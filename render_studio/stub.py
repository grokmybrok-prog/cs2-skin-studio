"""STUB worker for render.preview."""

from storage.png_swatch import solid_png
from task_queue.stub_support import TEST_RESOURCE_LABEL, stub_result


class RenderStudioStub:
    job_type = "render.preview"
    implementation = "stub"

    def render(self, ctx, prompt: str) -> dict:
        ctx.progress(45, "stub render_studio: writing preview swatch")
        asset_id = ctx.save_asset_bytes(
            filename="test-preview.png",
            data=solid_png(rgb=(240, 180, 40)),
            kind="preview",
            label=TEST_RESOURCE_LABEL,
            test_resource=True,
        )
        ctx.progress(100, "stub render_studio: stored preview")
        return stub_result("render_studio", asset_id=asset_id, prompt_excerpt=prompt[:80])

    def run(self, ctx) -> dict:
        return self.render(ctx, str(ctx.payload.get("prompt") or "test preview"))
