# WebSocket progress

Connect to:

```
ws://127.0.0.1:8765/api/v1/ws/progress
```

Optional query filters (both can be set; an event must match every filter that is set):

- `job_id` — only events for that job
- `project_id` — only events for that project

The hello message is sent to every connection and is not filtered.

## Event schema `cs2ss.progress.v1`

Every JSON message includes:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `type` | string | yes | `hello`, `job.progress`, `job.status`, or `pipeline.updated` |
| `schema_version` | number | yes | Always `1` |
| `ts` | string | yes | UTC timestamp in ISO 8601 |
| `job_id` | string or null | no | Present on job events |
| `project_id` | string or null | no | Present when the job or pipeline belongs to a project |
| `pipeline_id` | string or null | no | Present for Auto Studio steps and pipeline events |
| `status` | string or null | no | Job or pipeline status |
| `progress` | number or null | no | `0`–`100` on `job.progress` |
| `message` | string or null | no | Short human-readable status |
| `implementation` | string or null | no | `stub` while a placeholder worker reports progress, `platform` for queue control |

### `hello`

Sent once, immediately after accept.

```json
{
  "type": "hello",
  "schema_version": 1,
  "ts": "2026-12-01T00:00:00+00:00",
  "message": "cs2ss.progress.v1"
}
```

### `job.status`

Emitted when a job is queued, claimed, paused, resumed, cancelled, retried, or reaches a terminal status (`succeeded`, `failed`, `timed_out`, `cancelled`).

### `job.progress`

Emitted by the worker between those status changes. Stub workers emit several progress points before `succeeded`.

### `pipeline.updated`

Emitted when an Auto Studio run starts, pauses, or a step finishes and the run status changes.

## Client notes

The React app can import `frontend/src/api/events.ts`. REST `GET /api/v1/jobs/{id}` remains available; the socket is the live channel so the UI does not have to poll.

The socket is subject to the same loopback rule as HTTP. A non-local peer is closed with code `1008` when LAN access is off.

The server does not echo secrets on this socket. Do not put provider keys in job payloads.
