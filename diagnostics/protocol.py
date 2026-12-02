"""Diagnostics sample job. Modes: sample, fail_once, sleep."""

from typing import Protocol

from task_queue.contracts import JobContext


class DiagnosticsWorker(Protocol):
    implementation: str

    def run(self, ctx: JobContext) -> dict: ...
