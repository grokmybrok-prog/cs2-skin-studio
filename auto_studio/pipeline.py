"""Ordered Auto Studio pipeline from spec section 25.

Completion sets the project to ready_for_cs2 (Готов к проверке в CS2).
It never sets verified or published. A failed step stays on the job.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from backend.app.db import utcnow
from backend.app.errors import APIError
from backend.app.models import Job, Pipeline, Project
from backend.app.schemas import AutoStudioRequest, ResourceRequest
from backend.app.services.jobs import cancel_job, enqueue_job, pause_job, resume_job
from backend.app.services.library import mark_project_status, require_project

AUTO_STUDIO_STEPS = [
    "concept.generate",
    "similarity.check",
    "concept.names",
    "image.generate",
    "texture.build",
    "texture.uv",
    "material.compile",
    "render.preview",
    "workshop.check",
    "auto_studio.report",
    "workshop.export",
]

# Stage reached after a step succeeds. The last stage is ready for a human CS2 check.
STEP_STATUS = {
    "concept.generate": "concept",
    "similarity.check": "concept",
    "concept.names": "concept",
    "image.generate": "concept",
    "texture.build": "textures",
    "texture.uv": "textures",
    "material.compile": "editing",
    "render.preview": "testing",
    "workshop.check": "testing",
    "auto_studio.report": "testing",
    "workshop.export": "ready_for_cs2",
}


def _payload(config: dict) -> dict:
    return {
        "prompt": config["prompt"],
        "style": config.get("style"),
        "palette": config.get("palette") or [],
        "weapon_label": config.get("weapon_label"),
        "concept_count": config.get("concept_count") or 1,
        "categories": config.get("categories") or [],
        "test_resource": True,
        "model": "test-swatch",
        "shader": "studio_pbr_stub",
        "name": "Test material",
        "kind": "albedo",
        "note": "stub inspect",
    }


def start_run(session: Session, body: AutoStudioRequest, limits, priority: str = "normal") -> Pipeline:
    from weapon_library.catalog import ITEM_IDS

    project = require_project(session, body.project_id)
    if project.archived:
        raise APIError(409, "archived", "Archived projects cannot run Auto Studio.")
    unknown = [item for item in body.categories if item not in ITEM_IDS]
    if unknown:
        raise APIError(422, "unknown_category", f"Unknown item categories: {', '.join(unknown)}.")
    if body.budget_usd is not None and body.budget_usd > limits.max_api_spend_usd:
        raise APIError(422, "spend_limit", "Auto Studio budget exceeds the configured API spend limit.")
    steps = [{"job_type": job_type, "job_id": None} for job_type in AUTO_STUDIO_STEPS]
    pipeline = Pipeline(
        project_id=project.id,
        kind="auto_studio",
        status="running",
        current_step=0,
        steps=steps,
        config={
            "prompt": body.prompt,
            "style": body.style,
            "palette": list(body.palette),
            "weapon_label": body.weapon_label,
            "concept_count": body.concept_count,
            "categories": list(body.categories),
            "budget_usd": body.budget_usd,
            "use_test_resources": True,
        },
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(pipeline)
    session.commit()
    mark_project_status(session, project.id, "concept")
    job = enqueue_job(
        session,
        job_type=steps[0]["job_type"],
        project_id=project.id,
        priority=body.priority,
        timeout_seconds=None,
        resources=ResourceRequest(),
        payload=_payload(pipeline.config),
        limits=limits,
        pipeline_id=pipeline.id,
        step_index=0,
    )
    pipeline = session.get(Pipeline, pipeline.id)
    assert pipeline is not None
    steps[0]["job_id"] = job.id
    pipeline.steps = steps
    flag_modified(pipeline, "steps")
    pipeline.updated_at = utcnow()
    session.commit()
    return pipeline


def on_job_finished(session: Session, job: Job, limits, enqueue: Callable[..., Job]) -> Pipeline | None:
    if not job.pipeline_id:
        return None
    pipeline = session.get(Pipeline, job.pipeline_id)
    if pipeline is None or pipeline.status in {"cancelled", "failed", "succeeded"}:
        return pipeline
    pipeline.updated_at = utcnow()
    if job.status != "succeeded":
        if pipeline.status != "paused":
            pipeline.status = "failed" if job.status != "cancelled" else "cancelled"
            pipeline.error = job.error or job.message
        session.commit()
        return pipeline
    if pipeline.status == "paused":
        session.commit()
        return pipeline
    steps = list(pipeline.steps or [])
    nxt = (job.step_index or 0) + 1
    if nxt >= len(steps):
        pipeline.status = "succeeded"
        pipeline.current_step = len(steps) - 1
        session.commit()
        mark_project_status(session, pipeline.project_id, STEP_STATUS.get(job.job_type, "ready_for_cs2"))
        return pipeline
    created = enqueue(
        job_type=steps[nxt]["job_type"],
        project_id=pipeline.project_id,
        priority="normal",
        timeout_seconds=None,
        resources=ResourceRequest(),
        payload=_payload(pipeline.config),
        limits=limits,
        pipeline_id=pipeline.id,
        step_index=nxt,
    )
    steps[nxt]["job_id"] = created.id
    pipeline.steps = steps
    pipeline.current_step = nxt
    pipeline.status = "running"
    flag_modified(pipeline, "steps")
    session.commit()
    mark_project_status(session, pipeline.project_id, STEP_STATUS.get(job.job_type, "concept"))
    return pipeline


def _jobs(session: Session, pipeline_id: str) -> list[Job]:
    return list(session.scalars(select(Job).where(Job.pipeline_id == pipeline_id)))


def pause_run(session: Session, pipeline: Pipeline) -> Pipeline:
    if pipeline.status in {"succeeded", "failed", "cancelled"}:
        raise APIError(409, "invalid_state", "Finished runs cannot be paused.")
    pipeline.status = "paused"
    pipeline.updated_at = utcnow()
    for job in _jobs(session, pipeline.id):
        if job.status in {"queued", "running"}:
            pause_job(session, job)
    session.commit()
    return pipeline


def resume_run(session: Session, pipeline: Pipeline, limits) -> Pipeline:
    if pipeline.status != "paused":
        raise APIError(409, "invalid_state", "Only a paused run can be resumed.")
    pipeline.status = "running"
    pipeline.updated_at = utcnow()
    session.commit()
    jobs = _jobs(session, pipeline.id)
    for job in jobs:
        if job.status == "paused":
            resume_job(session, job)
    current = next((job for job in jobs if job.step_index == pipeline.current_step), None)
    if current and current.status == "succeeded":
        on_job_finished(session, current, limits, lambda **kwargs: enqueue_job(session, **kwargs))
    session.refresh(pipeline)
    return pipeline


def cancel_run(session: Session, pipeline: Pipeline) -> Pipeline:
    if pipeline.status in {"succeeded", "failed", "cancelled"}:
        return pipeline
    pipeline.status = "cancelled"
    pipeline.updated_at = utcnow()
    pipeline.error = pipeline.error or "cancelled"
    for job in _jobs(session, pipeline.id):
        if job.status not in {"succeeded", "failed", "timed_out", "cancelled"}:
            cancel_job(session, job)
    session.commit()
    return pipeline
