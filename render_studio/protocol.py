"""STUB CONTRACT for render studio. Does not launch a renderer or the game."""

from typing import Protocol

from task_queue.contracts import JobContext


class RenderStudio(Protocol):
    implementation: str

    def render(self, ctx: JobContext, prompt: str) -> dict: ...
