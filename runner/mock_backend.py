"""Local backend for recovery tests. A worker completes a fixed mock job."""

import argparse
import hashlib
import json
import os
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .durable_backend import DurableBackend
from .recovery import Ledger, QuotaObservation, json_text, reconcile


MOCK_ASSET = b"Public fixture for runner recovery.\n"


class MockBackend(DurableBackend):
    database = "mock-jobs.sqlite3"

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

        def execute(job_id, assignment, run_directory):
            if checkpoint is not None:
                checkpoint("worker_started", job_id)
            asset_directory = run_directory / "assets"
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
            return result

        return self._execute(row, execute)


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
