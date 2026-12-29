"""Real Telegram Bot remote bridge (pure stdlib urllib long-polling, strict chat_id allowlist)."""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from typing import Any, Callable


class TelegramBotBridge:
    """Polls Telegram Bot API and routes messages strictly from authorized chat_id."""

    def __init__(self, handler: Callable[[str], str]) -> None:
        self._handler = handler
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._token = ""
        self._allowed_chat_id = ""
        self._offset = 0
        self.running = False
        self.last_error = ""

    def start(self, bot_token: str, allowed_chat_id: str) -> dict[str, Any]:
        tok = (bot_token or "").strip()
        cid = (allowed_chat_id or "").strip()
        if not tok or not cid:
            return {"ok": False, "error": "Bot token and allowed Chat ID are required."}
        self.stop()
        self._token = tok
        self._allowed_chat_id = cid
        self._stop.clear()
        self.last_error = ""
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()
        self.running = True
        return {"ok": True, "running": True}

    def stop(self) -> None:
        self._stop.set()
        self.running = False

    def send_message(self, text: str) -> bool:
        if not self._token or not self._allowed_chat_id:
            return False
        try:
            url = f"https://api.telegram.org/bot{self._token}/sendMessage"
            data = json.dumps({"chat_id": self._allowed_chat_id, "text": (text or "")[:3800]}).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=8) as r:
                return 200 <= r.status < 300
        except Exception as exc:
            self.last_error = str(exc)[:120]
            return False

    def _poll_loop(self) -> None:
        while not self._stop.is_set():
            try:
                url = f"https://api.telegram.org/bot{self._token}/getUpdates?timeout=20&offset={self._offset}"
                with urllib.request.urlopen(url, timeout=28) as r:
                    data = json.loads(r.read().decode("utf-8"))
                for upd in data.get("result", []):
                    self._offset = int(upd["update_id"]) + 1
                    msg = upd.get("message") or {}
                    chat_id = str(msg.get("chat", {}).get("id", ""))
                    text = str(msg.get("text", "")).strip()
                    if not text:
                        continue
                    if chat_id != self._allowed_chat_id:
                        continue  # Strict authorization: silently ignore unknown users
                    reply = self._handler(text)
                    self.send_message(reply)
            except Exception as exc:
                self.last_error = str(exc)[:120]
                time.sleep(3)
        self.running = False
