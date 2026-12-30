"""Gemini API REST client (stdlib urllib, default gemini-3.5-flash-lite, real error diagnostics)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

from core_windows.actions_win import is_action_allowed
from core_windows.persona import build_system_prompt

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S | re.I)
_VALID_MOODS = {"normal", "funny", "roast", "serious"}
_VALID_INTENTS = {"task", "chat", "mix"}


def _extract_error_message(raw_body: str, http_code: int) -> str:
    try:
        err = json.loads(raw_body).get("error", {})
        msg = str(err.get("message", "")).strip()
        if msg:
            return f"http_{http_code}: {msg[:140]}"
    except Exception:
        pass
    if http_code == 429:
        return "rate_limited (429): free tier quota hit"
    if http_code in (401, 403):
        return f"invalid_key ({http_code}): API key rejected"
    if http_code == 404:
        return "model_not_found (404): check Model Name"
    return f"http_{http_code}"


def parse_llm_payload(raw_text: str, default_mood: str = "normal") -> dict[str, Any]:
    """Parse structured JSON from Gemini reply, stripping any disallowed action."""
    text = (raw_text or "").strip()
    m = _FENCE_RE.search(text)
    candidate = m.group(1).strip() if m else text
    if not candidate.startswith("{"):
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start >= 0 and end > start:
            candidate = candidate[start : end + 1]

    try:
        obj = json.loads(candidate)
    except (json.JSONDecodeError, ValueError):
        return {
            "intent": "chat",
            "mood": default_mood if default_mood in _VALID_MOODS else "normal",
            "reply": text[:700] or "Hmm, thoda unclear tha — phir se bolo?",
            "action": None,
            "memory_updates": [],
        }

    if not isinstance(obj, dict):
        return {
            "intent": "chat",
            "mood": default_mood if default_mood in _VALID_MOODS else "normal",
            "reply": str(obj)[:700],
            "action": None,
            "memory_updates": [],
        }

    intent = str(obj.get("intent", "chat")).lower()
    if intent not in _VALID_INTENTS:
        intent = "chat"

    mood = str(obj.get("mood", default_mood)).lower()
    if mood not in _VALID_MOODS:
        mood = default_mood if default_mood in _VALID_MOODS else "normal"

    reply = str(obj.get("reply", "")).strip()[:800]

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


def _extract_candidate_text(data: dict[str, Any]) -> str:
    parts = data["candidates"][0]["content"]["parts"]
    # Skip internal thought parts emitted by thinking models (Gemini 2.5 / 3.x)
    text_parts = [p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought")]
    return "".join(text_parts).strip()


def ask_gemini(
    user_text: str,
    persona: dict[str, Any],
    memory_summary: str,
    recent_turns: list[dict[str, Any]],
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    timeout: int = 12,
) -> dict[str, Any]:
    """Call Gemini REST generateContent endpoint safely; never logs api_key."""
    key = (api_key or "").strip()
    if not key:
        return {"ok": False, "error": "missing_key", "intent": "chat", "mood": persona["mood"], "reply": "", "action": None, "memory_updates": []}

    model_name = (model or DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    system_prompt = build_system_prompt(persona, memory_summary)
    contents: list[dict[str, Any]] = []
    for turn in (recent_turns or [])[-10:]:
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
            "maxOutputTokens": 700,
            "responseMimeType": "application/json",
        },
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw_text = _extract_candidate_text(data)
        parsed = parse_llm_payload(raw_text, default_mood=persona["mood"])
        parsed["ok"] = True
        parsed["error"] = None
        parsed["model"] = model_name
        return parsed
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        return {
            "ok": False,
            "error": _extract_error_message(body, exc.code),
            "intent": "chat",
            "mood": persona["mood"],
            "reply": "",
            "action": None,
            "memory_updates": [],
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": f"network_error: {str(exc)[:100]}",
            "intent": "chat",
            "mood": persona["mood"],
            "reply": "",
            "action": None,
            "memory_updates": [],
        }


def test_gemini(api_key: str, model: str = DEFAULT_GEMINI_MODEL, timeout: int = 12) -> dict[str, Any]:
    """Perform a live lightweight handshake against the configured Gemini model & key."""
    key = (api_key or "").strip()
    model_name = (model or DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    if not key:
        return {"ok": False, "model": model_name, "error": "API key empty hai."}
    payload = {
        "contents": [{"role": "user", "parts": [{"text": "Reply with one word: OK"}]}],
        "generationConfig": {"maxOutputTokens": 64, "temperature": 0.0},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        txt = _extract_candidate_text(data)
        return {"ok": True, "model": model_name, "reply": txt or "OK"}
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        return {"ok": False, "model": model_name, "error": _extract_error_message(body, exc.code)}
    except Exception as exc:
        return {"ok": False, "model": model_name, "error": f"network_error: {str(exc)[:120]}"}
