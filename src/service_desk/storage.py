"""SQLite persistence for runs, events, approvals, and mock tickets."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


class SQLiteStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _init_schema(self) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.executescript(
                    """
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    user_text TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    final_text TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    pending_action_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                    sequence INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(run_id, sequence)
                );
                CREATE TABLE IF NOT EXISTS tickets (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    idempotency_key TEXT NOT NULL UNIQUE,
                    category TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS approvals (
                    idempotency_key TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    action TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    approved_at TEXT NOT NULL
                );
                    """
                )

    def create_run(
        self,
        *,
        run_id: str,
        user_text: str,
        mode: str,
        status: str,
        final_text: str,
        citations: list[str],
        pending_action: dict[str, Any] | None,
        events: list[dict[str, Any]],
    ) -> None:
        timestamp = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                INSERT INTO runs(
                    id, user_text, mode, status, final_text, citations_json,
                    pending_action_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        user_text,
                        mode,
                        status,
                        final_text,
                        _json(citations),
                        _json(pending_action) if pending_action else None,
                        timestamp,
                        timestamp,
                    ),
                )
                for sequence, event in enumerate(events):
                    connection.execute(
                        """
                    INSERT INTO events(run_id, sequence, kind, data_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                        """,
                        (run_id, sequence, event["kind"], _json(event["data"]), timestamp),
                    )

    def append_events(self, run_id: str, events: list[dict[str, Any]]) -> None:
        if not events:
            return
        timestamp = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                row = connection.execute(
                    "SELECT COALESCE(MAX(sequence), -1) AS last_sequence "
                    "FROM events WHERE run_id = ?",
                    (run_id,),
                ).fetchone()
                sequence = int(row["last_sequence"]) + 1
                for event in events:
                    connection.execute(
                        """
                    INSERT INTO events(run_id, sequence, kind, data_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                        """,
                        (run_id, sequence, event["kind"], _json(event["data"]), timestamp),
                    )
                    sequence += 1
                connection.execute(
                    "UPDATE runs SET updated_at = ? WHERE id = ?",
                    (timestamp, run_id),
                )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                return None
            events = connection.execute(
                "SELECT sequence, kind, data_json, created_at FROM events "
                "WHERE run_id = ? ORDER BY sequence",
                (run_id,),
            ).fetchall()
            ticket = connection.execute(
                "SELECT id, idempotency_key, category, summary, reason, status, created_at "
                "FROM tickets WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        return {
            "id": row["id"],
            "user_text": row["user_text"],
            "mode": row["mode"],
            "status": row["status"],
            "final_text": row["final_text"],
            "citations": json.loads(row["citations_json"]),
            "pending_action": (
                json.loads(row["pending_action_json"])
                if row["pending_action_json"] is not None
                else None
            ),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "events": [
                {
                    "sequence": event["sequence"],
                    "kind": event["kind"],
                    "data": json.loads(event["data_json"]),
                    "created_at": event["created_at"],
                }
                for event in events
            ],
            "ticket": dict(ticket) if ticket else None,
        }

    def create_ticket_idempotent(
        self,
        *,
        run_id: str,
        idempotency_key: str,
        category: str,
        summary: str,
        reason: str,
    ) -> dict[str, Any]:
        timestamp = utc_now()
        ticket_id = "ticket_" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM tickets WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                connection.commit()
                return {**dict(existing), "created": False}

            connection.execute(
                """
                INSERT INTO tickets(
                    id, run_id, idempotency_key, category, summary, reason, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'mock_created', ?)
                """,
                (ticket_id, run_id, idempotency_key, category, summary, reason, timestamp),
            )
            result = {
                "id": ticket_id,
                "run_id": run_id,
                "idempotency_key": idempotency_key,
                "category": category,
                "summary": summary,
                "reason": reason,
                "status": "mock_created",
                "created_at": timestamp,
                "created": True,
            }
            connection.execute(
                """
                INSERT INTO approvals(idempotency_key, run_id, action, result_json, approved_at)
                VALUES (?, ?, 'create_mock_ticket', ?, ?)
                """,
                (idempotency_key, run_id, _json(result), timestamp),
            )
            connection.execute(
                """
                UPDATE runs
                SET status = 'approved', pending_action_json = NULL, updated_at = ?
                WHERE id = ?
                """,
                (timestamp, run_id),
            )
            connection.commit()
            return result
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
