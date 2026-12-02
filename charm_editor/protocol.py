"""STUB CONTRACT. Geometry is limited to the test_token placeholder."""

from typing import Protocol

from task_queue.contracts import JobContext


class CharmEditor(Protocol):
    implementation: str

    def apply(self, ctx: JobContext, document: dict) -> dict: ...
