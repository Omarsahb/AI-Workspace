"""Plugin manifest loading."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import PLUGINS_DIR, ensure_dirs
from .db import get_plugin, list_plugins, save_plugin, set_plugin_enabled


async def seed_builtin_plugins() -> None:
    ensure_dirs()
    roots = [PLUGINS_DIR / "installed", Path(__file__).resolve().parent / "defaults" / "plugins"]
    for root in roots:
        if not root.exists():
            continue
        for d in root.iterdir():
            if not d.is_dir():
                continue
            manifest_path = d / "plugin.json"
            if not manifest_path.exists():
                continue
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if "id" not in manifest:
                manifest["id"] = d.name
            if await get_plugin(manifest["id"]) is None:
                manifest.setdefault("enabled", True)
                manifest.setdefault("installed_at", int(__import__("time").time()))
                await save_plugin(manifest)


async def list_plugin_defs() -> list[dict[str, Any]]:
    return await list_plugins()


async def get_plugin_def(plugin_id: str) -> dict[str, Any] | None:
    return await get_plugin(plugin_id)


async def toggle_plugin(plugin_id: str, enabled: bool) -> bool:
    return await set_plugin_enabled(plugin_id, enabled)
