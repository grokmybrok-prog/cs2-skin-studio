# HTTP API

Base URL when running locally: `http://127.0.0.1:8765`.

Interactive docs: `/docs`. Machine-readable spec: `/openapi.json` and `frontend/openapi.json`.

The server accepts loopback clients only unless `CS2SS_ALLOW_LAN=1`.
There is no user login. The security boundary is the local bind plus the LAN check.
Provider API keys are write-only: responses include a hint (last four characters), never the secret.

Errors use `{ "error": "code", "message": "..." }`. Invalid bodies return 422.

Privileged project statuses `verified` and `published` are rejected on `PATCH /projects/{id}`.
Use `POST /projects/{id}/verify` and `POST /projects/{id}/publish` with actor, note, and evidence.
Auto Studio ends at `ready_for_cs2`. It does not verify or publish. Job failure stays on the job.

Stub job results include `stub: true` and a label that the payload is a test resource, not a CS2 skin.

## Project statuses

Section 24 order. `archived` is a boolean flag, not a status.

| Order | Slug | Russian | How it is set |
| --- | --- | --- | --- |
| 1 | `idea` | Идея | create, duplicate, import |
| 2 | `concept` | Концепт | patch, or Auto Studio start |
| 3 | `textures` | Создание текстур | patch, or the texture step |
| 4 | `editing` | Редактирование | patch, or the material step |
| 5 | `testing` | Тестирование | patch, or render and the technical check |
| 6 | `ready_for_cs2` | Готов к проверке в CS2 | patch, or Auto Studio success |
| 7 | `verified` | Проверен | recorded verify action |
| 8 | `published` | Опубликован | recorded publish action after verified |

`GET /projects` accepts `q`, `status`, `tag`, `collection_id`, `favorite`, `weapon_label`, `archived`, `group_by=collection`, `limit`, and `offset`.
Search is case-insensitive, including Cyrillic.

Version history snapshots project fields and structured JSON (concepts, materials, charms, stickers, editor documents).
Asset bytes are copied by duplicate, export, and backup, not by every autosave.
Restoring a version never grants `verified` or `published`.

## Routes

