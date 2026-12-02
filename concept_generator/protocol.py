"""STUB CONTRACT. Replace ConceptGenerator with a real generator. Do not treat output as a CS2 skin."""

from typing import Protocol

from task_queue.contracts import JobContext


class ConceptGenerator(Protocol):
    implementation: str

    def generate(self, ctx: JobContext, prompt: str, style: str | None, palette: list[str]) -> dict: ...
