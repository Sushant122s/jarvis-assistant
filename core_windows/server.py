"""Localhost + optional PIN-authenticated LAN HTTP server serving shared_hud and Jarvis API."""

from __future__ import annotations

import hashlib
import hmac
import json
import mimetypes
import secrets
import socket
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from core_windows import (
    actions_win,
    agents,
    brain_router,
    config,
    desktop_auto,
    dev_helper,
    docs_intel,
    email_client,
    media_research,
    office_docs,
    ota,
    persona,
    proactive,
    research,
    router,
    security,
    smarthome,
    system_extras,
    translator,
    vision,
    voice,
)
from core_windows.life import LifeStore
from core_windows.memory import MemoryStore
from core_windows.scheduler import TaskScheduler
from core_windows.telegram_bot import TelegramBotBridge
from core_windows.workflows import WorkflowStore

_MAX_BODY_BYTES = 1_048_576  # 1 MB
_MAX_PIN_FAILS = 5
_LOCKOUT_SECONDS = 60


def hash_pin(pin: str, salt: str) -> str:
    """Derive salted PBKDF2-HMAC-SHA256 hash for 6-digit LAN PIN."""
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt.encode("utf-8"), 50_000).hex()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_hud_dir() -> Path:
    """Locate shared_hud directory both in dev tree and inside PyInstaller bundle."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return (base / "shared_hud").resolve()


def get_local_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def _is_loopback(ip: str) -> bool:
    return ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def _sanitized_settings(cfg: dict[str, Any]) -> dict[str, Any]:
    return {
        "onboarded": bool(cfg.get("onboarded")),
        "user_gender": cfg.get("user_gender", "boy"),
        "user_name": cfg.get("user_name", ""),
        "custom_assistant_name": cfg.get("custom_assistant_name", ""),
        "mood": cfg.get("mood", "normal"),
        "gemini_configured": bool(str(cfg.get("gemini_api_key", "")).strip()),
        "gemini_model": cfg.get("gemini_model", "gemini-3.5-flash-lite"),
        "ai_provider": cfg.get("ai_provider", "auto"),
        "groq_configured": bool(str(cfg.get("groq_api_key", "")).strip()),
        "openrouter_configured": bool(str(cfg.get("openrouter_api_key", "")).strip()),
        "ollama_url": cfg.get("ollama_url", ""),
        "incognito_mode": bool(cfg.get("incognito_mode", False)),
        "monthly_budget": float(cfg.get("monthly_budget", 0.0)),
        "ha_configured": bool(str(cfg.get("ha_url", "")).strip() and str(cfg.get("ha_token", "")).strip()),
        "ha_url": cfg.get("ha_url", ""),
        "telegram_configured": bool(str(cfg.get("telegram_bot_token", "")).strip() and str(cfg.get("telegram_chat_id", "")).strip()),
        "telegram_chat_id": cfg.get("telegram_chat_id", ""),
        "email_configured": bool(str(cfg.get("email_address", "")).strip() and str(cfg.get("email_app_password", "")).strip()),
        "email_address": cfg.get("email_address", ""),
        "voice_rate_mul": float(cfg.get("voice_rate_mul", 1.0)),
        "voice_pitch_offset": int(cfg.get("voice_pitch_offset", 0)),
        "sfx_enabled": bool(cfg.get("sfx_enabled", True)),
        "sfx_volume": float(cfg.get("sfx_volume", 0.65)),
        "tts_enabled": bool(cfg.get("tts_enabled", True)),
        "continuous_listen": bool(cfg.get("continuous_listen", True)),
        "auto_start": bool(cfg.get("auto_start", False)),
        "lan_enabled": bool(cfg.get("lan_enabled", False)),
        "lan_port": int(cfg.get("lan_port", 8765)),
        "lan_pin_set": bool(cfg.get("lan_pin_hash")),
        "lan_ip": get_local_lan_ip(),
        "app_pin_set": bool(cfg.get("app_pin_hash")),
        "retention_days": int(cfg.get("retention_days", 0) or 0),
        "ota_repo": cfg.get("ota_repo", ""),
        "city": cfg.get("city", "Delhi"),
    }


class JarvisServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8765,
        *,
        dry_run: bool = False,
        memory: MemoryStore | None = None,
    ) -> None:
        self.cfg = config.load_config()
        self.dry_run = dry_run
        self.memory = memory or MemoryStore()
        self.life = LifeStore()
        self.workflows = WorkflowStore()
        self.scheduler = TaskScheduler()
        self.telegram = TelegramBotBridge(lambda msg: str(self.handle_chat(msg).get("reply", "Done.")))
        if not self.dry_run:
            self.scheduler.start_background(lambda lbl, st: self.life.log_audit("schedule_tick", f"{lbl}: {st}"))
            tg_tok = security.unprotect_secret(str(self.cfg.get("telegram_bot_token", "")))
            tg_cid = str(self.cfg.get("telegram_chat_id", "")).strip()
            if tg_tok and tg_cid:
                self.telegram.start(tg_tok, tg_cid)
        self.hud_dir = get_hud_dir()
        self.state_lock = threading.RLock()
        self._pin_failures: dict[str, list[float]] = {}
        self._lockouts: dict[str, float] = {}
        self.replay_guard = security.ReplayGuard()
        self.last_attempt_trace: list[dict[str, Any]] = []
        self.last_tts_engine = "ready"
        self.last_ai_status = "multi_ai_ready" if (
            security.unprotect_secret(str(self.cfg.get("gemini_api_key", "")))
            or security.unprotect_secret(str(self.cfg.get("groq_api_key", "")))
            or security.unprotect_secret(str(self.cfg.get("openrouter_api_key", "")))
            or str(self.cfg.get("ollama_url", "")).strip()
        ) else "offline_hinglish"
        self.started_at = time.time()

        super().__init__((host, port), _JarvisHandler)
        self.port = int(self.server_address[1])

    def active_persona(self, *, rotate_honorific: bool = False) -> dict[str, Any]:
        p = persona.build_persona(
            user_gender=self.cfg.get("user_gender", "unknown"),
            custom_name=self.cfg.get("custom_assistant_name", ""),
            mood=self.cfg.get("mood", "normal"),
            rotate_honorific=rotate_honorific,
            user_name=self.cfg.get("user_name", ""),
        )
        p["voice_rate_mul"] = float(self.cfg.get("voice_rate_mul", 1.0))
        p["voice_pitch_offset"] = int(self.cfg.get("voice_pitch_offset", 0))
        return p

    def is_authorized_remote(self, client_ip: str, auth_header: str) -> bool:
        if _is_loopback(client_ip):
            return True
        if not self.cfg.get("lan_enabled"):
            return False
        if not auth_header.lower().startswith("bearer "):
            return False
        raw_token = auth_header[7:].strip()
        if not raw_token:
            return False
        return self.memory.verify_device_token_hash(hash_token(raw_token)) is not None

    def attempt_pair(self, client_ip: str, pin: str, device_name: str = "Android Device") -> tuple[bool, int, dict[str, Any]]:
        now = time.time()
        with self.state_lock:
            locked_until = self._lockouts.get(client_ip, 0.0)
            if now < locked_until:
                wait = int(round(locked_until - now))
                return False, 429, {"ok": False, "error": f"Locked out. Try again in {wait}s."}

            expected_hash = str(self.cfg.get("lan_pin_hash", ""))
            salt = str(self.cfg.get("lan_pin_salt", ""))
            if not expected_hash or not salt:
                return False, 403, {"ok": False, "error": "LAN PIN not configured on laptop."}

            provided_hash = hash_pin(str(pin or "").strip(), salt)
            if not hmac.compare_digest(provided_hash, expected_hash):
                fails = [t for t in self._pin_failures.get(client_ip, []) if now - t < 300]
                fails.append(now)
                self._pin_failures[client_ip] = fails
                if len(fails) >= _MAX_PIN_FAILS:
                    self._lockouts[client_ip] = now + _LOCKOUT_SECONDS
                    self._pin_failures[client_ip] = []
                    return False, 429, {"ok": False, "error": "Too many wrong PINs. Locked for 60s."}
                return False, 401, {"ok": False, "error": "Invalid PIN."}

            self._pin_failures.pop(client_ip, None)
            self._lockouts.pop(client_ip, None)
            raw_token = secrets.token_urlsafe(32)
            dev = self.memory.register_device(device_name, hash_token(raw_token))
            return True, 200, {
                "ok": True,
                "token": raw_token,
                "device_id": dev["id"],
                "device_name": dev["name"],
                "expires_at": dev.get("expires_at"),
            }

    def attempt_unlock(self, client_ip: str, pin: str) -> tuple[bool, int, dict[str, Any]]:
        """Rate-limited local App PIN unlock (5 failed attempts -> 60s HTTP 429 lockout)."""
        expected = str(self.cfg.get("app_pin_hash", ""))
        salt = str(self.cfg.get("app_pin_salt", ""))
        if not expected:
            return True, 200, {"ok": True, "unlocked": True}
        bucket = f"unlock:{client_ip}"
        now = time.time()
        with self.state_lock:
            locked_until = self._lockouts.get(bucket, 0.0)
            if now < locked_until:
                wait = int(round(locked_until - now))
                return False, 429, {"ok": False, "unlocked": False, "error": f"Too many wrong PINs. Wait {wait}s."}
            if hmac.compare_digest(hash_pin(str(pin or "").strip(), salt), expected):
                self._pin_failures.pop(bucket, None)
                self._lockouts.pop(bucket, None)
                return True, 200, {"ok": True, "unlocked": True, "error": ""}
            fails = [t for t in self._pin_failures.get(bucket, []) if now - t < 300]
            fails.append(now)
            self._pin_failures[bucket] = fails
            if len(fails) >= _MAX_PIN_FAILS:
                self._lockouts[bucket] = now + _LOCKOUT_SECONDS
                self._pin_failures[bucket] = []
                self.life.log_audit("app_pin_lockout", f"ip={client_ip}", severity="warn")
                return False, 429, {"ok": False, "unlocked": False, "error": "Too many wrong PINs. Locked for 60s."}
            return False, 401, {"ok": False, "unlocked": False, "error": "Wrong PIN."}

    def build_state_payload(self) -> dict[str, Any]:
        p = self.active_persona()
        stats = actions_win.execute_action("system_stats", {}, dry_run=self.dry_run)["data"]
        return {
            "version": config.APP_VERSION,
            "persona": p,
            "settings": _sanitized_settings(self.cfg),
            "stats": stats,
            "notes": self.memory.list_notes(),
            "todos": self.memory.list_todos(),
            "facts": self.memory.list_facts(),
            "style": self.memory.get_style_snapshot(),
            "turns": self.memory.recent_turns(20),
            "devices": self.memory.list_devices(),
            "timers": actions_win.list_active_timers(),
            "fired_timers": actions_win.pop_fired_timers(),
            "alerts": proactive.evaluate_alerts(stats, self.life, monthly_budget=float(self.cfg.get("monthly_budget", 0.0))),
            "diagnostics": {
                "ai_status": self.last_ai_status,
                "tts_engine": self.last_tts_engine,
                "lan_url": f"http://{get_local_lan_ip()}:{self.port}" if self.cfg.get("lan_enabled") else "",
                "memory_recovered": self.memory.recovered_from_corruption,
                "ota_status": "dev_mode" if not self.cfg.get("ota_repo") else "configured",
                "uptime_seconds": int(time.time() - self.started_at),
            },
        }

    def handle_chat(self, text: str) -> dict[str, Any]:
        clean = (text or "").strip()
        p = self.active_persona(rotate_honorific=True)

        # Prompt-injection & suspicious command guard
        scan = security.scan_suspicious_input(clean)
        if not scan["safe"]:
            self.life.log_audit("blocked_input", scan["reason"], severity="warn")
            return {
                "ok": True,
                "intent": "chat",
                "mood": p["mood"],
                "persona": p,
                "reply": f"Security shield triggered, {p['honorific']} — ye command safe nahi lag raha, isliye block kar diya.",
                "action_result": None,
                "requires_confirm": False,
                "source": "security_shield",
                "confidence": 1.0,
            }

        # Check user-defined custom automation routine triggers first
        matched_routine = self.workflows.match_trigger(clean)
        if matched_routine is not None:
            rres = self.workflows.execute_routine(
                matched_routine, self.memory, str(self.cfg.get("city", "Delhi")), dry_run=self.dry_run
            )
            self.life.log_audit("routine_run", matched_routine["name"])
            return {
                "ok": True,
                "intent": "task",
                "mood": p["mood"],
                "persona": p,
                "reply": rres["summary"],
                "action_result": rres,
                "requires_confirm": False,
                "source": "custom_routine",
                "confidence": 1.0,
            }

        routed = router.route_input(clean, current_mood=p["mood"], persona=p)

        if routed["empty"]:
            return {
                "ok": True,
                "intent": "chat",
                "mood": p["mood"],
                "persona": p,
                "reply": routed["local_reply"],
                "action_result": None,
                "requires_confirm": False,
                "source": "local",
            }

        incognito = bool(self.cfg.get("incognito_mode", False))
        # Learn user speaking style unless Incognito/Privacy Mode is ON
        if not incognito:
            self.memory.learn_from_text(clean)
        active_mood = routed["mood"]
        if active_mood != self.cfg.get("mood"):
            self.cfg["mood"] = active_mood
            config.save_config(self.cfg)
        p = self.active_persona()

        reply = routed["local_reply"] or ""
        intent = routed["intent"]
        action_obj = routed["action"]
        source = "local"
        confidence = 0.78
        action_result: dict[str, Any] | None = None

        # Multi-provider AI enrichment with automatic fallback (Gemini -> Groq -> OpenRouter -> Ollama -> Offline)
        gem_key = security.unprotect_secret(str(self.cfg.get("gemini_api_key", "")))
        groq_key = security.unprotect_secret(str(self.cfg.get("groq_api_key", "")))
        or_key = security.unprotect_secret(str(self.cfg.get("openrouter_api_key", "")))
        ollama_url = str(self.cfg.get("ollama_url", "")).strip()
        if routed["needs_llm"] and (gem_key or groq_key or or_key or ollama_url) and self.cfg.get("ai_provider", "auto") != "offline":
            mem_ctx = self.memory.build_compact_summary()
            ep_sum = brain_router.summarize_turns_local(self.memory.recent_turns(24))
            if ep_sum:
                mem_ctx = f"{mem_ctx}\n{ep_sum}".strip()
            llm = brain_router.ask_best_provider(
                clean,
                p,
                mem_ctx,
                [] if incognito else self.memory.recent_turns(8),
                preferred=str(self.cfg.get("ai_provider", "auto")),
                gemini_key=gem_key,
                gemini_model=str(self.cfg.get("gemini_model", "gemini-3.5-flash-lite")),
                groq_key=groq_key,
                groq_model=str(self.cfg.get("groq_model", "llama-3.3-70b-versatile")),
                openrouter_key=or_key,
                openrouter_model=str(self.cfg.get("openrouter_model", "openrouter/free")),
                ollama_url=ollama_url,
                ollama_model=str(self.cfg.get("ollama_model", "llama3.2")),
            )
            if llm.get("ok"):
                self.last_attempt_trace = list(llm.get("attempt_trace") or [])
                source = llm.get("provider", "ai")
                confidence = float(llm.get("confidence", 0.86))
                self.last_ai_status = f"{source}_connected"
                intent = llm["intent"]
                if llm["mood"] != self.cfg.get("mood"):
                    self.cfg["mood"] = llm["mood"]
                    config.save_config(self.cfg)
                    p = self.active_persona()
                reply = llm["reply"] or reply
                if llm.get("action") is not None:
                    action_obj = llm["action"]
                if not incognito:
                    for upd in llm.get("memory_updates", []):
                        try:
                            self.memory.add_fact(upd["key"], upd["value"])
                        except ValueError:
                            pass
            else:
                self.last_ai_status = str(llm.get("error") or "offline_hinglish")

        # Handle state-changing actions inside server context
        if action_obj is not None:
            aname = action_obj["name"]
            aargs = action_obj.get("args", {})
            if aname == "switch_persona":
                new_gender = "girl" if str(aargs.get("user_gender", "")).lower() == "girl" else "boy"
                self.cfg["user_gender"] = new_gender
                self.cfg["onboarded"] = True
                config.save_config(self.cfg)
                self.memory.update_profile(user_gender=new_gender)
                p = self.active_persona()
                action_result = {"ok": True, "summary": f"Switched to {p['assistant_name']}.", "data": {"user_gender": new_gender}, "requires_confirm": False, "confirm_prompt": ""}
                reply = f"Online, {p['honorific']}. Main {p['assistant_name']} hoon — ready for your orders."
            elif aname == "set_mood":
                new_mood = str(aargs.get("mood", "normal")).lower()
                if new_mood in config.MOODS:
                    self.cfg["mood"] = new_mood
                    config.save_config(self.cfg)
                    p = self.active_persona()
                action_result = {"ok": True, "summary": f"Mood: {p['mood_label']}.", "data": {"mood": p["mood"]}, "requires_confirm": False, "confirm_prompt": ""}
                if not reply:
                    reply = f"{p['mood_label']} mode active, {p['honorific']}."
            elif aname == "convert_currency":
                cr = research.convert_currency(float(aargs.get("amount", 1)), str(aargs.get("from", "USD")), str(aargs.get("to", "INR")))
                msg = f"{cr['amount']} {cr['from']} = {cr['result']} {cr['to']} ({cr.get('date', '')})" if cr.get("ok") else cr.get("error", "Currency offline.")
                action_result = {"ok": cr.get("ok", False), "summary": msg, "data": cr, "requires_confirm": False, "confirm_prompt": ""}
                reply = router.format_task_reply(msg, aname, p["mood"], p["honorific"])
            elif aname == "crypto_price":
                cp = research.fetch_crypto_price(str(aargs.get("coin", "bitcoin")), str(aargs.get("vs", "inr")))
                msg = f"{cp['coin'].upper()}: ₹{cp['price']} (24h: {cp['change_24h']}%)" if cp.get("ok") else cp.get("error", "Crypto offline.")
                action_result = {"ok": cp.get("ok", False), "summary": msg, "data": cp, "requires_confirm": False, "confirm_prompt": ""}
                reply = router.format_task_reply(msg, aname, p["mood"], p["honorific"])
            elif aname == "translate_text":
                tr = translator.translate_text(str(aargs.get("text", "")), str(aargs.get("target", "hi")))
                msg = f"{tr['translated']}" if tr.get("ok") else tr.get("error", "Translation offline.")
                action_result = {"ok": tr.get("ok", False), "summary": msg, "data": tr, "requires_confirm": False, "confirm_prompt": ""}
                reply = router.format_task_reply(msg, aname, p["mood"], p["honorific"])
            elif aname == "wiki_summary":
                wk = research.fetch_wikipedia_summary(str(aargs.get("topic", "")))
                msg = wk["summary"][:360] if wk.get("ok") else wk.get("error", "Wikipedia unavailable.")
                action_result = {"ok": wk.get("ok", False), "summary": msg, "data": wk, "requires_confirm": False, "confirm_prompt": ""}
                reply = msg
            elif aname == "add_expense":
                ex = self.life.add_expense(float(aargs.get("amount", 0)), str(aargs.get("category", "general")), str(aargs.get("note", "")))
                msg = f"₹{ex['amount']} expense save ho gaya ({ex['category']})."
                action_result = {"ok": True, "summary": msg, "data": ex, "requires_confirm": False, "confirm_prompt": ""}
                reply = router.format_task_reply(msg, aname, p["mood"], p["honorific"])
            elif aname == "add_diary":
                dr = self.life.add_diary(str(aargs.get("text", "")), p["mood"])
                msg = "Diary entry save ho gayi!"
                action_result = {"ok": True, "summary": msg, "data": dr, "requires_confirm": False, "confirm_prompt": ""}
                reply = router.format_task_reply(msg, aname, p["mood"], p["honorific"])
            elif aname == "weekly_report":
                wr = self.life.generate_weekly_report(float(self.cfg.get("monthly_budget", 0.0)))
                msg = f"Weekly report saved: {wr['name']}"
                action_result = {"ok": True, "summary": msg, "data": wr, "requires_confirm": False, "confirm_prompt": ""}
                reply = router.format_task_reply(msg, aname, p["mood"], p["honorific"])
            elif aname == "research_topic":
                ag = agents.start_workflow("research_topic", {"topic": str(aargs.get("topic", ""))}, life=self.life, memory=self.memory, city=str(self.cfg.get("city", "Delhi")))
                msg = f"Research agent started for '{aargs.get('topic', '')}' — 🤖 drawer mein progress dekho!"
                action_result = {"ok": ag.get("ok", False), "summary": msg, "data": ag, "requires_confirm": False, "confirm_prompt": ""}
                reply = msg
            else:
                action_result = actions_win.execute_action(
                    aname,
                    aargs,
                    confirmed=False,
                    memory=self.memory,
                    dry_run=self.dry_run,
                    default_city=str(self.cfg.get("city", "Delhi")),
                )
                if action_result.get("requires_confirm"):
                    reply = f"{reply}{action_result['confirm_prompt']} Button dabake confirm karo, {p['honorific']}."
                elif not reply:
                    reply = router.format_task_reply(
                        action_result["summary"],
                        aname,
                        p["mood"],
                        p["honorific"],
                        action_result.get("data"),
                    )
                elif routed["intent"] == "mix":
                    reply = f"{reply}{action_result['summary']}"

        if not reply:
            reply = f"Done, {p['honorific']}."

        if not incognito:
            self.memory.add_turn("user", clean, p["mood"], intent)
            self.memory.add_turn("assistant", reply, p["mood"], intent)

        return {
            "ok": True,
            "intent": intent,
            "mood": p["mood"],
            "persona": p,
            "reply": reply,
            "action_result": action_result,
            "requires_confirm": bool(action_result and action_result.get("requires_confirm")),
            "confirm_prompt": action_result.get("confirm_prompt", "") if action_result else "",
            "pending_action": action_result.get("data", {}).get("pending_action") if action_result else None,
            "source": source,
            "confidence": confidence,
        }

    def close_all(self) -> None:
        try:
            self.memory.close()
        except Exception:
            pass
        try:
            self.telegram.stop()
        except Exception:
            pass
        try:
            self.scheduler.close()
        except Exception:
            pass
        try:
            self.life.close()
        except Exception:
            pass
        try:
            self.workflows.close()
        except Exception:
            pass
        self.server_close()


class _JarvisHandler(BaseHTTPRequestHandler):
    server: JarvisServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return  # Keep console/tray silent & low-overhead

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length < 0 or length > _MAX_BODY_BYTES:
            raise ValueError("Body too large")
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}

    def _require_auth(self) -> bool:
        ip = self.client_address[0]
        auth = self.headers.get("Authorization", "")
        if not self.server.is_authorized_remote(ip, auth):
            self._send_json(401, {"ok": False, "error": "Unauthorized. Pair with PIN first."})
            return False
        # Enforce replay protection whenever client supplies timestamp/nonce headers
        ts_hdr = self.headers.get("X-Jarvis-Timestamp", "")
        nonce_hdr = self.headers.get("X-Jarvis-Nonce", "")
        if ts_hdr or nonce_hdr:
            ok, reason = self.server.replay_guard.check_and_record(ts_hdr, nonce_hdr)
            if not ok:
                self._send_json(401, {"ok": False, "error": f"Replay check failed: {reason}"})
                return False
        return True

    def _serve_hud_file(self, rel_path: str) -> None:
        clean_rel = urllib.parse.unquote(rel_path).lstrip("/")
        if not clean_rel or clean_rel == "index.html":
            target = (self.server.hud_dir / "index.html").resolve()
        else:
            target = (self.server.hud_dir / clean_rel).resolve()
        if not target.is_relative_to(self.server.hud_dir) or not target.is_file():
            self._send_json(404, {"ok": False, "error": "Not found"})
            return
        ctype, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._serve_hud_file("index.html")
            return
        if path.startswith("/hud/"):
            self._serve_hud_file(path[5:])
            return
        if path.startswith("/css/") or path.startswith("/js/"):
            self._serve_hud_file(path.lstrip("/"))
            return

        if path == "/api/health":
            p = self.server.active_persona()
            self._send_json(200, {
                "ok": True,
                "version": config.APP_VERSION,
                "assistant_name": p["assistant_name"],
                "persona_gender": p["persona_gender"],
                "mood": p["mood"],
                "accent_color": p["accent_color"],
                "lan_enabled": bool(self.server.cfg.get("lan_enabled")),
            })
            return

        if not self._require_auth():
            return

        if path == "/api/state":
            self._send_json(200, self.server.build_state_payload())
            return

        if path == "/api/timers":
            self._send_json(200, {
                "ok": True,
                "timers": actions_win.list_active_timers(),
                "fired_timers": actions_win.pop_fired_timers(),
            })
            return

        if path == "/api/settings":
            self._send_json(200, {"ok": True, "settings": _sanitized_settings(self.server.cfg)})
            return

        if path == "/api/memory":
            self._send_json(200, {
                "ok": True,
                "facts": self.server.memory.list_facts(),
                "style": self.server.memory.get_style_snapshot(),
                "notes": self.server.memory.list_notes(),
                "todos": self.server.memory.list_todos(),
                "turns": self.server.memory.recent_turns(30),
            })
            return

        if path == "/api/ota/check":
            res = ota.check_for_update(
                current_version=config.APP_VERSION,
                ota_repo=str(self.server.cfg.get("ota_repo", "")),
                platform="windows",
            )
            self._send_json(200, res)
            return

        if path == "/api/life":
            budget = float(self.server.cfg.get("monthly_budget", 0.0))
            self._send_json(200, {
                "ok": True,
                "expenses": self.server.life.list_expenses(),
                "expense_summary": self.server.life.expense_summary(budget),
                "habits": self.server.life.list_habits(),
                "goals": self.server.life.list_goals(),
                "birthdays": self.server.life.list_birthdays(),
                "shopping": self.server.life.list_shopping(),
            })
            return

        if path == "/api/alerts":
            stats = actions_win.execute_action("system_stats", {}, dry_run=self.server.dry_run)["data"]
            self._send_json(200, {
                "ok": True,
                "alerts": proactive.evaluate_alerts(
                    stats, self.server.life, monthly_budget=float(self.server.cfg.get("monthly_budget", 0.0))
                ),
            })
            return

        if path == "/api/agents":
            self._send_json(200, {"ok": True, "tasks": self.server.life.list_agent_tasks()})
            return

        if path == "/api/research/reports":
            self._send_json(200, {"ok": True, "reports": docs_intel.list_reports(), "searches": self.server.life.list_searches()})
            return

        if path.startswith("/api/research/report/"):
            fname = Path(urllib.parse.unquote(path[len("/api/research/report/"):])).name
            rroot = (config.get_data_dir() / "reports").resolve()
            fpath = (rroot / fname).resolve()
            if not fpath.is_relative_to(rroot) or not fpath.is_file():
                self._send_json(404, {"ok": False, "error": "Report not found"})
                return
            self._send_json(200, {"ok": True, "name": fname, "content": fpath.read_text(encoding="utf-8", errors="ignore")[:20000]})
            return

        if path == "/api/research/wiki":
            qs = urllib.parse.parse_qs(parsed.query)
            q = (qs.get("q", [""])[0]).strip()
            self.server.life.add_search(q, "wiki")
            self._send_json(200, research.fetch_wikipedia_summary(q))
            return

        if path == "/api/research/currency":
            qs = urllib.parse.parse_qs(parsed.query)
            try:
                amt = float(qs.get("amount", ["1"])[0])
            except ValueError:
                amt = 1.0
            fc = qs.get("from", ["USD"])[0]
            tc = qs.get("to", ["INR"])[0]
            self._send_json(200, research.convert_currency(amt, fc, tc))
            return

        if path == "/api/security/audit":
            self._send_json(200, {"ok": True, "logs": self.server.life.list_audit(50)})
            return

        if path == "/api/smarthome/entities":
            ha_url = str(self.server.cfg.get("ha_url", ""))
            ha_tok = security.unprotect_secret(str(self.server.cfg.get("ha_token", "")))
            self._send_json(200, smarthome.list_entities(ha_url, ha_tok))
            return

        if path == "/api/research/crypto":
            qs = urllib.parse.parse_qs(parsed.query)
            coin = qs.get("coin", ["bitcoin"])[0]
            vs = qs.get("vs", ["inr"])[0]
            self._send_json(200, research.fetch_crypto_price(coin, vs))
            return

        if path == "/api/research/ping":
            qs = urllib.parse.parse_qs(parsed.query)
            self._send_json(200, research.ping_website(qs.get("url", [""])[0]))
            return

        if path == "/api/audio/devices":
            self._send_json(200, system_extras.list_audio_devices())
            return

        if path == "/api/system/processes":
            qs = urllib.parse.parse_qs(parsed.query)
            try:
                lim = int(qs.get("limit", ["12"])[0])
            except ValueError:
                lim = 12
            self._send_json(200, system_extras.list_top_processes(limit=lim))
            return

        if path == "/api/workflows":
            self._send_json(200, {"ok": True, "routines": self.server.workflows.list_routines()})
            return

        if path == "/api/dev/github":
            qs = urllib.parse.parse_qs(parsed.query)
            self._send_json(200, dev_helper.fetch_github_issues(qs.get("repo", [""])[0], qs.get("state", ["open"])[0]))
            return

        if path == "/api/ai/status":
            status = brain_router.get_provider_status(self.server.cfg)
            status["ok"] = True
            status["last_ai_status"] = self.server.last_ai_status
            status["last_attempt_trace"] = self.server.last_attempt_trace
            self._send_json(200, status)
            return

        if path == "/api/desktop/windows":
            self._send_json(200, {"ok": True, "windows": desktop_auto.list_open_windows()})
            return

        if path == "/api/scheduler":
            self._send_json(200, {"ok": True, "schedules": self.server.scheduler.list_all()})
            return

        if path == "/api/email/inbox":
            addr = str(self.server.cfg.get("email_address", ""))
            pwd = security.unprotect_secret(str(self.server.cfg.get("email_app_password", "")))
            host = str(self.server.cfg.get("email_imap_host", "imap.gmail.com"))
            self._send_json(200, email_client.fetch_recent_inbox(addr, pwd, host))
            return

        if path == "/api/life/diary":
            self._send_json(200, {"ok": True, "entries": self.server.life.list_diary(), "conflicts": self.server.life.detect_schedule_conflicts()})
            return

        if path == "/api/telegram/status":
            self._send_json(200, {"ok": True, "running": self.server.telegram.running, "last_error": self.server.telegram.last_error})
            return

        if path == "/api/pair/qr":
            lan_ip = get_local_lan_ip()
            pair_target = f"{lan_ip}:{self.server.port}"
            qr_uri = f"jarvis://pair?host={urllib.parse.quote(pair_target)}"
            try:
                import io
                import segno  # type: ignore

                qr = segno.make(qr_uri)
                buf = io.BytesIO()
                qr.save(buf, kind="svg", scale=4, border=2, dark="#00E5FF", light="#030711")
                svg = buf.getvalue().decode("utf-8")
                self._send_json(200, {"ok": True, "host": pair_target, "uri": qr_uri, "svg": svg})
            except Exception:
                self._send_json(200, {"ok": False, "host": pair_target, "uri": qr_uri, "svg": ""})
            return

        if path.startswith("/api/screenshot/"):
            fname = Path(urllib.parse.unquote(path[len("/api/screenshot/"):])).name
            fpath = (config.get_data_dir() / "screenshots" / fname).resolve()
            shot_root = (config.get_data_dir() / "screenshots").resolve()
            if not fpath.is_relative_to(shot_root) or not fpath.is_file():
                self._send_json(404, {"ok": False, "error": "Screenshot not found"})
                return
            data = fpath.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self._send_json(404, {"ok": False, "error": "Endpoint not found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json()
        except Exception:
            self._send_json(400, {"ok": False, "error": "Invalid JSON body"})
            return

        if path == "/api/pair":
            ok, code, res = self.server.attempt_pair(
                self.client_address[0],
                str(body.get("pin", "")),
                str(body.get("device_name", "Android Device")),
            )
            self._send_json(code, res)
            return

        if not self._require_auth():
            return

        if path == "/api/chat":
            res = self.server.handle_chat(str(body.get("text", "")))
            self._send_json(200, res)
            return

        if path == "/api/plan":
            from core_windows import planner
            p = self.server.active_persona()
            plan = planner.build_plan(str(body.get("text", "")), current_mood=self.server.cfg.get("mood", "normal"), persona=p)
            self._send_json(200, plan)
            return

        if path == "/api/action":
            name = str(body.get("name", ""))
            args = body.get("args") if isinstance(body.get("args"), dict) else {}
            confirmed = bool(body.get("confirmed", False))
            res = actions_win.execute_action(
                name,
                args,
                confirmed=confirmed,
                memory=self.server.memory,
                dry_run=self.server.dry_run,
                default_city=str(self.server.cfg.get("city", "Delhi")),
            )
            self._send_json(200, res)
            return

        if path == "/api/tts":
            text = str(body.get("text", ""))
            if not self.server.cfg.get("tts_enabled", True):
                self._send_json(200, {"ok": False, "engine": "disabled"})
                return
            p = self.server.active_persona()
            res = voice.synthesize_neural_mp3(text, p)
            self.server.last_tts_engine = res["engine"]
            if res["ok"] and res["audio_path"]:
                audio_bytes = Path(res["audio_path"]).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(audio_bytes)))
                self.send_header("X-TTS-Engine", "edge-tts")
                self.send_header("X-TTS-Voice", res.get("voice", ""))
                self.end_headers()
                self.wfile.write(audio_bytes)
                return
            self._send_json(200, {"ok": False, "engine": "fallback", "error": res.get("error")})
            return

        if path == "/api/onboarding":
            raw_g = str(body.get("user_gender", "unknown")).lower()
            gender = persona.normalize_gender(raw_g)
            user_name = str(body.get("user_name", "")).strip()[:40]
            self.server.cfg["user_gender"] = gender
            self.server.cfg["user_name"] = user_name
            self.server.cfg["onboarded"] = True
            config.save_config(self.server.cfg)
            self.server.memory.update_profile(user_gender=gender, user_name=user_name)
            p = self.server.active_persona()
            self._send_json(200, {"ok": True, "persona": p, "settings": _sanitized_settings(self.server.cfg)})
            return

        if path == "/api/persona/switch":
            raw_g = str(body.get("user_gender", "")).lower()
            gender = persona.normalize_gender(raw_g)
            self.server.cfg["user_gender"] = gender
            config.save_config(self.server.cfg)
            self.server.memory.update_profile(user_gender=gender)
            self._send_json(200, {"ok": True, "persona": self.server.active_persona()})
            return

        if path == "/api/ai/test":
            from core_windows import brain_gemini
            raw_key = str(body.get("api_key", "")).strip() or security.unprotect_secret(str(self.server.cfg.get("gemini_api_key", "")))
            raw_model = str(body.get("model", "")).strip() or str(self.server.cfg.get("gemini_model", "gemini-3.5-flash-lite"))
            res = brain_gemini.test_gemini(raw_key, raw_model)
            self.server.last_ai_status = "gemini_connected" if res.get("ok") else str(res.get("error", "error"))
            self._send_json(200, res)
            return

        if path == "/api/mood":
            mood = str(body.get("mood", "normal")).lower()
            if mood not in config.MOODS:
                self._send_json(400, {"ok": False, "error": "Invalid mood"})
                return
            self.server.cfg["mood"] = mood
            config.save_config(self.server.cfg)
            self._send_json(200, {"ok": True, "persona": self.server.active_persona()})
            return

        if path == "/api/settings":
            cfg = self.server.cfg
            for k in ("user_gender", "user_name", "custom_assistant_name", "mood", "city", "ota_repo", "gemini_model"):
                if k in body and isinstance(body[k], str):
                    cfg[k] = body[k].strip()
            for bk in ("sfx_enabled", "tts_enabled", "continuous_listen", "auto_start", "lan_enabled", "onboarded"):
                if bk in body:
                    cfg[bk] = bool(body[bk])
            if "sfx_volume" in body:
                try:
                    cfg["sfx_volume"] = max(0.0, min(1.0, float(body["sfx_volume"])))
                except (TypeError, ValueError):
                    pass
            if "gemini_api_key" in body and isinstance(body["gemini_api_key"], str):
                raw_k = body["gemini_api_key"].strip()
                cfg["gemini_api_key"] = security.protect_secret(raw_k) if raw_k else ""
                self.server.last_ai_status = "gemini_ready" if raw_k else "offline_hinglish"
            if "groq_api_key" in body and isinstance(body["groq_api_key"], str):
                raw_k = body["groq_api_key"].strip()
                cfg["groq_api_key"] = security.protect_secret(raw_k) if raw_k else ""
            if "openrouter_api_key" in body and isinstance(body["openrouter_api_key"], str):
                raw_k = body["openrouter_api_key"].strip()
                cfg["openrouter_api_key"] = security.protect_secret(raw_k) if raw_k else ""
            if "ha_token" in body and isinstance(body["ha_token"], str):
                raw_k = body["ha_token"].strip()
                cfg["ha_token"] = security.protect_secret(raw_k) if raw_k else ""
            if "telegram_bot_token" in body and isinstance(body["telegram_bot_token"], str):
                raw_k = body["telegram_bot_token"].strip()
                cfg["telegram_bot_token"] = security.protect_secret(raw_k) if raw_k else ""
            if "email_app_password" in body and isinstance(body["email_app_password"], str):
                raw_k = body["email_app_password"].strip()
                cfg["email_app_password"] = security.protect_secret(raw_k) if raw_k else ""
            for sk in ("ai_provider", "ollama_url", "ollama_model", "groq_model", "openrouter_model", "ha_url", "telegram_chat_id", "email_address", "email_imap_host", "email_smtp_host"):
                if sk in body and isinstance(body[sk], str):
                    cfg[sk] = body[sk].strip()
            if "incognito_mode" in body:
                cfg["incognito_mode"] = bool(body["incognito_mode"])
                self.server.life.log_audit("incognito_toggle", f"enabled={cfg['incognito_mode']}")
            if "monthly_budget" in body:
                try:
                    cfg["monthly_budget"] = max(0.0, float(body["monthly_budget"]))
                except (TypeError, ValueError):
                    pass
            if "voice_rate_mul" in body:
                try:
                    cfg["voice_rate_mul"] = max(0.7, min(1.5, float(body["voice_rate_mul"])))
                except (TypeError, ValueError):
                    pass
            if "voice_pitch_offset" in body:
                try:
                    cfg["voice_pitch_offset"] = max(-20, min(20, int(body["voice_pitch_offset"])))
                except (TypeError, ValueError):
                    pass
            if "lan_pin" in body and isinstance(body["lan_pin"], str):
                pin = body["lan_pin"].strip()
                if pin:
                    if not pin.isdigit() or len(pin) != 6:
                        self._send_json(400, {"ok": False, "error": "PIN must be exactly 6 digits."})
                        return
                    salt = secrets.token_hex(16)
                    cfg["lan_pin_salt"] = salt
                    cfg["lan_pin_hash"] = hash_pin(pin, salt)
            config.save_config(cfg)
            self._send_json(200, {"ok": True, "persona": self.server.active_persona(), "settings": _sanitized_settings(cfg)})
            return

        if path == "/api/memory/fact":
            try:
                fact = self.server.memory.add_fact(str(body.get("key", "")), str(body.get("value", "")))
                self._send_json(200, {"ok": True, "fact": fact})
            except ValueError as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/memory/fact/update":
            try:
                fid = int(body.get("id", 0))
                fact = self.server.memory.update_fact(fid, str(body.get("key", "")), str(body.get("value", "")))
                if not fact:
                    self._send_json(404, {"ok": False, "error": "Fact not found"})
                    return
                self._send_json(200, {"ok": True, "fact": fact})
            except (TypeError, ValueError) as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/memory/turns/clear":
            removed = self.server.memory.clear_turns()
            self._send_json(200, {"ok": True, "removed": removed})
            return

        if path == "/api/memory/note":
            try:
                note = self.server.memory.add_note(str(body.get("text", "")))
                self._send_json(200, {"ok": True, "note": note})
            except ValueError as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/memory/todo":
            try:
                todo = self.server.memory.add_todo(str(body.get("text", "")))
                self._send_json(200, {"ok": True, "todo": todo})
            except ValueError as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/memory/todo/toggle":
            res = self.server.memory.toggle_todo(int(body.get("id", 0)))
            self._send_json(200, {"ok": res is not None, "todo": res})
            return

        if path == "/api/memory/export":
            self._send_json(200, {"ok": True, "backup": self.server.memory.export_all()})
            return

        if path == "/api/memory/import":
            try:
                self.server.memory.import_all(body.get("backup", {}))
                self._send_json(200, {"ok": True})
            except ValueError as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/memory/wipe":
            res = actions_win.execute_action(
                "memory_wipe", {}, confirmed=bool(body.get("confirmed", False)), memory=self.server.memory
            )
            self._send_json(200, res)
            return

        if path == "/api/sync":
            merged = self.server.memory.merge_sync_payload(body)
            self._send_json(200, {"ok": True, "merged": merged})
            return

        if path == "/api/ota/apply":
            dl_url = str(body.get("url", "")).strip()
            expected_sha = str(body.get("sha256", "")).strip()
            dest = config.get_data_dir() / "ota_temp" / "jarvis_windows_update.zip"
            dl = ota.download_and_verify(dl_url, expected_sha, dest)
            if not dl["ok"]:
                self.server.life.log_audit("ota_rejected", dl.get("error", "failed"), severity="warn")
                self._send_json(400, dl)
                return
            app_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
            script = ota.generate_swapper_script(dest, app_dir, "Jarvis.exe")
            will_restart = bool(getattr(sys, "frozen", False) and not self.server.dry_run)
            self.server.life.log_audit("ota_apply", f"will_restart={will_restart}")
            if will_restart:
                import subprocess

                subprocess.Popen(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            self._send_json(200, {"ok": True, "script_path": str(script), "will_restart": will_restart})
            return

        # --- Module 06: Life Hub ---
        if path == "/api/life/expense":
            try:
                exp = self.server.life.add_expense(body.get("amount", 0), str(body.get("category", "general")), str(body.get("note", "")))
                self._send_json(200, {"ok": True, "expense": exp})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/life/habit":
            try:
                hb = self.server.life.add_habit(str(body.get("name", "")))
                self._send_json(200, {"ok": True, "habit": hb})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/life/habit/done":
            hb = self.server.life.mark_habit_done(int(body.get("id", 0)))
            self._send_json(200, {"ok": hb is not None, "habit": hb})
            return
        if path == "/api/life/goal":
            try:
                g = self.server.life.add_goal(str(body.get("title", "")), str(body.get("due_date", "")))
                self._send_json(200, {"ok": True, "goal": g})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/life/goal/toggle":
            g = self.server.life.toggle_goal(int(body.get("id", 0)))
            self._send_json(200, {"ok": g is not None, "goal": g})
            return
        if path == "/api/life/birthday":
            try:
                b = self.server.life.add_birthday(str(body.get("name", "")), str(body.get("month_day", "")))
                self._send_json(200, {"ok": True, "birthday": b})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/life/shopping":
            try:
                it = self.server.life.add_shopping(str(body.get("item", "")))
                self._send_json(200, {"ok": True, "item": it})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/life/shopping/toggle":
            it = self.server.life.toggle_shopping(int(body.get("id", 0)))
            self._send_json(200, {"ok": it is not None, "item": it})
            return

        # --- Module 05 & 09: Research & Docs Intel ---
        if path == "/api/research/report":
            topic = str(body.get("topic", "")).strip()
            self.server.life.add_search(topic, "report")
            self._send_json(200, research.generate_research_report(topic))
            return
        if path == "/api/docs/summarize":
            self._send_json(200, docs_intel.extract_metadata_and_summary(Path(str(body.get("path", "")))))
            return
        if path == "/api/docs/duplicates":
            folder = Path(str(body.get("folder") or (Path.home() / "Downloads")))
            self._send_json(200, docs_intel.find_duplicates(folder))
            return
        if path == "/api/docs/organize":
            folder = Path(str(body.get("folder") or (Path.home() / "Downloads")))
            res = docs_intel.apply_organize_folder(folder, confirmed=bool(body.get("confirmed", False)))
            if res.get("ok"):
                self.server.life.log_audit("docs_organize", f"moved={res.get('moved')} folder={folder}")
            self._send_json(200, res)
            return

        # --- Module 11: Autonomous Agents ---
        if path == "/api/agents/start":
            res = agents.start_workflow(
                str(body.get("workflow", "")),
                body.get("params") if isinstance(body.get("params"), dict) else {},
                life=self.server.life,
                memory=self.server.memory,
                monthly_budget=float(self.server.cfg.get("monthly_budget", 0.0)),
                city=str(self.server.cfg.get("city", "Delhi")),
                sync=bool(body.get("sync", False)),
            )
            self._send_json(200 if res.get("ok") else 400, res)
            return
        if path == "/api/agents/cancel":
            ok = agents.cancel_task(int(body.get("id", 0)), self.server.life)
            self._send_json(200, {"ok": ok})
            return

        # --- Module 13: Security Center ---
        if path == "/api/security/emergency_stop":
            desktop_auto.set_emergency_block(True)
            self.server.telegram.stop()
            cancelled = 0
            for t in self.server.life.list_agent_tasks(30):
                if t["status"] in ("queued", "running"):
                    agents.cancel_task(t["id"], self.server.life)
                    cancelled += 1
            self.server.life.log_audit("emergency_stop", f"cancelled_tasks={cancelled}", severity="critical")
            self._send_json(200, {"ok": True, "cancelled_tasks": cancelled})
            return

        # --- v1.0.0 Translator, Vision, Office Docs, Desktop Auto, Scheduler, Email, Telegram, Diary ---
        if path == "/api/translate":
            res = translator.translate_text(str(body.get("text", "")), str(body.get("target", "hi")), str(body.get("source", "auto")))
            self._send_json(200, res)
            return
        if path == "/api/vision/analyze":
            gem_k = security.unprotect_secret(str(self.server.cfg.get("gemini_api_key", "")))
            res = vision.analyze_image_vision(
                Path(str(body.get("path", ""))),
                str(body.get("prompt", "Describe this image clearly and extract any visible text (OCR).")),
                gemini_api_key=gem_k,
                model=str(self.server.cfg.get("gemini_model", "gemini-2.5-flash")),
            )
            self._send_json(200, res)
            return
        if path == "/api/office/create":
            kind = str(body.get("kind", "docx")).lower()
            title = str(body.get("title", "Jarvis Document"))
            if kind == "docx":
                res = office_docs.create_docx(title, str(body.get("body", "")), str(body.get("filename", "")))
            elif kind == "xlsx":
                raw_rows = body.get("rows") if isinstance(body.get("rows"), list) else [["Item", "Value"]]
                res = office_docs.create_xlsx(title, raw_rows, str(body.get("filename", "")))
            elif kind == "pptx":
                bullets = body.get("bullets") if isinstance(body.get("bullets"), list) else []
                res = office_docs.create_pptx(title, bullets, str(body.get("filename", "")))
            else:
                res = {"ok": False, "error": "kind must be docx, xlsx, or pptx"}
            self._send_json(200, res)
            return
        if path == "/api/office/read":
            p = Path(str(body.get("path", "")))
            ext = p.suffix.lower()
            if ext == ".docx":
                res = office_docs.read_docx(p)
            elif ext == ".xlsx":
                res = office_docs.read_xlsx(p)
            elif ext == ".pptx":
                res = office_docs.read_pptx(p)
            else:
                res = docs_intel.extract_metadata_and_summary(p)
            self._send_json(200, res)
            return
        if path == "/api/desktop/hotkey":
            res = desktop_auto.press_hotkey(str(body.get("hotkey", "")), dry_run=self.server.dry_run)
            self.server.life.log_audit("desktop_hotkey", str(body.get("hotkey", "")))
            self._send_json(200, res)
            return
        if path == "/api/desktop/focus":
            self._send_json(200, desktop_auto.focus_window(str(body.get("title", "")), dry_run=self.server.dry_run))
            return
        if path == "/api/scheduler/add":
            try:
                s = self.server.scheduler.add(
                    str(body.get("kind", "reminder")),
                    str(body.get("label", "Reminder")),
                    str(body.get("target", "")),
                    int(body.get("interval_minutes", 60)),
                )
                self._send_json(200, {"ok": True, "schedule": s})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/email/send":
            addr = str(self.server.cfg.get("email_address", ""))
            pwd = security.unprotect_secret(str(self.server.cfg.get("email_app_password", "")))
            host = str(self.server.cfg.get("email_smtp_host", "smtp.gmail.com"))
            res = email_client.send_email_tls(
                addr, pwd, str(body.get("to", "")), str(body.get("subject", "")), str(body.get("body", "")),
                host, confirmed=bool(body.get("confirmed", False)),
            )
            if res.get("ok"):
                self.server.life.log_audit("email_sent", f"to={body.get('to')}")
            self._send_json(200, res)
            return
        if path == "/api/life/diary":
            try:
                d = self.server.life.add_diary(str(body.get("text", "")), str(body.get("mood", "normal")))
                self._send_json(200, {"ok": True, "entry": d})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/life/weekly_report":
            res = self.server.life.generate_weekly_report(float(self.server.cfg.get("monthly_budget", 0.0)))
            self._send_json(200, res)
            return
        if path == "/api/telegram/toggle":
            want = bool(body.get("enabled", False))
            if want:
                tok = security.unprotect_secret(str(self.server.cfg.get("telegram_bot_token", "")))
                cid = str(self.server.cfg.get("telegram_chat_id", "")).strip()
                res = self.server.telegram.start(tok, cid)
                self._send_json(200, res)
            else:
                self.server.telegram.stop()
                self._send_json(200, {"ok": True, "running": False})
            return
        if path == "/api/security/backup":
            bundle = {
                "memory": self.server.memory.export_all(),
                "expenses": self.server.life.list_expenses(),
                "habits": self.server.life.list_habits(),
                "goals": self.server.life.list_goals(),
                "birthdays": self.server.life.list_birthdays(),
                "shopping": self.server.life.list_shopping(),
            }
            sha = security.compute_payload_sha256(bundle)
            self.server.life.log_audit("backup_export", f"sha256={sha[:16]}")
            self._send_json(200, {"ok": True, "sha256": sha, "backup": bundle})
            return

        # --- Module 07: Smart Home (Home Assistant) ---
        if path == "/api/smarthome/service":
            ha_url = str(self.server.cfg.get("ha_url", ""))
            ha_tok = security.unprotect_secret(str(self.server.cfg.get("ha_token", "")))
            res = smarthome.call_service(ha_url, ha_tok, str(body.get("entity_id", "")), str(body.get("action", "toggle")))
            self.server.life.log_audit("smarthome_call", f"{body.get('entity_id')} -> {body.get('action')}")
            self._send_json(200, res)
            return

        # --- v1.3.0: YouTube Summary, Doc Q&A, Feed Alert, Clip, Toast, Dev Helper, Routines, Retention & App Lock ---
        if path == "/api/media/youtube":
            self._send_json(200, media_research.summarize_youtube(str(body.get("url", ""))))
            return
        if path == "/api/docs/ask":
            self._send_json(200, media_research.ask_document(str(body.get("path", "")), str(body.get("question", ""))))
            return
        if path == "/api/docs/undo_organize":
            res = docs_intel.undo_last_organize()
            self.server.life.log_audit("organize_undo", f"restored={res.get('restored', 0)}")
            self._send_json(200, res)
            return
        if path == "/api/media/feed_alert":
            self._send_json(200, media_research.check_feed_alert(str(body.get("url", "")), str(body.get("keyword", ""))))
            return
        if path == "/api/system/notify":
            self._send_json(200, system_extras.send_desktop_notification(
                str(body.get("title", "J.A.R.V.I.S.")), str(body.get("message", "")), dry_run=self.server.dry_run
            ))
            return
        if path == "/api/system/clip":
            try:
                frames = int(body.get("frames", 5))
            except (TypeError, ValueError):
                frames = 5
            self._send_json(200, system_extras.capture_screen_clip(frames=frames, dry_run=self.server.dry_run))
            return
        if path == "/api/security/cleanup":
            try:
                days = int(body.get("days", self.server.cfg.get("retention_days", 30) or 30))
            except (TypeError, ValueError):
                days = 30
            res = system_extras.cleanup_old_data(retention_days=days)
            self.server.life.log_audit("retention_cleanup", res.get("summary", ""))
            self._send_json(200, res)
            return
        if path == "/api/security/pin":
            pin = str(body.get("pin", "")).strip()
            if not pin:
                self.server.cfg["app_pin_hash"] = ""
                self.server.cfg["app_pin_salt"] = ""
                config.save_config(self.server.cfg)
                self._send_json(200, {"ok": True, "app_pin_set": False})
                return
            if not (pin.isdigit() and 4 <= len(pin) <= 6):
                self._send_json(400, {"ok": False, "error": "PIN must be 4 to 6 digits."})
                return
            salt = secrets.token_hex(8)
            self.server.cfg["app_pin_salt"] = salt
            self.server.cfg["app_pin_hash"] = hash_pin(pin, salt)
            config.save_config(self.server.cfg)
            self.server.life.log_audit("app_pin_set", "App Lock PIN enabled")
            self._send_json(200, {"ok": True, "app_pin_set": True})
            return
        if path == "/api/devices/rotate":
            try:
                dev_id = int(body.get("device_id", 0))
            except (TypeError, ValueError):
                self._send_json(400, {"ok": False, "error": "Invalid device_id"})
                return
            if dev_id <= 0:
                self._send_json(400, {"ok": False, "error": "device_id required"})
                return
            # Owner-scoped enforcement: remote bearer tokens may rotate only their own device
            if not _is_loopback(self.client_address[0]):
                auth = self.headers.get("Authorization", "")
                raw_caller = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
                caller_dev = self.server.memory.verify_device_token_hash(hash_token(raw_caller)) if raw_caller else None
                if not caller_dev or int(caller_dev.get("id", -1)) != dev_id:
                    self._send_json(403, {"ok": False, "error": "Forbidden: cannot rotate another device's token."})
                    return
            new_token = secrets.token_urlsafe(32)
            dev = self.server.memory.rotate_device_token(dev_id, hash_token(new_token))
            if not dev:
                self._send_json(404, {"ok": False, "error": "Device not found"})
                return
            self.server.life.log_audit("device_rotate", f"device_id={dev_id}")
            self._send_json(200, {
                "ok": True,
                "token": new_token,
                "device_id": dev["id"],
                "device_name": dev["name"],
                "expires_at": dev.get("expires_at"),
            })
            return

        if path == "/api/security/unlock":
            _, code, payload = self.server.attempt_unlock(self.client_address[0], str(body.get("pin", "")))
            self._send_json(code, payload)
            return
        if path == "/api/dev/git":
            self._send_json(200, dev_helper.git_repo_summary(str(body.get("path", "."))))
            return
        if path == "/api/dev/log":
            if body.get("path"):
                self._send_json(200, dev_helper.analyze_log_file(str(body.get("path"))))
            else:
                self._send_json(200, dev_helper.analyze_log_text(str(body.get("text", ""))))
            return
        if path == "/api/workflows/add":
            try:
                rt = self.server.workflows.add_routine(
                    str(body.get("name", "")),
                    str(body.get("trigger_phrase", "")),
                    body.get("steps") if isinstance(body.get("steps"), list) else [],
                )
                self._send_json(200, {"ok": True, "routine": rt})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path == "/api/workflows/run":
            rid = int(body.get("id", 0))
            found = next((r for r in self.server.workflows.list_routines() if r["id"] == rid), None)
            if not found:
                self._send_json(404, {"ok": False, "error": "Routine not found."})
                return
            res = self.server.workflows.execute_routine(
                found, self.server.memory, str(self.server.cfg.get("city", "Delhi")), dry_run=self.server.dry_run
            )
            self._send_json(200, res)
            return

        self._send_json(404, {"ok": False, "error": "Endpoint not found"})

    def do_DELETE(self) -> None:  # noqa: N802
        if not self._require_auth():
            return
        parsed = urllib.parse.urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) == 4 and parts[:3] == ["api", "memory", "fact"]:
            ok = self.server.memory.delete_fact(int(parts[3]))
            self._send_json(200, {"ok": ok})
            return
        if len(parts) == 4 and parts[:3] == ["api", "memory", "note"]:
            ok = self.server.memory.delete_note(int(parts[3]))
            self._send_json(200, {"ok": ok})
            return
        if len(parts) == 4 and parts[:3] == ["api", "memory", "todo"]:
            ok = self.server.memory.delete_todo(int(parts[3]))
            self._send_json(200, {"ok": ok})
            return
        if len(parts) == 3 and parts[:2] == ["api", "devices"]:
            ok = self.server.memory.revoke_device(int(parts[2]))
            if ok:
                self.server.life.log_audit("device_revoke", f"device_id={parts[2]}")
            self._send_json(200, {"ok": ok})
            return
        if len(parts) == 4 and parts[:2] == ["api", "life"]:
            kind, rid = parts[2], int(parts[3])
            ok = False
            if kind == "expense":
                ok = self.server.life.delete_expense(rid)
            elif kind == "habit":
                ok = self.server.life.delete_habit(rid)
            elif kind == "goal":
                ok = self.server.life.delete_goal(rid)
            elif kind == "birthday":
                ok = self.server.life.delete_birthday(rid)
            elif kind == "shopping":
                ok = self.server.life.delete_shopping(rid)
            elif kind == "diary":
                ok = self.server.life.delete_diary(rid)
            self._send_json(200, {"ok": ok})
            return
        if len(parts) == 3 and parts[:2] == ["api", "scheduler"]:
            ok = self.server.scheduler.delete(int(parts[2]))
            self._send_json(200, {"ok": ok})
            return
        if len(parts) == 3 and parts[:2] == ["api", "workflows"]:
            ok = self.server.workflows.delete_routine(int(parts[2]))
            self._send_json(200, {"ok": ok})
            return
        self._send_json(404, {"ok": False, "error": "Endpoint not found"})
