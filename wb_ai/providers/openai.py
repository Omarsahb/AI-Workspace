"""OpenAI-compatible API provider (works with OpenAI, Groq, OpenRouter, ...)."""
from __future__ import annotations

import json
from typing import Any

from .base import ChatMessage, ChatResponse, ModelInfo, Provider, ToolSpec

try:
    import httpx
except Exception:  # pragma: no cover
    httpx = None


class OpenAIProvider(Provider):
    backend = "openai"

    def __init__(self, name: str = "openai", config: dict[str, Any] | None = None) -> None:
        super().__init__(name, config)
        self.api_key = (config or {}).get("api_key") or ""
        self.base_url = ((config or {}).get("base_url") or "https://api.openai.com/v1").rstrip("/")
        self._models = (config or {}).get("models") or ["gpt-4o-mini"]

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(id=m, name=m, family="openai", provider="openai",
                         backend="openai", capabilities=["chat", "tools"],
                         context_window=128000) for m in self._models]

    async def load(self, model_id: str, **kwargs: Any) -> None:
        self.ready = True

    async def unload(self, model_id: str) -> None:
        return None

    async def chat(self, model_id: str, messages: list[ChatMessage],
                   tools: list[ToolSpec] | None = None, **options: Any) -> ChatResponse:
        import httpx
        headers = {"Authorization": f"Bearer {self.api_key}",
                   "Content-Type": "application/json"}
        payload: dict[str, Any] = {
            "model": model_id,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": float(options.get("temperature", 0.7)),
            "max_tokens": int(options.get("max_tokens", 1024)),
        }
        if tools:
            payload["tools"] = [{"type": "function", "function": {
                "name": t.name, "description": t.description, "parameters": t.parameters,
            }} for t in tools]
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(f"{self.base_url}/chat/completions",
                                  headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message", {})
        return ChatResponse(
            text=msg.get("content", "") or "",
            model=model_id,
            finish_reason=choice.get("finish_reason", "stop"),
            tool_calls=msg.get("tool_calls"),
            usage=data.get("usage"),
        )

    async def health(self) -> dict[str, Any]:
        return {"provider": self.name, "backend": self.backend, "ready": bool(self.api_key),
                "base_url": self.base_url}
