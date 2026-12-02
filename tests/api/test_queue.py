"""Queue pause, cancel, retry, limits, and Auto Studio."""

import time

from backend.app.models import Job
from tests.conftest import make_settings
from backend.app.main import create_app
from fastapi.testclient import TestClient


def _sample(client, **extra):
    body = {"mode": "sample"}
    body.update(extra)
    response = client.post("/api/v1/diagnostics/jobs", json=body)
    assert response.status_code == 202, response.text
    return response.json()


def test_priority_pause_resume_cancel_retry(client):
    low = _sample(client, priority="low")
    urgent = _sample(client, priority="urgent")
    assert client.app.state.platform.queue.process_one() is True
    first = client.get(f"/api/v1/jobs/{urgent['id']}").json()
    assert first["status"] == "succeeded"
    assert client.get(f"/api/v1/jobs/{low['id']}").json()["status"] == "queued"

    paused = client.post(f"/api/v1/jobs/{low['id']}/pause")
    assert paused.json()["status"] == "paused"
    assert client.app.state.platform.queue.process_one() is False
    resumed = client.post(f"/api/v1/jobs/{low['id']}/resume")
    assert resumed.json()["status"] == "queued"

    waiting = _sample(client)
    cancelled = client.post(f"/api/v1/jobs/{waiting['id']}/cancel")
    assert cancelled.json()["status"] == "cancelled"
    retry = client.post(f"/api/v1/jobs/{waiting['id']}/retry")
    assert retry.json()["status"] == "queued"
    # Drain the resumed low-priority job and the retried sample.
    assert client.app.state.platform.queue.process_one() is True
    assert client.app.state.platform.queue.process_one() is True


def test_cancel_and_pause_while_running(client):
    job = _sample(client)

    def pause_at_forty(job_id, progress):
        if progress < 40:
            return
        session = client.app.state.platform.sessions()
        row = session.get(Job, job_id)
        row.control_request = "pause"
        session.commit()
        session.close()

    client.app.state.platform.queue.progress_interceptor = pause_at_forty
    assert client.app.state.platform.queue.process_one() is True
    paused = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert paused["status"] == "paused"
    assert paused["progress"] == 40

    client.post(f"/api/v1/jobs/{job['id']}/resume")
    client.app.state.platform.queue.progress_interceptor = None
    assert client.app.state.platform.queue.process_one() is True
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["status"] == "succeeded"

    other = _sample(client)

    def cancel_at_forty(job_id, progress):
        if progress < 40:
            return
        session = client.app.state.platform.sessions()
        row = session.get(Job, job_id)
        row.control_request = "cancel"
        session.commit()
        session.close()

    client.app.state.platform.queue.progress_interceptor = cancel_at_forty
    assert client.app.state.platform.queue.process_one() is True
    assert client.get(f"/api/v1/jobs/{other['id']}").json()["status"] == "cancelled"


def test_retry_after_failure_and_timeout(client):
    failed = client.post("/api/v1/diagnostics/jobs", json={"mode": "fail_once"}).json()
    assert client.app.state.platform.queue.process_one() is True
    assert client.get(f"/api/v1/jobs/{failed['id']}").json()["status"] == "failed"
    assert client.post(f"/api/v1/jobs/{failed['id']}/retry").status_code == 200
    assert client.app.state.platform.queue.process_one() is True
    retried = client.get(f"/api/v1/jobs/{failed['id']}").json()
    assert retried["status"] == "succeeded"
    assert retried["attempt"] == 2

    started = time.monotonic()
    sleepy = client.post(
        "/api/v1/diagnostics/jobs",
        json={"mode": "sleep", "sleep_seconds": 2, "timeout_seconds": 1},
    ).json()
    assert client.app.state.platform.queue.process_one() is True
    assert client.get(f"/api/v1/jobs/{sleepy['id']}").json()["status"] == "timed_out"
    assert time.monotonic() - started < 3


def test_resource_limits_block_claim(client):
    too_big = client.post(
        "/api/v1/diagnostics/jobs",
        json={"mode": "sample", "resources": {"ram_mb": 10_000_000, "vram_mb": 0, "api_spend_usd": 0, "uses_gpu": False}},
    )
    assert too_big.status_code == 422

    spend = client.post(
        "/api/v1/diagnostics/jobs",
        json={"mode": "sample", "resources": {"ram_mb": 64, "vram_mb": 0, "api_spend_usd": 1000, "uses_gpu": False}},
    )
    assert spend.status_code == 422

    running = Job(
        job_type="diagnostics.run",
        status="running",
        uses_gpu=True,
        vram_mb=1000,
        ram_mb=128,
        payload={"mode": "sample"},
        message="running",
    )
    session = client.app.state.platform.sessions()
    session.add(running)
    session.commit()
    session.close()
    queued = client.post(
        "/api/v1/diagnostics/jobs",
        json={"mode": "sample", "resources": {"ram_mb": 64, "vram_mb": 100, "api_spend_usd": 0, "uses_gpu": True}},
    ).json()
    assert client.app.state.platform.queue.claim_next() is None
    assert client.get(f"/api/v1/jobs/{queued['id']}").json()["status"] == "queued"


