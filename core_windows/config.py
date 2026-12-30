"""Configuration, constants, and local user-data path helpers for Jarvis/Friday."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


def _load_app_version() -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    vfile = base / "VERSION"
    if vfile.is_file():
        val = vfile.read_text(encoding="utf-8").strip()
        if val:
            return val
    return "2.1.0"


APP_VERSION: str = _load_app_version()
OTA_REPO: str = "Sushant122s/jarvis-assistant"

MOODS: dict[str, dict[str, str]] = {
    "normal": {
        "label": "Normal",
        "color": "#00E5FF",
        "rate": "+4%",
        "pitch": "+0Hz",
        "style": "Crisp, calm, sharp Iron Man–style confidence.",
    },
    "funny": {
        "label": "Funny",
        "color": "#B388FF",
        "rate": "+12%",
        "pitch": "+6Hz",
        "style": "Playful, witty, light majakiya Hinglish banter.",
    },
    "roast": {
        "label": "Roast",
        "color": "#FF3D00",
        "rate": "+14%",
        "pitch": "-4Hz",
        "style": "Sharp, clever, friendly roast. Never hateful, abusive, or cruel.",
    },
    "serious": {
        "label": "Serious",
        "color": "#FFD54F",
        "rate": "-4%",
        "pitch": "-3Hz",
        "style": "Focused, direct, respectful, and calm/empathetic when user is stressed.",
    },
}


def get_data_dir() -> Path:
    """Return user data directory (outside install folder so OTA never wipes data)."""
    override = os.environ.get("JARVIS_DATA_DIR", "").strip()
    if override:
        path = Path(override)
    else:
        appdata = os.environ.get("APPDATA", "").strip()
        path = (Path(appdata) / "Jarvis") if appdata else (Path.home() / ".jarvis")
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_config_path() -> Path:
    return get_data_dir() / "config.json"


def default_config() -> dict[str, Any]:
    return {
        "onboarded": False,
        "user_gender": "unknown",  # "unknown" (neutral), "boy" -> F.R.I.D.A.Y., "girl" -> J.A.R.V.I.S.
        "user_name": "",
        "custom_assistant_name": "",
        "mood": "normal",
        "gemini_api_key": "",
        "gemini_model": "gemini-3.5-flash-lite",
        "ai_provider": "auto",  # auto | gemini | groq | openrouter | ollama | offline
        "groq_api_key": "",
        "groq_model": "llama-3.3-70b-versatile",
        "openrouter_api_key": "",
        "openrouter_model": "openrouter/free",
        "ollama_url": "",
        "ollama_model": "llama3.2",
        "incognito_mode": False,
        "monthly_budget": 0.0,
        "ha_url": "",
        "ha_token": "",
        "telegram_bot_token": "",
        "telegram_chat_id": "",
        "email_address": "",
        "email_app_password": "",
        "email_imap_host": "imap.gmail.com",
        "email_smtp_host": "smtp.gmail.com",
        "voice_rate_mul": 1.0,
        "voice_pitch_offset": 0,
        "sfx_enabled": True,
        "sfx_volume": 0.65,
        "tts_enabled": True,
        "continuous_listen": True,
        "auto_start": False,
        "lan_enabled": False,
        "lan_port": 8765,
        "lan_pin_hash": "",
        "lan_pin_salt": "",
        "app_pin_hash": "",
        "app_pin_salt": "",
        "retention_days": 0,
        "ota_repo": OTA_REPO,
        "city": "Delhi",
    }


def load_config() -> dict[str, Any]:
    """Load config.json merged over defaults; corrupt JSON falls back cleanly."""
    cfg = default_config()
    path = get_config_path()
    if not path.exists():
        return cfg
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cfg.update(raw)
    except (OSError, json.JSONDecodeError, ValueError):
        return default_config()
    if cfg.get("mood") not in MOODS:
        cfg["mood"] = "normal"
    if cfg.get("user_gender") not in ("boy", "girl", "unknown"):
        cfg["user_gender"] = "unknown"
    if not str(cfg.get("gemini_model", "")).strip():
        cfg["gemini_model"] = "gemini-3.5-flash-lite"
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    """Persist config.json atomically in user data dir."""
    merged = default_config()
    merged.update(cfg)
    path = get_config_path()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
