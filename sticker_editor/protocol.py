"""STUB CONTRACT for sticker placement. No Valve sticker files are read."""

from typing import Protocol

from task_queue.contracts import JobContext


class StickerEditor(Protocol):
    implementation: str

    def apply(self, ctx: JobContext, document: dict) -> dict: ...
