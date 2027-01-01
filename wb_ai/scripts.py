"""User scripts: JavaScript snippets that add custom functions to WB AI.

Scripts are stored in the ``scripts`` table (and/or dropped into ``/scripts`` as
.js files). Each script defines a ``run(context)`` function:

    function run(context) {
      // context.wbai: log, store, library, chat, generateImage
      // context.args: user-supplied arguments
      return { message: "hello from my script" };
    }

Scripts run via a subprocess that invokes Node.js. They return a JSON-friendly
result. The same trust model as WordPress code snippets applies: only run
scripts you trust.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from .config import ensure_dirs

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"


def ensure_scripts_dir() -> Path:
    ensure_dirs()
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    return SCRIPTS_DIR


async def _db():
    from .db import connect
    return connect()


async def list_scripts() -> list[dict[str, Any]]:
    async with (await _db()) as db:
        async with db.execute("SELECT * FROM scripts ORDER BY created_at DESC") as cur:
            rows = await cur.fetchall()
    return [_row(r) for r in rows]


async def get_script(script_id: str) -> dict[str, Any] | None:
    async with (await _db()) as db:
        async with db.execute("SELECT * FROM scripts WHERE id = ?", (script_id,)) as cur:
            row = await cur.fetchone()
    return _row(row) if row else None


async def upsert_script(script: dict[str, Any]) -> dict[str, Any]:
    async with (await _db()) as db:
        await db.execute(
            """INSERT INTO scripts (id, name, description, code, enabled, created_at)
               VALUES (:id,:name,:description,:code,:enabled,:created_at)
               ON CONFLICT(id) DO UPDATE SET name=excluded.name,
               description=excluded.description, code=excluded.code,
               enabled=excluded.enabled""",
            {
                "id": script["id"], "name": script.get("name", script["id"]),
                "description": script.get("description", ""),
                "code": script["code"],
                "enabled": 1 if script.get("enabled", True) else 0,
                "created_at": script.get("created_at", int(time.time())),
            },
        )
        await db.commit()
    return await get_script(script["id"])


async def delete_script(script_id: str) -> bool:
    async with (await _db()) as db:
        cur = await db.execute("DELETE FROM scripts WHERE id = ?", (script_id,))
        await db.commit()
        return cur.rowcount > 0


async def set_script_enabled(script_id: str, enabled: bool) -> bool:
    async with (await _db()) as db:
        cur = await db.execute("UPDATE scripts SET enabled = ? WHERE id = ?",
                              (1 if enabled else 0, script_id))
        await db.commit()
        return cur.rowcount > 0


async def sync_scripts_from_files() -> list[str]:
    ensure_scripts_dir()
    added = []
    for path in sorted(SCRIPTS_DIR.glob("*.js")):
        sid = f"file:{path.stem}"
        if await get_script(sid) is None:
            await upsert_script({
                "id": sid,
                "name": path.stem.replace("-", " ").title(),
                "description": f"{path.name}",
                "code": path.read_text(encoding="utf-8"),
                "enabled": True,
                "created_at": int(path.stat().st_mtime),
            })
            added.append(sid)
    return added


def _row(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["enabled"] = bool(d.get("enabled"))
    return d


# ---- helper: write a runner .js file to a temp location ----
_RUNNER = r"""// runner.js - invoked by Node:  node runner.js  (stdin = JSON payload)
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const args = input.args || {};
const scriptId = input.scriptId;

// sandbox context
const ctx = {
  args: args,
  scriptId: scriptId,
  log: (...v) => console.error('[log]', ...v),
  store: { _d: {}, get(k, d){ return this._d[k] !== undefined ? this._d[k] : d; }, set(k, v){ this._d[k] = v; }, delete(k){ delete this._d[k]; } },
  library: { list: () => [], search: () => [] },
  chat: { send: () => '' },
  generateImage: { create: () => null },
  time: { now: () => Date.now() },
  console: { log: (...v) => console.error('[log]', ...v), info: (...v) => console.error('[info]', ...v), warn: (...v) => console.error('[warn]', ...v), error: (...v) => console.error('[error]', ...v) },
  wbai: null,
};
ctx.wbai = { log: ctx.log, store: ctx.store, library: ctx.library, chat: ctx.chat, generateImage: ctx.generateImage };

// --- THE SCRIPT CODE IS INJECTED HERE ---
// The host writes this runner file with the script body substituted for the
// placeholder below, then execs `node runner.js <payload-stdin>`.
// The script body is placed after the comment marker and must define
// a function named `run(ctx)`.

/* SCRIPT_BODY_PLACEHOLDER: insert script code here */

/* END OF PLACEHOLDER */

// run the script
let result = null;
let error = null;
try {
  // evaluate the script body, then call run(ctx) or return ctx result
  eval(/SCRIPT_BODY_PLACEHOLDER/);
  if (typeof run === 'function') {
    result = run(ctx);
  } else {
    // last expression result (REPL-style)
    result = (function(){try{return (typeof run==="function"?run:typeof execute==="function"?execute:null)();}catch(e){return String(e&&e.message||e);}})();
  }
} catch (e) {
  error = (e && e.message) ? e.message : String(e);
}
process.stdout.write(JSON.stringify({ ok: error === null, result: result, error: error }));
process.stderr.write(JSON.stringify({ ok: false, error: error || 'unknown' }));
process.exit(0);
"""

def run_script(script: dict[str, Any], args: dict[str, Any] | None = None,
               timeout: float = 10.0) -> dict[str, Any]:
    """Execute a script via Node.js and return a JSON-friendly result."""
    args = args or {}
    payload = {"args": args, "scriptId": script["id"]}

    # build runner: substitute the script code into the placeholder
    script_code = script["code"].replace("/*", "\\/*").replace("*/", "\\*/")  # escape for inline
    runner = _RUNNER.replace(
        "/* SCRIPT_BODY_PLACEHOLDER: insert script code here */",
        script_code
    ).replace(
        "/* END OF PLACEHOLDER */",
        ""
    )

    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(runner)
        runner_path = f.name
    try:
        proc = subprocess.run(
            ["node", runner_path],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        if not out and not err:
            return {"ok": False, "error": "no output", "script": script.get("name", script["id"])}
        try:
            data = json.loads(out)
            data["script"] = script.get("name", script["id"])
            return data
        except json.JSONDecodeError:
            return {"ok": False, "error": out or err, "script": script.get("name", script["id"])}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "script timed out", "script": script.get("name", script["id"])}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "script": script.get("name", script["id"])}
    finally:
        try:
            Path(runner_path).unlink(missing_ok=True)
        except Exception:
            pass


async def run_script_by_id(script_id: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    script = await get_script(script_id)
    if script is None:
        return {"ok": False, "error": "script not found"}
    if not script.get("enabled"):
        return {"ok": False, "error": "script disabled"}
    return run_script(script, args)
