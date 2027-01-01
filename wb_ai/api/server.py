"""FastAPI application wiring together providers, skills, plugins, library."""
from __future__ import annotations

from ..api._ui_html import _UI_HTML

from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from ..config import BASE, DATA_DIR, LIBRARY_DIR, ensure_dirs, VERSION
from ..db import (count_messages, delete_conversation, delete_library_item,
                  delete_model, delete_skill, get_conversation, get_library_item,
                  get_model, get_skill, list_conversations, list_library,
                  list_messages, list_models, list_plugins, list_skills,
                  save_conversation, save_library_item, save_message, save_model,
                  save_skill)
from ..library import add_file, get_item, list_items, remove_item, save_library_item, scan_folder
from ..imagegen import generate_image
from ..plugins import get_plugin_def, list_plugin_defs, seed_builtin_plugins, toggle_plugin
from ..providers.base import ChatMessage, ToolSpec
from ..skills import (build_system_prompt, create_skill, get_skill_def,
                      list_skill_defs, remove_skill, seed_builtin_skills,
                      toggle_skill)
from ..scripts import (list_scripts, upsert_script, get_script, run_script_by_id)
from ..providers.manager import ProviderManager  # noqa: F401  (kept for import checks)

manager: ProviderManager | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global manager
    ensure_dirs()
    manager = ProviderManager()
    await manager.start()
    await seed_builtin_skills()
    await seed_builtin_plugins()
    yield
    manager = None


