# Architecture

CS2 Skin Studio AI backend is a local platform. It stores projects, runs a durable job queue, and exposes module APIs the Vite/React client can call. Generation, texturing, Blender, rendering, and workshop packaging are **stub workers** behind typed protocols. Specialists replace those packages without changing the queue or the HTTP shape.

The process does not inject code into CS2 and does not talk to VAC. It does not ship Valve models.

## Layout

| Path | Role |
| --- | --- |
| `backend/` | FastAPI app, SQLAlchemy models, HTTP routers, settings and key encryption |
| `task_queue/` | Priorities, resource scheduling, recovery, worker registry, progress fan-out |
| `storage/` | Path-safe file store and the test-swatch PNG writer |
| `projects/` | Status machine. `verified` and `published` are privileged |
| `auto_studio/` | Ordered pipeline over the real queue |
| `concept_generator/`, `image_generation/`, `texture_pipeline/`, `material_engine/`, `blender_worker/`, `editors/`, `charm_editor/`, `sticker_editor/`, `render_studio/`, `workshop_export/`, `similarity/` | Protocol + **STUB** worker |
| `collection_library/` | Summarize-job stub. Collection CRUD is real and lives in `backend/` |
| `studio_settings/` | Module boundary. Limits and keys are implemented in `backend/` |
| `diagnostics/` | Sample / fail-once / sleep job used by tests and the progress socket |
| `frontend/src/api/` | TypeScript client and WebSocket helpers for the React app. No UI |
| `alembic/` | Migration `0001_initial` |
| `config/default.yaml` | Non-secret limits, bind host, CORS origins |

## Request path

1. HTTP hits FastAPI. Bodies are Pydantic models with `extra=forbid`.
2. A middleware rejects non-loopback peers unless `CS2SS_ALLOW_LAN=1`.
3. Services write SQLite and the file store.
4. Module routes enqueue a typed job. Unknown job types are rejected.
5. `QueueManager` claims work by priority, then by creation time, skipping anything that would exceed configured concurrency, RAM, VRAM, GPU slots, or daily API spend. Those budgets are **declared** by the job, not measured from the OS.
6. The worker calls the module stub (or, later, a real implementation) through `JobContext`.
7. Progress and status are stored on the job row and published to WebSocket subscribers.

Auto Studio follows spec section 25: ideas, similarity, names, images, textures, UV note, materials, render, technical checklist, report, then a local source package. The project moves through `concept`, `textures`, `editing`, and `testing`, and a successful run stops at `ready_for_cs2`. It never sets `verified` or `published`. A failed step is recorded on the job and the pipeline; it does not invent an error project status.

Section 27 names map onto these packages: `collection_library` is the collection generator (the name avoids shadowing Python's `collections`), `similarity` is the similarity engine, and `ai_providers` holds replaceable adapters that do not call a network. `weapon_library` is names only.

## Restart

Jobs live in SQLite. On startup, rows left in `running` are set back to `queued` (or `cancelled` if a cancel was already requested). `paused` stays paused. `queued` stays queued. The worker then claims them again.

Projects, versions, concepts, and asset bytes are in the same data directory, so they survive a process restart.

## Secrets

`CS2SS_MASTER_KEY` is a Fernet key or a passphrase (derived with PBKDF2). If it is unset, the process creates `data/master.key` with mode `0600` and does not log the value. Provider secrets are encrypted into `api_credentials.ciphertext`. API responses expose `hint` only. Logs pass through a redacting formatter.

Do not commit `.env`, `data/`, or `*.key`.

## What is intentionally stubbed

Each stub module has `protocol.py` (the specialist's interface) and `stub.py` (the worker the queue runs today). Stub results set `stub: true`, `game_asset_used: false`, `vac_interaction: false`, and a label that begins `TEST RESOURCE — not a real CS2 skin`. Image, texture, and preview outputs are flat generated PNGs. Charm geometry accepts only `test_token`. Materials accept only shader `studio_pbr_stub`. Workshop export writes a local zip of notes and does not upload anywhere. Similarity returns a hash heuristic and `legal_opinion: false`.

Blender is not imported. No `.mdl` / `.vmdl` upload is accepted.
