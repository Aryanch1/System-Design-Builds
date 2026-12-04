"""Job Queue — a persistent background job queue backed by SQLite.

Jobs have a name and a JSON payload. A worker claims the oldest queued job,
runs the handler registered for its name, and records the outcome:

    queued -> running -> done
                      -> queued   (retry, after a backoff delay)
                      -> failed   (retries exhausted)

State lives in SQLite, so jobs survive a restart and a second worker can
pick up where the first one stopped.

CLI:
    python cli.py enqueue send_email '{"to": "a@b.com"}'
    python cli.py work
    python cli.py list
"""

import json
import sqlite3
import time
import uuid
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id         TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    payload    TEXT NOT NULL,
    state      TEXT NOT NULL DEFAULT 'queued',
    attempts   INTEGER NOT NULL DEFAULT 0,
    max_retries INTEGER NOT NULL DEFAULT 3,
    last_error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

STATES = ("queued", "running", "done", "failed")


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JobQueue:
    def __init__(self, db_path="jobs.db", base_delay=0.05, sleep=time.sleep):
        self.db_path = db_path
        self.base_delay = base_delay
        self._sleep = sleep
        self.handlers = {}
        conn = self._connect()
        try:
            conn.execute(SCHEMA)
            conn.commit()
        finally:
            conn.close()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # -- producers ---------------------------------------------------------
    def register(self, name, handler):
        self.handlers[name] = handler

    def enqueue(self, name, payload=None, max_retries=3):
        job_id = uuid.uuid4().hex[:12]
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO jobs (id, name, payload, state, attempts, max_retries,"
                " created_at, updated_at) VALUES (?, ?, ?, 'queued', 0, ?, ?, ?)",
                (job_id, name, json.dumps(payload or {}), max_retries, _now(), _now()),
            )
            conn.commit()
        finally:
            conn.close()
        return job_id

    # -- inspection --------------------------------------------------------
    def get(self, job_id):
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        finally:
            conn.close()
        return self._row_to_dict(row) if row else None

    def list_jobs(self, state=None):
        conn = self._connect()
        try:
            if state:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE state = ? ORDER BY created_at, rowid",
                    (state,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at, rowid"
                ).fetchall()
        finally:
            conn.close()
        return [self._row_to_dict(r) for r in rows]

    @staticmethod
    def _row_to_dict(row):
        job = dict(row)
        job["payload"] = json.loads(job["payload"])
        return job

    # -- worker ------------------------------------------------------------
    def _set_state(self, job_id, state, error=None, bump_attempt=False):
        conn = self._connect()
        try:
            if bump_attempt:
                conn.execute(
                    "UPDATE jobs SET state = ?, last_error = ?, updated_at = ?,"
                    " attempts = attempts + 1 WHERE id = ?",
                    (state, error, _now(), job_id),
                )
            else:
                conn.execute(
                    "UPDATE jobs SET state = ?, last_error = ?, updated_at = ?"
                    " WHERE id = ?",
                    (state, error, _now(), job_id),
                )
            conn.commit()
        finally:
            conn.close()

    def _claim_next(self):
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM jobs WHERE state = 'queued'"
                " ORDER BY created_at, rowid LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            conn.execute(
                "UPDATE jobs SET state = 'running', updated_at = ? WHERE id = ?",
                (_now(), row["id"]),
            )
            conn.commit()
            return self._row_to_dict(row)
        finally:
            conn.close()

    def work_once(self):
        """Process a single job (with its retries). Returns False if idle."""
        job = self._claim_next()
        if job is None:
            return False
        handler = self.handlers.get(job["name"])
        while True:
            try:
                if handler is None:
                    raise KeyError(f"no handler registered for {job['name']!r}")
                handler(job["payload"])
                self._set_state(job["id"], "done", bump_attempt=True)
                return True
            except Exception as exc:  # noqa: BLE001 - a job failure is data, not a crash
                job = self.get(job["id"])
                attempts = job["attempts"] + 1
                if attempts > job["max_retries"]:
                    self._set_state(job["id"], "failed", error=str(exc), bump_attempt=True)
                    return True
                self._set_state(job["id"], "running", error=str(exc), bump_attempt=True)
                self._sleep(self.base_delay * (2 ** (attempts - 1)))
                job = self.get(job["id"])

    def work_all(self):
        """Process jobs until the queue is empty. Returns jobs handled."""
        handled = 0
        while self.work_once():
            handled += 1
        return handled
