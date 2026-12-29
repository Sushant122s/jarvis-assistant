"""Optional Gemini API free-tier REST client (stdlib urllib, strict allowlist validation)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

from core_windows.actions_win import is_action_allowed
from core_windows.persona import build_system_prompt

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S | re.I)
_VALID_MOODS = {"normal", "funny", "roast", "serious"}
_VALID_INTENTS = {"task", "chat", "mix"}


def parse_llm_payload(raw_text: str, default_mood: str = "normal") -> dict[str, Any]:
    """Parse structured JSON from Gemini reply, stripping any disallowed action."""
    text = (raw_text or "").strip()
    m = _FENCE_RE.search(text)
    candidate = m.group(1).strip() if m else text

    try:
        obj = json.loads(candidate)
    except (json.JSONDecodeError, ValueError):
        return {
            "intent": "chat",
            "mood": default_mood if default_mood in _VALID_MOODS else "normal",
            "reply": text[:600] or "Hmm, thoda unclear tha — phir se bolo?",
            "action": None,
            "memory_updates": [],
        }

    if not isinstance(obj, dict):
        return {
            "intent": "chat",
            "mood": default_mood if default_mood in _VALID_MOODS else "normal",
            "reply": str(obj)[:600],
            "action": None,
            "memory_updates": [],
        }

    intent = str(obj.get("intent", "chat")).lower()
    if intent not in _VALID_INTENTS:
        intent = "chat"

    mood = str(obj.get("mood", default_mood)).lower()
    if mood not in _VALID_MOODS:
        mood = default_mood if default_mood in _VALID_MOODS else "normal"

    reply = str(obj.get("reply", "")).strip()[:700]

    action = obj.get("action")
    safe_action: dict[str, Any] | None = None
    if isinstance(action, dict):
        act_name = str(action.get("name", "")).strip()
        act_args = action.get("args") if isinstance(action.get("args"), dict) else {}
        if is_action_allowed(act_name):
            safe_action = {"name": act_name, "args": act_args}

    mem_updates: list[dict[str, str]] = []
    raw_updates = obj.get("memory_updates")
    if isinstance(raw_updates, list):
        for item in raw_updates[:5]:
            if isinstance(item, dict) and item.get("key") and item.get("value"):
                mem_updates.append({"key": str(item["key"])[:64], "value": str(item["value"])[:240]})

    return {
        "intent": intent,
        "mood": mood,
        "reply": reply,
        "action": safe_action,
        "memory_updates": mem_updates,
    }


def ask_gemini(
    user_text: str,
    persona: dict[str, Any],
    memory_summary: str,
    recent_turns: list[dict[str, Any]],
    api_key: str,
    model: str = "gemini-2.5-flash",
    timeout: int = 8,
) -> dict[str, Any]:
    """Call Gemini REST generateContent endpoint safely; never logs api_key."""
    key = (api_key or "").strip()
    if not key:
        return {"ok": False, "error": "missing_key", "intent": "chat", "mood": persona["mood"], "reply": "", "action": None, "memory_updates": []}

    system_prompt = build_system_prompt(persona, memory_summary)
    contents: list[dict[str, Any]] = []
    for turn in (recent_turns or [])[-8:]:
        role = "model" if turn.get("role") == "assistant" else "user"
        txt = str(turn.get("text", "")).strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt}]})
    contents.append({"role": "user", "parts": [{"text": user_text}]})

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.75,
            "maxOutputTokens": 350,
            "responseMimeType": "application/json",
        },
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parts = data["candidates"][0]["content"]["parts"]
        raw_text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        parsed = parse_llm_payload(raw_text, default_mood=persona["mood"])
        parsed["ok"] = True
        parsed["error"] = None
        return parsed
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            err = "rate_limited"
        elif exc.code in (401, 403):
            err = "invalid_key"
        else:
            err = f"http_{exc.code}"
        return {"ok": False, "error": err, "intent": "chat", "mood": persona["mood"], "reply": "", "action": None, "memory_updates": []}
    except Exception:
        return {"ok": False, "error": "network_error", "intent": "chat", "mood": persona["mood"], "reply": "", "action": None, "memory_updates": []}
