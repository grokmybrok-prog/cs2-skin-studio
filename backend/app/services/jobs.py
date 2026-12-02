"""Job row transitions. The worker lives in task_queue."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.config import Limits
from backend.app.db import utcnow
from backend.app.errors import APIError
from backend.app.models import Job, Project
from backend.app.schemas import ResourceRequest
from backend.app.services.limits import spent_today
from task_queue.catalog import JOB_TYPES
from task_queue.priorities import PRIORITY_BY_NAME
from task_queue.scheduling import fits_alone

TERMINAL = {"succeeded", "failed", "cancelled", "timed_out"}


def enqueue_job(
    session: Session,
    *,
    job_type: str,
    project_id: str | None,
    priority: str,
    timeout_seconds: int | None,
    resources: ResourceRequest,
    payload: dict,
    limits: Limits,
    pipeline_id: str | None = None,
    step_index: int | None = None,
) -> Job:
    if job_type not in JOB_TYPES:
        raise APIError(422, "unknown_job", f"Unknown job type '{job_type}'.")
    if project_id is not None and session.get(Project, project_id) is None:
        raise APIError(404, "not_found", "Project not found.")
    probe = _Probe(resources)
    reason = fits_alone(probe, limits)
    if reason == "spend_limit" or (
        reason is None and spent_today(session) + resources.api_spend_usd > limits.max_api_spend_usd + 1e-9
    ):
        raise APIError(422, "spend_limit", "Declared API spend exceeds the configured budget.")
    if reason == "ram_limit":
        raise APIError(422, "ram_limit", "Declared RAM exceeds the configured budget.")
    if reason == "vram_limit":
        raise APIError(422, "vram_limit", "Declared VRAM exceeds the configured budget.")
    if reason == "gpu_limit":
        raise APIError(422, "gpu_limit", "GPU jobs are disabled by the current limits.")
    encoded = len(str(payload))
    if encoded > 262_144:
        raise APIError(413, "too_large", "Job payload is too large.")
    job = Job(
        job_type=job_type,
        priority=PRIORITY_BY_NAME[priority],
        status="queued",
        project_id=project_id,
        pipeline_id=pipeline_id,
        step_index=step_index,
        payload=payload,
        progress=0,
        message="queued",
        attempt=0,
        max_attempts=3,
        timeout_seconds=timeout_seconds or limits.default_timeout_seconds,
        ram_mb=resources.ram_mb,
        vram_mb=resources.vram_mb,
        api_spend_usd=resources.api_spend_usd,
        uses_gpu=resources.uses_gpu,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(job)
    session.commit()
    return job


class _Probe:
    def __init__(self, resources: ResourceRequest) -> None:
        self.ram_mb = resources.ram_mb
        self.vram_mb = resources.vram_mb
        self.api_spend_usd = resources.api_spend_usd
        self.uses_gpu = resources.uses_gpu


def get_job(session: Session, job_id: str) -> Job:
    row = session.get(Job, job_id)
    if row is None:
        raise APIError(404, "not_found", "Job not found.")
    return row


def list_jobs(
    session: Session,
    *,
    status: str | None,
    project_id: str | None,
    job_type: str | None,
    limit: int,
    offset: int,
) -> tuple[list[Job], int]:
    stmt = select(Job)
    count_stmt = select(func.count()).select_from(Job)
    if status:
        stmt = stmt.where(Job.status == status)
        count_stmt = count_stmt.where(Job.status == status)
    if project_id:
        stmt = stmt.where(Job.project_id == project_id)
        count_stmt = count_stmt.where(Job.project_id == project_id)
    if job_type:
        stmt = stmt.where(Job.job_type == job_type)
        count_stmt = count_stmt.where(Job.job_type == job_type)
    total = int(session.scalar(count_stmt) or 0)
    rows = list(session.scalars(stmt.order_by(Job.created_at.desc()).offset(offset).limit(limit)))
    return rows, total


def pause_job(session: Session, job: Job) -> Job:
    if job.status == "paused":
        return job
    if job.status == "queued":
        job.status = "paused"
        job.message = "paused"
    elif job.status == "running":
        job.control_request = "pause"
        job.message = "pause requested"
    else:
        raise APIError(409, "invalid_state", f"Cannot pause a job in status '{job.status}'.")
    job.updated_at = utcnow()
    session.commit()
    return job


def resume_job(session: Session, job: Job) -> Job:
    if job.status != "paused":
        raise APIError(409, "invalid_state", "Only a paused job can be resumed.")
    job.status = "queued"
    job.control_request = None
    job.message = "resumed"
    job.updated_at = utcnow()
    session.commit()
    return job


def cancel_job(session: Session, job: Job) -> Job:
    if job.status == "cancelled":
        return job
    if job.status in {"queued", "paused"}:
        job.status = "cancelled"
        job.control_request = None
        job.finished_at = utcnow()
        job.message = "cancelled"
    elif job.status == "running":
        job.control_request = "cancel"
        job.message = "cancel requested"
    else:
        raise APIError(409, "invalid_state", f"Cannot cancel a job in status '{job.status}'.")
    job.updated_at = utcnow()
    session.commit()
    return job


def retry_job(session: Session, job: Job) -> Job:
    if job.status not in {"failed", "timed_out", "cancelled"}:
        raise APIError(409, "invalid_state", "Retry is available after failure, timeout, or cancel.")
    job.status = "queued"
    job.error = None
    job.finished_at = None
    job.control_request = None
    job.progress = 0
    job.message = "retry requested"
    job.updated_at = utcnow()
    session.commit()
    return job


def queue_counts(session: Session) -> dict[str, int]:
    counts = {name: 0 for name in ("queued", "running", "paused", "succeeded", "failed", "cancelled", "timed_out")}
    rows = session.execute(select(Job.status, func.count()).group_by(Job.status)).all()
    for status, count in rows:
        counts[str(status)] = int(count)
    return counts
