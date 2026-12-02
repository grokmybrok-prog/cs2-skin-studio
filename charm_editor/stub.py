"""STUB worker for charm.apply."""

from task_queue.stub_support import stub_result


class CharmEditorStub:
    job_type = "charm.apply"
    implementation = "stub"

    def apply(self, ctx, document: dict) -> dict:
        ctx.progress(40, "stub charm_editor: storing test token")
        charm_id = ctx.save_charm(document)
        ctx.progress(100, "stub charm_editor: stored")
        return stub_result("charm_editor", charm_id=charm_id, geometry="test_token")

    def run(self, ctx) -> dict:
        document = ctx.payload.get("document")
        if not isinstance(document, dict):
            raise ValueError("document is required")
        return self.apply(ctx, document)
