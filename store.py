"""SQLite persistence: agents, tasks, reviews, the reputation ledger, audit log.

One file, no server, no ORM. Everything the system knows lives here so the
audit log and the reputation history cannot drift apart.
"""

from __future__ import annotations

import json
import sqlite3
import time
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
    agent_id        TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    owner           TEXT NOT NULL,
    capabilities    TEXT NOT NULL,
    allowed_actions TEXT NOT NULL,
    reputation      REAL NOT NULL,
    created_at      REAL NOT NULL,
    guaranteed_by   TEXT,
    bond            REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id    TEXT PRIMARY KEY,
    question   TEXT NOT NULL,
    required   TEXT NOT NULL,
    status     TEXT NOT NULL,
    result     TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    review_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    reviewer_id TEXT NOT NULL,
    subject_id  TEXT NOT NULL,
    task_id     TEXT NOT NULL,
    rating      REAL NOT NULL,
    weight      REAL NOT NULL,
    counted     INTEGER NOT NULL,
    reason      TEXT NOT NULL,
    ts          REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       REAL NOT NULL,
    agent_id TEXT NOT NULL,
    delta    REAL NOT NULL,
    reason   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       REAL NOT NULL,
    kind     TEXT NOT NULL,
    from_id  TEXT,
    to_id    TEXT,
    task_id  TEXT,
    code     TEXT,
    detail   TEXT
);
"""


class Store:
    def __init__(self, path: str = "vouch.db") -> None:
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---------------- agents ----------------

    def add_agent(
        self,
        agent_id: str,
        name: str,
        owner: str,
        capabilities: Iterable[str],
        allowed_actions: Iterable[str],
        reputation: float = 50.0,
        guaranteed_by: str | None = None,
    ) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO agents (agent_id, name, owner, capabilities,"
            " allowed_actions, reputation, created_at, guaranteed_by, bond)"
            " VALUES (?,?,?,?,?,?,?,?,0)",
            (
                agent_id,
                name,
                owner,
                json.dumps(sorted(capabilities)),
                json.dumps(sorted(allowed_actions)),
                reputation,
                time.time(),
                guaranteed_by,
            ),
        )
        self.conn.commit()

    def agent(self, agent_id: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)
        ).fetchone()

    def agents(self) -> list[sqlite3.Row]:
        return list(
            self.conn.execute("SELECT * FROM agents ORDER BY reputation DESC")
        )

    def set_reputation(self, agent_id: str, value: float) -> None:
        self.conn.execute(
            "UPDATE agents SET reputation = ? WHERE agent_id = ?", (value, agent_id)
        )
        self.conn.commit()

    def set_bond(self, agent_id: str, bond: float, guaranteed_by: str | None) -> None:
        self.conn.execute(
            "UPDATE agents SET bond = ?, guaranteed_by = ? WHERE agent_id = ?",
            (bond, guaranteed_by, agent_id),
        )
        self.conn.commit()

    def verified_work_count(self, agent_id: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM ledger WHERE agent_id = ? AND reason = ?",
            (agent_id, "task_verified"),
        ).fetchone()
        return int(row["n"])

    # ---------------- tasks ----------------

    def add_task(self, task_id: str, question: str, required: Iterable[str]) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO tasks (task_id, question, required, status,"
            " result, created_at) VALUES (?,?,?,?,?,?)",
            (task_id, question, json.dumps(sorted(required)), "open", None, time.time()),
        )
        self.conn.commit()

    def set_task_status(self, task_id: str, status: str, result: Any = None) -> None:
        self.conn.execute(
            "UPDATE tasks SET status = ?, result = ? WHERE task_id = ?",
            (status, json.dumps(result) if result is not None else None, task_id),
        )
        self.conn.commit()

    def task(self, task_id: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()

    # ---------------- reviews ----------------

    def add_review(
        self,
        reviewer_id: str,
        subject_id: str,
        task_id: str,
        rating: float,
        weight: float,
        counted: bool,
        reason: str,
    ) -> None:
        self.conn.execute(
            "INSERT INTO reviews (reviewer_id, subject_id, task_id, rating, weight,"
            " counted, reason, ts) VALUES (?,?,?,?,?,?,?,?)",
            (
                reviewer_id,
                subject_id,
                task_id,
                rating,
                weight,
                1 if counted else 0,
                reason,
                time.time(),
            ),
        )
        self.conn.commit()

    def reviews_for(self, subject_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM reviews WHERE subject_id = ? ORDER BY ts", (subject_id,)
            )
        )

    # ---------------- ledger + audit ----------------

    def ledger_entry(self, agent_id: str, delta: float, reason: str) -> None:
        self.conn.execute(
            "INSERT INTO ledger (ts, agent_id, delta, reason) VALUES (?,?,?,?)",
            (time.time(), agent_id, delta, reason),
        )
        self.conn.commit()

    def ledger_for(self, agent_id: str) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM ledger WHERE agent_id = ? ORDER BY entry_id", (agent_id,)
            )
        )

    def audit(
        self,
        kind: str,
        *,
        from_id: str | None = None,
        to_id: str | None = None,
        task_id: str | None = None,
        code: str | None = None,
        detail: str | None = None,
    ) -> None:
        self.conn.execute(
            "INSERT INTO audit (ts, kind, from_id, to_id, task_id, code, detail)"
            " VALUES (?,?,?,?,?,?,?)",
            (time.time(), kind, from_id, to_id, task_id, code, detail),
        )
        self.conn.commit()

    def audit_log(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM audit ORDER BY entry_id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
