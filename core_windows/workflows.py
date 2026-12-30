"""User-defined custom automation workflow builder (SQLite-backed, allowlisted safe actions only)."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from core_windows import actions_win
from core_windows.config import get_data_dir

_SAFE_WORKFLOW_ACTIONS = {
    "open_app", "open_url", "volume_change", "volume_mute", "media_control",
    "system_stats", "screenshot", "set_timer", "get_weather", "get_news",
    "add_note", "add_todo", "clipboard_get",
}


class WorkflowStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else (get_data_dir() / "jarvis_workflows.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS routines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                trigger_phrase TEXT NOT NULL UNIQUE,
                steps_json TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass

    def add_routine(self, name: str, trigger_phrase: str, steps: list[dict[str, Any]]) -> dict[str, Any]:
        clean_name = (name or "").strip()[:60]
        clean_trig = (trigger_phrase or "").strip().lower()[:80]
        if not clean_name or not clean_trig:
            raise ValueError("Name and trigger phrase are required.")
        valid_steps: list[dict[str, Any]] = []
        for s in (steps or [])[:8]:
            act = str(s.get("name", "")).strip()
            if act not in _SAFE_WORKFLOW_ACTIONS:
                raise ValueError(f"Step action '{act}' is not allowed in routines.")
            valid_steps.append({"name": act, "args": s.get("args") if isinstance(s.get("args"), dict) else {}})
        if not valid_steps:
            raise ValueError("Add at least one safe action step.")
        cur = self.conn.execute(
            "INSERT INTO routines (name, trigger_phrase, steps_json, created_at) VALUES (?, ?, ?, ?)",
            (clean_name, clean_trig, json.dumps(valid_steps), time.time()),
        )
        self.conn.commit()
        return {"id": cur.lastrowid, "name": clean_name, "trigger_phrase": clean_trig, "steps": valid_steps}

    def list_routines(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT id, name, trigger_phrase, steps_json, created_at FROM routines ORDER BY id DESC").fetchall()
        out = []
        for r in rows:
            out.append({
                "id": r["id"],
                "name": r["name"],
                "trigger_phrase": r["trigger_phrase"],
                "steps": json.loads(r["steps_json"]),
                "created_at": r["created_at"],
            })
        return out

    def delete_routine(self, rid: int) -> bool:
        cur = self.conn.execute("DELETE FROM routines WHERE id = ?", (int(rid),))
        self.conn.commit()
        return cur.rowcount > 0

    def match_trigger(self, user_text: str) -> dict[str, Any] | None:
        low = (user_text or "").strip().lower()
        if not low:
            return None
        for r in self.list_routines():
            if r["trigger_phrase"] in low:
                return r
        return None

    def execute_routine(self, routine: dict[str, Any], memory: Any, city: str, dry_run: bool = False) -> dict[str, Any]:
        results = []
        for step in routine.get("steps", []):
            res = actions_win.execute_action(
                step["name"], step.get("args", {}), confirmed=False, memory=memory, default_city=city, dry_run=dry_run
            )
            results.append({"action": step["name"], "ok": res.get("ok"), "summary": res.get("summary")})
        summary = f"Routine '{routine['name']}' done ({len(results)} step(s)): " + "; ".join(
            str(x["summary"]) for x in results
        )
        return {"ok": all(x["ok"] for x in results), "routine": routine["name"], "results": results, "summary": summary}
