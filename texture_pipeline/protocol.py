"""STUB CONTRACT for the texture pipeline. The real baker is not in this package."""

from typing import Protocol

from task_queue.contracts import JobContext


class TexturePipeline(Protocol):
    implementation: str

    def build(self, ctx: JobContext, kind: str) -> dict: ...
