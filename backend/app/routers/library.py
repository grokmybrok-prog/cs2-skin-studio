"""Project library, collections, import/export, and backups."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.app.deps import get_session
from backend.app.errors import APIError
from backend.app.schemas import (
    ActorNote,
    BackupRead,
    CollectionCreate,
    CollectionRead,
    CollectionUpdate,
    ManualVersionRequest,
    ProjectCreate,
    ProjectListResponse,
    ProjectRead,
    ProjectUpdate,
    PublishRequest,
    VerifyRequest,
    VersionDetail,
    VersionRead,
    ActionRead,
)
from backend.app.serialize import (
    action_read,
    backup_read,
    collection_read,
    project_read,
    version_detail,
    version_read,
)
from backend.app.services.content import copy_asset_files
from backend.app.services.library import (
    archive_project,
    collection_project_count,
    create_collection,
    create_project,
    delete_collection,
    delete_project,
    duplicate_project,
    get_version,
    list_actions,
    list_collections,
    list_projects,
    list_tags,
    list_versions,
    manual_version,
    projects_in_collection,
    publish_project,
    require_collection,
    require_project,
    restore_archived,
    restore_version,
    update_collection,
    update_project,
    verify_project,
)
from backend.app.services.limits import effective_limits
from backend.app.services.transfer import (
    create_backup,
    export_project_bytes,
    get_backup,
    import_project_bytes,
    list_backups,
    read_backup_bytes,
)
from storage.files import StorageError

router = APIRouter(prefix="/api/v1", tags=["projects"])


def _limits(request: Request, session: Session):
    return effective_limits(session, request.app.state.platform.settings.limits)


@router.get("/project-statuses", tags=["projects"])
def project_statuses() -> list[dict]:
    from projects.statuses import PRIVILEGED_STATUSES, STATUS_LABELS_RU, STATUS_ORDER

    return [
        {
            "order": index,
            "slug": slug,
            "label_ru": STATUS_LABELS_RU[slug],
            "requires_recorded_action": slug in PRIVILEGED_STATUSES,
        }
        for index, slug in enumerate(STATUS_ORDER, start=1)
    ]


@router.get("/items", tags=["weapon_library"])
def items() -> dict:
    from weapon_library.catalog import ITEMS

    return {
        "implementation": "platform",
        "geometry_included": False,
        "note": "Names only. No CS2 meshes or Valve files are shipped.",
        "items": ITEMS,
    }


@router.post("/projects", response_model=ProjectRead, status_code=201)
def post_project(body: ProjectCreate, session: Session = Depends(get_session)) -> ProjectRead:
    return project_read(create_project(session, body))


@router.get("/projects", response_model=ProjectListResponse)
def get_projects(
    session: Session = Depends(get_session),
    q: str | None = Query(default=None, max_length=200),
    status: str | None = None,
    tag: str | None = Query(default=None, max_length=40),
    collection_id: str | None = None,
    favorite: bool | None = None,
    weapon_label: str | None = Query(default=None, max_length=80),
    archived: bool | None = None,
    group_by: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ProjectListResponse:
    return list_projects(
        session,
        q=q,
        status=status,
        tag=tag,
        collection_id=collection_id,
        favorite=favorite,
        weapon_label=weapon_label,
        archived=archived,
        group_by=group_by,
        limit=limit,
        offset=offset,
    )


@router.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(project_id: str, session: Session = Depends(get_session)) -> ProjectRead:
    return project_read(require_project(session, project_id))


@router.patch("/projects/{project_id}", response_model=ProjectRead)
def patch_project(project_id: str, body: ProjectUpdate, session: Session = Depends(get_session)) -> ProjectRead:
    project = require_project(session, project_id)
    return project_read(update_project(session, project, body))


@router.delete("/projects/{project_id}", status_code=204)
def remove_project(project_id: str, request: Request, session: Session = Depends(get_session)) -> None:
    project = require_project(session, project_id)
    store = request.app.state.platform.store
    paths = delete_project(session, project)
    for relative in paths:
        try:
            store.delete(relative)
        except StorageError:
            pass
    try:
        store.delete_tree(f"projects/{project_id}")
    except StorageError:
        pass


@router.post("/projects/{project_id}/duplicate", response_model=ProjectRead, status_code=201)
def post_duplicate(
    project_id: str, body: ActorNote, request: Request, session: Session = Depends(get_session)
) -> ProjectRead:
    source = require_project(session, project_id)
    copy = duplicate_project(session, source, body.actor)
    limits = _limits(request, session)
    copy_asset_files(session, request.app.state.platform.store, source.id, copy.id, limits.max_upload_bytes)
    return project_read(require_project(session, copy.id))


@router.post("/projects/{project_id}/archive", response_model=ProjectRead)
def post_archive(project_id: str, body: ActorNote, session: Session = Depends(get_session)) -> ProjectRead:
    return project_read(archive_project(session, require_project(session, project_id), body))


@router.post("/projects/{project_id}/restore", response_model=ProjectRead)
def post_restore(project_id: str, body: ActorNote, session: Session = Depends(get_session)) -> ProjectRead:
    return project_read(restore_archived(session, require_project(session, project_id), body))


@router.post("/projects/{project_id}/verify", response_model=ProjectRead)
def post_verify(project_id: str, body: VerifyRequest, session: Session = Depends(get_session)) -> ProjectRead:
    return project_read(verify_project(session, require_project(session, project_id), body))


@router.post("/projects/{project_id}/publish", response_model=ProjectRead)
def post_publish(project_id: str, body: PublishRequest, session: Session = Depends(get_session)) -> ProjectRead:
    return project_read(publish_project(session, require_project(session, project_id), body))


@router.get("/projects/{project_id}/actions", response_model=list[ActionRead])
def get_actions(project_id: str, session: Session = Depends(get_session)) -> list[ActionRead]:
    require_project(session, project_id)
    return [action_read(row) for row in list_actions(session, project_id)]


@router.get("/projects/{project_id}/versions", response_model=list[VersionRead])
def get_versions(project_id: str, session: Session = Depends(get_session)) -> list[VersionRead]:
    require_project(session, project_id)
    return [version_read(row) for row in list_versions(session, project_id)]


@router.post("/projects/{project_id}/versions", response_model=VersionRead, status_code=201)
def post_version(project_id: str, body: ManualVersionRequest, session: Session = Depends(get_session)) -> VersionRead:
    project = require_project(session, project_id)
    return version_read(manual_version(session, project, body))


@router.get("/projects/{project_id}/versions/{version_id}", response_model=VersionDetail)
def get_one_version(project_id: str, version_id: str, session: Session = Depends(get_session)) -> VersionDetail:
    require_project(session, project_id)
    return version_detail(get_version(session, project_id, version_id))


@router.post("/projects/{project_id}/versions/{version_id}/restore", response_model=ProjectRead)
def post_restore_version(
    project_id: str,
    version_id: str,
    body: ActorNote,
    session: Session = Depends(get_session),
) -> ProjectRead:
    project = require_project(session, project_id)
    version = get_version(session, project_id, version_id)
    return project_read(restore_version(session, project, version, body.actor))


@router.get("/projects/{project_id}/export")
def export_project(project_id: str, request: Request, session: Session = Depends(get_session)) -> Response:
    project = require_project(session, project_id)
    payload = export_project_bytes(session, request.app.state.platform.store, project)
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{project.id}-sources.zip"'},
    )


@router.post("/projects/import", response_model=ProjectRead, status_code=201)
async def import_project(
    request: Request,
    session: Session = Depends(get_session),
    actor: str = Query(min_length=1, max_length=120),
) -> ProjectRead:
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        raise APIError(400, "bad_archive", "Attach the export as form field 'file'.")
    limits = _limits(request, session)
    data = await upload.read(limits.max_zip_bytes + 1)
    project = import_project_bytes(
        session,
        request.app.state.platform.store,
        data,
        max_zip_bytes=limits.max_zip_bytes,
        max_upload_bytes=limits.max_upload_bytes,
        actor=actor,
    )
    return project_read(project)


@router.get("/tags", response_model=list[str], tags=["tags"])
def get_tags(session: Session = Depends(get_session)) -> list[str]:
    return list_tags(session)


@router.post("/collections", response_model=CollectionRead, status_code=201, tags=["collections"])
def post_collection(body: CollectionCreate, session: Session = Depends(get_session)) -> CollectionRead:
    row = create_collection(session, body)
    return collection_read(row, 0)


@router.get("/collections", response_model=list[CollectionRead], tags=["collections"])
def get_collections(session: Session = Depends(get_session)) -> list[CollectionRead]:
    return [collection_read(row, count) for row, count in list_collections(session)]


@router.get("/collections/{collection_id}", response_model=CollectionRead, tags=["collections"])
def get_collection(collection_id: str, session: Session = Depends(get_session)) -> CollectionRead:
    row = require_collection(session, collection_id)
    return collection_read(row, collection_project_count(session, row.id))


@router.patch("/collections/{collection_id}", response_model=CollectionRead, tags=["collections"])
def patch_collection(
    collection_id: str, body: CollectionUpdate, session: Session = Depends(get_session)
) -> CollectionRead:
    row = update_collection(session, require_collection(session, collection_id), body)
    return collection_read(row, collection_project_count(session, row.id))


@router.delete("/collections/{collection_id}", status_code=204, tags=["collections"])
def remove_collection(collection_id: str, session: Session = Depends(get_session)) -> None:
    delete_collection(session, require_collection(session, collection_id))


@router.get("/collections/{collection_id}/projects", response_model=list[ProjectRead], tags=["collections"])
def get_collection_projects(collection_id: str, session: Session = Depends(get_session)) -> list[ProjectRead]:
    require_collection(session, collection_id)
    return [project_read(row) for row in projects_in_collection(session, collection_id)]


@router.post("/projects/{project_id}/backups", response_model=BackupRead, status_code=201, tags=["backups"])
def post_backup(
    project_id: str,
    request: Request,
    session: Session = Depends(get_session),
    note: str = Query(default="", max_length=400),
) -> BackupRead:
    project = require_project(session, project_id)
    row = create_backup(
        session,
        request.app.state.platform.store,
        Path(request.app.state.platform.backup_dir),
        project,
        note=note,
    )
    return backup_read(row)


@router.get("/projects/{project_id}/backups", response_model=list[BackupRead], tags=["backups"])
def get_backups(project_id: str, session: Session = Depends(get_session)) -> list[BackupRead]:
    return [backup_read(row) for row in list_backups(session, project_id)]


@router.get("/backups/{backup_id}", response_model=BackupRead, tags=["backups"])
def get_one_backup(backup_id: str, session: Session = Depends(get_session)) -> BackupRead:
    return backup_read(get_backup(session, backup_id))


@router.get("/backups/{backup_id}/download", tags=["backups"])
def download_backup(backup_id: str, request: Request, session: Session = Depends(get_session)) -> Response:
    row = get_backup(session, backup_id)
    payload = read_backup_bytes(Path(request.app.state.platform.backup_dir), row)
    return Response(content=payload, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{row.id}.zip"'})


@router.post("/backups/{backup_id}/restore", response_model=ProjectRead, status_code=201, tags=["backups"])
def restore_backup(
    backup_id: str,
    request: Request,
    session: Session = Depends(get_session),
    actor: str = Query(min_length=1, max_length=120),
) -> ProjectRead:
    row = get_backup(session, backup_id)
    payload = read_backup_bytes(Path(request.app.state.platform.backup_dir), row)
    limits = _limits(request, session)
    project = import_project_bytes(
        session,
        request.app.state.platform.store,
        payload,
        max_zip_bytes=limits.max_zip_bytes,
        max_upload_bytes=limits.max_upload_bytes,
        actor=actor,
    )
    return project_read(project)
