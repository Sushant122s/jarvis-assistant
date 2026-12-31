"""Local SQLite memory, style/slang learner, notes, todos, and paired device registry."""

from __future__ import annotations

import re
import shutil
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir

_STYLE_STOPWORDS = {
    "a", "an", "the", "is", "am", "are", "was", "were", "be", "to", "of", "in", "on", "at",
    "for", "and", "or", "but", "if", "so", "it", "this", "that", "my", "me", "you", "your",
    "we", "he", "she", "they", "them", "do", "does", "did", "can", "will", "just", "with",
    "ka", "ki", "ke", "ko", "se", "me", "mein", "par", "pe", "ne", "ek", "ye", "wo", "woh",
    "ho", "hi", "bhi", "to", "toh", "aur", "ya", "kya", "nahi", "nhi", "tha", "thi", "the",
    "hun", "hoon", "kar", "karo", "kr", "kro", "kuch", "ab", "phir", "koi",
}
_TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9']{1,20}")


class MemoryStore:
    """Thread-safe local SQLite store with corrupt-DB auto-recovery."""

    MAX_STYLE_TOKENS = 20
    MAX_TURNS = 200
    DEFAULT_TOKEN_TTL_SECONDS = 30 * 24 * 3600  # 30 days

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else (get_data_dir() / "jarvis_memory.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.recovered_from_corruption = False
        self._conn = self._open_and_init()

    def _open_and_init(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            # Trigger header read immediately to detect corrupted files
            conn.execute("PRAGMA quick_check(1)").fetchone()
            self._create_schema(conn)
            return conn
        except sqlite3.DatabaseError:
            try:
                conn.close()  # type: ignore[possibly-undefined]
            except Exception:
                pass
            if self.db_path.exists():
                backup = self.db_path.with_name(f"{self.db_path.name}.corrupt.{int(time.time())}")
                shutil.move(str(self.db_path), str(backup))
            self.recovered_from_corruption = True
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._create_schema(conn)
            return conn

    @staticmethod
    def _create_schema(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS profile (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS style_tokens (
                token TEXT PRIMARY KEY,
                count INTEGER NOT NULL DEFAULT 1,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE NOT NULL,
                value TEXT NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                text TEXT NOT NULL,
                mood TEXT NOT NULL DEFAULT 'normal',
                intent TEXT NOT NULL DEFAULT 'chat',
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS paired_devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                token_hash TEXT UNIQUE NOT NULL,
                created_at REAL NOT NULL,
                expires_at REAL
            );
            """
        )
        # Backward-compatible migration for pre-Phase-H DBs missing expires_at
        cols = {r[1] for r in conn.execute("PRAGMA table_info(paired_devices)").fetchall()}
        if "expires_at" not in cols:
            conn.execute("ALTER TABLE paired_devices ADD COLUMN expires_at REAL")
        conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # --- Profile ---
    def get_profile(self) -> dict[str, str]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM profile").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def update_profile(self, **fields: Any) -> dict[str, str]:
        with self._lock:
            for k, v in fields.items():
                if v is None:
                    continue
                self._conn.execute(
                    "INSERT INTO profile(key, value) VALUES(?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (str(k), str(v)),
                )
            self._conn.commit()
        return self.get_profile()

    # --- Style / Slang learning ---
    def learn_from_text(self, text: str) -> None:
        tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
        useful = [t for t in tokens if t not in _STYLE_STOPWORDS]
        if not useful:
            return
        now = time.time()
        with self._lock:
            for tok in useful[:15]:
                self._conn.execute(
                    "INSERT INTO style_tokens(token, count, updated_at) VALUES(?, 1, ?) "
                    "ON CONFLICT(token) DO UPDATE SET count = count + 1, updated_at = excluded.updated_at",
                    (tok, now),
                )
            # Keep only top MAX_STYLE_TOKENS rows to keep DB & prompts compact
            self._conn.execute(
                """
                DELETE FROM style_tokens WHERE token NOT IN (
                    SELECT token FROM style_tokens
                    ORDER BY count DESC, updated_at DESC
                    LIMIT ?
                )
                """,
                (self.MAX_STYLE_TOKENS,),
            )
            self._conn.commit()

    def get_style_snapshot(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT token, count FROM style_tokens ORDER BY count DESC, updated_at DESC LIMIT ?",
                (self.MAX_STYLE_TOKENS,),
            ).fetchall()
        return {
            "top_tokens": [r["token"] for r in rows],
            "counts": {r["token"]: r["count"] for r in rows},
        }

    # --- Facts ---
    def add_fact(self, key: str, value: str) -> dict[str, Any]:
        k = (key or "").strip()[:64]
        v = (value or "").strip()[:240]
        if not k or not v:
            raise ValueError("Fact key and value are required")
        now = time.time()
        with self._lock:
            self._conn.execute(
                "INSERT INTO facts(key, value, updated_at) VALUES(?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (k, v, now),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT id, key, value, updated_at FROM facts WHERE key = ?", (k,)
            ).fetchone()
            return dict(row)

    def list_facts(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, key, value, updated_at FROM facts ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def update_fact(self, fact_id: int, key: str, value: str) -> dict[str, Any] | None:
        k = (key or "").strip()[:64]
        v = (value or "").strip()[:240]
        if not k or not v:
            raise ValueError("Fact key and value are required")
        now = time.time()
        with self._lock:
            existing = self._conn.execute("SELECT id FROM facts WHERE id = ?", (int(fact_id),)).fetchone()
            if not existing:
                return None
            # Reject duplicate key belonging to another row cleanly
            dup = self._conn.execute("SELECT id FROM facts WHERE key = ? AND id != ?", (k, int(fact_id))).fetchone()
            if dup:
                raise ValueError(f"Fact key '{k}' already exists")
            self._conn.execute(
                "UPDATE facts SET key = ?, value = ?, updated_at = ? WHERE id = ?",
                (k, v, now, int(fact_id)),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT id, key, value, updated_at FROM facts WHERE id = ?", (int(fact_id),)
            ).fetchone()
            return dict(row) if row else None

    def delete_fact(self, fact_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM facts WHERE id = ?", (int(fact_id),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Conversation turns ---
    def add_turn(self, role: str, text: str, mood: str = "normal", intent: str = "chat") -> None:
        clean = (text or "").strip()
        if not clean:
            return
        with self._lock:
            self._conn.execute(
                "INSERT INTO turns(role, text, mood, intent, created_at) VALUES(?, ?, ?, ?, ?)",
                (role, clean[:1200], mood, intent, time.time()),
            )
            self._conn.execute(
                """
                DELETE FROM turns WHERE id NOT IN (
                    SELECT id FROM turns ORDER BY id DESC LIMIT ?
                )
                """,
                (self.MAX_TURNS,),
            )
            self._conn.commit()

    def clear_turns(self) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM turns")
            self._conn.commit()
            return cur.rowcount

    def recent_turns(self, limit: int = 12) -> list[dict[str, Any]]:
        cap = max(1, min(int(limit), self.MAX_TURNS))
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, role, text, mood, intent, created_at FROM turns ORDER BY id DESC LIMIT ?",
                (cap,),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    # --- Notes ---
    def add_note(self, text: str) -> dict[str, Any]:
        clean = (text or "").strip()[:500]
        if not clean:
            raise ValueError("Note text is required")
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO notes(text, created_at) VALUES(?, ?)", (clean, time.time())
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT id, text, created_at FROM notes WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def list_notes(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, text, created_at FROM notes ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_note(self, note_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM notes WHERE id = ?", (int(note_id),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Todos ---
    def add_todo(self, text: str) -> dict[str, Any]:
        clean = (text or "").strip()[:300]
        if not clean:
            raise ValueError("Todo text is required")
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO todos(text, done, created_at) VALUES(?, 0, ?)", (clean, time.time())
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT id, text, done, created_at FROM todos WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            d = dict(row)
            d["done"] = bool(d["done"])
            return d

    def list_todos(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, text, done, created_at FROM todos ORDER BY done ASC, id DESC"
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["done"] = bool(d["done"])
                out.append(d)
            return out

    def toggle_todo(self, todo_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id, text, done, created_at FROM todos WHERE id = ?", (int(todo_id),)
            ).fetchone()
            if not row:
                return None
            new_done = 0 if row["done"] else 1
            self._conn.execute("UPDATE todos SET done = ? WHERE id = ?", (new_done, int(todo_id)))
            self._conn.commit()
            return {"id": row["id"], "text": row["text"], "done": bool(new_done), "created_at": row["created_at"]}

    def delete_todo(self, todo_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM todos WHERE id = ?", (int(todo_id),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Paired devices (with TTL expiry & safe token rotation) ---
    def register_device(
        self,
        name: str,
        token_hash: str,
        ttl_seconds: float | None = DEFAULT_TOKEN_TTL_SECONDS,
    ) -> dict[str, Any]:
        clean_name = (name or "Android Device").strip()[:64]
        now = time.time()
        expires_at = (now + float(ttl_seconds)) if ttl_seconds is not None else None
        with self._lock:
            self._conn.execute(
                "INSERT INTO paired_devices(name, token_hash, created_at, expires_at) VALUES(?, ?, ?, ?) "
                "ON CONFLICT(token_hash) DO UPDATE SET name = excluded.name, expires_at = excluded.expires_at",
                (clean_name, token_hash, now, expires_at),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT id, name, created_at, expires_at FROM paired_devices WHERE token_hash = ?", (token_hash,)
            ).fetchone()
            return dict(row)

    def verify_device_token_hash(self, token_hash: str, *, now: float | None = None) -> dict[str, Any] | None:
        if not token_hash:
            return None
        cur = time.time() if now is None else now
        with self._lock:
            row = self._conn.execute(
                "SELECT id, name, created_at, expires_at FROM paired_devices WHERE token_hash = ?", (token_hash,)
            ).fetchone()
            if not row:
                return None
            exp = row["expires_at"]
            if exp is not None and float(exp) < cur:
                return None
            return dict(row)

    def rotate_device_token(
        self,
        device_id: int,
        new_token_hash: str,
        ttl_seconds: float | None = DEFAULT_TOKEN_TTL_SECONDS,
    ) -> dict[str, Any] | None:
        if not new_token_hash:
            return None
        now = time.time()
        expires_at = (now + float(ttl_seconds)) if ttl_seconds is not None else None
        with self._lock:
            cur = self._conn.execute(
                "UPDATE paired_devices SET token_hash = ?, expires_at = ? WHERE id = ?",
                (new_token_hash, expires_at, int(device_id)),
            )
            self._conn.commit()
            if cur.rowcount == 0:
                return None
            row = self._conn.execute(
                "SELECT id, name, created_at, expires_at FROM paired_devices WHERE id = ?",
                (int(device_id),),
            ).fetchone()
            return dict(row) if row else None

    def list_devices(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, name, created_at, expires_at FROM paired_devices ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def revoke_device(self, device_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM paired_devices WHERE id = ?", (int(device_id),))
            self._conn.commit()
            return cur.rowcount > 0

    # --- Summary, Export, Import, Wipe ---
    def build_compact_summary(self) -> str:
        parts: list[str] = []
        profile = self.get_profile()
        if profile.get("user_name"):
            parts.append(f"Name: {profile['user_name']}")
        facts = self.list_facts()[:15]
        if facts:
            parts.append("Facts: " + "; ".join(f"{f['key']}={f['value']}" for f in facts))
        style = self.get_style_snapshot()["top_tokens"][:12]
        if style:
            parts.append("User slang/style words: " + ", ".join(style))
        return "\n".join(parts)

    def export_all(self) -> dict[str, Any]:
        return {
            "profile": self.get_profile(),
            "style": self.get_style_snapshot()["counts"],
            "facts": [{"key": f["key"], "value": f["value"]} for f in self.list_facts()],
            "notes": [{"text": n["text"]} for n in self.list_notes()],
            "todos": [{"text": t["text"], "done": t["done"]} for t in self.list_todos()],
        }

    def import_all(self, payload: dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("Invalid memory backup format")
        if isinstance(payload.get("profile"), dict):
            self.update_profile(**payload["profile"])
        for f in payload.get("facts", []):
            if isinstance(f, dict) and f.get("key") and f.get("value"):
                self.add_fact(str(f["key"]), str(f["value"]))
        for n in payload.get("notes", []):
            if isinstance(n, dict) and n.get("text"):
                self.add_note(str(n["text"]))
        for t in payload.get("todos", []):
            if isinstance(t, dict) and t.get("text"):
                created = self.add_todo(str(t["text"]))
                if t.get("done"):
                    self.toggle_todo(created["id"])

    def merge_sync_payload(self, incoming: dict[str, Any]) -> dict[str, Any]:
        """Conflict-safe two-way merge for notes, todos, facts, and style tokens.

        - Notes deduped by normalized lowercase text.
        - Todos deduped by normalized text; done=True wins if completed on either device.
        - Facts upserted by key.
        - Returns canonical merged snapshot for the caller to mirror back.
        """
        if not isinstance(incoming, dict):
            return self.export_all()

        # Notes
        existing_notes = {n["text"].strip().lower() for n in self.list_notes()}
        for item in incoming.get("notes", []):
            txt = str(item.get("text", "") if isinstance(item, dict) else "").strip()
            if txt and txt.lower() not in existing_notes:
                self.add_note(txt)
                existing_notes.add(txt.lower())

        # Todos
        existing_todos = {t["text"].strip().lower(): t for t in self.list_todos()}
        for item in incoming.get("todos", []):
            if not isinstance(item, dict):
                continue
            txt = str(item.get("text", "")).strip()
            if not txt:
                continue
            key = txt.lower()
            done = bool(item.get("done", False))
            if key not in existing_todos:
                created = self.add_todo(txt)
                if done:
                    self.toggle_todo(created["id"])
                existing_todos[key] = created
            elif done and not existing_todos[key]["done"]:
                self.toggle_todo(existing_todos[key]["id"])

        # Facts
        for item in incoming.get("facts", []):
            if isinstance(item, dict) and item.get("key") and item.get("value"):
                self.add_fact(str(item["key"]), str(item["value"]))

        # Style tokens
        style = incoming.get("style", {})
        tokens = style.get("top_tokens", []) if isinstance(style, dict) else []
        if isinstance(tokens, list) and tokens:
            self.learn_from_text(" ".join(str(t) for t in tokens[:15]))

        return self.export_all()

    def wipe_user_memory(self) -> None:
        """Delete user memories/notes/todos/history while keeping paired device tokens intact."""
        with self._lock:
            self._conn.executescript(
                """
                DELETE FROM style_tokens;
                DELETE FROM facts;
                DELETE FROM turns;
                DELETE FROM notes;
                DELETE FROM todos;
                """
            )
            self._conn.commit()
