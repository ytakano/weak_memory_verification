"""Local backend for recovery tests. A worker completes a fixed mock job."""

import argparse
import hashlib
import json
import os
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .recovery import BackendError, JobStatus, Ledger, QuotaObservation, connect, json_text, reconcile


MOCK_ASSET = b"Public fixture for runner recovery.\n"


class MockBackend:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.path = self.root / "mock-jobs.sqlite3"
        try:
            with closing(self._connect(read_only=True)) as db:
                self.identity = db.execute("SELECT identity FROM backend").fetchone()[0]
        except (sqlite3.Error, TypeError) as error:
            raise BackendError(f"cannot open durable job store: {error}") from error

    @classmethod
    def create(cls, root):
        root.mkdir(parents=True, exist_ok=True)
        path = root / "mock-jobs.sqlite3"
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
        # Fail if the store disappears. Creating it here would conceal lost jobs.
        mode = "ro" if read_only else "rw"
        db = sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True, timeout=2)
        db.row_factory = sqlite3.Row
        if not read_only:
            db.execute("PRAGMA synchronous=FULL")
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

    def work(self, run_id, stop_reason="REVIEW_COMPLETED", checkpoint=None):
        if stop_reason not in ("REVIEW_COMPLETED", "PLAN_LIMIT_REACHED"):
            raise ValueError("unsupported mock stop reason")
        with closing(self._connect()) as db, db:
            started = db.execute("""
                UPDATE jobs SET state = 'running', starts = starts + 1, started_at = CURRENT_TIMESTAMP
                WHERE run_id = ? AND state = 'accepted'
            """, (run_id,)).rowcount
            row = db.execute("SELECT * FROM jobs WHERE run_id = ?", (run_id,)).fetchone()
            if row is None:
                raise ValueError(f"unknown mock job {run_id!r}")
        if not started:
            return self._status(row)
        if checkpoint is not None:
            checkpoint("worker_started", run_id)

        assignment = json.loads(row["assignment_json"])
        asset_directory = self.root / "runs" / run_id / "assets"
        asset_directory.mkdir(parents=True, exist_ok=True)
        asset_name = "mock-submission.txt"
        pending = asset_directory / ".pending-submission"
        with pending.open("xb") as destination:
            destination.write(MOCK_ASSET)
            destination.flush()
            os.fsync(destination.fileno())
        pending.replace(asset_directory / asset_name)
        for directory in (asset_directory, asset_directory.parent, asset_directory.parent.parent):
            fd = os.open(directory, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

        result = {
            "mock": True,
            "stop_reason": stop_reason,
            "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "final_submission_file": f"assets/{asset_name}",
            "usage": {
                "total_tokens": 12 if stop_reason == "REVIEW_COMPLETED" else None,
                "last_observed_tokens": 7 if stop_reason == "PLAN_LIMIT_REACHED" else None,
            },
        }
        if assignment["stage"] == "E0":
            result["assets"] = [{"path": asset_name, "sha256": hashlib.sha256(MOCK_ASSET).hexdigest()}]
        with closing(self._connect()) as db, db:
            db.execute("""
                UPDATE jobs SET state = 'finished', result_json = ?, finished_at = ?
                WHERE run_id = ? AND state = 'running'
            """, (json_text(result), result["finished_at"], run_id))
        return JobStatus("finished", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="local mock run directory")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    resume = commands.add_parser("reconcile")
    resume.add_argument("manifest", type=Path)
    resume.add_argument("stage")
    resume.add_argument("--quota", required=True, choices=["available", "insufficient", "unknown"])
    resume.add_argument("--resets-at")
    worker = commands.add_parser("work")
    worker.add_argument("run_id")
    worker.add_argument("--stop-reason", default="REVIEW_COMPLETED",
                        choices=["REVIEW_COMPLETED", "PLAN_LIMIT_REACHED"])
    args = parser.parse_args()
    if args.command == "init":
        MockBackend.create(args.root)
        return
    backend = MockBackend(args.root)
    if args.command == "reconcile":
        ledger = Ledger(args.root / "runs")
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        records = reconcile(ledger, backend, manifest, args.stage, QuotaObservation(args.quota, args.resets_at))
        print(json_text(records))
    else:
        status = backend.work(args.run_id, args.stop_reason)
        print(json_text({"state": status.state, "result": status.result}))


if __name__ == "__main__":
    main()
