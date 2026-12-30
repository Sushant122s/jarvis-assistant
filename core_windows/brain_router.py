"""Multi-provider AI router with automatic fallback: Gemini, Groq, OpenRouter, Ollama, Offline."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from core_windows import brain_gemini
from core_windows.persona import build_system_prompt


def _ask_openai_compat(
    endpoint: str,
    api_key: str,
    model: str,
    user_text: str,
    persona: dict[str, Any],
    memory_summary: str,
    recent_turns: list[dict[str, Any]],
    *,
    timeout: int = 8,
) -> dict[str, Any]:
    """Call OpenAI-compatible chat/completions API (Groq, OpenRouter, Ollama)."""
    messages: list[dict[str, str]] = [
        {"role": "system", "content": build_system_prompt(persona, memory_summary)}
    ]
    for t in (recent_turns or [])[-8:]:
        role = "assistant" if t.get("role") == "assistant" else "user"
        txt = str(t.get("text", "")).strip()
        if txt:
            messages.append({"role": role, "content": txt})
    messages.append({"role": "user", "content": user_text})

    headers = {"Content-Type": "application/json", "User-Agent": "JarvisHUD/0.5"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.75,
        "max_tokens": 350,
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw = data["choices"][0]["message"]["content"]
        parsed = brain_gemini.parse_llm_payload(raw, default_mood=persona["mood"])
        parsed["ok"] = True
        parsed["error"] = None
        parsed["confidence"] = 0.85
        return parsed
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        err = brain_gemini._extract_error_message(body, exc.code)
        return {"ok": False, "error": err, "reply": "", "action": None, "memory_updates": []}
    except Exception as exc:
        return {"ok": False, "error": f"network_error: {str(exc)[:100]}", "reply": "", "action": None, "memory_updates": []}


def get_provider_status(cfg: dict[str, Any]) -> dict[str, Any]:
    """Return safe AI provider availability summary (never exposes API key values)."""
    return {
        "preferred": str(cfg.get("ai_provider", "auto") or "auto"),
        "providers": [
            {
                "id": "gemini",
                "configured": bool(str(cfg.get("gemini_api_key", "")).strip()),
                "model": str(cfg.get("gemini_model", brain_gemini.DEFAULT_GEMINI_MODEL) or brain_gemini.DEFAULT_GEMINI_MODEL),
            },
            {
                "id": "groq",
                "configured": bool(str(cfg.get("groq_api_key", "")).strip()),
                "model": str(cfg.get("groq_model", "llama-3.3-70b-versatile") or "llama-3.3-70b-versatile"),
            },
            {
                "id": "openrouter",
                "configured": bool(str(cfg.get("openrouter_api_key", "")).strip()),
                "model": str(cfg.get("openrouter_model", "openrouter/free") or "openrouter/free"),
            },
            {
                "id": "ollama",
                "configured": bool(str(cfg.get("ollama_url", "")).strip()),
                "model": str(cfg.get("ollama_model", "llama3.2") or "llama3.2"),
            },
            {
                "id": "offline",
                "configured": True,
                "model": "hinglish-rules-v2",
            },
        ],
    }


def ask_best_provider(
    user_text: str,
    persona: dict[str, Any],
    memory_summary: str,
    recent_turns: list[dict[str, Any]],
    *,
    preferred: str = "auto",
    gemini_key: str = "",
    gemini_model: str = "gemini-3.5-flash-lite",
    groq_key: str = "",
    groq_model: str = "llama-3.3-70b-versatile",
    openrouter_key: str = "",
    openrouter_model: str = "openrouter/free",
    ollama_url: str = "",
    ollama_model: str = "llama3.2",
) -> dict[str, Any]:
    """Try configured AI providers in order with automatic graceful fallback."""
    pref = (preferred or "auto").strip().lower()
    if pref == "offline":
        return {"ok": False, "provider": "offline", "error": "offline_selected", "confidence": 0.6}

    order: list[str]
    if pref in ("gemini", "groq", "openrouter", "ollama"):
        order = [pref] + [p for p in ("gemini", "groq", "openrouter", "ollama") if p != pref]
    else:
        order = ["gemini", "groq", "openrouter", "ollama"]

    last_err = "no_provider_configured"
    fallback_used = False
    attempt_trace: list[dict[str, Any]] = []

    for idx, prov in enumerate(order):
        if prov == "gemini" and gemini_key:
            res = brain_gemini.ask_gemini(
                user_text, persona, memory_summary, recent_turns, api_key=gemini_key, model=gemini_model
            )
        elif prov == "groq" and groq_key:
            res = _ask_openai_compat(
                "https://api.groq.com/openai/v1/chat/completions",
                groq_key, groq_model, user_text, persona, memory_summary, recent_turns,
            )
        elif prov == "openrouter" and openrouter_key:
            res = _ask_openai_compat(
                "https://openrouter.ai/api/v1/chat/completions",
                openrouter_key, openrouter_model, user_text, persona, memory_summary, recent_turns,
            )
        elif prov == "ollama" and ollama_url:
            base = ollama_url.rstrip("/")
            res = _ask_openai_compat(
                f"{base}/v1/chat/completions",
                "", ollama_model, user_text, persona, memory_summary, recent_turns, timeout=6,
            )
        else:
            continue

        if res.get("ok"):
            attempt_trace.append({"provider": prov, "ok": True, "error": ""})
            res["provider"] = prov
            res["fallback_used"] = fallback_used or (pref != "auto" and prov != pref)
            res["attempt_trace"] = attempt_trace
            res.setdefault("confidence", 0.86)
            res["uncertainty"] = "Verify critical facts independently." if res["confidence"] < 0.7 else ""
            return res

        last_err = str(res.get("error") or "provider_failed")
        attempt_trace.append({"provider": prov, "ok": False, "error": last_err})
        fallback_used = True

    return {
        "ok": False,
        "provider": "offline",
        "error": last_err,
        "fallback_used": fallback_used,
        "attempt_trace": attempt_trace,
        "confidence": 0.55,
    }


def summarize_turns_local(turns: list[dict[str, Any]]) -> str:
    """Compact deterministic summary of older conversation turns (zero RAM/API cost)."""
    if not turns:
        return ""
    user_lines = [str(t.get("text", "")).strip() for t in turns if t.get("role") == "user" and t.get("text")]
    if not user_lines:
        return ""
    topics: list[str] = []
    for line in user_lines[-10:]:
        short = line[:60].strip()
        if short and short not in topics:
            topics.append(short)
    return "Recent topics discussed: " + " | ".join(topics[:6])
