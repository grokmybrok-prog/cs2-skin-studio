"""STUB worker for material.compile."""

from task_queue.stub_support import stub_result


class MaterialEngineStub:
    job_type = "material.compile"
    implementation = "stub"

    def compile(self, ctx, name: str) -> dict:
        ctx.progress(35, "stub material_engine: compiling test material")
        assets = ctx.list_assets()
        slots = {}
        for asset in assets:
            if asset["kind"] in {"albedo", "normal", "roughness", "orm"} and asset["kind"] not in slots:
                slots[asset["kind"]] = asset["id"]
        material_id = ctx.save_material(
            {
                "name": name,
                "shader": "studio_pbr_stub",
                "parameters": {"roughness": 0.5, "metalness": 0.0},
                "texture_slots": slots,
                "test_resource": True,
            }
        )
        ctx.progress(100, "stub material_engine: stored test material")
        return stub_result("material_engine", material_id=material_id)

    def run(self, ctx) -> dict:
        return self.compile(ctx, str(ctx.payload.get("name") or "Test material"))
