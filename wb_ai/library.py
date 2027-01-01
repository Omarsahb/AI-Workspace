"""Media library (images, videos, audio, documents)."""
from __future__ import annotations

import hashlib
import mimetypes
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from .config import LIBRARY_DIR, MEDIA_SUBFOLDERS, ensure_dirs
from .db import delete_library_item, get_library_item, list_library, save_library_item


KIND_BY_EXT = {
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image", ".gif": "image",
    ".mp4": "video", ".mov": "video", ".mkv": "video", ".webm": "video",
    ".mp3": "audio", ".wav": "audio", ".ogg": "audio", ".flac": "audio",
    ".pdf": "document", ".docx": "document", ".txt": "document", ".md": "document",
}


def _kind_for(path: Path) -> str:
    return KIND_BY_EXT.get(path.suffix.lower(), "file")


def _dimensions(path: Path) -> tuple[int | None, int | None]:
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None, None


async def add_file(path: str | Path, title: str | None = None) -> dict[str, Any]:
    ensure_dirs()
    src = Path(path)
    if not src.exists():
        raise FileNotFoundError(str(src))
    kind = _kind_for(src)
    folder = LIBRARY_DIR / (kind if kind in MEDIA_SUBFOLDERS else "documents")
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"{uuid.uuid4().hex}{src.suffix}"
    shutil.copy2(src, dest)
    w, h = _dimensions(dest) if kind == "image" else (None, None)
    try:
        rel = str(dest.relative_to(LIBRARY_DIR))
    except Exception:
        rel = dest.name
    item = {
        "id": uuid.uuid4().hex,
        "kind": kind,
        "title": title or src.stem,
        "path": str(dest),
        "url": rel,
        "mime": mimetypes.guess_type(str(dest))[0] or "application/octet-stream",
        "size_bytes": dest.stat().st_size,
        "width": w,
        "height": h,
        "duration": None,
        "meta": {"source": str(src), "sha256": _sha256(dest)},
        "created_at": int(time.time()),
    }
    await save_library_item(item)
    return item


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


async def list_items(kind: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    return await list_library(kind=kind, limit=limit)


async def get_item(item_id: str) -> dict[str, Any] | None:
    return await get_library_item(item_id)


async def remove_item(item_id: str) -> bool:
    item = await get_library_item(item_id)
    if item is None:
        return False
    try:
        Path(item["path"]).unlink(missing_ok=True)
    except Exception:
        pass
    return await delete_library_item(item_id)


async def scan_folder(folder: str | Path) -> list[dict[str, Any]]:
    root = Path(folder)
    out = []
    if not root.exists():
        return out
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in KIND_BY_EXT:
            try:
                out.append(await add_file(p))
            except Exception:
                continue
    return out
