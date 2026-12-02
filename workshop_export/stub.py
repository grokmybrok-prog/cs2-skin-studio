"""STUB worker. Writes a zip of notes, not a workshop item."""

import io
import json
import zipfile

from task_queue.stub_support import TEST_RESOURCE_LABEL, stub_result


class WorkshopExporterStub:
    job_type = "workshop.export"
    implementation = "stub"

    def package(self, ctx) -> dict:
        ctx.progress(40, "stub workshop_export: packing project sources")
        brief = ctx.project_brief()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(
                "README.txt",
                TEST_RESOURCE_LABEL
                + "\nThis package is local project source. It is not a CS2 item and must not be injected into the game.\n",
            )
            archive.writestr("project.json", json.dumps(brief, ensure_ascii=False, indent=2))
        asset_id = ctx.save_asset_bytes(
            filename="project-sources.zip",
            data=buffer.getvalue(),
            kind="workshop_source",
            label=TEST_RESOURCE_LABEL,
            test_resource=True,
            trusted_archive=True,
        )
        ctx.progress(100, "stub workshop_export: stored source zip")
        return stub_result("workshop_export", asset_id=asset_id, uploaded=False)

    def run(self, ctx) -> dict:
        return self.package(ctx)


class WorkshopCheckStub:
    """STUB technical check. It does not claim the project is ready for Workshop."""

    job_type = "workshop.check"
    implementation = "stub"

    def run(self, ctx) -> dict:
        ctx.progress(40, "stub workshop_export: technical checklist")
        ctx.progress(100, "stub workshop_export: not submitted")
        return stub_result(
            "workshop_export",
            ready_for_workshop=False,
            submitted=False,
            checks=[
                {"name": "files_present", "passed": False, "detail": "Stub did not validate Valve formats."},
                {"name": "texture_size", "passed": False, "detail": "No official size check ran."},
                {"name": "model_and_uv", "passed": False, "detail": "No official model or UV is loaded."},
            ],
        )
