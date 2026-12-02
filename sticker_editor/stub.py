"""STUB worker for sticker.apply."""

from task_queue.stub_support import stub_result


class StickerEditorStub:
    job_type = "sticker.apply"
    implementation = "stub"

    def apply(self, ctx, document: dict) -> dict:
        ctx.progress(40, "stub sticker_editor: storing placement")
        sticker_id = ctx.save_sticker(document)
        ctx.progress(100, "stub sticker_editor: stored")
        return stub_result("sticker_editor", sticker_id=sticker_id)

    def run(self, ctx) -> dict:
        document = ctx.payload.get("document")
        if not isinstance(document, dict):
            raise ValueError("document is required")
        return self.apply(ctx, document)
