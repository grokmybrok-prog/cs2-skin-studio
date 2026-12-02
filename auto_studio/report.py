"""STUB Auto Studio report. It is not a Valve acceptance notice."""

from task_queue.stub_support import TEST_RESOURCE_LABEL, stub_result


class AutoStudioReportStub:
    job_type = "auto_studio.report"
    implementation = "stub"

    def run(self, ctx) -> dict:
        ctx.progress(35, "stub auto_studio: writing test report")
        body = (
            TEST_RESOURCE_LABEL
            + "\nThis report does not claim that Valve accepted or will accept anything.\n"
            + "No game files were produced.\n"
        )
        asset_id = None
        if ctx.project_id:
            asset_id = ctx.save_asset_bytes(
                filename="auto-studio-report.txt",
                data=body.encode("utf-8"),
                kind="other",
                label=TEST_RESOURCE_LABEL,
                test_resource=True,
            )
        ctx.progress(100, "stub auto_studio: report stored")
        return stub_result("auto_studio", asset_id=asset_id, valve_acceptance=False)