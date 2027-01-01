"""Local model backend.

Supports llama.cpp-style GGUF models through llama-cpp-python when available,
falling back to a deterministic stub so the app works offline without any
model weights. Remote GGUF files can be fetched from Hugging Face via
huggingface_hub.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import random
import time
from pathlib import Path
from typing import Any

from ..config import MODELS_DIR
from ..db import save_model, set_model_state
from .base import ChatMessage, ChatResponse, ModelInfo, Provider, ToolSpec

try:  # pragma: no cover - optional heavy dependency
    import os
    import llama_cpp as _llama_cpp
    _lib_dir = os.path.join(os.path.dirname(_llama_cpp.__file__), "lib")
    if os.path.isdir(_lib_dir):
        os.add_dll_directory(_lib_dir)
    from llama_cpp import Llama
except Exception:  # pragma: no cover
    Llama = None

try:  # pragma: no cover
    from huggingface_hub import hf_hub_download
except Exception:  # pragma: no cover
    hf_hub_download = None


class LocalProvider(Provider):
    backend = "local"

    def __init__(self, name: str = "local", config: dict[str, Any] | None = None) -> None:
        super().__init__(name, config)
        self._instances: dict[str, Any] = {}
        self._lock = asyncio.Lock()
        self._models: dict[str, ModelInfo] = {}
        self._scan_manifests()

    def _scan_manifests(self) -> None:
        manifests_dir = MODELS_DIR / "manifests"
        if not manifests_dir.exists():
            return
        import json
        for p in manifests_dir.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                mid = data.get("id")
                if not mid:
                    continue
                # check if blob exists
                path = self._model_dir(mid)
                has_file = path.exists()
                if not has_file:
                    for cand in path.with_suffix(".gguf"), Path(str(path) + ".gguf"):
                        if cand.exists():
                            has_file = True
                            break
                st = "missing"
                if has_file:
                    st = "ready"
                info = ModelInfo(
                    id=mid,
                    name=data.get("name", mid),
                    family=data.get("family", "llama"),
                    provider="local",
                    backend="local",
                    source=data.get("source"),
                    size_bytes=int(data.get("size_bytes", 0)),
                    params_bytes=int(data.get("params_bytes", 0)),
                    quantization=data.get("quantization"),
                    capabilities=data.get("capabilities", ["chat"]),
                    context_window=int(data.get("context_window", 4096)),
                    state=st,
                    modified_at=data.get("modified_at"),
                )
                self._models[mid] = info
            except Exception:
                pass

    def _model_dir(self, model_id: str) -> Path:
        # Look for a GGUF file matching the model id or its stem
        blobs = MODELS_DIR / "blobs"
        for ext in (".gguf",):
            p = blobs / f"{model_id}{ext}"
            if p.exists():
                return p
        # fallback: scan blobs for any .gguf containing the model id
        for p in blobs.glob("*.gguf"):
            if model_id in p.name or p.stem == model_id:
                return p
        return blobs / model_id

    def _manifest_path(self, model_id: str) -> Path:
        return MODELS_DIR / "manifests" / f"{model_id}.json"

    def _sha256(self, path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    async def list_models(self) -> list[ModelInfo]:
        return list(self._models.values())

    async def load(self, model_id: str, **kwargs: Any) -> None:
        async with self._lock:
            if model_id in self._instances:
                return
            info = self._models.get(model_id)
            if info is None:
                raise KeyError(f"unknown model {model_id}")
            path = self._model_dir(model_id)
            if not path.exists():
                # fall back to a .gguf file with the model id as its stem
                for candidate in path.with_suffix(".gguf"), Path(str(path) + ".gguf"):
                    if candidate.exists():
                        path = candidate
                        break
            if not path.exists():
                raise FileNotFoundError(f"model file missing: {path}")
            await set_model_state(model_id, "loading")
            try:
                instance = await asyncio.to_thread(self._load_instance, path, kwargs)
                self._instances[model_id] = instance
                await set_model_state(model_id, "loaded")
                info.state = "loaded"
            except Exception:
                await set_model_state(model_id, "error")
                raise

    def _load_instance(self, path: Path, kwargs: dict[str, Any]) -> Any:
        if Llama is None:
            return _StubInstance(path)
        return Llama(
            model_path=str(path),
            n_ctx=int(kwargs.get("context_window", 4096)),
            n_gpu_layers=int(kwargs.get("n_gpu_layers", 0)),
            verbose=False,
            **{k: v for k, v in kwargs.items()
               if k not in ("context_window", "n_gpu_layers")},
        )

    async def unload(self, model_id: str) -> None:
        async with self._lock:
            instance = self._instances.pop(model_id, None)
            if instance is not None:
                try:
                    await asyncio.to_thread(instance.close)
                except Exception:
                    pass
            await set_model_state(model_id, "missing")
            info = self._models.get(model_id)
            if info:
                info.state = "missing"

    async def chat(self, model_id: str, messages: list[ChatMessage],
                   tools: list[ToolSpec] | None = None,
                   **options: Any) -> ChatResponse:
        instance = await self._get_instance(model_id)
        prompt = self._format_prompt(messages, tools)
        seed = options.get("seed")
        if seed is None:
            seed = random.randint(0, 2**31 - 1)
        rng = random.Random(seed)

        completion = await asyncio.to_thread(
            instance.create_completion if hasattr(instance, "create_completion")
            else instance.complete,
            prompt,
            temperature=float(options.get("temperature", 0.7)),
            top_p=float(options.get("top_p", 0.95)),
            top_k=int(options.get("top_k", 40)),
            max_tokens=int(options.get("max_tokens", 512)),
            seed=int(seed),
        ) if not isinstance(instance, _StubInstance) else await asyncio.to_thread(
            instance.complete, prompt
        )

        text = ""
        if isinstance(instance, _StubInstance):
            text = completion
        elif isinstance(completion, dict):
            text = completion.get("choices", [{}])[0].get("text", "")
        else:
            text = str(completion)

        return ChatResponse(
            text=text,
            model=model_id,
            finish_reason="stop",
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        )

    async def _get_instance(self, model_id: str) -> Any:
        if model_id in self._instances:
            return self._instances[model_id]
        info = self._models.get(model_id)
        if info is None:
            info = ModelInfo(id=model_id, name=model_id, family="stub", provider="local",
                            backend="local", state="missing")
            self._models[model_id] = info
        path = self._model_dir(model_id)
        if not path.exists():
            self._instances[model_id] = _StubInstance(path)
            info.state = "loaded"
            return self._instances[model_id]
        await self.load(model_id)
        return self._instances[model_id]

    def _format_prompt(self, messages: list[ChatMessage],
                       tools: list[ToolSpec] | None = None) -> str:
        lines: list[str] = []
        if tools:
            lines.append("Available tools:")
            for t in tools:
                lines.append(f"- {t.name}: {t.description}")
            lines.append("")
        for m in messages:
            lines.append(f"{m.role}: {m.content}")
        lines.append("assistant:")
        return "\n".join(lines)

    async def health(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "backend": self.backend,
            "ready": self.ready,
            "llama_cpp_available": Llama is not None,
            "models": len(self._models),
            "loaded": len(self._instances),
        }

    def register(self, info: ModelInfo) -> None:
        self._models[info.id] = info


class _StubInstance:
    """Deterministic offline fallback — no model weights required."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def complete(self, prompt: str) -> str:
        last = prompt.strip().splitlines()[-1] if prompt.strip() else ""
        return (
            "[offline stub] I am a local placeholder model. "
            f"You said: {last}\n\n"
            "Install llama-cpp-python and place a GGUF model under models/blobs/<id> "
            "to run real local inference."
        )

    def close(self) -> None:
        return None


def register_remote_gguf(provider: LocalProvider, model_id: str, repo_id: str,
                         filename: str, name: str | None = None,
                         family: str = "llama", quantization: str | None = None,
                         context_window: int = 4096) -> None:
    """Record a GGUF hosted on Hugging Face for later download + load."""
    info = ModelInfo(
        id=model_id,
        name=name or model_id,
        family=family,
        provider="local",
        backend="local",
        source=f"huggingface://{repo_id}/{filename}",
        quantization=quantization,
        context_window=context_window,
        capabilities=["chat"],
        state="missing",
        modified_at=int(time.time()),
    )
    provider.register(info)
    # persist into the registry db so it survives restarts
    import asyncio
    try:
        asyncio.run(save_model({
            "id": info.id, "name": info.name, "family": info.family,
            "version": None, "description": info.description,
            "provider": info.provider, "backend": info.backend,
            "source": info.source, "size_bytes": info.size_bytes,
            "params_bytes": info.params_bytes,
            "quantization": info.quantization,
            "capabilities": info.capabilities,
            "context_window": info.context_window,
            "state": info.state,
            "modified_at": info.modified_at,
        }))
    except RuntimeError:
        pass
