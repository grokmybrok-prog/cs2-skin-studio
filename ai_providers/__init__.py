"""Image provider adapters. Stubs do not call OpenAI, ComfyUI, or any other API."""

from ai_providers.protocol import UnavailableProvider

PROVIDERS = (
    UnavailableProvider("openai"),
    UnavailableProvider("comfyui"),
)

__all__ = ["PROVIDERS", "UnavailableProvider"]
