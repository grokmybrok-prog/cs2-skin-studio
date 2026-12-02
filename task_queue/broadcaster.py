"""In-process fan-out for WebSocket progress."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any


def _match(filt: dict, event: dict) -> bool:
    job_id = filt.get("job_id")
    project_id = filt.get("project_id")
    if job_id and event.get("job_id") != job_id:
        return False
    if project_id and event.get("project_id") != project_id:
        return False
    return True


class Broadcaster:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._subs: list[tuple[asyncio.Queue, dict]] = []
        self.history: list[dict] = []

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, filt: dict | None = None) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._subs.append((queue, filt or {}))
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subs = [(candidate, filt) for candidate, filt in self._subs if candidate is not queue]

    def publish(self, event: dict[str, Any]) -> None:
        payload = dict(event)
        payload.setdefault("schema_version", 1)
        payload.setdefault("ts", datetime.now(timezone.utc).isoformat())
        self.history.append(payload)
        if len(self.history) > 500:
            self.history = self.history[-500:]
        loop = self._loop
        subs = list(self._subs)
        if loop is None or not loop.is_running():
            return

        def _put() -> None:
            for queue, filt in subs:
                if _match(filt, payload):
                    try:
                        queue.put_nowait(payload)
                    except asyncio.QueueFull:
                        pass

        loop.call_soon_threadsafe(_put)
