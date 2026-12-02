"""STUB CONTRACT for image generation. No external image API is called."""

from typing import Protocol

from task_queue.contracts import JobContext


class ImageGenerator(Protocol):
    implementation: str

    def generate(self, ctx: JobContext, prompt: str, model: str) -> dict: ...