| Method | Path | Summary |
| --- | --- | --- |
| `GET` | `/` | Root |
| `GET` | `/api/v1/project-statuses` | Project Statuses |
| `GET` | `/api/v1/items` | Items |
| `POST` | `/api/v1/projects` | Post Project |
| `GET` | `/api/v1/projects` | Get Projects |
| `GET` | `/api/v1/projects/{project_id}` | Get Project |
| `PATCH` | `/api/v1/projects/{project_id}` | Patch Project |
| `DELETE` | `/api/v1/projects/{project_id}` | Remove Project |
| `POST` | `/api/v1/projects/{project_id}/duplicate` | Post Duplicate |
| `POST` | `/api/v1/projects/{project_id}/archive` | Post Archive |
| `POST` | `/api/v1/projects/{project_id}/restore` | Post Restore |
| `POST` | `/api/v1/projects/{project_id}/verify` | Post Verify |
| `POST` | `/api/v1/projects/{project_id}/publish` | Post Publish |
| `GET` | `/api/v1/projects/{project_id}/actions` | Get Actions |
| `GET` | `/api/v1/projects/{project_id}/versions` | Get Versions |
| `POST` | `/api/v1/projects/{project_id}/versions` | Post Version |
| `GET` | `/api/v1/projects/{project_id}/versions/{version_id}` | Get One Version |
| `POST` | `/api/v1/projects/{project_id}/versions/{version_id}/restore` | Post Restore Version |
| `GET` | `/api/v1/projects/{project_id}/export` | Export Project |
| `POST` | `/api/v1/projects/import` | Import Project |
| `GET` | `/api/v1/tags` | Get Tags |
| `GET` | `/api/v1/collections` | Get Collections |
| `POST` | `/api/v1/collections` | Post Collection |
| `GET` | `/api/v1/collections/{collection_id}` | Get Collection |
| `PATCH` | `/api/v1/collections/{collection_id}` | Patch Collection |
| `DELETE` | `/api/v1/collections/{collection_id}` | Remove Collection |
| `GET` | `/api/v1/collections/{collection_id}/projects` | Get Collection Projects |
| `POST` | `/api/v1/projects/{project_id}/backups` | Post Backup |
| `GET` | `/api/v1/projects/{project_id}/backups` | Get Backups |
| `GET` | `/api/v1/backups/{backup_id}` | Get One Backup |
| `GET` | `/api/v1/backups/{backup_id}/download` | Download Backup |
| `POST` | `/api/v1/backups/{backup_id}/restore` | Restore Backup |
| `POST` | `/api/v1/projects/{project_id}/concepts` | Post Concept |
| `GET` | `/api/v1/projects/{project_id}/concepts` | Get Concepts |
| `GET` | `/api/v1/concepts/{concept_id}` | Get One Concept |
| `PATCH` | `/api/v1/concepts/{concept_id}` | Patch Concept |
| `DELETE` | `/api/v1/concepts/{concept_id}` | Remove Concept |
| `POST` | `/api/v1/projects/{project_id}/assets` | Post Asset |
| `GET` | `/api/v1/projects/{project_id}/assets` | Get Assets |
| `GET` | `/api/v1/assets/{asset_id}` | Get One Asset |
| `PATCH` | `/api/v1/assets/{asset_id}` | Patch Asset |
| `DELETE` | `/api/v1/assets/{asset_id}` | Remove Asset |
| `GET` | `/api/v1/assets/{asset_id}/content` | Download Asset |
| `PUT` | `/api/v1/assets/{asset_id}/content` | Put Asset Content |
| `POST` | `/api/v1/projects/{project_id}/materials` | Post Material |
| `GET` | `/api/v1/projects/{project_id}/materials` | Get Materials |
| `GET` | `/api/v1/materials/{material_id}` | Get One Material |
| `PATCH` | `/api/v1/materials/{material_id}` | Patch Material |
| `DELETE` | `/api/v1/materials/{material_id}` | Remove Material |
| `POST` | `/api/v1/projects/{project_id}/charms` | Post Charm |
| `GET` | `/api/v1/projects/{project_id}/charms` | Get Charms |
| `GET` | `/api/v1/charms/{charm_id}` | Get One Charm |
| `PUT` | `/api/v1/charms/{charm_id}` | Put Charm |
| `DELETE` | `/api/v1/charms/{charm_id}` | Remove Charm |
| `POST` | `/api/v1/projects/{project_id}/stickers` | Post Sticker |
| `GET` | `/api/v1/projects/{project_id}/stickers` | Get Stickers |
| `GET` | `/api/v1/stickers/{sticker_id}` | Get One Sticker |
| `PUT` | `/api/v1/stickers/{sticker_id}` | Put Sticker |
| `DELETE` | `/api/v1/stickers/{sticker_id}` | Remove Sticker |
| `GET` | `/api/v1/projects/{project_id}/editors/{kind}` | Get Editor |
| `PUT` | `/api/v1/projects/{project_id}/editors/{kind}` | Put Editor |
| `GET` | `/api/v1/jobs` | Get Jobs |
| `GET` | `/api/v1/jobs/{job_id}` | Get One Job |
| `POST` | `/api/v1/jobs/{job_id}/pause` | Post Pause |
| `POST` | `/api/v1/jobs/{job_id}/resume` | Post Resume |
| `POST` | `/api/v1/jobs/{job_id}/cancel` | Post Cancel |
| `POST` | `/api/v1/jobs/{job_id}/retry` | Post Retry |
| `GET` | `/api/v1/concept-generator/styles` | Concept Styles |
| `POST` | `/api/v1/concept-generator/jobs` | Post Concept Job |
| `POST` | `/api/v1/concept-generator/name-jobs` | Post Concept Names |
| `POST` | `/api/v1/concept-generator/score-jobs` | Post Concept Score |
| `GET` | `/api/v1/image-generation/models` | Image Models |
| `POST` | `/api/v1/image-generation/jobs` | Post Image Job |
| `POST` | `/api/v1/texture-pipeline/jobs` | Post Texture Job |
| `POST` | `/api/v1/texture-pipeline/uv-jobs` | Post Texture Uv |
| `POST` | `/api/v1/material-engine/jobs` | Post Material Job |
| `POST` | `/api/v1/editors/3d/jobs` | Post Editor 3D |
| `POST` | `/api/v1/editors/texture/jobs` | Post Editor Texture |
| `POST` | `/api/v1/editors/material/jobs` | Post Editor Material |
| `POST` | `/api/v1/charm-editor/jobs` | Post Charm Job |
| `POST` | `/api/v1/sticker-editor/jobs` | Post Sticker Job |
| `POST` | `/api/v1/collections/jobs` | Post Collection Job |
| `POST` | `/api/v1/render-studio/jobs` | Post Render Job |
| `POST` | `/api/v1/workshop-export/jobs` | Post Workshop Job |
| `POST` | `/api/v1/workshop-export/checks` | Post Workshop Check |
| `POST` | `/api/v1/auto-studio/reports` | Post Auto Report |
| `POST` | `/api/v1/similarity/jobs` | Post Similarity Job |
| `POST` | `/api/v1/blender/jobs` | Post Blender Job |
| `POST` | `/api/v1/diagnostics/jobs` | Post Diagnostics Job |
| `GET` | `/api/v1/auto-studio/runs` | Get Runs |
| `POST` | `/api/v1/auto-studio/runs` | Post Auto Studio |
| `GET` | `/api/v1/auto-studio/runs/{run_id}` | Get Run |
| `POST` | `/api/v1/auto-studio/runs/{run_id}/pause` | Post Run Pause |
| `POST` | `/api/v1/auto-studio/runs/{run_id}/resume` | Post Run Resume |
| `POST` | `/api/v1/auto-studio/runs/{run_id}/cancel` | Post Run Cancel |
| `GET` | `/api/v1/health` | Health |
| `GET` | `/api/v1/modules` | Modules |
| `GET` | `/api/v1/diagnostics` | Diagnostics |
| `GET` | `/api/v1/settings` | Get Settings |
| `PUT` | `/api/v1/settings` | Put Settings |
| `GET` | `/api/v1/settings/api-keys` | List Keys |
| `POST` | `/api/v1/settings/api-keys` | Create Key |
| `PATCH` | `/api/v1/settings/api-keys/{key_id}` | Update Key |
| `DELETE` | `/api/v1/settings/api-keys/{key_id}` | Delete Key |

## WebSocket

See [WEBSOCKET.md](WEBSOCKET.md). Connect to `ws://127.0.0.1:8765/api/v1/ws/progress`.
