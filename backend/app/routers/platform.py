"""Health, settings, diagnostics, and WebSocket progress."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend import APP_VERSION
from backend.app.config import Limits
from backend.app.deps import LOCAL_HOSTS, get_session
from backend.app.errors import APIError
from backend.app.models import ApiCredential
from backend.app.schemas import (
    ApiKeyCreate,
    ApiKeyRead,
    ApiKeyUpdate,
    DiagnosticsRead,
    HealthRead,
    LimitsRead,
    ModuleRead,
    SettingsRead,
    SettingsUpdate,
)
from backend.app.security import redact
from backend.app.serialize import api_key_read
from backend.app.services.jobs import queue_counts
from backend.app.services.limits import effective_limits, save_limits
from task_queue.catalog import MODULES
import logging

logger = logging.getLogger("cs2ss")
router = APIRouter(prefix="/api/v1")


@router.get("/health", response_model=HealthRead, tags=["diagnostics"])
def health(request: Request) -> HealthRead:
    settings = request.app.state.platform.settings
    return HealthRead(version=APP_VERSION, bind_host=settings.host, lan_exposed=settings.allow_lan)


@router.get("/modules", response_model=list[ModuleRead], tags=["diagnostics"])
def modules() -> list[ModuleRead]:
    return [ModuleRead.model_validate(item) for item in MODULES]


@router.get("/diagnostics", response_model=DiagnosticsRead, tags=["diagnostics"])
def diagnostics(request: Request, session: Session = Depends(get_session)) -> DiagnosticsRead:
    platform = request.app.state.platform
    session.execute(text("SELECT 1"))
    probe = platform.store.root / ".write-probe"
    probe.write_text("ok", encoding="utf-8")
    probe.unlink(missing_ok=True)
    limits = effective_limits(session, platform.settings.limits)
    counts = queue_counts(session)
    return DiagnosticsRead(
        status="ok",
        version=APP_VERSION,
        database="ok",
        storage="ok",
        bind_host=platform.settings.host,
        lan_exposed=platform.settings.allow_lan,
        queue=counts,
        limits=LimitsRead.model_validate(limits.model_dump()),
        modules=[ModuleRead.model_validate(item) for item in MODULES],
        notes=[
            "Stub workers return labeled test resources. Those resources are not CS2 skins.",
            "This server does not inject into CS2 and does not interact with VAC.",
            "No Valve or CS2 original models are shipped.",
        ],
    )


@router.get("/settings", response_model=SettingsRead, tags=["settings"])
def get_settings(request: Request, session: Session = Depends(get_session)) -> SettingsRead:
    platform = request.app.state.platform
    limits = effective_limits(session, platform.settings.limits)
    return SettingsRead(
        version=APP_VERSION,
        host=platform.settings.host,
        port=platform.settings.port,
        allow_lan=platform.settings.allow_lan,
        worker_enabled=platform.settings.worker_enabled,
        cors_origins=list(platform.settings.cors_origins),
        limits=LimitsRead.model_validate(limits.model_dump()),
        master_key_source=platform.master_key_source,
    )


@router.put("/settings", response_model=SettingsRead, tags=["settings"])
def put_settings(body: SettingsUpdate, request: Request, session: Session = Depends(get_session)) -> SettingsRead:
    limits = save_limits(session, Limits.model_validate(body.limits.model_dump()))
    platform = request.app.state.platform
    logger.info("runtime limits updated")
    return SettingsRead(
        version=APP_VERSION,
        host=platform.settings.host,
        port=platform.settings.port,
        allow_lan=platform.settings.allow_lan,
        worker_enabled=platform.settings.worker_enabled,
        cors_origins=list(platform.settings.cors_origins),
        limits=LimitsRead.model_validate(limits.model_dump()),
        master_key_source=platform.master_key_source,
    )


@router.get("/settings/api-keys", response_model=list[ApiKeyRead], tags=["settings"])
def list_keys(session: Session = Depends(get_session)) -> list[ApiKeyRead]:
    rows = session.query(ApiCredential).order_by(ApiCredential.created_at).all()
    return [api_key_read(row) for row in rows]


@router.post("/settings/api-keys", response_model=ApiKeyRead, status_code=201, tags=["settings"])
def create_key(body: ApiKeyCreate, request: Request, session: Session = Depends(get_session)) -> ApiKeyRead:
    ciphertext, hint = request.app.state.platform.keys.encrypt(body.secret)
    row = ApiCredential(provider=body.provider, label=body.label, ciphertext=ciphertext, hint=hint)
    session.add(row)
    session.commit()
    logger.info("api key stored id=%s provider=%s hint=%s", row.id, row.provider, row.hint)
    return api_key_read(row)


@router.patch("/settings/api-keys/{key_id}", response_model=ApiKeyRead, tags=["settings"])
def update_key(key_id: str, body: ApiKeyUpdate, request: Request, session: Session = Depends(get_session)) -> ApiKeyRead:
    row = session.get(ApiCredential, key_id)
    if row is None:
        raise APIError(404, "not_found", "API key not found.")
    if body.label is not None:
        row.label = body.label
    if body.secret is not None:
        ciphertext, hint = request.app.state.platform.keys.encrypt(body.secret)
        row.ciphertext = ciphertext
        row.hint = hint
    row.updated_at = datetime.now(timezone.utc)
    session.commit()
    logger.info("api key updated id=%s hint=%s", row.id, row.hint)
    return api_key_read(row)


@router.delete("/settings/api-keys/{key_id}", status_code=204, tags=["settings"])
def delete_key(key_id: str, session: Session = Depends(get_session)) -> None:
    row = session.get(ApiCredential, key_id)
    if row is None:
        raise APIError(404, "not_found", "API key not found.")
    session.delete(row)
    session.commit()
    logger.info("api key deleted id=%s", key_id)


@router.websocket("/ws/progress")
async def ws_progress(websocket: WebSocket, job_id: str | None = None, project_id: str | None = None) -> None:
    platform = websocket.app.state.platform
    host = websocket.client.host if websocket.client else ""
    if not platform.settings.allow_lan and host not in LOCAL_HOSTS:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    await websocket.send_json(
        {
            "type": "hello",
            "schema_version": 1,
            "ts": datetime.now(timezone.utc).isoformat(),
            "message": "cs2ss.progress.v1",
        }
    )
    queue = platform.broadcaster.subscribe({"job_id": job_id, "project_id": project_id})

    async def sender() -> None:
        while True:
            event = await queue.get()
            await websocket.send_json(event)

    async def receiver() -> None:
        while True:
            await websocket.receive_text()

    send_task = asyncio.create_task(sender())
    recv_task = asyncio.create_task(receiver())
    try:
        done, pending = await asyncio.wait({send_task, recv_task}, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        for task in done:
            task.result()
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass
    except Exception as exc:
        logger.info("websocket closed: %s", redact(str(exc)))
    finally:
        send_task.cancel()
        recv_task.cancel()
        platform.broadcaster.unsubscribe(queue)
