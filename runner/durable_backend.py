"""A local job store shared by the runner and an independent, trusted worker."""

import json
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from .recovery import BackendError, JobStatus, connect, json_text


class DurableBackend:
    database = "jobs.sqlite3"

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.path = self.root / self.database
        try:
            with closing(self._connect(read_only=True)) as db:
                self.identity = db.execute("SELECT identity FROM backend").fetchone()[0]
        except (sqlite3.Error, TypeError) as error:
            raise BackendError(f"cannot open durable job store: {error}") from error

    @classmethod
    def create(cls, root: Path):
        root.mkdir(parents=True, exist_ok=True)
        path = root / cls.database
        with path.open("xb"):
            pass
        with closing(connect(path)) as db, db:
            db.executescript("""
                CREATE TABLE backend (identity TEXT PRIMARY KEY);
                CREATE TABLE jobs (
                    run_id TEXT PRIMARY KEY,
                    assignment_json TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'accepted',
                    accepted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    starts INTEGER NOT NULL DEFAULT 0 CHECK (starts IN (0, 1)),
                    started_at TEXT,
                    finished_at TEXT,
                    result_json TEXT
                );
            """)
            db.execute("INSERT INTO backend VALUES (?)", (str(uuid.uuid4()),))
        return cls(root)

    def _connect(self, *, read_only=False):
        # Opening this store cannot silently create a replacement.
        mode = "ro" if read_only else "rw"
        db = sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True, timeout=2)
        try:
            db.row_factory = sqlite3.Row
            if not read_only:
                db.execute("PRAGMA synchronous=FULL")
            expected = getattr(self, "identity", None)
            if expected is not None:
                saved = db.execute("SELECT identity FROM backend").fetchone()
                if saved is None or saved[0] != expected:
                    raise BackendError("durable job store identity changed")
        except BaseException:
            db.close()
            raise
        return db

    @staticmethod
    def _status(row):
        return JobStatus(row["state"], json.loads(row["result_json"]) if row["result_json"] else None)

    def lookup(self, run_id):
        try:
            with closing(self._connect(read_only=True)) as db:
                row = db.execute("SELECT * FROM jobs WHERE run_id = ?", (run_id,)).fetchone()
        except (sqlite3.Error, OSError) as error:
            raise BackendError(f"job lookup failed: {error}") from error
        return self._status(row) if row is not None else None

    def accept(self, run_id, assignment):
        if str(uuid.UUID(run_id)) != run_id:
            raise ValueError("run ID must be a canonical UUID")
        spec = json_text(assignment)
        try:
            with closing(self._connect()) as db, db:
                db.execute("""
                    INSERT INTO jobs (run_id, assignment_json)
                    VALUES (?, ?) ON CONFLICT (run_id) DO NOTHING
                """, (run_id, spec))
                row = db.execute("SELECT * FROM jobs WHERE run_id = ?", (run_id,)).fetchone()
                if row["assignment_json"] != spec:
                    raise BackendError("job ID already accepted for a different assignment")
                return self._status(row)
        except sqlite3.Error as error:
            raise BackendError(f"job acceptance failed: {error}") from error

    def work_next(self, execute, *, before_claim=None):
        """Claim one accepted job. Call from a worker that outlives the runner.

        The optional before_claim(run_id, assignment) hook runs without a database
        lock. The caller cleans up preflight side effects if the claim loses a race
        and this method returns None.
        """
        candidate_id = None
        if before_claim is not None:
            with closing(self._connect(read_only=True)) as db:
                candidate = db.execute("""
                    SELECT run_id, assignment_json FROM jobs
                    WHERE state = 'accepted' ORDER BY rowid LIMIT 1
                """).fetchone()
            if candidate is None:
                return None
            candidate_id = candidate["run_id"]
            before_claim(candidate_id, json.loads(candidate["assignment_json"]))

        with closing(self._connect()) as db, db:
            row = db.execute("""
                UPDATE jobs SET state = 'running', starts = starts + 1, started_at = CURRENT_TIMESTAMP
                WHERE state = 'accepted' AND run_id = COALESCE(
                    ?, (SELECT run_id FROM jobs WHERE state = 'accepted' ORDER BY rowid LIMIT 1)
                )
                RETURNING run_id, assignment_json
            """, (candidate_id,)).fetchone()
        return self._execute(row, execute) if row is not None else None

    def _execute(self, row, execute):
        run_id = row["run_id"]
        directory = self.root / "runs" / run_id
        directory.mkdir(parents=True, exist_ok=True)
        # The trusted worker owns the callback and finalizes artifacts before returning.
        # An interruption leaves running as an uncertain state for explicit recovery.
        result = execute(run_id, json.loads(row["assignment_json"]), directory)
        return self.finish(run_id, result)

    def finish(self, run_id, result):
        """Persist the terminal result of a claimed job without starting it again."""
        if not isinstance(result, dict):
            raise TypeError("job result must be a JSON object")
        with closing(self._connect()) as db, db:
            recorded = db.execute("""
                UPDATE jobs SET state = 'finished', result_json = ?, finished_at = CURRENT_TIMESTAMP
                WHERE run_id = ? AND state = 'running'
            """, (json_text(result), run_id)).rowcount
            if recorded != 1:
                raise BackendError("claimed job no longer exists in running state")
        return JobStatus("finished", result)
