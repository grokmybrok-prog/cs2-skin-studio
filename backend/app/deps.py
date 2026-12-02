"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import Request
from sqlalchemy.orm import Session

from backend.app.config import Settings
from backend.app.security import KeyStore
from storage.files import FileStore
from task_queue.broadcaster import Broadcaster
from task_queue.manager import QueueManager

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


@dataclass
class Platform:
    settings: Settings
    sessions: object
    store: FileStore
    keys: KeyStore
    broadcaster: Broadcaster
    queue: QueueManager
    registry: dict
    master_key_source: str
    backup_dir: object


def get_session(request: Request) -> Iterator[Session]:
    session = request.app.state.platform.sessions()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def platform_of(request: Request) -> Platform:
    return request.app.state.platform
