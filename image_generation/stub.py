"""STUB worker. Writes a flat test swatch, not a generated skin."""

from storage.png_swatch import solid_png
from task_queue.stub_support import TEST_RESOURCE_LABEL, stub_result


class ImageGeneratorStub:
    job_type = "image.generate"
    implementation = "stub"

    def generate(self, ctx, prompt: str, model: str) -> dict:
        ctx.progress(30, "stub image_generation: painting test swatch")
        asset_id = ctx.save_asset_bytes(
            filename="test-swatch.png",
            data=solid_png(rgb=(255, 0, 128)),
            kind="reference",
            label=TEST_RESOURCE_LABEL,
            test_resource=True,
        )
        ctx.progress(100, "stub image_generation: stored test swatch")
        return stub_result("image_generation", asset_id=asset_id, model=model, prompt_excerpt=prompt[:80])

    def run(self, ctx) -> dict:
        return self.generate(ctx, str(ctx.payload.get("prompt") or "test"), str(ctx.payload.get("model") or "test-swatch"))
