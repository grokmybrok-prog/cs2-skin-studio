"""Concepts, assets, materials, charms, stickers, and editor documents."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db import new_id, utcnow
from backend.app.errors import APIError
from backend.app.models import Asset, Charm, Concept, EditorDocument, Material, Project, Sticker
from backend.app.schemas import (
    AssetKind,
    AssetUpdate,
    CharmDocument,
    ConceptCreate,
    ConceptUpdate,
    EditorKind,
    MaterialBody,
    MaterialUpdate,
    StickerDocument,
)
from backend.app.services.library import record_version, require_project
from storage.files import FileStore, validate_upload

ASSET_KINDS = {
    "reference",
    "albedo",
    "normal",
    "roughness",
    "metalness",
    "orm",
    "mask",
    "preview",
    "workshop_source",
    "other",
}
MEDIA_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".tga": "image/x-tga",
    ".json": "application/json",
    ".txt": "text/plain",
    ".zip": "application/zip",
}
TEST_LABEL = "TEST RESOURCE — not a real CS2 skin, not a Valve asset, and not for injection into CS2"


def _touch(session: Session, project: Project, message: str) -> None:
    record_version(session, project, kind="autosave", message=message, force=False)


def _concept_attributes(body: ConceptCreate) -> dict:
    attributes = dict(body.attributes)
    document = {
        "title_en": body.title_en,
        "title_ru": body.title_ru,
        "idea": body.idea,
        "negative_prompt": body.negative_prompt,
        "workshop_description_en": body.workshop_description_en,
        "workshop_description_ru": body.workshop_description_ru,
        "recommendations": body.recommendations,
        "wear": body.wear,
        "reflection": body.reflection,
        "placement": body.placement,
        "element_prompts": body.element_prompts,
    }
    document = {key: value for key, value in document.items() if value not in (None, "", {}, [])}
    if document:
        attributes["document"] = document
    if len(attributes) > 40:
        raise APIError(422, "validation_error", "Too many concept attributes.")
    return attributes


def create_concept(session: Session, project_id: str, body: ConceptCreate) -> Concept:
    project = require_project(session, project_id)
    row = Concept(
        project_id=project.id,
        title=body.title.strip(),
        prompt=body.prompt,
        style=body.style,
        palette=list(body.palette),
        notes=body.notes,
        weapon_label=body.weapon_label,
        test_resource=body.test_resource,
        attributes=_concept_attributes(body),
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(row)
    session.flush()
    _touch(session, project, "Концепт сохранён")
    session.commit()
    return row


def update_concept(session: Session, row: Concept, body: ConceptUpdate) -> Concept:
    data = body.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(row, key, value)
    row.updated_at = utcnow()
    project = require_project(session, row.project_id)
    _touch(session, project, "Концепт обновлён")
    session.commit()
    return row


def delete_concept(session: Session, row: Concept) -> None:
    project = require_project(session, row.project_id)
    session.delete(row)
    session.flush()
    _touch(session, project, "Концепт удалён")
    session.commit()


def list_concepts(session: Session, project_id: str) -> list[Concept]:
    require_project(session, project_id)
    return list(session.scalars(select(Concept).where(Concept.project_id == project_id).order_by(Concept.created_at)))


def get_concept(session: Session, concept_id: str) -> Concept:
    row = session.get(Concept, concept_id)
    if row is None:
        raise APIError(404, "not_found", "Concept not found.")
    return row


def create_asset_bytes(
    session: Session,
    store: FileStore,
    *,
    project_id: str,
    filename: str,
    data: bytes,
    kind: str,
    max_bytes: int,
    test_resource: bool = True,
    label: str = "",
    trusted_archive: bool = False,
    meta: dict | None = None,
) -> Asset:
    if kind not in ASSET_KINDS:
        raise APIError(422, "invalid_kind", "Unknown asset kind.")
    project = require_project(session, project_id)
    safe_name = validate_upload(filename, data, trusted_archive=trusted_archive)
    asset_id = new_id()
    relative = f"projects/{project.id}/assets/{asset_id}/{safe_name}"
    stored = store.put(relative, data, max_bytes=max_bytes)
    ext = "." + safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    row = Asset(
        id=asset_id,
        project_id=project.id,
        kind=kind,
        filename=safe_name,
        relative_path=stored,
        media_type=MEDIA_BY_EXT.get(ext, "application/octet-stream"),
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        label=label or (TEST_LABEL if test_resource else ""),
        test_resource=test_resource,
        meta=meta or {},
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    _touch(session, project, "Файл сохранён")
    session.commit()
    return row


def replace_asset_bytes(
    session: Session,
    store: FileStore,
    row: Asset,
    *,
    filename: str,
    data: bytes,
    max_bytes: int,
) -> Asset:
    safe_name = validate_upload(filename, data, trusted_archive=row.filename.endswith(".zip"))
    store.delete(row.relative_path)
    relative = f"projects/{row.project_id}/assets/{row.id}/{safe_name}"
    stored = store.put(relative, data, max_bytes=max_bytes)
    ext = "." + safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    row.filename = safe_name
    row.relative_path = stored
    row.media_type = MEDIA_BY_EXT.get(ext, "application/octet-stream")
    row.size_bytes = len(data)
    row.sha256 = hashlib.sha256(data).hexdigest()
    project = require_project(session, row.project_id)
    _touch(session, project, "Файл заменён")
    session.commit()
    return row


def update_asset(session: Session, row: Asset, body: AssetUpdate) -> Asset:
    if body.kind is not None:
        row.kind = body.kind
    if body.label is not None:
        row.label = body.label
    if body.test_resource is not None:
        row.test_resource = body.test_resource
    session.commit()
    return row


def delete_asset(session: Session, store: FileStore, row: Asset) -> None:
    store.delete(row.relative_path)
    project = require_project(session, row.project_id)
    session.delete(row)
    session.flush()
    _touch(session, project, "Файл удалён")
    session.commit()


def list_assets(session: Session, project_id: str) -> list[Asset]:
    require_project(session, project_id)
    return list(session.scalars(select(Asset).where(Asset.project_id == project_id).order_by(Asset.created_at)))


def get_asset(session: Session, asset_id: str) -> Asset:
    row = session.get(Asset, asset_id)
    if row is None:
        raise APIError(404, "not_found", "Asset not found.")
    return row


def _check_parameters(parameters: dict[str, Any]) -> None:
    if len(parameters) > 32:
        raise APIError(422, "validation_error", "Too many material parameters.")
    for key in parameters:
        if not key or len(key) > 64:
            raise APIError(422, "validation_error", "Invalid material parameter name.")


def create_material(session: Session, project_id: str, body: MaterialBody) -> Material:
    project = require_project(session, project_id)
    _check_parameters(body.parameters)
    row = Material(
        project_id=project.id,
        name=body.name.strip(),
        shader=body.shader,
        parameters=dict(body.parameters),
        texture_slots=dict(body.texture_slots),
        test_resource=body.test_resource,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(row)
    session.flush()
    _touch(session, project, "Материал сохранён")
    session.commit()
    return row


def update_material(session: Session, row: Material, body: MaterialUpdate) -> Material:
    if body.name is not None:
        row.name = body.name.strip()
    if body.parameters is not None:
        _check_parameters(body.parameters)
        row.parameters = dict(body.parameters)
    if body.texture_slots is not None:
        row.texture_slots = dict(body.texture_slots)
    if body.test_resource is not None:
        row.test_resource = body.test_resource
    row.updated_at = utcnow()
    project = require_project(session, row.project_id)
    _touch(session, project, "Материал обновлён")
    session.commit()
    return row


def delete_material(session: Session, row: Material) -> None:
    project = require_project(session, row.project_id)
    session.delete(row)
    session.flush()
    _touch(session, project, "Материал удалён")
    session.commit()


def list_materials(session: Session, project_id: str) -> list[Material]:
    require_project(session, project_id)
    return list(session.scalars(select(Material).where(Material.project_id == project_id).order_by(Material.created_at)))


def get_material(session: Session, material_id: str) -> Material:
    row = session.get(Material, material_id)
    if row is None:
        raise APIError(404, "not_found", "Material not found.")
    return row


def create_charm(session: Session, project_id: str, body: CharmDocument) -> Charm:
    project = require_project(session, project_id)
    row = Charm(
        project_id=project.id,
        name=body.name.strip(),
        document=body.model_dump(),
        test_resource=body.test_resource,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(row)
    session.flush()
    _touch(session, project, "Брелок сохранён")
    session.commit()
    return row


def update_charm(session: Session, row: Charm, body: CharmDocument) -> Charm:
    row.name = body.name.strip()
    row.document = body.model_dump()
    row.test_resource = body.test_resource
    row.updated_at = utcnow()
    project = require_project(session, row.project_id)
    _touch(session, project, "Брелок обновлён")
    session.commit()
    return row


def delete_charm(session: Session, row: Charm) -> None:
    project = require_project(session, row.project_id)
    session.delete(row)
    session.flush()
    _touch(session, project, "Брелок удалён")
    session.commit()


def list_charms(session: Session, project_id: str) -> list[Charm]:
    require_project(session, project_id)
    return list(session.scalars(select(Charm).where(Charm.project_id == project_id).order_by(Charm.created_at)))


def get_charm(session: Session, charm_id: str) -> Charm:
    row = session.get(Charm, charm_id)
    if row is None:
        raise APIError(404, "not_found", "Charm not found.")
    return row


def create_sticker(session: Session, project_id: str, body: StickerDocument) -> Sticker:
    project = require_project(session, project_id)
    row = Sticker(
        project_id=project.id,
        name=body.name.strip(),
        document=body.model_dump(),
        test_resource=body.test_resource,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(row)
    session.flush()
    _touch(session, project, "Наклейка сохранена")
    session.commit()
    return row


def update_sticker(session: Session, row: Sticker, body: StickerDocument) -> Sticker:
    row.name = body.name.strip()
    row.document = body.model_dump()
    row.test_resource = body.test_resource
    row.updated_at = utcnow()
    project = require_project(session, row.project_id)
    _touch(session, project, "Наклейка обновлена")
    session.commit()
    return row


def delete_sticker(session: Session, row: Sticker) -> None:
    project = require_project(session, row.project_id)
    session.delete(row)
    session.flush()
    _touch(session, project, "Наклейка удалена")
    session.commit()


def list_stickers(session: Session, project_id: str) -> list[Sticker]:
    require_project(session, project_id)
    return list(session.scalars(select(Sticker).where(Sticker.project_id == project_id).order_by(Sticker.created_at)))


def get_sticker(session: Session, sticker_id: str) -> Sticker:
    row = session.get(Sticker, sticker_id)
    if row is None:
        raise APIError(404, "not_found", "Sticker not found.")
    return row


def put_editor_document(session: Session, project_id: str, kind: EditorKind, document: dict) -> EditorDocument:
    encoded = json.dumps(document)
    if len(encoded) > 200_000:
        raise APIError(413, "too_large", "Editor document is too large.")
    project = require_project(session, project_id)
    row = session.scalar(select(EditorDocument).where(EditorDocument.project_id == project_id, EditorDocument.kind == kind))
    if row is None:
        row = EditorDocument(project_id=project_id, kind=kind, document=document, updated_at=utcnow())
        session.add(row)
    else:
        row.document = document
        row.updated_at = utcnow()
    session.flush()
    _touch(session, project, f"Документ редактора {kind}")
    session.commit()
    return row


def get_editor_document(session: Session, project_id: str, kind: str) -> EditorDocument:
    require_project(session, project_id)
    row = session.scalar(select(EditorDocument).where(EditorDocument.project_id == project_id, EditorDocument.kind == kind))
    if row is None:
        raise APIError(404, "not_found", "Editor document not found.")
    return row


def copy_asset_files(session: Session, store: FileStore, source_id: str, target_id: str, max_bytes: int) -> None:
    for row in session.scalars(select(Asset).where(Asset.project_id == source_id)):
        data = store.get(row.relative_path)
        asset_id = new_id()
        relative = f"projects/{target_id}/assets/{asset_id}/{row.filename}"
        stored = store.put(relative, data, max_bytes=max_bytes)
        session.add(
            Asset(
                id=asset_id,
                project_id=target_id,
                kind=row.kind,
                filename=row.filename,
                relative_path=stored,
                media_type=row.media_type,
                size_bytes=len(data),
                sha256=row.sha256,
                label=row.label,
                test_resource=row.test_resource,
                meta=dict(row.meta or {}),
                created_at=utcnow(),
            )
        )
    session.commit()
