"""Visual Intelligence & Screenshot/Image Analyzer (local Pillow stats + optional Gemini Vision)."""

from __future__ import annotations

import base64
import json
import mimetypes
import urllib.request
from pathlib import Path
from typing import Any


def analyze_image_local(image_path: Path) -> dict[str, Any]:
    """Extract basic image dimensions, format, mode, and average RGB color locally."""
    p = Path(image_path)
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": "Image file not found."}
    try:
        from PIL import Image  # type: ignore

        with Image.open(p) as img:
            w, h = img.size
            fmt = img.format or p.suffix.lstrip(".").upper()
            thumb = img.convert("RGB").resize((16, 16))
            pixels = list(thumb.get_flattened_data() if hasattr(thumb, "get_flattened_data") else thumb.getdata())
            avg_r = sum(px[0] for px in pixels) // len(pixels)
            avg_g = sum(px[1] for px in pixels) // len(pixels)
            avg_b = sum(px[2] for px in pixels) // len(pixels)
            return {
                "ok": True,
                "name": p.name,
                "width": w,
                "height": h,
                "format": fmt,
                "size_bytes": p.stat().st_size,
                "dominant_hex": f"#{avg_r:02x}{avg_g:02x}{avg_b:02x}",
                "engine": "local_pillow",
            }
    except Exception as exc:
        return {"ok": False, "error": f"Image inspection failed: {exc}"}


def analyze_image_vision(
    image_path: Path,
    prompt: str = "Describe this image clearly and extract any visible text (OCR).",
    *,
    gemini_api_key: str = "",
    model: str = "gemini-2.5-flash",
) -> dict[str, Any]:
    """Analyze image/screenshot via free Gemini Vision API, with local metadata fallback."""
    p = Path(image_path)
    local = analyze_image_local(p)
    if not local["ok"]:
        return local

    key = (gemini_api_key or "").strip()
    if not key:
        return {
            **local,
            "description": f"{local['name']}: {local['width']}x{local['height']} {local['format']} (avg color {local['dominant_hex']}). Add free Gemini key in Settings for AI Vision & OCR.",
            "ocr_available": False,
        }

    try:
        raw_bytes = p.read_bytes()
        if len(raw_bytes) > 4_000_000:
            return {**local, "ok": False, "error": "Image too large (>4 MB)."}
        mime = mimetypes.guess_type(str(p))[0] or "image/png"
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt[:400]},
                    {"inline_data": {"mime_type": mime, "data": b64}},
                ]
            }],
            "generationConfig": {"maxOutputTokens": 450},
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        text = "".join(
            part.get("text", "") for part in data["candidates"][0]["content"]["parts"] if isinstance(part, dict)
        ).strip()
        return {**local, "description": text, "engine": "gemini_vision", "ocr_available": True}
    except Exception:
        return {
            **local,
            "description": f"{local['name']}: {local['width']}x{local['height']} {local['format']} (Vision API unavailable/offline).",
            "ocr_available": False,
        }
