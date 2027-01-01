"""Manages the set of providers and their loaded models."""
from __future__ import annotations

import json
import os
import time
from typing import Any

from ..config import CONFIG_PATH, ensure_dirs
from ..db import get_model, list_models, save_model, set_model_state
from .base import ModelInfo, Provider
from .local import LocalProvider
from .registry import create_provider

DEFAULT_CONFIG = {
    "providers": {
        "local": {"kind": "local"},
        "openai": {"kind": "openai", "api_key": "", "models": ["gpt-4o-mini"]},
        "anthropic": {"kind": "anthropic", "api_key": "", "models": ["claude-sonnet-4-5"]},
    },
}


class ProviderManager:
    def __init__(self) -> None:
        self.providers: dict[str, Provider] = {}
        self.config: dict[str, Any] = {}
        self._ensure_config()
        self._bootstrap()

    def _ensure_config(self) -> None:
        ensure_dirs()
        import yaml
        if not CONFIG_PATH.exists():
            CONFIG_PATH.write_text(yaml.safe_dump(DEFAULT_CONFIG, sort_keys=False), encoding="utf-8")
        self.config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}

    def _bootstrap(self) -> None:
        for name, cfg in (self.config.get("providers") or {}).items():
            kind = cfg.pop("kind", name)
            # don't mutate the stored config
            cfg = dict(cfg)
            kind = cfg.get("kind", name) if "kind" in cfg else kind
            cfg.setdefault("kind", kind)
            provider = create_provider(kind, name, {k: v for k, v in cfg.items() if k != "kind"})
            self.providers[name] = provider
        # ensure a local provider always exists
        if "local" not in self.providers:
            self.providers["local"] = LocalProvider("local")
        self._sync_models_from_db()

    def _sync_models_from_db(self) -> None:
        import asyncio
        try:
            asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        try:
            models = loop.run_until_complete(list_models()) if not asyncio.get_event_loop().is_running() else None
        except RuntimeError:
            models = None
        # best-effort; DB may be empty
        if models:
            for m in models:
                p = self.providers.get(m["provider"])
                if p is None:
                    continue
                if hasattr(p, "register"):
                    try:
                        p.register(ModelInfo(**{k: m[k] for k in ModelInfo.__dataclass_fields__ if k in m}))
                    except Exception:
                        pass

    async def list_all_models(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for p in self.providers.values():
            try:
                for m in await p.list_models():
                    out.append({
                        "id": m.id, "name": m.name, "family": m.family,
                        "version": m.version, "description": m.description,
                        "provider": m.provider, "backend": m.backend,
                        "source": m.source, "size_bytes": m.size_bytes,
                        "params_bytes": m.params_bytes, "quantization": m.quantization,
                        "capabilities": m.capabilities, "context_window": m.context_window,
                        "state": m.state, "modified_at": m.modified_at,
                    })
            except Exception:
                continue
        # merge with db state (db wins on state)
        db_rows = await list_models()
        by_id = {r["id"]: r for r in db_rows}
        for m in out:
            if m["id"] in by_id:
                m["state"] = by_id[m["id"]]["state"]
        return out

    async def get_provider_for_model(self, model_id: str) -> Provider:
        models = await self.list_all_models()
        for m in models:
            if m["id"] == model_id:
                return self.providers[m["provider"]]
        # default to local
        return self.providers.get("local", list(self.providers.values())[0])

    async def chat(self, model_id: str, messages, tools=None, **options):
        provider = await self.get_provider_for_model(model_id)
        return await provider.chat(model_id, messages, tools=tools, **options)

    def get_provider(self, name: str) -> Provider | None:
        return self.providers.get(name)

    async def health(self) -> dict[str, Any]:
        return {name: await p.health() for name, p in self.providers.items()}
