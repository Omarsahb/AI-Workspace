"""Registry of available provider factories."""
from __future__ import annotations

from typing import Any

from .anthropic import AnthropicProvider
from .base import Provider
from .local import LocalProvider
from .openai import OpenAIProvider

REGISTRY: dict[str, type[Provider]] = {
    "local": LocalProvider,
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
}


def create_provider(kind: str, name: str, config: dict[str, Any] | None = None) -> Provider:
    if kind not in REGISTRY:
        raise ValueError(f"unknown provider kind: {kind}")
    return REGISTRY[kind](name=name, config=config)
