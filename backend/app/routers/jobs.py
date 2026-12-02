"""Queue control and module job endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from ai_providers import PROVIDERS
from auto_studio.pipeline import cancel_run, pause_run, resume_run, start_run
from backend.app.deps import get_session
from backend.app.models import Job, Pipeline
from backend.app.schemas import (
    AutoStudioRequest,
    BlenderJobRequest,
    CharmJobRequest,
    CollectionJobRequest,
    ConceptJobRequest,
    DiagnosticsJobRequest,
    EditorJobRequest,
    ImageJobRequest,
    JobListResponse,
    JobRead,
    MaterialJobRequest,
    PipelineRead,
    RenderJobRequest,
    ResourceRequest,
    SimilarityJobRequest,
    StickerJobRequest,
    TextureJobRequest,
    WorkshopJobRequest,
)
from backend.app.serialize import job_read, pipeline_read
from backend.app.services.jobs import cancel_job, enqueue_job, get_job, list_jobs, pause_job, resume_job, retry_job
from backend.app.services.library import require_collection, require_project
from backend.app.services.limits import effective_limits
from task_queue.stub_support import TEST_RESOURCE_LABEL

router = APIRouter(prefix="/api/v1")


def _limits(request: Request, session: Session):
    return effective_limits(session, request.app.state.platform.settings.limits)


def _publish(request: Request, job: Job) -> None:
    request.app.state.platform.broadcaster.publish(
        {
            "type": "job.status",
            "job_id": job.id,
            "project_id": job.project_id,
            "pipeline_id": job.pipeline_id,
            "status": job.status,
            "progress": job.progress,
            "message": job.message,
            "implementation": "platform",
        }
    )


def _enqueue(request: Request, session: Session, job_type: str, body, payload: dict) -> JobRead:
    job = enqueue_job(
        session,
        job_type=job_type,
        project_id=getattr(body, "project_id", None),
        priority=body.priority,
        timeout_seconds=body.timeout_seconds,
        resources=body.resources,
        payload=payload,
        limits=_limits(request, session),
    )
    _publish(request, job)
    return job_read(job)


def _pipeline(session: Session, row: Pipeline) -> PipelineRead:
    jobs = session.query(Job).filter(Job.pipeline_id == row.id).all()
    return pipeline_read(row, {job.id: job.status for job in jobs})


@router.get("/jobs", response_model=JobListResponse, tags=["jobs"])
def get_jobs(
    session: Session = Depends(get_session),
    status: str | None = None,
    project_id: str | None = None,
    job_type: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> JobListResponse:
    rows, total = list_jobs(session, status=status, project_id=project_id, job_type=job_type, limit=limit, offset=offset)
    return JobListResponse(items=[job_read(row) for row in rows], total=total)


@router.get("/jobs/{job_id}", response_model=JobRead, tags=["jobs"])
def get_one_job(job_id: str, session: Session = Depends(get_session)) -> JobRead:
    return job_read(get_job(session, job_id))


@router.post("/jobs/{job_id}/pause", response_model=JobRead, tags=["jobs"])
def post_pause(job_id: str, request: Request, session: Session = Depends(get_session)) -> JobRead:
    job = pause_job(session, get_job(session, job_id))
    _publish(request, job)
    return job_read(job)


@router.post("/jobs/{job_id}/resume", response_model=JobRead, tags=["jobs"])
def post_resume(job_id: str, request: Request, session: Session = Depends(get_session)) -> JobRead:
    job = resume_job(session, get_job(session, job_id))
    _publish(request, job)
    return job_read(job)


@router.post("/jobs/{job_id}/cancel", response_model=JobRead, tags=["jobs"])
def post_cancel(job_id: str, request: Request, session: Session = Depends(get_session)) -> JobRead:
    job = cancel_job(session, get_job(session, job_id))
    _publish(request, job)
    return job_read(job)


@router.post("/jobs/{job_id}/retry", response_model=JobRead, tags=["jobs"])
def post_retry(job_id: str, request: Request, session: Session = Depends(get_session)) -> JobRead:
    job = retry_job(session, get_job(session, job_id))
    _publish(request, job)
    return job_read(job)


@router.get("/concept-generator/styles", tags=["concept_generator"])
def concept_styles() -> dict:
    return {
        "implementation": "stub",
        "label": TEST_RESOURCE_LABEL,
        "styles": [
            {"id": "cosmic", "label_ru": "Космический"},
            {"id": "japanese", "label_ru": "Японский"},
            {"id": "cyberpunk", "label_ru": "Киберпанк"},
            {"id": "premium", "label_ru": "Премиальный"},
            {"id": "industrial", "label_ru": "Индустриальный"},
            {"id": "biomechanical", "label_ru": "Биомеханический"},
            {"id": "mythological", "label_ru": "Мифологический"},
            {"id": "retrofuturism", "label_ru": "Ретрофутуристический"},
            {"id": "postapocalyptic", "label_ru": "Постапокалиптический"},
            {"id": "military", "label_ru": "Военный"},
            {"id": "abstract", "label_ru": "Абстрактный"},
            {"id": "gothic", "label_ru": "Готический"},
            {"id": "minimal", "label_ru": "Минималистичный"},
            {"id": "horror", "label_ru": "Хоррор"},
            {"id": "deep_sea", "label_ru": "Глубоководный"},
            {"id": "nature", "label_ru": "Природный"},
            {"id": "fantasy", "label_ru": "Фэнтези"},
            {"id": "geometric", "label_ru": "Геометрический"},
            {"id": "neon", "label_ru": "Неоновый"},
            {"id": "artdeco", "label_ru": "Ар-деко"},
            {"id": "steampunk", "label_ru": "Стимпанк"},
            {"id": "scifi", "label_ru": "Научно-фантастический"},
            {"id": "procedural", "label_ru": "Процедурный"},
            {"id": "author", "label_ru": "Авторский"},
            {"id": "mixed", "label_ru": "Смешанный"},
        ],
    }


@router.post("/concept-generator/jobs", response_model=JobRead, status_code=202, tags=["concept_generator"])
def post_concept_job(body: ConceptJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(
        request,
        session,
        "concept.generate",
        body,
        {
            "prompt": body.prompt,
            "style": body.style,
            "palette": body.palette,
            "weapon_label": body.weapon_label,
            "test_resource": True,
        },
    )


@router.post("/concept-generator/name-jobs", response_model=JobRead, status_code=202, tags=["concept_generator"])
def post_concept_names(body: ConceptJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(
        request,
        session,
        "concept.names",
        body,
        {"prompt": body.prompt, "style": body.style, "test_resource": True},
    )


@router.post("/concept-generator/score-jobs", response_model=JobRead, status_code=202, tags=["concept_generator"])
def post_concept_score(body: WorkshopJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "concept.score", body, {"test_resource": True})


@router.get("/image-generation/models", tags=["image_generation"])
def image_models() -> dict:
    return {
        "implementation": "stub",
        "label": TEST_RESOURCE_LABEL,
        "models": [{"id": "test-swatch", "label": TEST_RESOURCE_LABEL, "calls_network": False}],
        "providers": [
            {
                "id": provider.provider_id,
                "implementation": "stub",
                "configured": False,
                "calls_network": False,
                "note": "Adapter only. No request is sent and no model name is invented.",
            }
            for provider in PROVIDERS
        ],
    }


@router.post("/image-generation/jobs", response_model=JobRead, status_code=202, tags=["image_generation"])
def post_image_job(body: ImageJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(
        request,
        session,
        "image.generate",
        body,
        {"prompt": body.prompt, "model": body.model, "test_resource": True},
    )


@router.post("/texture-pipeline/jobs", response_model=JobRead, status_code=202, tags=["texture_pipeline"])
def post_texture_job(body: TextureJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(
        request,
        session,
        "texture.build",
        body,
        {"prompt": body.prompt, "kind": body.kind, "test_resource": True},
    )


@router.post("/texture-pipeline/uv-jobs", response_model=JobRead, status_code=202, tags=["texture_pipeline"])
def post_texture_uv(body: WorkshopJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "texture.uv", body, {"test_resource": True})


@router.post("/material-engine/jobs", response_model=JobRead, status_code=202, tags=["material_engine"])
def post_material_job(body: MaterialJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "material.compile", body, {"name": body.name, "test_resource": True})


@router.post("/editors/3d/jobs", response_model=JobRead, status_code=202, tags=["editors"])
def post_editor_3d(body: EditorJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "editor.3d", body, {"document": body.document})


@router.post("/editors/texture/jobs", response_model=JobRead, status_code=202, tags=["editors"])
def post_editor_texture(body: EditorJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "editor.texture", body, {"document": body.document})


@router.post("/editors/material/jobs", response_model=JobRead, status_code=202, tags=["editors"])
def post_editor_material(body: EditorJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "editor.material", body, {"document": body.document})


@router.post("/charm-editor/jobs", response_model=JobRead, status_code=202, tags=["charm_editor"])
def post_charm_job(body: CharmJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(
        request,
        session,
        "charm.apply",
        body,
        {"charm_id": body.charm_id, "document": body.document.model_dump()},
    )


@router.post("/sticker-editor/jobs", response_model=JobRead, status_code=202, tags=["sticker_editor"])
def post_sticker_job(body: StickerJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(
        request,
        session,
        "sticker.apply",
        body,
        {"sticker_id": body.sticker_id, "document": body.document.model_dump()},
    )


@router.post("/collections/jobs", response_model=JobRead, status_code=202, tags=["collections"])
def post_collection_job(body: CollectionJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_collection(session, body.collection_id)
    return _enqueue(request, session, "collection.summarize", body, {"collection_id": body.collection_id})


@router.post("/render-studio/jobs", response_model=JobRead, status_code=202, tags=["render_studio"])
def post_render_job(body: RenderJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "render.preview", body, {"prompt": body.prompt, "test_resource": True})


@router.post("/workshop-export/jobs", response_model=JobRead, status_code=202, tags=["workshop_export"])
def post_workshop_job(body: WorkshopJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "workshop.export", body, {"test_resource": True})


@router.post("/workshop-export/checks", response_model=JobRead, status_code=202, tags=["workshop_export"])
def post_workshop_check(body: WorkshopJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "workshop.check", body, {"test_resource": True})


@router.post("/auto-studio/reports", response_model=JobRead, status_code=202, tags=["auto_studio"])
def post_auto_report(body: WorkshopJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "auto_studio.report", body, {"test_resource": True})


@router.post("/similarity/jobs", response_model=JobRead, status_code=202, tags=["similarity"])
def post_similarity_job(body: SimilarityJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "similarity.check", body, {"test_resource": True})


@router.post("/blender/jobs", response_model=JobRead, status_code=202, tags=["blender_worker"])
def post_blender_job(body: BlenderJobRequest, request: Request, session: Session = Depends(get_session)) -> JobRead:
    require_project(session, body.project_id)
    return _enqueue(request, session, "blender.inspect", body, {"note": body.note, "test_resource": True})


@router.post("/diagnostics/jobs", response_model=JobRead, status_code=202, tags=["diagnostics"])
def post_diagnostics_job(
    body: DiagnosticsJobRequest, request: Request, session: Session = Depends(get_session)
) -> JobRead:
    if body.project_id:
        require_project(session, body.project_id)
    return _enqueue(
        request,
        session,
        "diagnostics.run",
        body,
        {"mode": body.mode, "sleep_seconds": body.sleep_seconds},
    )


@router.post("/auto-studio/runs", response_model=PipelineRead, status_code=202, tags=["auto_studio"])
def post_auto_studio(body: AutoStudioRequest, request: Request, session: Session = Depends(get_session)) -> PipelineRead:
    pipeline = start_run(session, body, _limits(request, session))
    request.app.state.platform.broadcaster.publish(
        {
            "type": "pipeline.updated",
            "pipeline_id": pipeline.id,
            "project_id": pipeline.project_id,
            "status": pipeline.status,
            "message": "auto studio started",
            "implementation": "platform",
        }
    )
    return _pipeline(session, pipeline)


@router.get("/auto-studio/runs", response_model=list[PipelineRead], tags=["auto_studio"])
def get_runs(session: Session = Depends(get_session)) -> list[PipelineRead]:
    rows = session.query(Pipeline).filter(Pipeline.kind == "auto_studio").order_by(Pipeline.created_at.desc()).all()
    return [_pipeline(session, row) for row in rows]


@router.get("/auto-studio/runs/{run_id}", response_model=PipelineRead, tags=["auto_studio"])
def get_run(run_id: str, session: Session = Depends(get_session)) -> PipelineRead:
    row = session.get(Pipeline, run_id)
    if row is None:
        from backend.app.errors import APIError

        raise APIError(404, "not_found", "Auto Studio run not found.")
    return _pipeline(session, row)


@router.post("/auto-studio/runs/{run_id}/pause", response_model=PipelineRead, tags=["auto_studio"])
def post_run_pause(run_id: str, request: Request, session: Session = Depends(get_session)) -> PipelineRead:
    row = session.get(Pipeline, run_id)
    if row is None:
        from backend.app.errors import APIError

        raise APIError(404, "not_found", "Auto Studio run not found.")
    paused = pause_run(session, row)
    request.app.state.platform.broadcaster.publish(
        {
            "type": "pipeline.updated",
            "pipeline_id": paused.id,
            "project_id": paused.project_id,
            "status": paused.status,
            "message": "paused",
            "implementation": "platform",
        }
    )
    return _pipeline(session, paused)


@router.post("/auto-studio/runs/{run_id}/resume", response_model=PipelineRead, tags=["auto_studio"])
def post_run_resume(run_id: str, request: Request, session: Session = Depends(get_session)) -> PipelineRead:
    row = session.get(Pipeline, run_id)
    if row is None:
        from backend.app.errors import APIError

        raise APIError(404, "not_found", "Auto Studio run not found.")
    resumed = resume_run(session, row, _limits(request, session))
    return _pipeline(session, resumed)


@router.post("/auto-studio/runs/{run_id}/cancel", response_model=PipelineRead, tags=["auto_studio"])
def post_run_cancel(run_id: str, request: Request, session: Session = Depends(get_session)) -> PipelineRead:
    row = session.get(Pipeline, run_id)
    if row is None:
        from backend.app.errors import APIError

        raise APIError(404, "not_found", "Auto Studio run not found.")
    cancelled = cancel_run(session, row)
    return _pipeline(session, cancelled)


# ResourceRequest is imported so OpenAPI models stay referenced from this module's jobs.
_ = ResourceRequest
