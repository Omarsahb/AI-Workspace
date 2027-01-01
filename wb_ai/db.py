"""SQLite access layer (aiosqlite)."""
from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from .config import DATA_DIR, DB_PATH, ensure_dirs

SCHEMA = """
CREATE TABLE IF NOT EXISTS models (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  family TEXT NOT NULL,
  version TEXT,
  description TEXT,
  provider TEXT NOT NULL DEFAULT 'local',
  backend TEXT NOT NULL DEFAULT 'local',
  source TEXT,
  size_bytes INTEGER DEFAULT 0,
  params_bytes INTEGER DEFAULT 0,
  quantization TEXT,
  capabilities TEXT NOT NULL DEFAULT '["chat"]',
  context_window INTEGER DEFAULT 4096,
  state TEXT NOT NULL DEFAULT 'missing',
  modified_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS skills (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'builtin',
  enabled INTEGER NOT NULL DEFAULT 1,
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS plugins (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  version TEXT NOT NULL DEFAULT '0.0.0',
  author TEXT NOT NULL DEFAULT '',
  manifest TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  installed_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL DEFAULT 'New chat',
  model TEXT NOT NULL,
  system_prompt TEXT,
  skill_ids TEXT NOT NULL DEFAULT '[]',
  plugin_ids TEXT NOT NULL DEFAULT '[]',
  meta TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY,
  conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  tool_calls TEXT NOT NULL DEFAULT '[]',
  attachments TEXT NOT NULL DEFAULT '[]',
  meta TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS scripts (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  code TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS library_items (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  path TEXT NOT NULL,
  mime TEXT NOT NULL,
  size_bytes INTEGER NOT NULL,
  width INTEGER,
  height INTEGER,
  duration REAL,
  meta TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_library_kind ON library_items(kind);
"""

def ensure_db() -> None:
    ensure_dirs()
    import asyncio
    try:
        asyncio.run(_init())
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_init())
        loop.close()

async def _init() -> None:
    import aiosqlite
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        await db.executescript(SCHEMA)
        await db.commit()

@asynccontextmanager
async def connect() -> AsyncIterator[aiosqlite.Connection]:
    import aiosqlite
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
        await db.execute("PRAGMA journal_mode = WAL")
        yield db

