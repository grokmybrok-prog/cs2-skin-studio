"""Concepts, assets, materials, charms, stickers, and editor documents."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.app.deps import get_session
from backend.app.errors import APIError
from backend.app.schemas import (
    AssetRead,
    AssetUpdate,
    CharmDocument,
    CharmRead,
    ConceptCreate,
    ConceptRead,
    ConceptUpdate,
    EditorDocumentBody,
    EditorDocumentRead,
    EditorKind,
    MaterialBody,
    MaterialRead,
    MaterialUpdate,
    StickerDocument,
    StickerRead,
)
from backend.app.serialize import asset_read, charm_read, concept_read, editor_read, material_read, sticker_read
from backend.app.services.content import (
    create_asset_bytes,
    create_charm,
    create_concept,
    create_material,
    create_sticker,
    delete_asset,
    delete_charm,
    delete_concept,
    delete_material,
    delete_sticker,
    get_asset,
    get_charm,
    get_concept,
    get_editor_document,
    get_material,
    get_sticker,
    list_assets,
    list_charms,
    list_concepts,
    list_materials,
    list_stickers,
    put_editor_document,
    replace_asset_bytes,
    update_asset,
    update_charm,
    update_concept,
    update_material,
    update_sticker,
)
from backend.app.services.library import require_project
from backend.app.services.limits import effective_limits

router = APIRouter(prefix="/api/v1", tags=["content"])


def _read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise APIError(413, "too_large", "Upload exceeds the configured size limit.")
    if not data:
        raise APIError(400, "empty_upload", "Upload is empty.")
    return data


@router.post("/projects/{project_id}/concepts", response_model=ConceptRead, status_code=201)
def post_concept(project_id: str, body: ConceptCreate, session: Session = Depends(get_session)) -> ConceptRead:
    return concept_read(create_concept(session, project_id, body))


@router.get("/projects/{project_id}/concepts", response_model=list[ConceptRead])
def get_concepts(project_id: str, session: Session = Depends(get_session)) -> list[ConceptRead]:
    return [concept_read(row) for row in list_concepts(session, project_id)]


@router.get("/concepts/{concept_id}", response_model=ConceptRead)
def get_one_concept(concept_id: str, session: Session = Depends(get_session)) -> ConceptRead:
    return concept_read(get_concept(session, concept_id))


@router.patch("/concepts/{concept_id}", response_model=ConceptRead)
def patch_concept(concept_id: str, body: ConceptUpdate, session: Session = Depends(get_session)) -> ConceptRead:
    return concept_read(update_concept(session, get_concept(session, concept_id), body))


@router.delete("/concepts/{concept_id}", status_code=204)
def remove_concept(concept_id: str, session: Session = Depends(get_session)) -> None:
    delete_concept(session, get_concept(session, concept_id))


@router.post("/projects/{project_id}/assets", response_model=AssetRead, status_code=201, tags=["assets"])
def post_asset(
    project_id: str,
    request: Request,
    session: Session = Depends(get_session),
    file: UploadFile = File(...),
    kind: str = Form(default="reference"),
    test_resource: bool = Form(default=True),
    label: str = Form(default=""),
) -> AssetRead:
    require_project(session, project_id)
    limits = effective_limits(session, request.app.state.platform.settings.limits)
    data = _read_limited(file, limits.max_upload_bytes)
    row = create_asset_bytes(
        session,
        request.app.state.platform.store,
        project_id=project_id,
        filename=file.filename or "upload.bin",
        data=data,
        kind=kind,
        max_bytes=limits.max_upload_bytes,
        test_resource=test_resource,
        label=label[:500],
    )
    return asset_read(row)


@router.get("/projects/{project_id}/assets", response_model=list[AssetRead], tags=["assets"])
def get_assets(project_id: str, session: Session = Depends(get_session)) -> list[AssetRead]:
    return [asset_read(row) for row in list_assets(session, project_id)]


@router.get("/assets/{asset_id}", response_model=AssetRead, tags=["assets"])
def get_one_asset(asset_id: str, session: Session = Depends(get_session)) -> AssetRead:
    return asset_read(get_asset(session, asset_id))


@router.get("/assets/{asset_id}/content", tags=["assets"])
def download_asset(asset_id: str, request: Request, session: Session = Depends(get_session)) -> Response:
    row = get_asset(session, asset_id)
    data = request.app.state.platform.store.get(row.relative_path)
    return Response(
        content=data,
        media_type=row.media_type,
        headers={"Content-Disposition": f'attachment; filename="{row.filename}"'},
    )


@router.patch("/assets/{asset_id}", response_model=AssetRead, tags=["assets"])
def patch_asset(asset_id: str, body: AssetUpdate, session: Session = Depends(get_session)) -> AssetRead:
    return asset_read(update_asset(session, get_asset(session, asset_id), body))


@router.put("/assets/{asset_id}/content", response_model=AssetRead, tags=["assets"])
def put_asset_content(
    asset_id: str,
    request: Request,
    session: Session = Depends(get_session),
    file: UploadFile = File(...),
) -> AssetRead:
    row = get_asset(session, asset_id)
    limits = effective_limits(session, request.app.state.platform.settings.limits)
    data = _read_limited(file, limits.max_upload_bytes)
    updated = replace_asset_bytes(
        session,
        request.app.state.platform.store,
        row,
        filename=file.filename or row.filename,
        data=data,
        max_bytes=limits.max_upload_bytes,
    )
    return asset_read(updated)


@router.delete("/assets/{asset_id}", status_code=204, tags=["assets"])
def remove_asset(asset_id: str, request: Request, session: Session = Depends(get_session)) -> None:
    delete_asset(session, request.app.state.platform.store, get_asset(session, asset_id))


@router.post("/projects/{project_id}/materials", response_model=MaterialRead, status_code=201, tags=["materials"])
def post_material(project_id: str, body: MaterialBody, session: Session = Depends(get_session)) -> MaterialRead:
    return material_read(create_material(session, project_id, body))


@router.get("/projects/{project_id}/materials", response_model=list[MaterialRead], tags=["materials"])
def get_materials(project_id: str, session: Session = Depends(get_session)) -> list[MaterialRead]:
    return [material_read(row) for row in list_materials(session, project_id)]


@router.get("/materials/{material_id}", response_model=MaterialRead, tags=["materials"])
def get_one_material(material_id: str, session: Session = Depends(get_session)) -> MaterialRead:
    return material_read(get_material(session, material_id))


@router.patch("/materials/{material_id}", response_model=MaterialRead, tags=["materials"])
def patch_material(material_id: str, body: MaterialUpdate, session: Session = Depends(get_session)) -> MaterialRead:
    return material_read(update_material(session, get_material(session, material_id), body))


@router.delete("/materials/{material_id}", status_code=204, tags=["materials"])
def remove_material(material_id: str, session: Session = Depends(get_session)) -> None:
    delete_material(session, get_material(session, material_id))


@router.post("/projects/{project_id}/charms", response_model=CharmRead, status_code=201, tags=["charms"])
def post_charm(project_id: str, body: CharmDocument, session: Session = Depends(get_session)) -> CharmRead:
    return charm_read(create_charm(session, project_id, body))


@router.get("/projects/{project_id}/charms", response_model=list[CharmRead], tags=["charms"])
def get_charms(project_id: str, session: Session = Depends(get_session)) -> list[CharmRead]:
    return [charm_read(row) for row in list_charms(session, project_id)]


@router.get("/charms/{charm_id}", response_model=CharmRead, tags=["charms"])
def get_one_charm(charm_id: str, session: Session = Depends(get_session)) -> CharmRead:
    return charm_read(get_charm(session, charm_id))


@router.put("/charms/{charm_id}", response_model=CharmRead, tags=["charms"])
def put_charm(charm_id: str, body: CharmDocument, session: Session = Depends(get_session)) -> CharmRead:
    return charm_read(update_charm(session, get_charm(session, charm_id), body))


@router.delete("/charms/{charm_id}", status_code=204, tags=["charms"])
def remove_charm(charm_id: str, session: Session = Depends(get_session)) -> None:
    delete_charm(session, get_charm(session, charm_id))


@router.post("/projects/{project_id}/stickers", response_model=StickerRead, status_code=201, tags=["stickers"])
def post_sticker(project_id: str, body: StickerDocument, session: Session = Depends(get_session)) -> StickerRead:
    return sticker_read(create_sticker(session, project_id, body))


@router.get("/projects/{project_id}/stickers", response_model=list[StickerRead], tags=["stickers"])
def get_stickers(project_id: str, session: Session = Depends(get_session)) -> list[StickerRead]:
    return [sticker_read(row) for row in list_stickers(session, project_id)]


@router.get("/stickers/{sticker_id}", response_model=StickerRead, tags=["stickers"])
def get_one_sticker(sticker_id: str, session: Session = Depends(get_session)) -> StickerRead:
    return sticker_read(get_sticker(session, sticker_id))


@router.put("/stickers/{sticker_id}", response_model=StickerRead, tags=["stickers"])
def put_sticker(sticker_id: str, body: StickerDocument, session: Session = Depends(get_session)) -> StickerRead:
    return sticker_read(update_sticker(session, get_sticker(session, sticker_id), body))


@router.delete("/stickers/{sticker_id}", status_code=204, tags=["stickers"])
def remove_sticker(sticker_id: str, session: Session = Depends(get_session)) -> None:
    delete_sticker(session, get_sticker(session, sticker_id))


@router.get("/projects/{project_id}/editors/{kind}", response_model=EditorDocumentRead, tags=["editors"])
def get_editor(project_id: str, kind: EditorKind, session: Session = Depends(get_session)) -> EditorDocumentRead:
    return editor_read(get_editor_document(session, project_id, kind))


@router.put("/projects/{project_id}/editors/{kind}", response_model=EditorDocumentRead, tags=["editors"])
def put_editor(
    project_id: str, kind: EditorKind, body: EditorDocumentBody, session: Session = Depends(get_session)
) -> EditorDocumentRead:
    return editor_read(put_editor_document(session, project_id, kind, body.document))
