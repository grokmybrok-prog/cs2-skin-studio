# Frontend boundary

The React + Vite UI is not in this repository yet. This folder holds the API client the UI can import:

- `src/api/types.ts` — response shapes
- `src/api/client.ts` — `fetch` wrapper for the backend
- `src/api/events.ts` — WebSocket progress (`cs2ss.progress.v1`)
- `openapi.json` — generated OpenAPI document

Default base URL is `http://127.0.0.1:8765`. The backend allows `http://localhost:5173` and `http://127.0.0.1:5173`.

Do not treat stub job results as CS2 skins.
