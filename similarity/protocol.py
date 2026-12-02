"""STUB CONTRACT. The score is a hash heuristic, not a legal originality opinion."""

from typing import Protocol

from task_queue.contracts import JobContext


class SimilarityChecker(Protocol):
    implementation: str

    def check(self, ctx: JobContext) -> dict: ...
