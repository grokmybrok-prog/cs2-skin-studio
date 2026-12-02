"""SQLite-backed queue. Restart requeues jobs that were running."""

from __future__ import annotations

import asyncio
import logging
import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db import utcnow
from backend.app.models import Job
from backend.app.security import redact
from backend.app.services.limits import effective_limits, record_spend, spent_today
from task_queue.context import JobRuntime
from task_queue.contracts import JobCancelled, JobPaused, JobTimedOut
from task_queue.scheduling import select_runnable

logger = logging.getLogger("cs2ss")


class QueueManager:
    def __init__(self, *, session_factory, registry, broadcaster, settings, store) -> None:
        self.session_factory = session_factory
        self.registry = registry
        self.broadcaster = broadcaster
        self.settings = settings
        self.store = store
        self.progress_interceptor = None
        self._stopped = threading.Event()

    def limits_for_session(self):
        with self.session_factory() as session:
            return effective_limits(session, self.settings.limits)

    def recover(self) -> int:
        recovered = 0
        with self.session_factory() as session:
            rows = list(session.scalars(select(Job).where(Job.status == "running")))
            for job in rows:
                recovered += 1
                if job.control_request == "cancel":
                    job.status = "cancelled"
                    job.finished_at = utcnow()
                    job.message = "cancelled during restart recovery"
                else:
                    job.status = "queued"
                    job.control_request = None
                    job.message = "requeued after restart"
                job.updated_at = utcnow()
            session.commit()
        if recovered:
            logger.info("recovered %s running job(s) after restart", recovered)
        return recovered

    def claim_next(self) -> str | None:
        with self.session_factory() as session:
            running = list(session.scalars(select(Job).where(Job.status == "running")))
            queued = list(
                session.scalars(
                    select(Job).where(Job.status == "queued").order_by(Job.priority.desc(), Job.created_at.asc(), Job.id.asc())
                )
            )
            limits = effective_limits(session, self.settings.limits)
            chosen = select_runnable(queued, running, limits, spent_today(session))
            if chosen is None:
                return None
            chosen.status = "running"
            chosen.started_at = utcnow()
            chosen.attempt = int(chosen.attempt or 0) + 1
            chosen.updated_at = utcnow()
            chosen.message = "running"
            job_id = chosen.id
            project_id = chosen.project_id
            pipeline_id = chosen.pipeline_id
            session.commit()
        self._publish_status(job_id, "running", project_id, pipeline_id, "running")
        return job_id

    def execute(self, job_id: str) -> None:
        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return
            job_type = job.job_type
        handler = self.registry.get(job_type)
        if handler is None:
            self._finish(job_id, "failed", error=f"no worker for {job_type}")
            return
        ctx = JobRuntime(self, job_id)
        try:
            result = handler.run(ctx)
        except JobPaused:
            self._finish(job_id, "paused", message="paused")
            return
        except JobCancelled:
            self._finish(job_id, "cancelled", message="cancelled")
            self._after_terminal(job_id)
        except JobTimedOut:
            self._finish(job_id, "timed_out", error="timed out", message="timed out")
            self._after_terminal(job_id)
        except Exception as exc:
            self._finish(job_id, "failed", error=redact(f"{type(exc).__name__}: {exc}"), message="failed")
            self._after_terminal(job_id)
        else:
            self._finish(job_id, "succeeded", result=result, message="succeeded")
            self._after_terminal(job_id)

    def process_one(self) -> bool:
        job_id = self.claim_next()
        if not job_id:
            return False
        self.execute(job_id)
        return True

    def _after_terminal(self, job_id: str) -> None:
        from auto_studio.pipeline import on_job_finished

        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return
            if job.status == "succeeded" and job.api_spend_usd:
                record_spend(session, job.id, job.api_spend_usd)
                job = session.get(Job, job_id)
            if job and job.pipeline_id:
                limits = effective_limits(session, self.settings.limits)

                def _enqueue(**kwargs):
                    from backend.app.services.jobs import enqueue_job

                    created = enqueue_job(session, **kwargs)
                    self._publish_status(created.id, "queued", created.project_id, created.pipeline_id, "queued")
                    return created

                pipeline = on_job_finished(session, job, limits, _enqueue)
                if pipeline is not None:
                    self.broadcaster.publish(
                        {
                            "type": "pipeline.updated",
                            "pipeline_id": pipeline.id,
                            "project_id": pipeline.project_id,
                            "status": pipeline.status,
                            "message": pipeline.error or pipeline.status,
                            "implementation": "platform",
                        }
                    )

    def _finish(self, job_id: str, status: str, *, result=None, error: str | None = None, message: str | None = None) -> None:
        project_id = None
        pipeline_id = None
        with self.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return
            job.status = status
            job.updated_at = utcnow()
            job.control_request = None
            if status in {"succeeded", "failed", "cancelled", "timed_out"}:
                job.finished_at = utcnow()
            if status == "succeeded":
                job.progress = 100
            if error:
                job.error = error[:2000]
            if result is not None:
                job.result = result
            if message:
                job.message = message
            project_id = job.project_id
            pipeline_id = job.pipeline_id
            session.commit()
        logger.info("job %s -> %s", job_id, status)
        self._publish_status(job_id, status, project_id, pipeline_id, message or status)

    def _publish_status(self, job_id, status, project_id, pipeline_id, message: str) -> None:
        self.broadcaster.publish(
            {
                "type": "job.status",
                "job_id": job_id,
                "project_id": project_id,
                "pipeline_id": pipeline_id,
                "status": status,
                "message": message,
                "implementation": "platform",
            }
        )

    async def loop(self) -> None:
        while not self._stopped.is_set():
            did = await asyncio.to_thread(self.process_one)
            if not did:
                await asyncio.sleep(0.2)

    def stop(self) -> None:
        self._stopped.set()
