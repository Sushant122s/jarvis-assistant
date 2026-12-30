"""Natural human-like TTS engine using edge-tts neural Indian voices with clean fallback."""

from __future__ import annotations

import asyncio
import hashlib
import re
import time
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_HINGLISH_MARKERS = {
    "kya", "hai", "hain", "hoon", "hun", "nahi", "nhi", "bhai", "yaar", "arre", "are",
    "kaise", "kaisa", "kaisi", "karo", "kholo", "batao", "banao", "lagao", "aaj", "kal",
    "mausam", "gaana", "chup", "ruko", "mast", "badhiya", "bahut", "thoda", "dimaag",
    "samajh", "sakti", "sakta", "hoon", "mera", "meri", "mere", "tum", "aap", "ji",
    "khol", "diya", "gaya", "gayi", "raha", "rahi", "bhi", "toh", "aur", "ek", "se",
}


def select_voice(persona: dict[str, Any], text: str) -> str:
    """Pick Hindi/Hinglish neural voice when Devanagari or Hinglish tokens appear."""
    raw = (text or "").strip()
    if _DEVANAGARI_RE.search(raw):
        return persona["voice_hi"]
    words = set(re.findall(r"[a-zA-Z']+", raw.lower()))
    if len(words & _HINGLISH_MARKERS) >= 1:
        return persona["voice_hi"]
    return persona["voice_en"]


def get_cache_dir() -> Path:
    d = get_data_dir() / "tts_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def cleanup_old_cache(cache_dir: Path | None = None, max_files: int = 20) -> int:
    """Keep only the newest `max_files` MP3 clips to protect disk space."""
    d = Path(cache_dir) if cache_dir else get_cache_dir()
    if not d.exists():
        return 0
    files = sorted(d.glob("*.mp3"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for old in files[max_files:]:
        try:
            old.unlink()
            removed += 1
        except OSError:
            pass
    return removed


async def _edge_tts_save(text: str, voice_id: str, rate: str, pitch: str, out_path: Path) -> None:
    import edge_tts  # type: ignore

    comm = edge_tts.Communicate(text=text, voice=voice_id, rate=rate, pitch=pitch)
    await comm.save(str(out_path))


def _run_edge_tts(text: str, voice_id: str, rate: str, pitch: str, out_path: Path) -> None:
    asyncio.run(_edge_tts_save(text, voice_id, rate, pitch, out_path))


def clean_for_speech(text: str) -> str:
    """Make acronyms, currency, symbols, and emojis sound natural in Indian TTS."""
    s = (text or "").strip()
    s = s.replace("F.R.I.D.A.Y.", "Friday").replace("J.A.R.V.I.S.", "Jarvis")
    s = s.replace("°C", " degree celsius").replace("°F", " degree fahrenheit")
    s = s.replace("₹", " rupaye ").replace("$", " dollars ").replace("%", " percent ")
    s = s.replace("—", ", ").replace("·", ", ").replace("|", ", ").replace("`", "").replace("*", "")
    s = re.sub(r"[\u2300-\u23FF\u2600-\u27BF\uFE0F\u200D\U00010000-\U0010ffff]", " ", s)
    s = re.sub(r"\s+,", ",", s)
    return re.sub(r"\s+", " ", s).strip()


def synthesize_neural_mp3(text: str, persona: dict[str, Any]) -> dict[str, Any]:
    """Synthesize natural neural MP3 or return clean fallback signal."""
    clean = clean_for_speech(text)
    if not clean:
        return {"ok": False, "engine": "fallback", "audio_path": None, "error": "empty_text"}

    voice_id = select_voice(persona, clean)
    base_rate = str(persona.get("voice_rate", "+0%"))
    base_pitch = str(persona.get("voice_pitch", "+0Hz"))
    # Apply user custom speed multiplier & pitch offset safely
    rate_mul = float(persona.get("voice_rate_mul", 1.0) or 1.0)
    pitch_off = int(persona.get("voice_pitch_offset", 0) or 0)
    try:
        r_pct = int(base_rate.replace("%", "").replace("+", "")) + int(round((rate_mul - 1.0) * 100))
        rate = f"{max(-40, min(50, r_pct)):+d}%"
    except ValueError:
        rate = base_rate
    try:
        p_hz = int(base_pitch.replace("Hz", "").replace("+", "")) + pitch_off
        pitch = f"{max(-30, min(30, p_hz)):+d}Hz"
    except ValueError:
        pitch = base_pitch

    key = hashlib.sha256(f"{voice_id}|{rate}|{pitch}|{clean}".encode("utf-8")).hexdigest()[:20]
    cache_dir = get_cache_dir()
    out_path = cache_dir / f"{key}.mp3"

    if out_path.exists() and out_path.stat().st_size > 200:
        return {"ok": True, "engine": "edge-tts", "audio_path": str(out_path), "voice": voice_id, "error": None}

    try:
        _run_edge_tts(clean[:600], voice_id, rate, pitch, out_path)
        if not out_path.exists() or out_path.stat().st_size == 0:
            raise RuntimeError("Empty audio generated")
        cleanup_old_cache(cache_dir, max_files=20)
        return {"ok": True, "engine": "edge-tts", "audio_path": str(out_path), "voice": voice_id, "error": None}
    except Exception as exc:
        if out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass
        return {
            "ok": False,
            "engine": "fallback",
            "audio_path": None,
            "voice": voice_id,
            "error": str(exc)[:120] or f"tts_failed_{int(time.time())}",
        }
