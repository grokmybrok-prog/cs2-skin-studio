"""WebSocket progress, secrets, CORS, LAN block, migrations, OpenAPI coverage."""

import io
import zipfile

from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from backend.app.config import Limits
from backend.app.main import create_app
from backend.app.models import ApiCredential
from tests.conftest import make_settings


def test_websocket_sample_progress(client):
    with client.websocket_connect("/api/v1/ws/progress") as socket:
        hello = socket.receive_json()
        assert hello["type"] == "hello"
        assert hello["schema_version"] == 1
        created = client.post("/api/v1/diagnostics/jobs", json={"mode": "sample"}).json()
        assert client.app.state.platform.queue.process_one() is True
        events = []
        while len(events) < 12:
            event = socket.receive_json()
            events.append(event)
            if event.get("type") == "job.status" and event.get("status") == "succeeded" and event.get("job_id") == created["id"]:
                break
        else:
            raise AssertionError(events)
    assert any(event["type"] == "job.progress" and event["job_id"] == created["id"] for event in events)
    assert all(event["schema_version"] == 1 for event in events)


def test_api_key_is_encrypted_and_not_returned(client, caplog):
    secret = "sk-live-" + "z" * 24
    with caplog.at_level("INFO", logger="cs2ss"):
        created = client.post(
            "/api/v1/settings/api-keys",
            json={"provider": "example", "label": "local", "secret": secret},
        )
    assert created.status_code == 201, created.text
    body = created.json()
    assert secret not in created.text
    assert "ciphertext" not in body
    assert body["hint"] == secret[-4:]
    assert secret not in caplog.text
    session = client.app.state.platform.sessions()
    row = session.get(ApiCredential, body["id"])
    assert secret not in row.ciphertext
    assert client.app.state.platform.keys.decrypt(row.ciphertext) == secret
    session.close()
    listed = client.get("/api/v1/settings/api-keys")
    assert secret not in listed.text


def test_cors_and_health(client):
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.json()["vac_interaction"] is False
    assert response.json()["game_injection"] is False
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    preflight = client.options(
        "/api/v1/health",
        headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "GET"},
    )
    assert preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_lan_client_is_blocked(tmp_path):
    app = create_app(make_settings(tmp_path))
    with TestClient(app, client=("192.168.1.20", 50000)) as remote:
        response = remote.get("/api/v1/health")
        assert response.status_code == 403
        assert response.json()["error"] == "lan_blocked"


def test_settings_roundtrip(client):
    current = client.get("/api/v1/settings").json()
    current["limits"]["max_concurrent_jobs"] = 3
    updated = client.put("/api/v1/settings", json={"limits": current["limits"]})
    assert updated.status_code == 200
    assert updated.json()["limits"]["max_concurrent_jobs"] == 3
    assert updated.json()["master_key_source"] == "environment"
    assert "gAAAA" not in updated.text


def test_alembic_upgrade(tmp_path, monkeypatch):
    database = tmp_path / "migrated.sqlite3"
    url = "sqlite:///" + database.as_posix()
    monkeypatch.setenv("CS2SS_DATA_DIR", str(tmp_path / "unused"))
    monkeypatch.setenv("CS2SS_DATABASE_URL", url)
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    engine = create_engine(url)
    names = set(inspect(engine).get_table_names())
    assert {"projects", "jobs", "api_credentials", "pipelines", "concepts", "assets"} <= names
    with engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == "0002_project_statuses"
    engine.dispose()


def test_openapi_matches_documented_paths():
    from pathlib import Path

    text = Path("docs/API.md").read_text(encoding="utf-8")
    app = create_app(
        make_settings(
            Path("/tmp/cs2ss-openapi-check"),
            limits=Limits(),
        )
    )
    # Avoid leftover dirs: settings data_dir is created inside create_app.
    spec = app.openapi()
    missing = [path for path in spec["paths"] if path not in text]
    assert not missing, missing


def test_small_upload_limit(tmp_path):
    limits = Limits(max_upload_bytes=64)
    app = create_app(make_settings(tmp_path, limits=limits))
    with TestClient(app) as client:
        project = client.post("/api/v1/projects", json={"name": "Малый лимит"}).json()
        response = client.post(
            f"/api/v1/projects/{project['id']}/assets",
            files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"x" * 200, "image/png")},
        )
        assert response.status_code == 413
