"""Run the local API. Binds to 127.0.0.1 unless CS2SS_ALLOW_LAN=1."""

from backend.app.config import load_settings
from backend.app.main import create_app


def main() -> None:
    settings = load_settings()
    if settings.host.strip() in {"0.0.0.0", "::", "[::]"} and not settings.allow_lan:
        raise SystemExit(
            "Refusing to listen on all interfaces. "
            "The server binds to 127.0.0.1 by default. "
            "Set CS2SS_ALLOW_LAN=1 only when LAN access is intentional."
        )
    import uvicorn

    uvicorn.run(
        "backend.app.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
