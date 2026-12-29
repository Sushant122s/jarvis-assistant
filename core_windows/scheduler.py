"""Persistent lightweight SQLite Scheduler (daily briefings, website uptime checks, recurring reminders)."""

from __future__ import annotations

import datetime
import sqlite3
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

from core_windows.config import get_data_dir


class TaskScheduler:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else (get_data_dir() / "jarvis_schedule.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                label TEXT NOT NULL,
                target TEXT NOT NULL DEFAULT '',
                interval_minutes INTEGER NOT NULL DEFAULT 60,
                enabled INTEGER NOT NULL DEFAULT 1,
                last_run_at REAL NOT NULL DEFAULT 0,
                last_status TEXT NOT NULL DEFAULT ''
            );
            """
        )
        self._conn.commit()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def close(self) -> None:
        self._stop.set()
        with self._lock:
            self._conn.close()

    def add(self, kind: str, label: str, target: str = "", interval_minutes: int = 60) -> dict[str, Any]:
        k = (kind or "reminder").strip().lower()
        if k not in ("reminder", "ping_url", "briefing"):
            raise ValueError("kind must be reminder, ping_url, or briefing")
        mins = max(5, min(10080, int(interval_minutes)))
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO schedules(kind, label, target, interval_minutes, enabled) VALUES(?, ?, ?, ?, 1)",
                (k, (label or k)[:100], (target or "")[:300], mins),
            )
            self._conn.commit()
            d = dict(self._conn.execute("SELECT * FROM schedules WHERE id=?", (cur.lastrowid,)).fetchone())
            d["enabled"] = bool(d["enabled"])
            return d

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM schedules ORDER BY id DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["enabled"] = bool(d["enabled"])
                out.append(d)
            return out

    def delete(self, sid: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM schedules WHERE id=?", (int(sid),))
            self._conn.commit()
            return cur.rowcount > 0

    def tick_once(self, on_event: Callable[[str, str], None] | None = None) -> list[dict[str, Any]]:
        now = time.time()
        fired: list[dict[str, Any]] = []
        for s in self.list_all():
            if not s["enabled"]:
                continue
            if now - float(s["last_run_at"]) < s["interval_minutes"] * 60:
                continue
            status = "ok"
            if s["kind"] == "ping_url" and s["target"].startswith(("http://", "https://")):
                try:
                    req = urllib.request.Request(s["target"], headers={"User-Agent": "JarvisMonitor/1.0"})
                    with urllib.request.urlopen(req, timeout=6) as r:
                        status = f"HTTP {r.status}"
                except Exception as exc:
                    status = f"DOWN ({str(exc)[:40]})"
            elif s["kind"] == "reminder":
                status = f"Reminder due @ {datetime.datetime.now().strftime('%H:%M')}"
            elif s["kind"] == "briefing":
                status = f"Briefing ready @ {datetime.datetime.now().strftime('%H:%M')}"
            with self._lock:
                self._conn.execute(
                    "UPDATE schedules SET last_run_at=?, last_status=? WHERE id=?", (now, status, s["id"])
                )
                self._conn.commit()
            fired.append({"id": s["id"], "label": s["label"], "status": status})
            if on_event:
                try:
                    on_event(s["label"], status)
                except Exception:
                    pass
        return fired

    def start_background(self, on_event: Callable[[str, str], None] | None = None) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()

        def _loop() -> None:
            while not self._stop.is_set():
                try:
                    self.tick_once(on_event)
                except Exception:
                    pass
                self._stop.wait(60)

        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()