def _json(value: str, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default

# ---------------- models ----------------
async def save_model(row: dict[str, Any]) -> None:
    async with connect() as db:
        await db.execute(
            """INSERT INTO models (id,name,family,version,description,provider,backend,source,
               size_bytes,params_bytes,quantization,capabilities,context_window,state,modified_at)
               VALUES (:id,:name,:family,:version,:description,:provider,:backend,:source,
               :size_bytes,:params_bytes,:quantization,:capabilities,:context_window,:state,:modified_at)
               ON CONFLICT(id) DO UPDATE SET name=excluded.name, description=excluded.description,
               provider=excluded.provider, backend=excluded.backend, source=excluded.source,
               size_bytes=excluded.size_bytes, params_bytes=excluded.params_bytes,
               quantization=excluded.quantization, capabilities=excluded.capabilities,
               context_window=excluded.context_window, state=excluded.state, modified_at=excluded.modified_at""",
            {
                "id": row["id"], "name": row["name"], "family": row.get("family", "unknown"),
                "version": row.get("version"), "description": row.get("description", ""),
                "provider": row.get("provider", "local"), "backend": row.get("backend", "local"),
                "source": row.get("source"), "size_bytes": row.get("size_bytes", 0),
                "params_bytes": row.get("params_bytes", 0), "quantization": row.get("quantization"),
                "capabilities": json.dumps(row.get("capabilities", ["chat"])),
                "context_window": row.get("context_window", 4096),
                "state": row.get("state", "missing"),
                "modified_at": row.get("modified_at", int(time.time())),
            },
        )
        await db.commit()

async def list_models() -> list[dict[str, Any]]:
    async with connect() as db:
        async with db.execute("SELECT * FROM models ORDER BY name") as cur:
            rows = await cur.fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["capabilities"] = _json(d["capabilities"], ["chat"])
        out.append(d)
    return out

async def get_model(model_id: str) -> dict[str, Any] | None:
    async with connect() as db:
        async with db.execute("SELECT * FROM models WHERE id = ?", (model_id,)) as cur:
            row = await cur.fetchone()
    if row is None:
        return None
    d = dict(row)
    d["capabilities"] = _json(d["capabilities"], ["chat"])
    return d

async def delete_model(model_id: str) -> bool:
    async with connect() as db:
        cur = await db.execute("DELETE FROM models WHERE id = ?", (model_id,))
        await db.commit()
        return cur.rowcount > 0

async def set_model_state(model_id: str, state: str) -> None:
    async with connect() as db:
        await db.execute("UPDATE models SET state = ?, modified_at = ? WHERE id = ?",
                        (state, int(time.time()), model_id))
        await db.commit()

# ---------------- skills ----------------
async def save_skill(skill: dict[str, Any]) -> None:
    async with connect() as db:
        await db.execute(
            """INSERT INTO skills (id,name,description,content,source,enabled,created_at)
               VALUES (:id,:name,:description,:content,:source,:enabled,:created_at)
               ON CONFLICT(id) DO UPDATE SET name=excluded.name, description=excluded.description,
               content=excluded.content, source=excluded.source, enabled=excluded.enabled""",
            {
                "id": skill["id"], "name": skill["name"],
                "description": skill.get("description", ""),
                "content": skill["content"],
                "source": skill.get("source", "local"),
                "enabled": 1 if skill.get("enabled", True) else 0,
                "created_at": skill.get("created_at", int(time.time())),
            },
        )
        await db.commit()

async def list_skills(enabled_only: bool = False) -> list[dict[str, Any]]:
    sql = "SELECT * FROM skills"
    if enabled_only:
        sql += " WHERE enabled = 1"
    sql += " ORDER BY name"
    async with connect() as db:
        async with db.execute(sql) as cur:
            rows = await cur.fetchall()
    return [dict(r) for r in rows]

async def get_skill(skill_id: str) -> dict[str, Any] | None:
    async with connect() as db:
        async with db.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None

async def delete_skill(skill_id: str) -> bool:
    async with connect() as db:
        cur = await db.execute("DELETE FROM skills WHERE id = ?", (skill_id,))
        await db.commit()
        return cur.rowcount > 0

async def set_skill_enabled(skill_id: str, enabled: bool) -> bool:
    async with connect() as db:
        cur = await db.execute("UPDATE skills SET enabled = ? WHERE id = ?",
                              (1 if enabled else 0, skill_id))
        await db.commit()
        return cur.rowcount > 0

# ---------------- plugins ----------------
async def save_plugin(manifest: dict[str, Any]) -> None:
    async with connect() as db:
        await db.execute(
            """INSERT INTO plugins (id,name,description,version,author,manifest,enabled,installed_at)
               VALUES (:id,:name,:description,:version,:author,:manifest,:enabled,:installed_at)
               ON CONFLICT(id) DO UPDATE SET name=excluded.name, description=excluded.description,
               version=excluded.version, author=excluded.author, manifest=excluded.manifest,
               enabled=excluded.enabled""",
            {
                "id": manifest["id"], "name": manifest.get("name", manifest["id"]),
                "description": manifest.get("description", ""),
                "version": manifest.get("version", "0.0.0"),
                "author": manifest.get("author", ""),
                "manifest": json.dumps(manifest),
                "enabled": 1 if manifest.get("enabled", True) else 0,
                "installed_at": manifest.get("installed_at", int(time.time())),
            },
        )
        await db.commit()

async def list_plugins() -> list[dict[str, Any]]:
    async with connect() as db:
        async with db.execute("SELECT * FROM plugins ORDER BY name") as cur:
            rows = await cur.fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["manifest"] = _json(d["manifest"], {})
        out.append(d)
    return out

async def get_plugin(plugin_id: str) -> dict[str, Any] | None:
    async with connect() as db:
        async with db.execute("SELECT * FROM plugins WHERE id = ?", (plugin_id,)) as cur:
            row = await cur.fetchone()
    if row is None:
        return None
    d = dict(row)
    d["manifest"] = _json(d["manifest"], {})
    return d

async def set_plugin_enabled(plugin_id: str, enabled: bool) -> bool:
    async with connect() as db:
        cur = await db.execute("UPDATE plugins SET enabled = ? WHERE id = ?",
                              (1 if enabled else 0, plugin_id))
        await db.commit()
        return cur.rowcount > 0

# ---------------- conversations ----------------
async def save_conversation(conv: dict[str, Any]) -> None:
    async with connect() as db:
        await db.execute(
            """INSERT INTO conversations (id,title,model,system_prompt,skill_ids,plugin_ids,meta,
               created_at,updated_at)
               VALUES (:id,:title,:model,:system_prompt,:skill_ids,:plugin_ids,:meta,
               :created_at,:updated_at)
               ON CONFLICT(id) DO UPDATE SET title=excluded.title, model=excluded.model,
               system_prompt=excluded.system_prompt, skill_ids=excluded.skill_ids,
               plugin_ids=excluded.plugin_ids, meta=excluded.meta, updated_at=excluded.updated_at""",
            {
                "id": conv["id"], "title": conv.get("title", "New chat"),
                "model": conv["model"],
                "system_prompt": conv.get("system_prompt"),
                "skill_ids": json.dumps(conv.get("skill_ids", [])),
                "plugin_ids": json.dumps(conv.get("plugin_ids", [])),
                "meta": json.dumps(conv.get("meta", {})),
                "created_at": conv.get("created_at", int(time.time())),
                "updated_at": conv.get("updated_at", int(time.time())),
            },
        )
        await db.commit()

async def list_conversations(limit: int = 50) -> list[dict[str, Any]]:
    async with connect() as db:
        async with db.execute("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ?",
                            (limit,)) as cur:
            rows = await cur.fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["skill_ids"] = _json(d["skill_ids"], [])
        d["plugin_ids"] = _json(d["plugin_ids"], [])
        d["meta"] = _json(d["meta"], {})
        out.append(d)
    return out

async def get_conversation(conv_id: str) -> dict[str, Any] | None:
    async with connect() as db:
        async with db.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,)) as cur:
            row = await cur.fetchone()
    if row is None:
        return None
    d = dict(row)
    d["skill_ids"] = _json(d["skill_ids"], [])
    d["plugin_ids"] = _json(d["plugin_ids"], [])
    d["meta"] = _json(d["meta"], {})
    return d

