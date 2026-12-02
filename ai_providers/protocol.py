"""Replaceable image-provider adapters. None of these call a network API."""

from typing import Protocol


class ImageProvider(Protocol):
    provider_id: str
    implementation: str

    def configured(self) -> bool: ...


class UnavailableProvider:
    """STUB adapter. It records that a provider exists and never sends a request."""

    implementation = "stub"

    def __init__(self, provider_id: str) -> None:
        self.provider_id = provider_id

    def configured(self) -> bool:
        return False
