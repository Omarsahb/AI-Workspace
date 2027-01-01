"""Abstract interface for every inference backend."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelInfo:
    id: str
    name: str
    family: str = "unknown"
    version: str | None = None
    description: str = ""
    provider: str = "local"
    backend: str = "local"
    source: str | None = None
    size_bytes: int = 0
    params_bytes: int = 0
    quantization: str | None = None
    capabilities: list[str] = field(default_factory=lambda: ["chat"])
    context_window: int = 4096
    state: str = "missing"
    modified_at: int | None = None


@dataclass
class ChatMessage:
    role: str
    content: str = ""
    tool_calls: list[dict[str, Any]] | None = None


@dataclass
class ChatResponse:
    text: str = ""
    model: str = ""
    finish_reason: str = "stop"
    tool_calls: list[dict[str, Any]] | None = None
    usage: dict[str, int] | None = None


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


class Provider(ABC):
    """A single inference backend (local model, OpenAI API, Anthropic API, ...)."""

    def __init__(self, name: str, config: dict[str, Any] | None = None) -> None:
        self.name = name
        self.config = config or {}
        self.ready = False

    @property
    @abstractmethod
    def backend(self) -> str:
        ...

    @abstractmethod
    async def list_models(self) -> list[ModelInfo]:
        """Models this provider can serve."""

    @abstractmethod
    async def load(self, model_id: str, **kwargs: Any) -> None:
        """Load / pull a model so it is ready for chat."""

    @abstractmethod
    async def unload(self, model_id: str) -> None:
        ...

    @abstractmethod
    async def chat(self, model_id: str, messages: list[ChatMessage],
                   tools: list[ToolSpec] | None = None,
                   **options: Any) -> ChatResponse:
        ...

    @abstractmethod
    async def health(self) -> dict[str, Any]:
        ...
