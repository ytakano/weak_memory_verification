"""Durable reservation and reconciliation shared by runner backends."""

import hashlib
import json
import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Literal, Protocol


def json_text(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def connect(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA synchronous=FULL")
    return connection


@dataclass(frozen=True)
class QuotaObservation:
    status: Literal["available", "insufficient", "unknown"]
    resets_at: str | None = None


@dataclass(frozen=True)
class JobStatus:
    state: Literal["accepted", "running", "finished"]
    result: dict | None = None


class BackendError(RuntimeError):
    pass


class Backend(Protocol):
    identity: str

    def lookup(self, run_id: str) -> JobStatus | None:
        """Return None for confirmed absence. Raise BackendError on uncertainty."""
        ...

    def accept(self, run_id: str, assignment: dict) -> JobStatus:
        """Durably accept once per run ID and return the current job state."""
        ...


class Ledger:
    def __init__(self, directory: Path):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "ledger.sqlite3"
        with closing(connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS binding (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    manifest_sha256 TEXT NOT NULL,
                    backend_identity TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS runs (
                    assignment_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL UNIQUE,
                    stage TEXT NOT NULL,
                    assignment_json TEXT NOT NULL,
                    reserved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    state TEXT NOT NULL DEFAULT 'reserved',
                    last_error TEXT,
                    result_json TEXT,
                    grading_state TEXT,
                    asset_checks_json TEXT
                );
                CREATE TABLE IF NOT EXISTS quota_observations (
                    stage TEXT NOT NULL,
                    status TEXT NOT NULL,
                    resets_at TEXT,
                    observed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def bind(self, manifest, backend_identity):
        digest = hashlib.sha256(json_text(manifest).encode()).hexdigest()
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO binding VALUES (1, ?, ?)", (digest, backend_identity))
            saved = db.execute("SELECT manifest_sha256, backend_identity FROM binding").fetchone()
            if tuple(saved) != (digest, backend_identity):
                raise ValueError("ledger is bound to a different frozen manifest or job backend")

    def reserve(self, assignment):
        assignment_id = assignment["assignment_id"]
        with closing(connect(self.path)) as db, db:
            db.execute("""
                INSERT INTO runs (assignment_id, run_id, stage, assignment_json)
                VALUES (?, ?, ?, ?) ON CONFLICT (assignment_id) DO NOTHING
            """, (assignment_id, str(uuid.uuid4()), assignment["stage"], json_text(assignment)))
            return db.execute("SELECT * FROM runs WHERE assignment_id = ?", (assignment_id,)).fetchone()

    def record_quota(self, stage, quota):
        with closing(connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO quota_observations (stage, status, resets_at) VALUES (?, ?, ?)",
                (stage, quota.status, quota.resets_at),
            )

    def defer(self, run_id, state, error=None):
        with closing(connect(self.path)) as db, db:
            db.execute("""
                UPDATE runs SET state = CASE WHEN state IN ('accepted', 'running') THEN state ELSE ? END,
                    last_error = ?
                WHERE run_id = ? AND state != 'finished'
            """, (state, error, run_id))

    def observe_job(self, run_id, status):
        with closing(connect(self.path)) as db, db:
            if status.state == "finished":
                if status.result is None:
                    raise BackendError("finished job has no saved result envelope")
                db.execute("""
                    UPDATE runs SET state = 'finished', last_error = NULL, result_json = ?,
                        grading_state = 'awaiting_asset_check'
                    WHERE run_id = ? AND state != 'finished'
                """, (json_text(status.result), run_id))
            else:
                db.execute("""
                    UPDATE runs SET state = ?, last_error = NULL
                    WHERE run_id = ? AND state != 'finished'
                        AND NOT (state = 'running' AND ? = 'accepted')
                """, (status.state, run_id, status.state))

    def verify_for_grading(self, run_id):
        with closing(connect(self.path)) as db:
            row = db.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if row["grading_state"] not in ("awaiting_asset_check", "pending"):
                return
            result = json.loads(row["result_json"])
            checks = None
            if row["stage"] == "E0" or (
                row["stage"] in ("P2", "P3a", "P3c")
                and json.loads(row["assignment_json"]).get("phase") == "preparation"
            ):
                assets = result.get("assets")
                checks = {"manifest_present": assets is not None, "files": []}
                asset_directory = self.directory / run_id / "assets"
                for asset in assets or []:
                    checks["files"].append(check_asset(asset_directory, asset))
            with db:
                db.execute("""
                    UPDATE runs SET grading_state = 'pending', asset_checks_json = ?
                    WHERE run_id = ? AND grading_state IN ('awaiting_asset_check', 'pending')
                """, (json_text(checks) if checks is not None else None, run_id))

    def stage_records(self, stage):
        with closing(connect(self.path)) as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM runs WHERE stage = ? ORDER BY assignment_id", (stage,)
            )]


def check_asset(directory, asset):
    relative_path = PurePosixPath(asset["path"])
    check = {"path": asset["path"], "expected_sha256": asset["sha256"], "actual_sha256": None}
    path = directory / relative_path
    if relative_path.is_absolute() or ".." in relative_path.parts or not relative_path.parts:
        check["status"] = "invalid_path"
        return check
    try:
        resolved = path.resolve()
        if not resolved.is_relative_to(directory):
            check["status"] = "invalid_path"
            return check
        with resolved.open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
    except FileNotFoundError:
        check["status"] = "missing"
    except (OSError, RuntimeError):
        check["status"] = "unreadable"
    else:
        check["actual_sha256"] = actual
        check["status"] = "verified" if actual == asset["sha256"] else "hash_mismatch"
    return check


def reconcile(
    ledger: Ledger,
    backend: Backend,
    manifest: dict,
    stage: str,
    quota: QuotaObservation,
    checkpoint: Callable[[str, str], None] | None = None,
    *,
    new_start_limit: int | None = None,
):
    """Refresh a frozen stage. A capped controller checks all existing jobs before admission."""
    assignments = manifest["assignments"]
    identifiers = [assignment["assignment_id"] for assignment in assignments]
    if any(not isinstance(key, str) or not key for key in identifiers):
        raise ValueError("assignment IDs must be nonempty strings")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("assignment IDs must be unique")
    stage_assignments = [assignment for assignment in assignments if assignment["stage"] == stage]
    if not stage_assignments:
        raise ValueError(f"manifest has no assignments for stage {stage!r}")
    if quota.status not in ("available", "insufficient", "unknown"):
        raise ValueError("unrecognized quota observation")
    if new_start_limit is not None and (type(new_start_limit) is not int or new_start_limit < 0):
        raise ValueError("new start limit must be a nonnegative integer")
    ledger.bind(manifest, backend.identity)
    ledger.record_quota(stage, quota)
    pending = []
    occupied = False
    for assignment in stage_assignments:
        row = ledger.reserve(assignment)
        run_id = row["run_id"]
        if row["state"] == "finished":
            ledger.verify_for_grading(run_id)
            continue
        if checkpoint is not None:
            checkpoint("after_reservation", run_id)
        try:
            status = backend.lookup(run_id)
        except BackendError as error:
            ledger.defer(run_id, "lookup_retry", str(error))
            occupied = True
            continue
        if status is not None:
            _record_status(ledger, run_id, status, checkpoint)
            occupied = occupied or status.state != "finished"
        elif row["state"] in ("accepted", "running"):
            ledger.defer(run_id, "lookup_retry", "recorded job missing from backend")
            occupied = True
        elif quota.status != "available":
            ledger.defer(run_id, "waiting_quota")
        elif new_start_limit is None:
            _request_job(ledger, backend, run_id, assignment, checkpoint)
        else:
            pending.append((run_id, assignment))
    if new_start_limit is not None:
        remaining = 0 if occupied else new_start_limit
        for run_id, assignment in pending:
            if remaining == 0:
                ledger.defer(run_id, "waiting_launch_slot")
                continue
            status = _request_job(ledger, backend, run_id, assignment, checkpoint)
            remaining = 0 if status is None else remaining - 1
    return ledger.stage_records(stage)


def _request_job(ledger, backend, run_id, assignment, checkpoint):
    if checkpoint is not None:
        checkpoint("before_acceptance", run_id)
    try:
        status = backend.accept(run_id, assignment)
    except BackendError as error:
        ledger.defer(run_id, "acceptance_unknown", str(error))
        return None
    if checkpoint is not None:
        checkpoint("after_acceptance", run_id)
    _record_status(ledger, run_id, status, checkpoint)
    return status


def _record_status(ledger, run_id, status, checkpoint):
    ledger.observe_job(run_id, status)
    if status.state == "finished":
        if checkpoint is not None:
            checkpoint("after_terminal_record", run_id)
        ledger.verify_for_grading(run_id)
