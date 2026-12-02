"""Project library: versions, archive, search, collections, tags."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db import utcnow
from backend.app.errors import APIError
from backend.app.models import (
    Asset,
    Charm,
    Collection,
    Concept,
    EditorDocument,
    Material,
    Project,
    ProjectAction,
    ProjectVersion,
    Sticker,
    Tag,
)
from backend.app.schemas import (
    ActorNote,
    CollectionCreate,
    CollectionUpdate,
    ManualVersionRequest,
    ProjectCreate,
    ProjectGroup,
    ProjectListResponse,
    ProjectUpdate,
    PublishRequest,
    VerifyRequest,
)
from backend.app.serialize import collection_read, project_read
from projects.statuses import (
    ALL_STATUSES,
    FREE_STATUSES,
    PRIVILEGED_STATUSES,
    STATUS_LABELS_RU,
    StatusError,
    assert_patch_status,
    coerce_snapshot_status,
)


def _normalize_tag(name: str) -> str:
    cleaned = " ".join(name.strip().split())
    if not cleaned or len(cleaned) > 40:
        raise APIError(422, "invalid_tag", "Tags must be 1–40 characters.")
    return cleaned


def _get_or_create_tag(session: Session, name: str) -> Tag:
    cleaned = _normalize_tag(name)
    existing = session.scalar(select(Tag).where(func.lower(Tag.name) == cleaned.lower()))
    if existing:
        return existing
    tag = Tag(name=cleaned)
    session.add(tag)
    session.flush()
    return tag


def _set_tags(session: Session, project: Project, names: list[str]) -> None:
    project.tags = [_get_or_create_tag(session, name) for name in names]


def require_project(session: Session, project_id: str) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise APIError(404, "not_found", "Project not found.")
    return project


def require_collection(session: Session, collection_id: str) -> Collection:
    row = session.get(Collection, collection_id)
    if row is None:
        raise APIError(404, "not_found", "Collection not found.")
    return row


def _snapshot(session: Session, project: Project) -> dict:
    concepts = session.scalars(select(Concept).where(Concept.project_id == project.id).order_by(Concept.created_at)).all()
    materials = session.scalars(select(Material).where(Material.project_id == project.id).order_by(Material.created_at)).all()
    charms = session.scalars(select(Charm).where(Charm.project_id == project.id).order_by(Charm.created_at)).all()
    stickers = session.scalars(select(Sticker).where(Sticker.project_id == project.id).order_by(Sticker.created_at)).all()
    editors = session.scalars(
        select(EditorDocument).where(EditorDocument.project_id == project.id).order_by(EditorDocument.kind)
    ).all()
    return {
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "favorite": project.favorite,
        "collection_id": project.collection_id,
        "weapon_label": project.weapon_label,
        "tags": sorted(tag.name for tag in project.tags),
        "concepts": [
            {
                "id": row.id,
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
        "materials": [
            {
                "id": row.id,
                "name": row.name,
                "shader": row.shader,
                "parameters": row.parameters,
                "texture_slots": row.texture_slots,
                "test_resource": row.test_resource,
            }
            for row in materials
        ],
        "charms": [
            {"id": row.id, "name": row.name, "document": row.document, "test_resource": row.test_resource} for row in charms
        ],
        "stickers": [
            {"id": row.id, "name": row.name, "document": row.document, "test_resource": row.test_resource}
            for row in stickers
        ],
        "editor_documents": [{"kind": row.kind, "document": row.document} for row in editors],
    }


def _hash_snapshot(snapshot: dict) -> str:
    blob = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def record_version(
    session: Session,
    project: Project,
    *,
    kind: str,
    message: str,
    force: bool = False,
) -> ProjectVersion | None:
    snapshot = _snapshot(session, project)
    digest = _hash_snapshot(snapshot)
    if not force and kind == "autosave" and digest == project.content_hash:
        return None
    project.content_hash = digest
    project.updated_at = utcnow()
    number = session.scalar(select(func.max(ProjectVersion.number)).where(ProjectVersion.project_id == project.id)) or 0
    version = ProjectVersion(
        project_id=project.id,
        number=int(number) + 1,
        kind=kind,
        message=message,
        snapshot=snapshot,
        created_at=utcnow(),
    )
    session.add(version)
    session.flush()
    return version


def record_action(
    session: Session,
    project: Project,
    *,
    action: str,
    actor: str,
    note: str = "",
    evidence: str = "",
) -> ProjectAction:
    row = ProjectAction(
        project_id=project.id,
        action=action,
        actor=actor,
        note=note,
        evidence=evidence,
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    return row


def create_project(session: Session, body: ProjectCreate) -> Project:
    if body.collection_id:
        require_collection(session, body.collection_id)
    project = Project(
        name=body.name.strip(),
        description=body.description,
        status="idea",
        archived=False,
        favorite=body.favorite,
        collection_id=body.collection_id,
        weapon_label=body.weapon_label,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(project)
    session.flush()
    _set_tags(session, project, body.tags)
    record_version(session, project, kind="create", message="Создание проекта", force=True)
    session.commit()
    return project


def update_project(session: Session, project: Project, body: ProjectUpdate) -> Project:
    if project.archived:
        raise APIError(409, "archived", "Archived projects cannot be edited. Restore them first.")
    if body.status is not None:
        try:
            assert_patch_status(body.status)
        except StatusError as exc:
            raise APIError(409, exc.code, exc.message) from exc
        project.status = body.status
    if body.name is not None:
        project.name = body.name.strip()
    if body.description is not None:
        project.description = body.description
    if body.weapon_label is not None:
        project.weapon_label = body.weapon_label
    if body.favorite is not None:
        project.favorite = body.favorite
    if body.clear_collection:
        project.collection_id = None
    elif body.collection_id is not None:
        require_collection(session, body.collection_id)
        project.collection_id = body.collection_id
    if body.tags is not None:
        _set_tags(session, project, body.tags)
    kind = "autosave" if body.autosave else "manual"
    record_version(session, project, kind=kind, message="Автосохранение" if body.autosave else "Ручное сохранение", force=not body.autosave)
    session.commit()
    return project


def delete_project(session: Session, project: Project) -> list[str]:
    paths = list(session.scalars(select(Asset.relative_path).where(Asset.project_id == project.id)))
    session.delete(project)
    session.commit()
    return paths


def duplicate_project(session: Session, project: Project, actor: str) -> Project:
    copy = Project(
        name=f"Копия — {project.name}"[:200],
        description=project.description,
        status="idea",
        archived=False,
        favorite=False,
        collection_id=project.collection_id,
        weapon_label=project.weapon_label,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(copy)
    session.flush()
    _set_tags(session, copy, [tag.name for tag in project.tags])
    for row in session.scalars(select(Concept).where(Concept.project_id == project.id)):
        session.add(
            Concept(
                project_id=copy.id,
                title=row.title,
                prompt=row.prompt,
                style=row.style,
                palette=list(row.palette or []),
                notes=row.notes,
                weapon_label=row.weapon_label,
                test_resource=row.test_resource,
                attributes=dict(row.attributes or {}),
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in session.scalars(select(Material).where(Material.project_id == project.id)):
        session.add(
            Material(
                project_id=copy.id,
                name=row.name,
                shader=row.shader,
                parameters=dict(row.parameters or {}),
                texture_slots=dict(row.texture_slots or {}),
                test_resource=row.test_resource,
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in session.scalars(select(Charm).where(Charm.project_id == project.id)):
        session.add(
            Charm(
                project_id=copy.id,
                name=row.name,
                document=dict(row.document),
                test_resource=row.test_resource,
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in session.scalars(select(Sticker).where(Sticker.project_id == project.id)):
        session.add(
            Sticker(
                project_id=copy.id,
                name=row.name,
                document=dict(row.document),
                test_resource=row.test_resource,
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in session.scalars(select(EditorDocument).where(EditorDocument.project_id == project.id)):
        session.add(EditorDocument(project_id=copy.id, kind=row.kind, document=dict(row.document), updated_at=utcnow()))
    session.flush()
    record_action(session, copy, action="duplicate", actor=actor, note=f"Скопирован из {project.id}")
    record_version(session, copy, kind="duplicate", message=f"Копия {project.id}", force=True)
    session.commit()
    return copy


def archive_project(session: Session, project: Project, body: ActorNote) -> Project:
    if project.archived:
        return project
    project.previous_status = project.status
    project.archived = True
    project.archived_at = utcnow()
    record_action(session, project, action="archive", actor=body.actor, note=body.note)
    record_version(session, project, kind="archive", message="Архив", force=True)
    session.commit()
    return project


def restore_archived(session: Session, project: Project, body: ActorNote) -> Project:
    if not project.archived:
        raise APIError(409, "not_archived", "Project is not archived.")
    project.archived = False
    project.archived_at = None
    record_action(session, project, action="restore", actor=body.actor, note=body.note or "Возвращён из архива")
    record_version(session, project, kind="restore", message="Восстановление из архива", force=True)
    session.commit()
    return project


def verify_project(session: Session, project: Project, body: VerifyRequest) -> Project:
    if project.archived:
        raise APIError(409, "archived", "Archived projects cannot be verified.")
    if project.status == "published":
        raise APIError(409, "published", "Published projects stay published until a person changes them.")
    project.previous_status = project.status
    project.status = "verified"
    record_action(
        session,
        project,
        action="verify",
        actor=body.actor,
        note=body.note,
        evidence=body.evidence,
    )
    record_version(session, project, kind="verify", message="Проверен человеком", force=True)
    session.commit()
    return project


def publish_project(session: Session, project: Project, body: PublishRequest) -> Project:
    if project.status != "verified":
        raise APIError(
            409,
            "not_verified",
            "Publish requires a recorded verify action first. Status is not set automatically.",
        )
    project.previous_status = project.status
    project.status = "published"
    record_action(
        session,
        project,
        action="publish",
        actor=body.actor,
        note=body.note,
        evidence=body.destination,
    )
    record_version(session, project, kind="publish", message=f"Публикация: {body.destination}", force=True)
    session.commit()
    return project


def list_versions(session: Session, project_id: str) -> list[ProjectVersion]:
    return list(
        session.scalars(
            select(ProjectVersion).where(ProjectVersion.project_id == project_id).order_by(ProjectVersion.number.desc())
        )
    )


def get_version(session: Session, project_id: str, version_id: str) -> ProjectVersion:
    row = session.get(ProjectVersion, version_id)
    if row is None or row.project_id != project_id:
        raise APIError(404, "not_found", "Version not found.")
    return row


def restore_version(session: Session, project: Project, version: ProjectVersion, actor: str) -> Project:
    if project.archived:
        raise APIError(409, "archived", "Restore the project from the archive before restoring a version.")
    _apply_snapshot(session, project, version.snapshot)
    record_action(
        session,
        project,
        action="restore_version",
        actor=actor,
        note=f"Восстановлена версия {version.number}",
    )
    record_version(session, project, kind="restore", message=f"Откат к версии {version.number}", force=True)
    session.commit()
    return project


def _apply_snapshot(session: Session, project: Project, snapshot: dict) -> None:
    project.name = snapshot["name"]
    project.description = snapshot.get("description") or ""
    project.favorite = bool(snapshot.get("favorite"))
    project.collection_id = snapshot.get("collection_id")
    project.weapon_label = snapshot.get("weapon_label")
    project.status = coerce_snapshot_status(snapshot.get("status"), current=project.status)
    _set_tags(session, project, list(snapshot.get("tags") or []))
    session.query(Concept).filter(Concept.project_id == project.id).delete()
    session.query(Material).filter(Material.project_id == project.id).delete()
    session.query(Charm).filter(Charm.project_id == project.id).delete()
    session.query(Sticker).filter(Sticker.project_id == project.id).delete()
    session.query(EditorDocument).filter(EditorDocument.project_id == project.id).delete()
    session.flush()
    for row in snapshot.get("concepts") or []:
        session.add(
            Concept(
                id=row["id"],
                project_id=project.id,
                title=row["title"],
                prompt=row["prompt"],
                style=row.get("style"),
                palette=row.get("palette") or [],
                notes=row.get("notes") or "",
                weapon_label=row.get("weapon_label"),
                test_resource=bool(row.get("test_resource", True)),
                attributes=row.get("attributes") or {},
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in snapshot.get("materials") or []:
        session.add(
            Material(
                id=row["id"],
                project_id=project.id,
                name=row["name"],
                shader=row["shader"],
                parameters=row.get("parameters") or {},
                texture_slots=row.get("texture_slots") or {},
                test_resource=bool(row.get("test_resource", True)),
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in snapshot.get("charms") or []:
        session.add(
            Charm(
                id=row["id"],
                project_id=project.id,
                name=row["name"],
                document=row.get("document") or {},
                test_resource=bool(row.get("test_resource", True)),
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in snapshot.get("stickers") or []:
        session.add(
            Sticker(
                id=row["id"],
                project_id=project.id,
                name=row["name"],
                document=row.get("document") or {},
                test_resource=bool(row.get("test_resource", True)),
                created_at=utcnow(),
                updated_at=utcnow(),
            )
        )
    for row in snapshot.get("editor_documents") or []:
        session.add(
            EditorDocument(project_id=project.id, kind=row["kind"], document=row.get("document") or {}, updated_at=utcnow())
        )
    session.flush()


def manual_version(session: Session, project: Project, body: ManualVersionRequest) -> ProjectVersion:
    version = record_version(session, project, kind="manual", message=body.message, force=True)
    session.commit()
    assert version is not None
    return version


def list_projects(
    session: Session,
    *,
    q: str | None,
    status: str | None,
    tag: str | None,
    collection_id: str | None,
    favorite: bool | None,
    weapon_label: str | None,
    archived: bool | None,
    group_by: str | None,
    limit: int,
    offset: int,
) -> ProjectListResponse:
    if status and status not in ALL_STATUSES:
        raise APIError(422, "invalid_status", "Unknown status filter.")
    if group_by not in {None, "collection"}:
        raise APIError(422, "invalid_group", "group_by must be 'collection'.")
    stmt = select(Project)
    if status:
        stmt = stmt.where(Project.status == status)
    if favorite is not None:
        stmt = stmt.where(Project.favorite == favorite)
    if archived is not None:
        stmt = stmt.where(Project.archived == archived)
    if collection_id:
        stmt = stmt.where(Project.collection_id == collection_id)
    stmt = stmt.order_by(Project.updated_at.desc())
    rows = list(session.scalars(stmt))
    # Case folding happens in Python. SQLite lower() does not fold Cyrillic.
    if weapon_label:
        needle = weapon_label.casefold()
        rows = [row for row in rows if (row.weapon_label or "").casefold() == needle]
    if tag:
        needle = tag.strip().casefold()
        rows = [row for row in rows if any(item.name.casefold() == needle for item in row.tags)]
    if q:
        needle = q.casefold()
        rows = [
            row
            for row in rows
            if needle
            in " ".join(
                [row.name, row.description or "", row.weapon_label or "", *(item.name for item in row.tags)]
            ).casefold()
        ]
    total = len(rows)
    page = rows if group_by else rows[offset : offset + limit]
    items = [project_read(row) for row in page]
    groups = None
    if group_by == "collection":
        collection_ids = [item.collection_id for item in items if item.collection_id]
        name_rows = (
            session.scalars(select(Collection).where(Collection.id.in_(collection_ids))).all() if collection_ids else []
        )
        names = {row.id: row.name for row in name_rows}
        buckets: dict[str | None, list] = defaultdict(list)
        for item in items:
            buckets[item.collection_id].append(item)
        groups = [
            ProjectGroup(
                collection_id=key,
                collection_name=names.get(key) if key else None,
                projects=value,
            )
            for key, value in buckets.items()
        ]
        groups.sort(key=lambda group: (group.collection_name is None, group.collection_name or ""))
    return ProjectListResponse(items=items, total=total, groups=groups)


def create_collection(session: Session, body: CollectionCreate) -> Collection:
    row = Collection(name=body.name.strip(), description=body.description, created_at=utcnow(), updated_at=utcnow())
    session.add(row)
    session.commit()
    return row


def update_collection(session: Session, row: Collection, body: CollectionUpdate) -> Collection:
    if body.name is not None:
        row.name = body.name.strip()
    if body.description is not None:
        row.description = body.description
    row.updated_at = utcnow()
    session.commit()
    return row


def delete_collection(session: Session, row: Collection) -> None:
    session.query(Project).filter(Project.collection_id == row.id).update({Project.collection_id: None})
    session.delete(row)
    session.commit()


def collection_project_count(session: Session, collection_id: str) -> int:
    return int(session.scalar(select(func.count()).select_from(Project).where(Project.collection_id == collection_id)) or 0)


def list_collections(session: Session) -> list[tuple[Collection, int]]:
    rows = list(session.scalars(select(Collection).order_by(Collection.name)))
    return [(row, collection_project_count(session, row.id)) for row in rows]


def projects_in_collection(session: Session, collection_id: str) -> list[Project]:
    return list(session.scalars(select(Project).where(Project.collection_id == collection_id).order_by(Project.name)))


def list_actions(session: Session, project_id: str) -> list[ProjectAction]:
    return list(
        session.scalars(
            select(ProjectAction).where(ProjectAction.project_id == project_id).order_by(ProjectAction.created_at)
        )
    )


def list_tags(session: Session) -> list[str]:
    return list(session.scalars(select(Tag.name).order_by(Tag.name)))


def mark_project_status(session: Session, project_id: str, status: str) -> None:
    """Queue-driven status. Refuses privileged statuses."""
    if status in PRIVILEGED_STATUSES:
        return
    project = session.get(Project, project_id)
    if project is None or project.archived or project.status in PRIVILEGED_STATUSES:
        return
    if status not in FREE_STATUSES:
        return
    project.status = status
    project.updated_at = utcnow()
    session.commit()
