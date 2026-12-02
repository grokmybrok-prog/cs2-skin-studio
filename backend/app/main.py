"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend import APP_VERSION
from backend.app.config import Settings, load_settings
from backend.app.db import Base, make_engine, make_session_factory
from backend.app.deps import LOCAL_HOSTS, Platform
from backend.app.errors import APIError
from backend.app.routers import content, jobs, library, platform
from backend.app.security import KeyStore, install_logging, load_fernet, redact_obj
from backend.app import models as _models  # noqa: F401  (register tables)
from storage.files import FileStore, StorageError
from task_queue.broadcaster import Broadcaster
from task_queue.manager import QueueManager
from task_queue.registry import build_registry

logger = logging.getLogger("cs2ss")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    install_logging()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    backup_dir = settings.data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    engine = make_engine(settings.resolved_database_url())
    Base.metadata.create_all(engine)
    sessions = make_session_factory(engine)
    store = FileStore(settings.data_dir / "storage")
    fernet, key_source = load_fernet(settings.master_key, settings.data_dir)
    logger.info("master key source: %s", key_source)
    broadcaster = Broadcaster()
    registry = build_registry()
    queue = QueueManager(
        session_factory=sessions,
        registry=registry,
        broadcaster=broadcaster,
        settings=settings,
        store=store,
    )
    app_platform = Platform(
        settings=settings,
        sessions=sessions,
        store=store,
        keys=KeyStore(fernet),
        broadcaster=broadcaster,
        queue=queue,
        registry=registry,
        master_key_source=key_source,
        backup_dir=backup_dir,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        broadcaster.bind_loop(asyncio.get_running_loop())
        queue.recover()
        worker = None
        if settings.worker_enabled:
            worker = asyncio.create_task(queue.loop())
        yield
        queue.stop()
        if worker is not None:
            worker.cancel()
            try:
                await worker
            except asyncio.CancelledError:
                pass
        engine.dispose()

    app = FastAPI(
        title="CS2 Skin Studio AI",
        version=APP_VERSION,
        description=(
            "Local backend platform for CS2 Skin Studio AI. "
            "It does not inject into CS2 and does not interact with VAC. "
            "Generator, texture, Blender, render, and workshop workers are labeled stubs."
        ),
        lifespan=lifespan,
    )
    app.state.platform = app_platform

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if not settings.allow_lan:
            host = request.client.host if request.client else ""
            if host not in LOCAL_HOSTS:
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": "lan_blocked",
                        "message": "This server accepts local clients only. Set CS2SS_ALLOW_LAN=1 to override.",
                    },
                )
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(APIError)
    async def api_error(_request: Request, exc: APIError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.code, "message": exc.message})

    @app.exception_handler(StorageError)
    async def storage_error(_request: Request, exc: StorageError) -> JSONResponse:
        status = 413 if exc.code == "too_large" else 400
        return JSONResponse(status_code=status, content={"error": exc.code, "message": exc.message})

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": "validation_error",
                "message": "Request validation failed.",
                "details": redact_obj(exc.errors()),
            },
        )

    @app.get("/", tags=["diagnostics"])
    def root() -> dict:
        return {
            "service": "cs2-skin-studio",
            "version": APP_VERSION,
            "health": "/api/v1/health",
            "docs": "/docs",
            "openapi": "/openapi.json",
            "vac_interaction": False,
            "game_injection": False,
        }

    app.include_router(library.router)
    app.include_router(content.router)
    app.include_router(jobs.router)
    app.include_router(platform.router)
    return app
