"""Runtime context passed into workers. Workers do not touch SQLAlchemy directly."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db import as_utc, utcnow
from backend.app.models import Asset, Collection, Job, Project
from backend.app.schemas import CharmDocument, ConceptCreate, MaterialBody, StickerDocument
from backend.app.services.content import (
    create_asset_bytes,
    create_charm,
    create_concept,
    create_material,
    create_sticker,
    put_editor_document,
)
from backend.app.services.library import collection_project_count
from task_queue.contracts import JobCancelled, JobPaused, JobTimedOut


class JobRuntime:
    def __init__(self, manager, job_id: str) -> None:
        self._manager = manager
        self.job_id = job_id
        with manager.session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                raise JobCancelled()
            self.job_type = job.job_type
            self.project_id = job.project_id
            self.attempt = int(job.attempt or 0)
            self.payload = dict(job.payload or {})
            self._implementation = "stub"

    def progress(self, value: float, message: str) -> None:
        value = max(0.0, min(100.0, float(value)))
        message = message[:500]
        project_id = None
        pipeline_id = None
        status = "running"
        with self._manager.session_factory() as session:
            job = session.get(Job, self.job_id)
            if job is None:
                raise JobCancelled()
            job.progress = value
            job.message = message
            job.updated_at = utcnow()
            project_id = job.project_id
            pipeline_id = job.pipeline_id
            status = job.status
            session.commit()
        self._manager.broadcaster.publish(
            {
                "type": "job.progress",
                "job_id": self.job_id,
                "project_id": project_id,
                "pipeline_id": pipeline_id,
                "status": status,
                "progress": value,
                "message": message,
                "implementation": "stub",
            }
        )
        if self._manager.progress_interceptor is not None:
            self._manager.progress_interceptor(self.job_id, value)
        self.check_control()

    def check_control(self) -> None:
        with self._manager.session_factory() as session:
            job = session.get(Job, self.job_id)
            if job is None or job.status == "cancelled" or job.control_request == "cancel":
                raise JobCancelled()
            if job.status == "paused" or job.control_request == "pause":
                raise JobPaused()
            started = as_utc(job.started_at)
            timeout = max(1, int(job.timeout_seconds or 1))
            if started and utcnow() > started + timedelta(seconds=timeout):
                raise JobTimedOut()

    def save_concept(self, data: dict) -> str:
        if not self.project_id:
            raise ValueError("concept jobs require a project")
        with self._manager.session_factory() as session:
            row = create_concept(session, self.project_id, ConceptCreate.model_validate(data))
            return row.id

    def save_asset_bytes(
        self,
        *,
        filename: str,
        data: bytes,
        kind: str,
        label: str,
        test_resource: bool = True,
        trusted_archive: bool = False,
    ) -> str:
        if not self.project_id:
            raise ValueError("asset output requires a project")
        limits = self._manager.limits_for_session()
        with self._manager.session_factory() as session:
            row = create_asset_bytes(
                session,
                self._manager.store,
                project_id=self.project_id,
                filename=filename,
                data=data,
                kind=kind,
                max_bytes=limits.max_upload_bytes,
                test_resource=test_resource,
                label=label,
                trusted_archive=trusted_archive,
            )
            return row.id

    def save_material(self, data: dict) -> str:
        if not self.project_id:
            raise ValueError("material jobs require a project")
        with self._manager.session_factory() as session:
            row = create_material(session, self.project_id, MaterialBody.model_validate(data))
            return row.id

    def save_charm(self, data: dict) -> str:
        if not self.project_id:
            raise ValueError("charm jobs require a project")
        with self._manager.session_factory() as session:
            row = create_charm(session, self.project_id, CharmDocument.model_validate(data))
            return row.id

    def save_sticker(self, data: dict) -> str:
        if not self.project_id:
            raise ValueError("sticker jobs require a project")
        with self._manager.session_factory() as session:
            row = create_sticker(session, self.project_id, StickerDocument.model_validate(data))
            return row.id

    def save_editor_document(self, kind: str, document: dict) -> str:
        if not self.project_id:
            raise ValueError("editor jobs require a project")
        with self._manager.session_factory() as session:
            row = put_editor_document(session, self.project_id, kind, document)  # type: ignore[arg-type]
            return row.id

    def list_assets(self) -> list[dict]:
        if not self.project_id:
            return []
        with self._manager.session_factory() as session:
            rows = session.scalars(select(Asset).where(Asset.project_id == self.project_id)).all()
            return [
                {"id": row.id, "kind": row.kind, "sha256": row.sha256, "filename": row.filename, "test_resource": row.test_resource}
                for row in rows
            ]

    def summarize_collection(self, collection_id: str) -> dict:
        with self._manager.session_factory() as session:
            row = session.get(Collection, collection_id)
            if row is None:
                return {"found": False, "collection_id": collection_id}
            return {
                "found": True,
                "collection_id": row.id,
                "name": row.name,
                "project_count": collection_project_count(session, row.id),
            }

    def project_brief(self) -> dict:
        if not self.project_id:
            return {}
        with self._manager.session_factory() as session:
            project = session.get(Project, self.project_id)
            if project is None:
                return {}
            return {
                "id": project.id,
                "name": project.name,
                "description": project.description,
                "weapon_label": project.weapon_label,
                "status": project.status,
                "tags": [tag.name for tag in project.tags],
            }
