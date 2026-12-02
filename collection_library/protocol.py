"""Collection summarize job contract. CRUD itself is implemented in the backend."""

from typing import Protocol

from task_queue.contracts import JobContext


class CollectionSummarizer(Protocol):
    implementation: str

    def summarize(self, ctx: JobContext, collection_id: str) -> dict: ...
