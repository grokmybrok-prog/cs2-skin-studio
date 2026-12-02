"""STUB diagnostics worker used to prove progress, retry, and timeouts."""

import time

from task_queue.stub_support import stub_result


class DiagnosticsStub:
    job_type = "diagnostics.run"
    implementation = "stub"

    def run(self, ctx) -> dict:
        mode = str(ctx.payload.get("mode") or "sample")
        if mode == "fail_once":
            ctx.progress(10, "stub diagnostics: checking attempt")
            if ctx.attempt <= 1:
                raise RuntimeError("simulated first-attempt failure")
            ctx.progress(100, "stub diagnostics: recovered on retry")
            return stub_result("diagnostics", mode=mode)
        if mode == "sleep":
            seconds = float(ctx.payload.get("sleep_seconds") or 0)
            ctx.progress(5, "stub diagnostics: sleeping")
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                ctx.check_control()
                time.sleep(0.05)
            ctx.progress(100, "stub diagnostics: woke")
            return stub_result("diagnostics", mode=mode)
        for value in (10, 40, 70, 100):
            ctx.progress(float(value), f"stub diagnostics: progress {value}")
        return stub_result("diagnostics", mode="sample")
