"""Anthropic Claude API provider."""
from __future__ import annotations

from typing import Any

from .base import ChatMessage, ChatResponse, ModelInfo, Provider, ToolSpec

try:
    import httpx
except Exception:  # pragma: no cover
    httpx = None


class AnthropicProvider(Provider):
    backend = "anthropic"

    def __init__(self, name: str = "anthropic", config: dict[str, Any] | None = None) -> None:
        super().__init__(name, config)
        self.api_key = (config or {}).get("api_key") or ""
        self.base_url = ((config or {}).get("base_url") or "https://api.anthropic.com/v1").rstrip("/")
        self._models = (config or {}).get("models") or [
            "claude-sonnet-4-5", "claude-opus-4-5", "claude-haiku-4-5",
        ]

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(id=m, name=m, family="claude", provider="anthropic",
                         backend="anthropic", capabilities=["chat", "tools"],
                         context_window=200000) for m in self._models]

    async def load(self, model_id: str, **kwargs: Any) -> None:
        self.ready = True

    async def unload(self, model_id: str) -> None:
        return None

    async def chat(self, model_id: str, messages: list[ChatMessage],
                   tools: list[ToolSpec] | None = None, **options: Any) -> ChatResponse:
        import httpx
        system_msgs = [m.content for m in messages if m.role == "system"]
        msgs = [{"role": m.role, "content": m.content}
                for m in messages if m.role in ("user", "assistant")]
        payload: dict[str, Any] = {
            "model": model_id,
            "max_tokens": int(options.get("max_tokens", 1024)),
            "temperature": float(options.get("temperature", 0.7)),
            "system": "\n\n".join(system_msgs),
            "messages": msgs,
        }
        if tools:
            payload["tools"] = [{"name": t.name, "description": t.description,
                                 "input_schema": t.parameters} for t in tools]
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(f"{self.base_url}/messages", headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()
        content = data.get("content", [])
        text = "".join(c.get("text", "") for c in content if c.get("type") == "text")
        tool_calls = [c for c in content if c.get("type") == "tool_use"]
        return ChatResponse(
            text=text, model=model_id,
            finish_reason=data.get("stop_reason", "stop"),
            tool_calls=tool_calls or None,
            usage=data.get("usage"),
        )

    async def health(self) -> dict[str, Any]:
        return {"provider": self.name, "backend": self.backend, "ready": bool(self.api_key)}
