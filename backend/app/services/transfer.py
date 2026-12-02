"""Project source import/export and backups. Not a Steam workshop upload."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db import new_id, utcnow
from backend.app.errors import APIError
from backend.app.models import Asset, Backup, Charm, Concept, EditorDocument, Material, Project, Sticker
from backend.app.schemas import ProjectCreate
from backend.app.services.library import create_project, record_action, require_project
from storage.files import FileStore, PathTraversalError, safe_relative, validate_upload

FORMAT = "cs2ss-project-source"
FORMAT_VERSION = 1
EXPORT_LABEL = (
    "Project source export. Not a CS2 workshop item, not a Valve asset, and not for injection into the game."
)


def _zip_name_ok(name: str) -> str:
    try:
        return safe_relative(name)
    except PathTraversalError as exc:
        raise APIError(400, "path_traversal", "Archive contains an unsafe path.") from exc


def export_project_bytes(session: Session, store: FileStore, project: Project) -> bytes:
    concepts = list(session.scalars(select(Concept).where(Concept.project_id == project.id)))
    materials = list(session.scalars(select(Material).where(Material.project_id == project.id)))
    charms = list(session.scalars(select(Charm).where(Charm.project_id == project.id)))
    stickers = list(session.scalars(select(Sticker).where(Sticker.project_id == project.id)))
    editors = list(session.scalars(select(EditorDocument).where(EditorDocument.project_id == project.id)))
    assets = list(session.scalars(select(Asset).where(Asset.project_id == project.id)))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": FORMAT,
                    "version": FORMAT_VERSION,
                    "label": EXPORT_LABEL,
                    "game_injection": False,
                    "vac_interaction": False,
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
        archive.writestr(
            "project.json",
            json.dumps(
                {
                    "name": project.name,
                    "description": project.description,
                    "status": project.status,
                    "favorite": project.favorite,
                    "weapon_label": project.weapon_label,
                    "tags": [tag.name for tag in project.tags],
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
        archive.writestr(
            "concepts.json",
            json.dumps(
                [
                    {
                        "title": row.title,
                        "prompt": row.prompt,
                        "style": row.style,
                        "palette": row.palette,
                        "notes": row.notes,
                        "weapon_label": row.weapon_label,
                        "test_resource": row.test_resource,
                        "attributes": row.attributes,
                    }
                    for row in concepts
                ],
                ensure_ascii=False,
            ),
        )
        archive.writestr(
            "materials.json",
            json.dumps(
                [
                    {
                        "name": row.name,
                        "shader": row.shader,
                        "parameters": row.parameters,
                        "texture_slots": {},
                        "test_resource": row.test_resource,
                    }
                    for row in materials
                ],
                ensure_ascii=False,
            ),
        )
        archive.writestr(
            "charms.json",
            json.dumps([{"name": row.name, "document": row.document, "test_resource": row.test_resource} for row in charms], ensure_ascii=False),
        )
        archive.writestr(
            "stickers.json",
            json.dumps(
                [{"name": row.name, "document": row.document, "test_resource": row.test_resource} for row in stickers],
                ensure_ascii=False,
            ),
        )
        archive.writestr(
            "editor_documents.json",
            json.dumps([{"kind": row.kind, "document": row.document} for row in editors], ensure_ascii=False),
        )
        index = []
        for row in assets:
            arcname = _zip_name_ok(f"assets/{row.id}/{row.filename}")
            archive.writestr(arcname, store.get(row.relative_path))
            index.append(
                {
                    "filename": row.filename,
                    "kind": row.kind,
                    "arcname": arcname,
                    "test_resource": row.test_resource,
                    "label": row.label,
                    "media_type": row.media_type,
                }
            )
        archive.writestr("assets/index.json", json.dumps(index, ensure_ascii=False))
        archive.writestr(
            "README.txt",
            EXPORT_LABEL + "\nThis archive is project source for the local studio. Do not drop it into CS2.\n",
        )
    return buffer.getvalue()


def import_project_bytes(
    session: Session,
    store: FileStore,
    data: bytes,
    *,
    max_zip_bytes: int,
    max_upload_bytes: int,
    actor: str,
) -> Project:
    if len(data) > max_zip_bytes:
        raise APIError(413, "too_large", "Archive exceeds the configured size limit.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise APIError(400, "bad_archive", "Upload is not a zip archive.") from exc
    total = 0
    for info in archive.infolist():
        _zip_name_ok(info.filename) if info.filename not in {"", "/"} and not info.is_dir() else None
        if info.is_dir():
            continue
        _zip_name_ok(info.filename.rstrip("/"))
        total += info.file_size
        if info.file_size > max_upload_bytes or total > max_zip_bytes:
            raise APIError(413, "too_large", "Archive expands beyond the configured size limit.")
    try:
        manifest = json.loads(archive.read("manifest.json"))
    except KeyError as exc:
        raise APIError(400, "bad_archive", "manifest.json is required.") from exc
    except json.JSONDecodeError as exc:
        raise APIError(400, "bad_archive", "manifest.json is not valid JSON.") from exc
    if manifest.get("format") != FORMAT or manifest.get("version") != FORMAT_VERSION:
        raise APIError(400, "bad_archive", "Unsupported project source format.")
    try:
        project_json = json.loads(archive.read("project.json"))
    except (KeyError, json.JSONDecodeError) as exc:
        raise APIError(400, "bad_archive", "project.json is missing or invalid.") from exc
    body = ProjectCreate(
        name=str(project_json.get("name") or "Импорт")[:200],
        description=str(project_json.get("description") or "")[:8000],
        weapon_label=project_json.get("weapon_label"),
        tags=list(project_json.get("tags") or [])[:32],
        favorite=bool(project_json.get("favorite")),
    )
    project = create_project(session, body)
    requested = project_json.get("status")
    note = "Импорт исходников проекта."
    if requested in {"verified", "published"}:
        note += " Привилегированный статус из архива не применён."
    _import_children(session, store, archive, project, max_upload_bytes)
    record_action(session, project, action="import", actor=actor, note=note, evidence=EXPORT_LABEL)
    session.commit()
    return project


def _import_children(session: Session, store: FileStore, archive: zipfile.ZipFile, project: Project, max_bytes: int) -> None:
    from backend.app.schemas import CharmDocument, ConceptCreate, MaterialBody, StickerDocument

    def load(name: str):
        try:
            return json.loads(archive.read(name))
        except KeyError:
            return []

    for raw in load("concepts.json"):
        create_raw = ConceptCreate.model_validate(raw)
        from backend.app.services.content import create_concept

        create_concept(session, project.id, create_raw)
    for raw in load("materials.json"):
        if raw.get("shader") != "studio_pbr_stub":
            raw["shader"] = "studio_pbr_stub"
        raw["texture_slots"] = {}
        from backend.app.services.content import create_material

        create_material(session, project.id, MaterialBody.model_validate(raw))
    for raw in load("charms.json"):
        document = CharmDocument.model_validate(raw["document"])
        from backend.app.services.content import create_charm

        create_charm(session, project.id, document)
    for raw in load("stickers.json"):
        document = StickerDocument.model_validate(raw["document"])
        from backend.app.services.content import create_sticker

        create_sticker(session, project.id, document)
    for raw in load("editor_documents.json"):
        from backend.app.services.content import put_editor_document

        put_editor_document(session, project.id, raw["kind"], raw.get("document") or {})
    try:
        index = json.loads(archive.read("assets/index.json"))
    except KeyError:
        index = []
    from backend.app.services.content import create_asset_bytes

    for item in index:
        arcname = _zip_name_ok(item["arcname"])
        blob = archive.read(arcname)
        trusted = str(item.get("filename", "")).lower().endswith(".zip")
        create_asset_bytes(
            session,
            store,
            project_id=project.id,
            filename=item["filename"],
            data=blob,
            kind=item.get("kind") or "other",
            max_bytes=max_bytes,
            test_resource=bool(item.get("test_resource", True)),
            label=item.get("label") or "",
            trusted_archive=trusted,
        )


def create_backup(
    session: Session,
    store: FileStore,
    backup_dir: Path,
    project: Project,
    *,
    note: str,
) -> Backup:
    payload = export_project_bytes(session, store, project)
    backup_id = new_id()
    backup_dir.mkdir(parents=True, exist_ok=True)
    path = backup_dir / f"{backup_id}.zip"
    path.write_bytes(payload)
    row = Backup(
        id=backup_id,
        project_id=project.id,
        relative_path=path.name,
        size_bytes=len(payload),
        note=note,
        created_at=utcnow(),
    )
    session.add(row)
    session.commit()
    return row


def list_backups(session: Session, project_id: str) -> list[Backup]:
    require_project(session, project_id)
    return list(session.scalars(select(Backup).where(Backup.project_id == project_id).order_by(Backup.created_at.desc())))


def get_backup(session: Session, backup_id: str) -> Backup:
    row = session.get(Backup, backup_id)
    if row is None:
        raise APIError(404, "not_found", "Backup not found.")
    return row


def read_backup_bytes(backup_dir: Path, row: Backup) -> bytes:
    # The stored name is always "{uuid}.zip" produced by this service.
    safe_relative(row.relative_path)
    path = (backup_dir / row.relative_path).resolve()
    root = backup_dir.resolve()
    if root not in path.parents or not path.is_file():
        raise APIError(400, "path_traversal", "Backup path is not inside the backup directory.")
    return path.read_bytes()