def test_auto_studio_pipeline_does_not_verify(client):
    project = client.post("/api/v1/projects", json={"name": "Авто", "description": "тест"}).json()
    run = client.post(
        "/api/v1/auto-studio/runs",
        json={"project_id": project["id"], "prompt": "плоский тестовый цвет", "use_test_resources": True},
    )
    assert run.status_code == 202, run.text
    run_id = run.json()["id"]
    assert client.post(f"/api/v1/auto-studio/runs/{run_id}/pause").json()["status"] == "paused"
    assert client.app.state.platform.queue.process_one() is False
    assert client.post(f"/api/v1/auto-studio/runs/{run_id}/resume").json()["status"] == "running"
    for _ in range(20):
        if not client.app.state.platform.queue.process_one():
            break
    finished = client.get(f"/api/v1/auto-studio/runs/{run_id}").json()
    assert finished["status"] == "succeeded", finished
    assert all(step["status"] == "succeeded" for step in finished["steps"])
    project_after = client.get(f"/api/v1/projects/{project['id']}").json()
    assert project_after["status"] == "ready_for_cs2"
    assert project_after["status_label_ru"] == "Готов к проверке в CS2"
    assert project_after["status"] not in {"verified", "published"}
    concepts = client.get(f"/api/v1/projects/{project['id']}/concepts").json()
    assets = client.get(f"/api/v1/projects/{project['id']}/assets").json()
    assert concepts and concepts[0]["test_resource"] is True
    assert assets
    assert all(asset["test_resource"] is True for asset in assets)
    assert all("not a real CS2 skin" in (asset["label"] or "") for asset in assets)


def test_module_jobs_are_real(client):
    project = client.post("/api/v1/projects", json={"name": "Модули"}).json()
    collection = client.post("/api/v1/collections", json={"name": "Папка"}).json()
    calls = [
        ("/api/v1/concept-generator/jobs", {"project_id": project["id"], "prompt": "тест"}),
        ("/api/v1/image-generation/jobs", {"project_id": project["id"], "prompt": "тест", "model": "test-swatch"}),
        ("/api/v1/texture-pipeline/jobs", {"project_id": project["id"], "kind": "albedo"}),
        ("/api/v1/material-engine/jobs", {"project_id": project["id"], "name": "Тест"}),
        ("/api/v1/editors/3d/jobs", {"project_id": project["id"], "document": {"nodes": []}}),
        ("/api/v1/charm-editor/jobs", {"project_id": project["id"], "document": {"name": "Жетон", "tint": "#112233"}}),
        ("/api/v1/sticker-editor/jobs", {"project_id": project["id"], "document": {"name": "Метка", "slot": 0}}),
        ("/api/v1/collections/jobs", {"collection_id": collection["id"]}),
        ("/api/v1/render-studio/jobs", {"project_id": project["id"], "prompt": "превью"}),
        ("/api/v1/workshop-export/jobs", {"project_id": project["id"]}),
        ("/api/v1/similarity/jobs", {"project_id": project["id"]}),
        ("/api/v1/blender/jobs", {"project_id": project["id"], "note": "без blender"}),
    ]
    for path, body in calls:
        created = client.post(path, json=body)
        assert created.status_code == 202, (path, created.text)
    guard = 0
    while client.app.state.platform.queue.process_one():
        guard += 1
        assert guard < 30
    styles = client.get("/api/v1/concept-generator/styles").json()
    models = client.get("/api/v1/image-generation/models").json()
    assert styles["implementation"] == "stub"
    assert models["models"][0]["id"] == "test-swatch"
    charms = client.get(f"/api/v1/projects/{project['id']}/charms").json()
    assert charms and charms[0]["document"]["geometry"] == "test_token"


def test_restart_recovers_project_and_running_job(tmp_path):
    settings = make_settings(tmp_path)
    first = create_app(settings)
    with TestClient(first) as client:
        project = client.post("/api/v1/projects", json={"name": "Переживёт перезапуск"}).json()
        job = client.post("/api/v1/diagnostics/jobs", json={"mode": "sample"}).json()
        session = client.app.state.platform.sessions()
        row = session.get(Job, job["id"])
        row.status = "running"
        row.message = "running"
        paused = Job(
            job_type="diagnostics.run",
            status="paused",
            payload={"mode": "sample"},
            message="paused",
        )
        session.add(paused)
        session.commit()
        paused_id = paused.id
        session.close()
        project_id = project["id"]
        job_id = job["id"]

    second = create_app(settings)
    with TestClient(second) as client:
        assert client.get(f"/api/v1/projects/{project_id}").status_code == 200
        recovered = client.get(f"/api/v1/jobs/{job_id}").json()
        assert recovered["status"] == "queued"
        assert "restart" in recovered["message"]
        assert client.get(f"/api/v1/jobs/{paused_id}").json()["status"] == "paused"
        assert client.app.state.platform.queue.process_one() is True
        assert client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "succeeded"
