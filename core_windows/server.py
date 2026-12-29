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

from core_windows import actions_win, brain_gemini, config, ota, persona, router, voice
from core_windows.memory import MemoryStore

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
        "gemini_model": cfg.get("gemini_model", "gemini-2.5-flash"),
        "sfx_enabled": bool(cfg.get("sfx_enabled", True)),
        "sfx_volume": float(cfg.get("sfx_volume", 0.65)),
        "tts_enabled": bool(cfg.get("tts_enabled", True)),
        "continuous_listen": bool(cfg.get("continuous_listen", True)),
        "auto_start": bool(cfg.get("auto_start", False)),
        "lan_enabled": bool(cfg.get("lan_enabled", False)),
        "lan_port": int(cfg.get("lan_port", 8765)),
        "lan_pin_set": bool(cfg.get("lan_pin_hash")),
        "lan_ip": get_local_lan_ip(),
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
        self.hud_dir = get_hud_dir()
        self.state_lock = threading.RLock()
        self._pin_failures: dict[str, list[float]] = {}
        self._lockouts: dict[str, float] = {}
        self.last_tts_engine = "ready"
        self.last_ai_status = "gemini_ready" if str(self.cfg.get("gemini_api_key", "")).strip() else "offline_rules"
        self.started_at = time.time()

        super().__init__((host, port), _JarvisHandler)
        self.port = int(self.server_address[1])

    def active_persona(self, *, rotate_honorific: bool = False) -> dict[str, Any]:
        return persona.build_persona(
            user_gender=self.cfg.get("user_gender", "boy"),
            custom_name=self.cfg.get("custom_assistant_name", ""),
            mood=self.cfg.get("mood", "normal"),
            rotate_honorific=rotate_honorific,
        )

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
            return True, 200, {"ok": True, "token": raw_token, "device_id": dev["id"], "device_name": dev["name"]}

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

        # Learn user speaking style & log turn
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
        action_result: dict[str, Any] | None = None

        # Optional Gemini enrichment for chat/mix when key exists
        api_key = str(self.cfg.get("gemini_api_key", "")).strip()
        if routed["needs_llm"] and api_key:
            llm = brain_gemini.ask_gemini(
                clean,
                p,
                self.memory.build_compact_summary(),
                self.memory.recent_turns(8),
                api_key=api_key,
                model=str(self.cfg.get("gemini_model", "gemini-2.5-flash")),
            )
            if llm["ok"]:
                source = "gemini"
                self.last_ai_status = "gemini_connected"
                intent = llm["intent"]
                if llm["mood"] != self.cfg.get("mood"):
                    self.cfg["mood"] = llm["mood"]
                    config.save_config(self.cfg)
                    p = self.active_persona()
                reply = llm["reply"] or reply
                if llm["action"] is not None:
                    action_obj = llm["action"]
                for upd in llm.get("memory_updates", []):
                    try:
                        self.memory.add_fact(upd["key"], upd["value"])
                    except ValueError:
                        pass
            else:
                self.last_ai_status = llm["error"] or "offline_rules"
                if llm["error"] == "rate_limited":
                    reply = f"{p['honorific']}, AI free-tier limit hit ho gaya — thodi der mein retry karte hain. Local commands active hain!"
                elif llm["error"] == "invalid_key":
                    reply = f"{p['honorific']}, Gemini API key invalid lag rahi hai — Settings mein check kar lo."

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
        }

    def close_all(self) -> None:
        try:
            self.memory.close()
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
        if self.server.is_authorized_remote(ip, auth):
            return True
        self._send_json(401, {"ok": False, "error": "Unauthorized. Pair with PIN first."})
        return False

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
            gender = "girl" if str(body.get("user_gender", "boy")).lower() == "girl" else "boy"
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
            gender = "girl" if str(body.get("user_gender", "")).lower() == "girl" else "boy"
            self.server.cfg["user_gender"] = gender
            config.save_config(self.server.cfg)
            self.server.memory.update_profile(user_gender=gender)
            self._send_json(200, {"ok": True, "persona": self.server.active_persona()})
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
                cfg["gemini_api_key"] = body["gemini_api_key"].strip()
                self.server.last_ai_status = "gemini_ready" if cfg["gemini_api_key"] else "offline_rules"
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
                self._send_json(400, dl)
                return
            app_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
            script = ota.generate_swapper_script(dest, app_dir, "Jarvis.exe")
            will_restart = bool(getattr(sys, "frozen", False) and not self.server.dry_run)
            if will_restart:
                import subprocess

                subprocess.Popen(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            self._send_json(200, {"ok": True, "script_path": str(script), "will_restart": will_restart})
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
            self._send_json(200, {"ok": ok})
            return
        self._send_json(404, {"ok": False, "error": "Endpoint not found"})
