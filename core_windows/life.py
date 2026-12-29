"""Personal Life Management: Expenses/Budget, Habits/Streaks, Goals/Deadlines, Birthdays, Shopping, Audit Log."""

from __future__ import annotations

import datetime
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir


class LifeStore:
    """Thread-safe SQLite store for personal life management + security audit log."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else (get_data_dir() / "jarvis_life.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                note TEXT NOT NULL DEFAULT '',
                month TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS habits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                streak INTEGER NOT NULL DEFAULT 0,
                last_done_date TEXT NOT NULL DEFAULT '',
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                due_date TEXT NOT NULL DEFAULT '',
                progress INTEGER NOT NULL DEFAULT 0,
                done INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS birthdays (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                month_day TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS shopping (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT '',
                severity TEXT NOT NULL DEFAULT 'info',
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS agent_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow TEXT NOT NULL,
                params_json TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'queued',
                progress INTEGER NOT NULL DEFAULT 0,
                result_summary TEXT NOT NULL DEFAULT '',
                output_path TEXT NOT NULL DEFAULT '',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'web',
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS diary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_date TEXT NOT NULL,
                mood TEXT NOT NULL DEFAULT 'normal',
                text TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # --- Expenses ---
    def add_expense(self, amount: float, category: str = "general", note: str = "") -> dict[str, Any]:
        amt = round(float(amount), 2)
        if amt <= 0:
            raise ValueError("Amount must be positive")
        month = datetime.date.today().strftime("%Y-%m")
        cat = (category or "general").strip().lower()[:32]
        nt = (note or "").strip()[:160]
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO expenses(amount, category, note, month, created_at) VALUES(?, ?, ?, ?, ?)",
                (amt, cat, nt, month, time.time()),
            )
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM expenses WHERE id=?", (cur.lastrowid,)).fetchone())

    def list_expenses(self, month: str | None = None) -> list[dict[str, Any]]:
        m = month or datetime.date.today().strftime("%Y-%m")
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM expenses WHERE month=? ORDER BY id DESC LIMIT 100", (m,)
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_expense(self, exp_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM expenses WHERE id=?", (int(exp_id),))
            self._conn.commit()
            return cur.rowcount > 0

    def expense_summary(self, monthly_budget: float = 0.0, month: str | None = None) -> dict[str, Any]:
        m = month or datetime.date.today().strftime("%Y-%m")
        rows = self.list_expenses(m)
        total = round(sum(float(r["amount"]) for r in rows), 2)
        by_cat: dict[str, float] = {}
        for r in rows:
            by_cat[r["category"]] = round(by_cat.get(r["category"], 0.0) + float(r["amount"]), 2)
        pct = round((total / monthly_budget) * 100, 1) if monthly_budget > 0 else 0.0
        return {"month": m, "total": total, "count": len(rows), "by_category": by_cat, "budget": monthly_budget, "budget_pct": pct}

    # --- Habits ---
    def add_habit(self, name: str) -> dict[str, Any]:
        clean = (name or "").strip()[:80]
        if not clean:
            raise ValueError("Habit name required")
        with self._lock:
            self._conn.execute(
                "INSERT OR IGNORE INTO habits(name, streak, last_done_date, created_at) VALUES(?, 0, '', ?)",
                (clean, time.time()),
            )
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM habits WHERE name=?", (clean,)).fetchone())

    def mark_habit_done(self, habit_id: int) -> dict[str, Any] | None:
        today = datetime.date.today()
        today_s = today.isoformat()
        yest_s = (today - datetime.timedelta(days=1)).isoformat()
        with self._lock:
            row = self._conn.execute("SELECT * FROM habits WHERE id=?", (int(habit_id),)).fetchone()
            if not row:
                return None
            if row["last_done_date"] == today_s:
                return dict(row)
            new_streak = (row["streak"] + 1) if row["last_done_date"] == yest_s else 1
            self._conn.execute(
                "UPDATE habits SET streak=?, last_done_date=? WHERE id=?", (new_streak, today_s, int(habit_id))
            )
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM habits WHERE id=?", (int(habit_id),)).fetchone())

    def list_habits(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute("SELECT * FROM habits ORDER BY id DESC").fetchall()]

    def delete_habit(self, habit_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM habits WHERE id=?", (int(habit_id),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Goals / Deadlines ---
    def add_goal(self, title: str, due_date: str = "") -> dict[str, Any]:
        clean = (title or "").strip()[:140]
        if not clean:
            raise ValueError("Goal title required")
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO goals(title, due_date, progress, done, created_at) VALUES(?, ?, 0, 0, ?)",
                (clean, (due_date or "").strip()[:10], time.time()),
            )
            self._conn.commit()
            d = dict(self._conn.execute("SELECT * FROM goals WHERE id=?", (cur.lastrowid,)).fetchone())
            d["done"] = bool(d["done"])
            return d

    def list_goals(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM goals ORDER BY done ASC, due_date ASC, id DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["done"] = bool(d["done"])
                out.append(d)
            return out

    def toggle_goal(self, goal_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM goals WHERE id=?", (int(goal_id),)).fetchone()
            if not row:
                return None
            new_done = 0 if row["done"] else 1
            prog = 100 if new_done else row["progress"]
            self._conn.execute("UPDATE goals SET done=?, progress=? WHERE id=?", (new_done, prog, int(goal_id)))
            self._conn.commit()
            d = dict(self._conn.execute("SELECT * FROM goals WHERE id=?", (int(goal_id),)).fetchone())
            d["done"] = bool(d["done"])
            return d

    def delete_goal(self, goal_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM goals WHERE id=?", (int(goal_id),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Birthdays ---
    def add_birthday(self, name: str, month_day: str) -> dict[str, Any]:
        nm = (name or "").strip()[:80]
        md = (month_day or "").strip()[:5]  # MM-DD
        if not nm or len(md) != 5 or md[2] != "-":
            raise ValueError("Provide name and MM-DD date")
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO birthdays(name, month_day, created_at) VALUES(?, ?, ?)", (nm, md, time.time())
            )
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM birthdays WHERE id=?", (cur.lastrowid,)).fetchone())

    def list_birthdays(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute("SELECT * FROM birthdays ORDER BY month_day ASC").fetchall()]

    def delete_birthday(self, bid: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM birthdays WHERE id=?", (int(bid),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Shopping List ---
    def add_shopping(self, item: str) -> dict[str, Any]:
        clean = (item or "").strip()[:120]
        if not clean:
            raise ValueError("Item name required")
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO shopping(item, done, created_at) VALUES(?, 0, ?)", (clean, time.time())
            )
            self._conn.commit()
            d = dict(self._conn.execute("SELECT * FROM shopping WHERE id=?", (cur.lastrowid,)).fetchone())
            d["done"] = bool(d["done"])
            return d

    def list_shopping(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM shopping ORDER BY done ASC, id DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["done"] = bool(d["done"])
                out.append(d)
            return out

    def toggle_shopping(self, item_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM shopping WHERE id=?", (int(item_id),)).fetchone()
            if not row:
                return None
            new_done = 0 if row["done"] else 1
            self._conn.execute("UPDATE shopping SET done=? WHERE id=?", (new_done, int(item_id)))
            self._conn.commit()
            d = dict(self._conn.execute("SELECT * FROM shopping WHERE id=?", (int(item_id),)).fetchone())
            d["done"] = bool(d["done"])
            return d

    def delete_shopping(self, item_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM shopping WHERE id=?", (int(item_id),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Audit Log ---
    def log_audit(self, event: str, detail: str = "", severity: str = "info") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO audit_log(event, detail, severity, created_at) VALUES(?, ?, ?, ?)",
                (str(event)[:64], str(detail)[:300], severity, time.time()),
            )
            self._conn.execute(
                "DELETE FROM audit_log WHERE id NOT IN (SELECT id FROM audit_log ORDER BY id DESC LIMIT 200)"
            )
            self._conn.commit()

    def list_audit(self, limit: int = 40) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (max(1, min(limit, 200)),)
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Search History ---
    def add_search(self, query: str, source: str = "web") -> None:
        clean = (query or "").strip()[:200]
        if not clean:
            return
        with self._lock:
            self._conn.execute(
                "INSERT INTO search_history(query, source, created_at) VALUES(?, ?, ?)",
                (clean, source[:32], time.time()),
            )
            self._conn.execute(
                "DELETE FROM search_history WHERE id NOT IN (SELECT id FROM search_history ORDER BY id DESC LIMIT 100)"
            )
            self._conn.commit()

    def list_searches(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(
                "SELECT * FROM search_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()]

    # --- Agent Tasks Persistence ---
    def create_agent_task(self, workflow: str, params_json: str = "{}") -> dict[str, Any]:
        now = time.time()
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO agent_tasks(workflow, params_json, status, progress, result_summary, output_path, created_at, updated_at) "
                "VALUES(?, ?, 'queued', 0, '', '', ?, ?)",
                (workflow, params_json, now, now),
            )
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM agent_tasks WHERE id=?", (cur.lastrowid,)).fetchone())

    def update_agent_task(self, task_id: int, **fields: Any) -> None:
        allowed = {"status", "progress", "result_summary", "output_path"}
        sets = []
        vals: list[Any] = []
        for k, v in fields.items():
            if k in allowed:
                sets.append(f"{k}=?")
                vals.append(v)
        if not sets:
            return
        sets.append("updated_at=?")
        vals.append(time.time())
        vals.append(int(task_id))
        with self._lock:
            self._conn.execute(f"UPDATE agent_tasks SET {', '.join(sets)} WHERE id=?", vals)
            self._conn.commit()

    def get_agent_task(self, task_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM agent_tasks WHERE id=?", (int(task_id),)).fetchone()
            return dict(row) if row else None

    def list_agent_tasks(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(
                "SELECT * FROM agent_tasks ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()]

    def export_expense_csv(self, out_path: Path, month: str | None = None) -> Path:
        rows = self.list_expenses(month)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        lines = ["id,month,category,amount,note"]
        for r in rows:
            safe_note = str(r["note"]).replace('"', '""')
            lines.append(f'{r["id"]},{r["month"]},{r["category"]},{r["amount"]},"{safe_note}"')
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path

    # --- Personal Diary / Journal & Weekly Productivity Report ---
    def add_diary(self, text: str, mood: str = "normal") -> dict[str, Any]:
        clean = (text or "").strip()[:1200]
        if not clean:
            raise ValueError("Diary entry cannot be empty")
        today_s = datetime.date.today().isoformat()
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO diary(entry_date, mood, text, created_at) VALUES(?, ?, ?, ?)",
                (today_s, mood[:16], clean, time.time()),
            )
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM diary WHERE id=?", (cur.lastrowid,)).fetchone())

    def list_diary(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(
                "SELECT * FROM diary ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()]

    def delete_diary(self, did: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM diary WHERE id=?", (int(did),))
            self._conn.commit()
            return cur.rowcount > 0

    def detect_schedule_conflicts(self) -> list[dict[str, Any]]:
        """Flag dates where 2+ pending goals collide on the same due_date."""
        by_date: dict[str, list[str]] = {}
        for g in self.list_goals():
            if not g["done"] and g.get("due_date"):
                by_date.setdefault(g["due_date"], []).append(g["title"])
        return [
            {"date": d, "goals": titles}
            for d, titles in sorted(by_date.items())
            if len(titles) >= 2
        ]

    def generate_weekly_report(self, monthly_budget: float = 0.0) -> dict[str, Any]:
        goals = self.list_goals()
        done_goals = sum(1 for g in goals if g["done"])
        habits = self.list_habits()
        top_streak = max((int(h["streak"]) for h in habits), default=0)
        exp = self.expense_summary(monthly_budget)
        conflicts = self.detect_schedule_conflicts()
        lines = [
            f"# Weekly Productivity Report ({datetime.date.today().isoformat()})",
            f"- **Goals Completed:** {done_goals} / {len(goals)}",
            f"- **Habits Tracked:** {len(habits)} (Best Streak: {top_streak}d)",
            f"- **Monthly Expenses:** ₹{exp['total']}" + (f" / ₹{monthly_budget} ({exp['budget_pct']}%)" if monthly_budget > 0 else ""),
            f"- **Diary Entries:** {len(self.list_diary(100))}",
            f"- **Schedule Conflicts:** {len(conflicts)}",
        ]
        out_dir = get_data_dir() / "reports"
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"weekly_report_{datetime.date.today().isoformat()}.md"
        out.write_text("\n".join(lines), encoding="utf-8")
        return {"ok": True, "path": str(out), "name": out.name, "summary": "\n".join(lines)}
