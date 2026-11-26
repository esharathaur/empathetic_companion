"""SQLite conversation and message persistence."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import uuid

from .config import INITIAL_GREETING


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ConversationStore:
    """Thread-safe SQLite store for companion conversations."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );
                """
            )

    def create_conversation(self, title: str = "New Check-In") -> dict:
        conv_id = uuid.uuid4().hex[:12]
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conv_id, title, now, now),
            )
            msg_id = uuid.uuid4().hex[:12]
            greeting_meta = {"emotion": "neutral", "safety_category": "greeting"}
            conn.execute(
                "INSERT INTO messages (id, conversation_id, role, content, metadata_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (msg_id, conv_id, "assistant", INITIAL_GREETING, json.dumps(greeting_meta), now),
            )
        return self.get_conversation(conv_id)  # type: ignore[return-value]

    def list_conversations(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_conversation(self, conv_id: str) -> dict | None:
        with self._connect() as conn:
            conv = conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
                (conv_id,),
            ).fetchone()
            if conv is None:
                return None
            msgs = conn.execute(
                "SELECT id, role, content, metadata_json, created_at "
                "FROM messages WHERE conversation_id = ? ORDER BY rowid ASC",
                (conv_id,),
            ).fetchall()
            result = dict(conv)
            result["messages"] = [
                {
                    "id": row["id"],
                    "role": row["role"],
                    "content": row["content"],
                    "metadata": json.loads(row["metadata_json"] or "{}"),
                    "created_at": row["created_at"],
                }
                for row in msgs
            ]
            return result

    def add_message(self, conv_id: str, role: str, content: str, metadata: dict | None = None) -> dict:
        msg_id = uuid.uuid4().hex[:12]
        now = _utc_now()
        meta_json = json.dumps(metadata or {})
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO messages (id, conversation_id, role, content, metadata_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (msg_id, conv_id, role, content, meta_json, now),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conv_id),
            )
        return {
            "id": msg_id,
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": now,
        }

    def update_title_if_default(self, conv_id: str, first_user_message: str) -> None:
        snippet = " ".join(first_user_message.strip().split())
        if not snippet:
            return
        title = snippet[:44] + ("..." if len(snippet) > 44 else "")
        with self._connect() as conn:
            conn.execute(
                "UPDATE conversations SET title = ? WHERE id = ? AND title = 'New Check-In'",
                (title, conv_id),
            )

    def delete_conversation(self, conv_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
            return cursor.rowcount > 0
