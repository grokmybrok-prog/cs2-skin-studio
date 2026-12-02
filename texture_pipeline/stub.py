"""STUB worker for texture.build."""

from storage.png_swatch import solid_png
from task_queue.stub_support import TEST_RESOURCE_LABEL, stub_result


class TexturePipelineStub:
    job_type = "texture.build"
    implementation = "stub"

    def build(self, ctx, kind: str) -> dict:
        ctx.progress(40, "stub texture_pipeline: writing test map")
        asset_id = ctx.save_asset_bytes(
            filename=f"test-{kind}.png",
            data=solid_png(rgb=(40, 140, 220)),
            kind=kind if kind in {"albedo", "normal", "roughness", "orm"} else "albedo",
            label=TEST_RESOURCE_LABEL,
            test_resource=True,
        )
        ctx.progress(100, "stub texture_pipeline: stored test map")
        return stub_result("texture_pipeline", asset_id=asset_id, kind=kind)

    def run(self, ctx) -> dict:
        return self.build(ctx, str(ctx.payload.get("kind") or "albedo"))


class TextureUvStub:
    """STUB. No official UV template is loaded, so nothing is adapted onto a game mesh."""

    job_type = "texture.uv"
    implementation = "stub"

    def run(self, ctx) -> dict:
        ctx.progress(30, "stub texture_pipeline: no UV template")
        ctx.progress(100, "stub texture_pipeline: UV adapt skipped")
        return stub_result(
            "texture_pipeline",
            uv_adapted=False,
            reason="No official UV template is loaded. This stub does not invent one.",
        )
