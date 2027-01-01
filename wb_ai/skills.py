"""Skill loading and management."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .config import SKILLS_DIR, ensure_dirs
from .db import get_skill, list_skills, save_skill, delete_skill, set_skill_enabled


async def seed_builtin_skills() -> None:
    ensure_dirs()
    builtin = SKILLS_DIR / "installed"
    if builtin.exists():
        for p in builtin.glob("*.md"):
            sid = p.stem
            if await get_skill(sid) is None:
                await save_skill({
                    "id": sid,
                    "name": p.stem.replace("-", " ").title(),
                    "description": _first_line(p.read_text(encoding="utf-8")),
                    "content": p.read_text(encoding="utf-8"),
                    "source": "builtin",
                    "enabled": True,
                })
    # default skills shipped
    defaults = Path(__file__).resolve().parent / "defaults" / "skills"
    if defaults.exists():
        for p in defaults.glob("*.md"):
            sid = p.stem
            if await get_skill(sid) is None:
                await save_skill({
                    "id": sid,
                    "name": p.stem.replace("-", " ").title(),
                    "description": _first_line(p.read_text(encoding="utf-8")),
                    "content": p.read_text(encoding="utf-8"),
                    "source": "builtin",
                    "enabled": True,
                })


def _first_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line[:160]
    return ""


async def list_skill_defs(enabled_only: bool = False) -> list[dict[str, Any]]:
    return await list_skills(enabled_only=enabled_only)


async def get_skill_def(skill_id: str) -> dict[str, Any] | None:
    return await get_skill(skill_id)


async def create_skill(name: str, content: str, description: str = "") -> dict[str, Any]:
    sid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    skill = {"id": sid, "name": name, "description": description or _first_line(content),
            "content": content, "source": "local", "enabled": True}
    await save_skill(skill)
    return skill


async def remove_skill(skill_id: str) -> bool:
    return await delete_skill(skill_id)


async def toggle_skill(skill_id: str, enabled: bool) -> bool:
    return await set_skill_enabled(skill_id, enabled)


def build_system_prompt(base: str, skill_ids: list[str], skills: list[dict[str, Any]]) -> str:
    by_id = {s["id"]: s for s in skills}
    parts = [base]
    for sid in skill_ids:
        s = by_id.get(sid)
        if s and s.get("enabled", 1):
            parts.append(f"\n## Skill: {s['name']}\n{s['content']}")
    return "\n\n".join(parts)