app = FastAPI(title="WB AI", version=VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _mgr() -> ProviderManager:
    if manager is None:
        raise HTTPException(status_code=503, detail="server not ready")
    return manager


# ---------- static / UI ----------
ensure_dirs()
app.mount("/library", StaticFiles(directory=str(LIBRARY_DIR)), name="library")


@app.get("/")
async def root() -> HTMLResponse:
    return HTMLResponse(_UI_HTML)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    m = _mgr()
    return {"status": "ok", "version": VERSION, "providers": await m.health()}


# ---------- models ----------
@app.get("/api/models")
async def api_list_models() -> list[dict[str, Any]]:
    m = _mgr()
    return await m.list_all_models()


@app.post("/api/models")
async def api_add_model(request: Request) -> dict[str, Any]:
    body = await request.json()
    model_id = body["id"]
    info = {
        "id": model_id,
        "name": body.get("name", model_id),
        "family": body.get("family", "unknown"),
        "version": body.get("version"),
        "description": body.get("description", ""),
        "provider": body.get("provider", "local"),
        "backend": body.get("backend", "local"),
        "source": body.get("source"),
        "size_bytes": int(body.get("size_bytes", 0)),
        "params_bytes": int(body.get("params_bytes", 0)),
        "quantization": body.get("quantization"),
        "capabilities": body.get("capabilities", ["chat"]),
        "context_window": int(body.get("context_window", 4096)),
        "state": "missing",
        "modified_at": int(__import__("time").time()),
    }
    await save_model(info)
    prov = _mgr().providers.get(info["provider"])
    if prov is not None and hasattr(prov, "register"):
        prov.register(_to_model_info(info))
    return {"ok": True, "model": info}


@app.post("/api/models/{model_id}/load")
async def api_load_model(model_id: str) -> dict[str, Any]:
    m = _mgr()
    prov = await m.get_provider_for_model(model_id)
    await prov.load(model_id)
    await set_model_state(model_id, "loaded")
    return {"ok": True, "model": model_id, "state": "loaded"}


@app.post("/api/models/{model_id}/unload")
async def api_unload_model(model_id: str) -> dict[str, Any]:
    m = _mgr()
    prov = await m.get_provider_for_model(model_id)
    await prov.unload(model_id)
    await set_model_state(model_id, "missing")
    return {"ok": True, "model": model_id, "state": "missing"}


@app.delete("/api/models/{model_id}")
async def api_delete_model(model_id: str) -> dict[str, bool]:
    ok = await delete_model(model_id)
    if not ok:
        raise HTTPException(status_code=404, detail="model not found")
    return {"ok": True}


# ---------- chat ----------
@app.post("/api/chat")
async def api_chat(request: Request) -> dict[str, Any]:
    body = await request.json()
    conv_id = body.get("conversation_id") or uuid4().hex
    model_id = body["model"]
    user_text = body.get("message", "")
    system = body.get("system_prompt")
    skill_ids = body.get("skill_ids", [])
    plugin_ids = body.get("plugin_ids", [])
    temperature = float(body.get("temperature", 0.7))
    max_tokens = int(body.get("max_tokens", 1024))

    m = _mgr()
    user_msg = {"id": uuid4().hex, "conversation_id": conv_id, "role": "user",
                "content": user_text, "created_at": int(__import__("time").time())}

    conv = await get_conversation(conv_id)
    if conv is None:
        await save_conversation({
            "id": conv_id, "title": user_text[:60] or "New chat",
            "model": model_id, "system_prompt": system,
            "skill_ids": skill_ids, "plugin_ids": plugin_ids,
            "created_at": user_msg["created_at"],
            "updated_at": user_msg["created_at"],
        })
    await save_message(user_msg)

    # system prompt with skills
    skills = await list_skill_defs(enabled_only=True)
    by_id = {s["id"]: s for s in skills}
    active_skills = [by_id[sid] for sid in skill_ids if sid in by_id]
    full_system = build_system_prompt(system or "", skill_ids, active_skills)

    messages: list[ChatMessage] = []
    if full_system:
        messages.append(ChatMessage(role="system", content=full_system))
    # history already persisted by the caller? no - the user message was just added,
    # so read everything and drop the trailing duplicate we just wrote.
    history = await list_messages(conv_id)
    for h in history:
        messages.append(ChatMessage(role=h["role"], content=h.get("content", "")))

    tools = [ToolSpec(name=t["name"], description=t.get("description", ""),
                     parameters=t.get("parameters", {}))
             for t in active_skills]  # skills exposed as tools too

    resp = await m.chat(model_id, messages, tools=tools,
                       temperature=temperature, max_tokens=max_tokens)

    attachments = []
    # placeholder image generation when the user asks for an image
    low = user_text.lower()
    trigger = ("image" in low and any(k in low for k in ("generate", "create", "draw", "paint", "render", "make")))
    if trigger:
        item = generate_image(prompt=user_text, width=512, height=512)
        await save_library_item(item)
        attachments.append(item)
        resp.text = (resp.text + "\n\nImage generated: " + item["title"]).strip()

    asst_msg = {"id": uuid4().hex, "conversation_id": conv_id, "role": "assistant",
                "content": resp.text,
                "tool_calls": resp.tool_calls or [],
                "attachments": attachments,
                "created_at": int(__import__("time").time())}
    await save_message(asst_msg)

    return {
        "conversation_id": conv_id,
        "message": {"role": "assistant", "content": resp.text},
        "tool_calls": resp.tool_calls,
        "attachments": attachments,
        "usage": resp.usage,
    }


@app.get("/api/conversations")
async def api_list_conversations() -> list[dict[str, Any]]:
    return await list_conversations()


@app.get("/api/conversations/{conv_id}")
async def api_get_conversation(conv_id: str) -> dict[str, Any]:
    conv = await get_conversation(conv_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    conv["messages"] = await list_messages(conv_id)
    return conv


@app.delete("/api/conversations/{conv_id}")
async def api_delete_conversation(conv_id: str) -> dict[str, bool]:
    ok = await delete_conversation(conv_id)
    if not ok:
        raise HTTPException(status_code=404, detail="conversation not found")
    return {"ok": True}


# ---------- skills ----------
@app.get("/api/skills")
async def api_list_skills() -> list[dict[str, Any]]:
    return await list_skill_defs()


@app.post("/api/skills")
async def api_add_skill(request: Request) -> dict[str, Any]:
    body = await request.json()
    skill = await create_skill(body["name"], body.get("content", ""), body.get("description", ""))
    return {"ok": True, "skill": skill}


@app.delete("/api/skills/{skill_id}")
async def api_delete_skill(skill_id: str) -> dict[str, bool]:
    ok = await remove_skill(skill_id)
    if not ok:
        raise HTTPException(status_code=404, detail="skill not found")
    return {"ok": True}


@app.post("/api/skills/{skill_id}/toggle")
async def api_toggle_skill(skill_id: str) -> dict[str, Any]:
    skill = await get_skill_def(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="skill not found")
    await toggle_skill(skill_id, not bool(skill.get("enabled", 1)))
    return {"ok": True, "enabled": not bool(skill.get("enabled", 1))}


# ---------- plugins ----------
@app.get("/api/plugins")
async def api_list_plugins() -> list[dict[str, Any]]:
    return await list_plugin_defs()


@app.post("/api/plugins/{plugin_id}/toggle")
async def api_toggle_plugin(plugin_id: str) -> dict[str, Any]:
    pl = await get_plugin_def(plugin_id)
    if pl is None:
        raise HTTPException(status_code=404, detail="plugin not found")
    await toggle_plugin(plugin_id, not bool(pl.get("enabled", 1)))
    pl2 = await get_plugin_def(plugin_id)
    return {"ok": True, "enabled": bool(pl2.get("enabled", 1)) if pl2 else False}


# ---------- library ----------
@app.get("/api/library")
async def api_list_library(kind: str | None = None) -> list[dict[str, Any]]:
    return await list_items(kind=kind)


@app.post("/api/library")
async def api_add_library(request: Request) -> dict[str, Any]:
    body = await request.json()
    item = await add_file(body["path"], title=body.get("title"))
    return {"ok": True, "item": item}


@app.post("/api/library/scan")
async def api_scan_library(request: Request) -> dict[str, Any]:
    body = await request.json()
    items = await scan_folder(body["folder"])
    return {"ok": True, "count": len(items), "items": items}

@app.post("/api/generate-image")
async def api_generate_image(request: Request) -> dict[str, Any]:
    body = await request.json()
    prompt = body.get("prompt", "")
    width = int(body.get("width", 512))
    height = int(body.get("height", 512))
    seed = body.get("seed")
    item = generate_image(prompt=prompt, width=width, height=height, seed=seed)
    await save_library_item(item)
    return {"ok": True, "item": item}


@app.get("/api/library/{item_id}")
async def api_get_library(item_id: str) -> dict[str, Any]:
    item = await get_item(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    return item


@app.delete("/api/library/{item_id}")
async def api_delete_library(item_id: str) -> dict[str, bool]:
    ok = await remove_item(item_id)
    if not ok:
        raise HTTPException(status_code=404, detail="item not found")
    return {"ok": True}


# ---------- scripts ----------
@app.get("/api/scripts", name="list_scripts")
async def api_list_scripts() -> list[dict[str, Any]]:
    return await list_scripts()
@app.post("/api/scripts", name="add_script")
async def api_add_script(request: Request) -> dict[str, Any]:
    body = await request.json()
    script = await upsert_script({k: body[k] for k in ("id","name","description","code","enabled") if k in body})
    return {"ok": True, "script": script}
@app.get("/api/scripts/{script_id}", name="get_script")
async def api_get_script(script_id: str) -> dict[str, Any]:
    s = await get_script(script_id)
    if s is None:
        raise HTTPException(status_code=404, detail="script not found")
    return s
@app.post("/api/scripts/{script_id}/run", name="run_script")
async def api_run_script(script_id: str, request: Request) -> dict[str, Any]:
    body = await request.json()
    result = await run_script_by_id(script_id, body)
    return {"ok": True, "result": result.get("result"), "error": result.get("error") if not result.get("ok") else None}

# ---------- legacy ollama-compatible ----------
@app.get("/api/tags")
async def api_tags() -> dict[str, Any]:
    models = await list_models()
    return {"models": [
        {"name": m["id"], "model": m["id"], "modified_at": m.get("modified_at"),
         "size": m.get("size_bytes", 0), "digest": m["id"][:12], "details": {
             "family": m.get("family"), "parameter_size": m.get("params_bytes"),
             "quantization_level": m.get("quantization")}}
        for m in models
    ]}


def _to_model_info(info: dict[str, Any]):
    from ..providers.base import ModelInfo
    return ModelInfo(
        id=info["id"], name=info["name"], family=info.get("family", "unknown"),
        version=info.get("version"), description=info.get("description", ""),
        provider=info.get("provider", "local"), backend=info.get("backend", "local"),
        source=info.get("source"), size_bytes=info.get("size_bytes", 0),
        params_bytes=info.get("params_bytes", 0), quantization=info.get("quantization"),
        capabilities=info.get("capabilities", ["chat"]),
        context_window=info.get("context_window", 4096),
        state=info.get("state", "missing"),
        modified_at=info.get("modified_at"),
    )
