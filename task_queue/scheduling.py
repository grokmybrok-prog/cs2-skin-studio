"""Pure scheduling against declared RAM, VRAM, GPU slots, and API spend."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, TypeVar


class ResourceSnapshot(Protocol):
    ram_mb: int
    vram_mb: int
    api_spend_usd: float
    uses_gpu: bool


class LimitsView(Protocol):
    max_concurrent_jobs: int
    max_concurrent_gpu_jobs: int
    max_ram_mb: int
    max_vram_mb: int
    max_api_spend_usd: float


T = TypeVar("T", bound=ResourceSnapshot)


def fits_alone(job: ResourceSnapshot, limits: LimitsView) -> str | None:
    if job.ram_mb > limits.max_ram_mb:
        return "ram_limit"
    if job.vram_mb > limits.max_vram_mb:
        return "vram_limit"
    if job.uses_gpu and limits.max_concurrent_gpu_jobs < 1:
        return "gpu_limit"
    if job.api_spend_usd > limits.max_api_spend_usd + 1e-9:
        return "spend_limit"
    return None


def select_runnable(
    queued: list[T],
    running: list[ResourceSnapshot],
    limits: LimitsView,
    spent_today: float,
) -> T | None:
    if len(running) >= limits.max_concurrent_jobs:
        return None
    used_ram = sum(job.ram_mb for job in running)
    used_vram = sum(job.vram_mb for job in running)
    used_gpu = sum(1 for job in running if job.uses_gpu)
    inflight_spend = sum(job.api_spend_usd for job in running)
    for job in queued:
        if used_ram + job.ram_mb > limits.max_ram_mb:
            continue
        if used_vram + job.vram_mb > limits.max_vram_mb:
            continue
        if job.uses_gpu and used_gpu >= limits.max_concurrent_gpu_jobs:
            continue
        if spent_today + inflight_spend + job.api_spend_usd > limits.max_api_spend_usd + 1e-9:
            continue
        return job
    return None
