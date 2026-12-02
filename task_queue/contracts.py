"""Job contracts shared with stub workers and future specialists."""

from __future__ import annotations

from typing import Protocol


class JobPaused(Exception):
    """The worker observed a pause request and should stop without failing."""


class JobCancelled(Exception):
    """The worker observed a cancel request."""


class JobTimedOut(Exception):
    """The job exceeded its timeout."""


class JobContext(Protocol):
    job_id: str
    job_type: str
    project_id: str | None
    attempt: int
    payload: dict

    def progress(self, value: float, message: str) -> None: ...

    def check_control(self) -> None: ...

    def save_concept(self, data: dict) -> str: ...

    def save_asset_bytes(
        self,
        *,
        filename: str,
        data: bytes,
        kind: str,
        label: str,
        test_resource: bool = True,
        trusted_archive: bool = False,
    ) -> str: ...

    def save_material(self, data: dict) -> str: ...

    def save_charm(self, data: dict) -> str: ...

    def save_sticker(self, data: dict) -> str: ...

    def save_editor_document(self, kind: str, document: dict) -> str: ...

    def list_assets(self) -> list[dict]: ...

    def summarize_collection(self, collection_id: str) -> dict: ...

    def project_brief(self) -> dict: ...


class Worker(Protocol):
    job_type: str
    implementation: str

    def run(self, ctx: JobContext) -> dict: ...
