"""STUB CONTRACT for a local source package. This is not a Steam upload."""

from typing import Protocol

from task_queue.contracts import JobContext


class WorkshopExporter(Protocol):
    implementation: str

    def package(self, ctx: JobContext) -> dict: ...
