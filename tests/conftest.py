"""Isolated app per test. The background worker stays off unless a test enables it."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from backend.app.config import Limits, Settings
from backend.app.main import create_app

TEST_MASTER = Fernet.generate_key().decode("ascii")


def make_settings(tmp_path: Path, **overrides) -> Settings:
    limits = overrides.pop("limits", None) or Limits()
    return Settings(
        data_dir=tmp_path / "data",
        database_url="sqlite:///" + (tmp_path / "app.sqlite3").as_posix(),
        host="127.0.0.1",
        port=8765,
        allow_lan=False,
        master_key=TEST_MASTER,
        worker_enabled=False,
        cors_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        limits=limits,
        **overrides,
    )


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def app(settings: Settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
