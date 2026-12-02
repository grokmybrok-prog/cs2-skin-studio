"""Runtime configuration. Secrets are never given defaults in source."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_concurrent_jobs: int = Field(2, ge=1, le=64)
    max_concurrent_gpu_jobs: int = Field(1, ge=0, le=32)
    max_ram_mb: int = Field(16384, ge=64, le=1_048_576)
    max_vram_mb: int = Field(12288, ge=0, le=1_048_576)
    max_api_spend_usd: float = Field(25, ge=0, le=100_000)
    default_timeout_seconds: int = Field(300, ge=1, le=86_400)
    max_upload_bytes: int = Field(33_554_432, ge=32, le=67_108_864)
    max_zip_bytes: int = Field(67_108_864, ge=1024, le=134_217_728)


class Settings(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    data_dir: Path = Path("data")
    database_url: str = ""
    host: str = "127.0.0.1"
    port: int = 8765
    allow_lan: bool = False
    master_key: str = ""
    worker_enabled: bool = True
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ]
    )
    limits: Limits = Field(default_factory=Limits)

    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        path = (self.data_dir / "studio.sqlite3").resolve()
        return "sqlite:///" + path.as_posix()


def _env_flag(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def load_settings() -> Settings:
    config_path = Path(os.environ.get("CS2SS_CONFIG", "config/default.yaml"))
    raw: dict = {}
    if config_path.is_file():
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise RuntimeError(f"config file {config_path} must be a mapping")
        raw = loaded
    server = raw.get("server") or {}
    limits_raw = Limits().model_dump()
    limits_raw.update(raw.get("limits") or {})
    origins = list((raw.get("cors") or {}).get("origins") or Settings().cors_origins)
    if os.environ.get("CS2SS_CORS_ORIGINS"):
        origins = [item.strip() for item in os.environ["CS2SS_CORS_ORIGINS"].split(",") if item.strip()]
    return Settings(
        data_dir=Path(os.environ.get("CS2SS_DATA_DIR", "data")),
        database_url=os.environ.get("CS2SS_DATABASE_URL", ""),
        host=os.environ.get("CS2SS_HOST", str(server.get("host", "127.0.0.1"))),
        port=int(os.environ.get("CS2SS_PORT", server.get("port", 8765))),
        allow_lan=_env_flag("CS2SS_ALLOW_LAN", "0"),
        master_key=os.environ.get("CS2SS_MASTER_KEY", ""),
        worker_enabled=_env_flag("CS2SS_WORKER_ENABLED", "1"),
        cors_origins=origins,
        limits=Limits.model_validate(limits_raw),
    )
