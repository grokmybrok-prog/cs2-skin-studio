"""Write frontend/openapi.json and the route catalog inside docs/API.md."""

from __future__ import annotations

import json
from pathlib import Path

from cryptography.fernet import Fernet

from backend.app.config import Settings
from backend.app.main import create_app

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    settings = Settings(
        data_dir=ROOT / ".openapi-tmp",
        database_url="sqlite:///" + (ROOT / ".openapi-tmp" / "openapi.sqlite3").as_posix(),
        master_key=Fernet.generate_key().decode("ascii"),
        worker_enabled=False,
    )
    app = create_app(settings)
    spec = app.openapi()
    target = ROOT / "frontend" / "openapi.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# HTTP API",
        "",
        "Base URL when running locally: `http://127.0.0.1:8765`.",
        "",
        "Interactive docs: `/docs`. Machine-readable spec: `/openapi.json` and `frontend/openapi.json`.",
        "",
        "The server accepts loopback clients only unless `CS2SS_ALLOW_LAN=1`.",
        "There is no user login. The security boundary is the local bind plus the LAN check.",
        "Provider API keys are write-only: responses include a hint (last four characters), never the secret.",
        "",
        "Errors use `{ \"error\": \"code\", \"message\": \"...\" }`. Invalid bodies return 422.",
        "",
        "Privileged project statuses `verified` and `published` are rejected on `PATCH /projects/{id}`.",
        "Use `POST /projects/{id}/verify` and `POST /projects/{id}/publish` with actor, note, and evidence.",
        "Auto Studio ends at `ready_for_cs2`. It does not verify or publish. Job failure stays on the job.",
        "",
        "Stub job results include `stub: true` and a label that the payload is a test resource, not a CS2 skin.",
        "",
        "## Project statuses",
        "",
        "Section 24 order. `archived` is a boolean flag, not a status.",
        "",
        "| Order | Slug | Russian | How it is set |",
        "| --- | --- | --- | --- |",
        "| 1 | `idea` | Идея | create, duplicate, import |",
        "| 2 | `concept` | Концепт | patch, or Auto Studio start |",
        "| 3 | `textures` | Создание текстур | patch, or the texture step |",
        "| 4 | `editing` | Редактирование | patch, or the material step |",
        "| 5 | `testing` | Тестирование | patch, or render and the technical check |",
        "| 6 | `ready_for_cs2` | Готов к проверке в CS2 | patch, or Auto Studio success |",
        "| 7 | `verified` | Проверен | recorded verify action |",
        "| 8 | `published` | Опубликован | recorded publish action after verified |",
        "",
        "`GET /projects` accepts `q`, `status`, `tag`, `collection_id`, `favorite`, `weapon_label`, `archived`, `group_by=collection`, `limit`, and `offset`.",
        "Search is case-insensitive, including Cyrillic.",
        "",
        "Version history snapshots project fields and structured JSON (concepts, materials, charms, stickers, editor documents).",
        "Asset bytes are copied by duplicate, export, and backup, not by every autosave.",
        "Restoring a version never grants `verified` or `published`.",
        "",
        "## Routes",
        "",
        "| Method | Path | Summary |",
        "| --- | --- | --- |",
    ]
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            if method.startswith("x-"):
                continue
            summary = (operation.get("summary") or operation.get("operationId") or "").replace("|", "/")
            lines.append(f"| `{method.upper()}` | `{path}` | {summary} |")
    lines += [
        "",
        "## WebSocket",
        "",
        "See [WEBSOCKET.md](WEBSOCKET.md). Connect to `ws://127.0.0.1:8765/api/v1/ws/progress`.",
        "",
    ]
    (ROOT / "docs" / "API.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {target} and docs/API.md ({len(spec['paths'])} paths)")


if __name__ == "__main__":
    main()