async def delete_conversation(conv_id: str) -> bool:
    async with connect() as db:
        cur = await db.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
        await db.commit()
        return cur.rowcount > 0

# ---------------- messages ----------------
async def save_message(msg: dict[str, Any]) -> None:
    async with connect() as db:
        await db.execute(
            """INSERT INTO messages (id,conversation_id,role,content,tool_calls,attachments,meta,created_at)
               VALUES (:id,:conversation_id,:role,:content,:tool_calls,:attachments,:meta,:created_at)""",
            {
                "id": msg["id"], "conversation_id": msg["conversation_id"], "role": msg["role"],
                "content": msg.get("content", ""),
                "tool_calls": json.dumps(msg.get("tool_calls", [])),
                "attachments": json.dumps(msg.get("attachments", [])),
                "meta": json.dumps(msg.get("meta", {})),
                "created_at": msg.get("created_at", int(time.time())),
            },
        )
        await db.execute("UPDATE conversations SET updated_at = ? WHERE id = ?",
                        (msg.get("created_at", int(time.time())), msg["conversation_id"]))
        await db.commit()

async def list_messages(conv_id: str) -> list[dict[str, Any]]:
    async with connect() as db:
        async with db.execute("SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                            (conv_id,)) as cur:
            rows = await cur.fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["tool_calls"] = _json(d["tool_calls"], [])
        d["attachments"] = _json(d["attachments"], [])
        d["meta"] = _json(d["meta"], {})
        out.append(d)
    return out

# ---------------- library ----------------
async def save_library_item(item: dict[str, Any]) -> None:
    async with connect() as db:
        await db.execute(
            """INSERT INTO library_items (id,kind,title,path,mime,size_bytes,width,height,duration,meta,created_at)
               VALUES (:id,:kind,:title,:path,:mime,:size_bytes,:width,:height,:duration,:meta,:created_at)
               ON CONFLICT(id) DO UPDATE SET title=excluded.title, meta=excluded.meta""",
            {
                "id": item["id"], "kind": item["kind"], "title": item["title"],
                "path": item["path"], "mime": item["mime"],
                "size_bytes": item.get("size_bytes", 0),
                "width": item.get("width"), "height": item.get("height"),
                "duration": item.get("duration"),
                "meta": json.dumps(item.get("meta", {})),
                "created_at": item.get("created_at", int(time.time())),
            },
        )
        await db.commit()

async def list_library(kind: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    sql = "SELECT * FROM library_items"
    params: list[Any] = []
    if kind:
        sql += " WHERE kind = ?"
        params.append(kind)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    async with connect() as db:
        async with db.execute(sql, params) as cur:
            rows = await cur.fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["meta"] = _json(d["meta"], {})
        out.append(d)
    return out

async def get_library_item(item_id: str) -> dict[str, Any] | None:
    async with connect() as db:
        async with db.execute("SELECT * FROM library_items WHERE id = ?", (item_id,)) as cur:
            row = await cur.fetchone()
    if row is None:
        return None
    d = dict(row)
    d["meta"] = _json(d["meta"], {})
    return d

async def delete_library_item(item_id: str) -> bool:
    async with connect() as db:
        cur = await db.execute("DELETE FROM library_items WHERE id = ?", (item_id,))
        await db.commit()
        return cur.rowcount > 0


async def count_messages(conv_id: str) -> int:
    async with connect() as db:
        async with db.execute("SELECT COUNT(*) AS n FROM messages WHERE conversation_id = ?",
                            (conv_id,)) as cur:
            row = await cur.fetchone()
    return int(row["n"])
