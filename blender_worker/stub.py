"""STUB worker. Does not import bpy and does not load a game mesh."""

from task_queue.stub_support import stub_result


class BlenderWorkerStub:
    job_type = "blender.inspect"
    implementation = "stub"

    def inspect(self, ctx, note: str) -> dict:
        ctx.progress(20, "stub blender_worker: skipping Blender")
        ctx.progress(100, "stub blender_worker: no mesh loaded")
        return stub_result(
            "blender_worker",
            blender_invoked=False,
            valve_mesh_loaded=False,
            note=note,
            report="No scene was opened. Replace blender_worker.stub with a real worker.",
        )

    def run(self, ctx) -> dict:
        return self.inspect(ctx, str(ctx.payload.get("note") or ""))
