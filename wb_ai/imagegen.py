"""Image generation.

Pipeline:
1. If a local/remote image model is configured, it is used (stubbed by default).
2. Otherwise a deterministic placeholder image is generated with Pillow — a
   tinted card showing the prompt, seed and dimensions so the UI has a visual
   result immediately instead of a blank bubble.

Real backend hook: implement ``generate()`` in a provider or set
``config.yaml -> imagegen.backend: openai`` with ``api_key``/``base_url`` to
use an OpenAI-compatible image endpoint.
"""
from __future__ import annotations

import hashlib
import io
import json
import time
import uuid
from pathlib import Path
from typing import Any
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw, ImageFont

if TYPE_CHECKING:
    from .providers.base import ChatResponse

GENERATED_DIR = Path(__file__).resolve().parent.parent / "library" / "generated"


def _dir() -> Path:
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    return GENERATED_DIR


def _font(size: int) -> Any:
    for name in ("DejaVuSans.ttf", "arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: Any, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=font) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _placeholder_png(prompt: str, width: int, height: int, seed: int,
                    label: str | None = None) -> bytes:
    rng = __import__("random").Random(seed)
    hue = rng.randint(0, 359)
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    # vertical gradient between two close hues for a soft backdrop
    top = (hue, 30, 60)
    bottom = (hue, 20, 45)
    for y in range(height):
        t = y / max(1, height - 1)
        draw.line([(0, y), (width, y)],
                  fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    # grid
    for x in range(0, width, 40):
        draw.line([(x, 0), (x, height)], fill=(255, 255, 255, 18), width=1)
    for y in range(0, height, 40):
        draw.line([(0, y), (width, y)], fill=(255, 255, 255, 18), width=1)
    # centered card
    pad = 32
    card_w = width - pad * 2
    box = (pad, height // 2 - 110, pad + card_w, height // 2 + 110)
    draw.rounded_rectangle(box, radius=24, fill=(255, 255, 255, 235),
                          outline=(255, 255, 255, 120), width=2)
    f_title = _font(22)
    f_body = _font(14)
    f_small = _font(12)
    lines = _wrap(draw, prompt or "(empty prompt)", f_body, card_w - 40)[:4]
    y = box[1] + 44
    for line in lines:
        draw.text((box[0] + 20, y), line, fill="#1a1d24", font=f_body)
        y += 22
    draw.text((box[0] + 20, y + 16), label or "WB AI image preview",
              fill="#6b7280", font=f_small)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _openai_generate(prompt: str, width: int, height: int, api_key: str,
                     base_url: str, model: str = "dalle-3") -> tuple[bytes, dict]:
    import httpx
    params = {"width": width, "height": height}
    if width * height > 1024 * 1024:
        raise ValueError("image too large for this backend")
    r = httpx.post(f"{base_url.rstrip('/')}/images/generations",
                   headers={"Authorization": f"Bearer {api_key}"},
                   json={"prompt": prompt, "model": model, "size": "1024x1024"},
                   timeout=120)
    r.raise_for_status()
    data = r.json()
    url = data["data"][0]["url"]
    if url.startswith("/"):
        url = base_url + url
    with httpx.Client(timeout=120) as c:
        img = c.get(url).content
    meta = {"backend": "openai", "prompt": prompt, "size": f"{width}x{height}"}
    return img, meta


def generate_image(prompt: str, width: int = 512, height: int = 512,
                   seed: int | None = None, config: dict[str, Any] | None = None,
                   model_id: str | None = None) -> dict[str, Any]:
    """Generate an image and persist it. Returns an item dict for the library."""
    cfg = config or {}
    seed = int(seed if seed is not None else int(__import__("time").time() * 1000) % (2 ** 31))
    width, height = max(64, min(1024, int(width))), max(64, min(1024, int(height)))
    backend = (cfg.get("backend") or "placeholder")
    image_bytes: bytes
    meta: dict[str, Any] = {"prompt": prompt, "seed": seed,
                            "width": width, "height": height,
                            "created_at": int(time.time())}

    if backend == "openai":
        api_key = cfg.get("api_key") or ""
        base_url = cfg.get("base_url") or "https://api.openai.com/v1"
        if api_key:
            try:
                image_bytes, extra = _openai_generate(
                    prompt, width, height, api_key, base_url,
                    cfg.get("model", "dalle-3"))
                meta.update(extra)
            except Exception as exc:
                meta["fallback_reason"] = str(exc)
                image_bytes = _placeholder_png(prompt, width, height, seed, "placeholder")
        else:
            meta["fallback_reason"] = "no API key configured"
            image_bytes = _placeholder_png(prompt, width, height, seed, "placeholder")
    else:
        image_bytes = _placeholder_png(prompt, width, height, seed, "placeholder")

    # deterministic hash id
    digest = hashlib.sha256(image_bytes).hexdigest()[:16]
    path = _dir() / f"img_{digest}.png"
    path.write_bytes(image_bytes)
    meta["sha256"] = digest
    meta["fallback"] = backend != "openai" or "fallback_reason" in meta
    rel = f"generated/{path.name}"
    return {
        "id": digest,
        "kind": "image",
        "title": prompt[:80] or "Generated image",
        "path": str(path),
        "url": rel,
        "mime": "image/png",
        "size_bytes": len(image_bytes),
        "width": width,
        "height": height,
        "duration": None,
        "meta": meta,
        "created_at": int(time.time()),
    }
