"""STUB worker that counts real collection rows."""

from task_queue.stub_support import stub_result


class CollectionSummarizerStub:
    job_type = "collection.summarize"
    implementation = "stub"

    def summarize(self, ctx, collection_id: str) -> dict:
        ctx.progress(50, "stub collections: counting projects")
        summary = ctx.summarize_collection(collection_id)
        ctx.progress(100, "stub collections: done")
        return stub_result("collections", summary=summary)

    def run(self, ctx) -> dict:
        collection_id = str(ctx.payload.get("collection_id") or "")
        if not collection_id:
            raise ValueError("collection_id is required")
        return self.summarize(ctx, collection_id)
