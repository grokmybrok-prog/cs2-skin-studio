"""ORM rows to response models."""

from __future__ import annotations

from backend.app.models import (
    ApiCredential,
    Asset,
    Backup,
    Charm,
    Collection,
    Concept,
    EditorDocument,
    Job,
    Material,
    Pipeline,
    Project,
    ProjectAction,
    ProjectVersion,
    Sticker,
)
from backend.app.schemas import (
    ActionRead,
    ApiKeyRead,
    AssetRead,
    BackupRead,
    CharmRead,
    CollectionRead,
    ConceptRead,
    EditorDocumentRead,
    JobRead,
    MaterialRead,
    PipelineRead,
    PipelineStepRead,
    ProjectRead,
    StickerRead,
    VersionDetail,
    VersionRead,
)
from backend.app.security import redact_obj
from projects.statuses import STATUS_LABELS_RU
from task_queue.priorities import priority_name


def project_read(project: Project) -> ProjectRead:
    return ProjectRead(
        id=project.id,
        name=project.name,
        description=project.description,
        status=project.status,
        status_label_ru=STATUS_LABELS_RU.get(project.status, project.status),
        previous_status=project.previous_status,
        archived=bool(project.archived),
        favorite=project.favorite,
        collection_id=project.collection_id,
        weapon_label=project.weapon_label,
        tags=sorted(tag.name for tag in project.tags),
        content_hash=project.content_hash,
        created_at=project.created_at,
        updated_at=project.updated_at,
        archived_at=project.archived_at,
    )


def action_read(row: ProjectAction) -> ActionRead:
    return ActionRead.model_validate(row, from_attributes=True)


def version_read(row: ProjectVersion) -> VersionRead:
    return VersionRead.model_validate(row, from_attributes=True)


def version_detail(row: ProjectVersion) -> VersionDetail:
    return VersionDetail(
        id=row.id,
        project_id=row.project_id,
        number=row.number,
        kind=row.kind,
        message=row.message,
        created_at=row.created_at,
        snapshot=row.snapshot,
    )


def collection_read(row: Collection, project_count: int) -> CollectionRead:
    return CollectionRead(
        id=row.id,
        name=row.name,
        description=row.description,
        project_count=project_count,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def concept_read(row: Concept) -> ConceptRead:
    return ConceptRead.model_validate(row, from_attributes=True)


def asset_read(row: Asset) -> AssetRead:
    return AssetRead(
        id=row.id,
        project_id=row.project_id,
        kind=row.kind,
        filename=row.filename,
        media_type=row.media_type,
        size_bytes=row.size_bytes,
        sha256=row.sha256,
        label=row.label,
        test_resource=row.test_resource,
        meta=row.meta or {},
        created_at=row.created_at,
    )


def material_read(row: Material) -> MaterialRead:
    return MaterialRead.model_validate(row, from_attributes=True)


def charm_read(row: Charm) -> CharmRead:
    return CharmRead.model_validate(row, from_attributes=True)


def sticker_read(row: Sticker) -> StickerRead:
    return StickerRead.model_validate(row, from_attributes=True)


def editor_read(row: EditorDocument) -> EditorDocumentRead:
    return EditorDocumentRead.model_validate(row, from_attributes=True)


def job_read(row: Job) -> JobRead:
    return JobRead(
        id=row.id,
        job_type=row.job_type,
        priority=row.priority,
        priority_name=priority_name(row.priority),
        status=row.status,
        project_id=row.project_id,
        pipeline_id=row.pipeline_id,
        step_index=row.step_index,
        progress=row.progress,
        message=row.message,
        error=row.error,
        attempt=row.attempt,
        max_attempts=row.max_attempts,
        timeout_seconds=row.timeout_seconds,
        ram_mb=row.ram_mb,
        vram_mb=row.vram_mb,
        api_spend_usd=row.api_spend_usd,
        uses_gpu=row.uses_gpu,
        payload=redact_obj(row.payload or {}),
        result=redact_obj(row.result) if row.result is not None else None,
        created_at=row.created_at,
        started_at=row.started_at,
        finished_at=row.finished_at,
        updated_at=row.updated_at,
    )


def pipeline_read(row: Pipeline, job_status: dict[str, str]) -> PipelineRead:
    steps = []
    for index, step in enumerate(row.steps or []):
        job_id = step.get("job_id")
        steps.append(
            PipelineStepRead(
                index=index,
                job_type=step["job_type"],
                job_id=job_id,
                status=job_status.get(job_id) if job_id else None,
            )
        )
    return PipelineRead(
        id=row.id,
        project_id=row.project_id,
        kind=row.kind,
        status=row.status,
        current_step=row.current_step,
        steps=steps,
        error=row.error,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def api_key_read(row: ApiCredential) -> ApiKeyRead:
    return ApiKeyRead(
        id=row.id,
        provider=row.provider,
        label=row.label,
        hint=row.hint,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def backup_read(row: Backup) -> BackupRead:
    return BackupRead.model_validate(row, from_attributes=True)
