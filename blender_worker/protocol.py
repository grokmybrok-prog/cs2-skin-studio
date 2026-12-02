"""STUB CONTRACT for the Blender worker.

A future specialist may shell out to Blender. This package must not ship Valve/CS2
meshes and must not inject anything into the game.
"""

from typing import Protocol

from task_queue.contracts import JobContext


class BlenderWorker(Protocol):
    implementation: str

    def inspect(self, ctx: JobContext, note: str) -> dict: ...
