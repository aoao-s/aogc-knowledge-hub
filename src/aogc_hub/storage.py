"""SQLite 持久化层；知识、记忆、会话和运行轨迹共享同一事务边界。"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .models import DocumentRecord, MemoryRecord, MessageRecord


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, database: Path) -> None:
        self.database = database
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self.connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    source TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    vector_json TEXT NOT NULL,
                    UNIQUE(document_id, ordinal)
                );
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    steps_json TEXT NOT NULL,
                    review_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
                CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);
                CREATE INDEX IF NOT EXISTS idx_runs_session ON runs(session_id, id);
                """
            )

    def add_document(
        self,
        title: str,
        source: str,
        content: str,
        chunks: list[tuple[int, str, dict[str, float]]],
    ) -> int:
        with self.connection() as connection:
            cursor = connection.execute(
                "INSERT INTO documents(title, source, content, created_at) VALUES (?, ?, ?, ?)",
                (title, source, content, utc_now()),
            )
            document_id = int(cursor.lastrowid)
            connection.executemany(
                "INSERT INTO chunks(document_id, ordinal, text, vector_json) VALUES (?, ?, ?, ?)",
                [
                    (document_id, ordinal, text, json.dumps(vector, ensure_ascii=False))
                    for ordinal, text, vector in chunks
                ],
            )
            return document_id

    def list_documents(self) -> list[DocumentRecord]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT d.*, COUNT(c.id) AS chunk_count
                FROM documents d LEFT JOIN chunks c ON c.document_id = d.id
                GROUP BY d.id ORDER BY d.id DESC
                """
            ).fetchall()
        return [
            DocumentRecord(
                id=row["id"], title=row["title"], source=row["source"],
                content=row["content"], created_at=row["created_at"], chunks=row["chunk_count"]
            )
            for row in rows
        ]

    def get_document(self, document_id: int) -> DocumentRecord | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        if row is None:
            return None
        return DocumentRecord(
            id=row["id"], title=row["title"], source=row["source"],
            content=row["content"], created_at=row["created_at"]
        )

    def delete_document(self, document_id: int) -> bool:
        with self.connection() as connection:
            cursor = connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            return cursor.rowcount > 0

    def list_chunks(self) -> list[tuple[sqlite3.Row, dict[str, float]]]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT c.*, d.title AS document_title, d.source
                FROM chunks c JOIN documents d ON d.id = c.document_id
                ORDER BY c.id
                """
            ).fetchall()
        return [(row, json.loads(row["vector_json"])) for row in rows]

    def add_memory(self, content: str, kind: str) -> int:
        with self.connection() as connection:
            cursor = connection.execute(
                "INSERT INTO memories(content, kind, created_at) VALUES (?, ?, ?)",
                (content, kind, utc_now()),
            )
            return int(cursor.lastrowid)

    def list_memories(self) -> list[MemoryRecord]:
        with self.connection() as connection:
            rows = connection.execute("SELECT * FROM memories ORDER BY id DESC").fetchall()
        return [MemoryRecord(row["id"], row["content"], row["kind"], row["created_at"]) for row in rows]

    def delete_memory(self, memory_id: int) -> bool:
        with self.connection() as connection:
            cursor = connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cursor.rowcount > 0

    def ensure_session(self, title: str, session_id: str | None = None) -> str:
        session_id = session_id or uuid.uuid4().hex
        with self.connection() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO sessions(id, title, created_at) VALUES (?, ?, ?)",
                (session_id, title[:60], utc_now()),
            )
        return session_id

    def add_message(self, session_id: str, role: str, content: str) -> None:
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO messages(session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (session_id, role, content, utc_now()),
            )

    def recent_messages(self, session_id: str, limit: int) -> list[MessageRecord]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM (
                    SELECT * FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?
                ) ORDER BY id ASC
                """,
                (session_id, limit),
            ).fetchall()
        return [MessageRecord(row["session_id"], row["role"], row["content"], row["created_at"]) for row in rows]

    def save_run(
        self,
        session_id: str,
        question: str,
        answer: str,
        citations: list[dict[str, Any]],
        steps: list[dict[str, Any]],
        review: dict[str, Any],
    ) -> int:
        with self.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO runs(session_id, question, answer, citations_json, steps_json, review_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id, question, answer,
                    json.dumps(citations, ensure_ascii=False),
                    json.dumps(steps, ensure_ascii=False),
                    json.dumps(review, ensure_ascii=False), utc_now(),
                ),
            )
            return int(cursor.lastrowid)

    def list_runs(self, limit: int = 12) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {
                "id": row["id"], "session_id": row["session_id"], "question": row["question"],
                "answer": row["answer"], "citations": json.loads(row["citations_json"]),
                "steps": json.loads(row["steps_json"]), "review": json.loads(row["review_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def stats(self) -> dict[str, int]:
        with self.connection() as connection:
            return {
                table: int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                for table in ("documents", "chunks", "memories", "sessions", "runs")
            }
