"""Pure rules: statuses, paths, scheduling, redaction."""

from backend.app.security import redact
from projects.statuses import StatusError, assert_patch_status
from storage.files import PathTraversalError, safe_relative, validate_upload
from storage.png_swatch import solid_png
from task_queue.broadcaster import _match
from task_queue.scheduling import select_runnable


class _Res:
    def __init__(self, ram=0, vram=0, spend=0.0, gpu=False):
        self.ram_mb = ram
        self.vram_mb = vram
        self.api_spend_usd = spend
        self.uses_gpu = gpu


class _Limits:
    max_concurrent_jobs = 2
    max_concurrent_gpu_jobs = 1
    max_ram_mb = 1000
    max_vram_mb = 1000
    max_api_spend_usd = 5


def test_privileged_status_is_rejected():
    for status in ("verified", "published"):
        try:
            assert_patch_status(status)
        except StatusError as exc:
            assert exc.code == "privileged_status"
        else:
            raise AssertionError(status)
    for status in ("archived", "error", "draft", "review"):
        try:
            assert_patch_status(status)
        except StatusError as exc:
            assert exc.code == "invalid_status"
        else:
            raise AssertionError(status)
    assert_patch_status("idea")
    assert_patch_status("ready_for_cs2")


def test_safe_relative_blocks_escape():
    assert safe_relative("projects/abc/file.png") == "projects/abc/file.png"
    for bad in ("../etc/passwd", "/etc/passwd", "C:/windows", "a/../../b", "a\\..\\b", "bad\x00name"):
        try:
            safe_relative(bad)
        except PathTraversalError:
            pass
        else:
            raise AssertionError(bad)


def test_upload_rejects_executables_and_mdl():
    png = solid_png()
    assert validate_upload("swatch.png", png).endswith(".png")
    for name in ("gun.mdl", "tool.exe", "run.py", "skin.vmdl"):
        try:
            validate_upload(name, b"not-really")
        except Exception:
            pass
        else:
            raise AssertionError(name)


def test_scheduler_respects_gpu_ram_and_spend():
    limits = _Limits()
    gpu = _Res(vram=100, gpu=True)
    assert select_runnable([gpu], [_Res(gpu=True, vram=10)], limits, 0) is None
    assert select_runnable([_Res(ram=100)], [_Res(ram=950)], limits, 0) is None
    small = _Res(ram=10)
    assert select_runnable([_Res(ram=960), small], [_Res(ram=50)], limits, 0) is small
    pricey = _Res(spend=4)
    assert select_runnable([pricey], [], limits, 2) is None
    assert select_runnable([_Res(ram=1), _Res(ram=1)], [_Res(), _Res()], limits, 0) is None


def test_redact_strips_secret_shapes():
    secret = "sk-" + "a" * 24
    cleaned = redact(f"authorization bearer {secret} and api_key={secret}")
    assert secret not in cleaned
    assert "[redacted]" in cleaned


def test_websocket_filter():
    assert _match({}, {"job_id": "a", "project_id": "p"})
    assert _match({"job_id": "a"}, {"job_id": "a", "project_id": "p"})
    assert not _match({"job_id": "b"}, {"job_id": "a"})
    assert not _match({"project_id": "p"}, {"job_id": "a", "project_id": "q"})
