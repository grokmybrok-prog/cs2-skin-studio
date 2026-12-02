"""STUB CONTRACT for the material engine. Shader id is studio_pbr_stub only."""

from typing import Protocol

from task_queue.contracts import JobContext


class MaterialEngine(Protocol):
    implementation: str

    def compile(self, ctx: JobContext, name: str) -> dict: ...
