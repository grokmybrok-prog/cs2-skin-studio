"""STUB CONTRACT for the 3D, texture, and material editor workers."""

from typing import Protocol

from task_queue.contracts import JobContext


class EditorWorker(Protocol):
    implementation: str
    kind: str

    def apply(self, ctx: JobContext, document: dict) -> dict: ...
