"""P2 process-level recovery checks with a fixed public case and local worker."""

import hashlib
import json
import os
import select
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

from .durable_backend import DurableBackend
from .recovery import BackendError, Ledger, QuotaObservation, json_text, reconcile


CASE = Path(__file__).resolve().parents[1] / "benchmark/public/train-development/P1-2G5Y.md"
CASE_ID = "P1-2G5Y"
MODULE = "runner.test_durable_backend"


def say(value):
    print(json_text(value), flush=True)


def append_record(path, data):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json_text(data) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class UnavailableLookup(DurableBackend):
    def lookup(self, run_id):
        raise BackendError("P2 simulated lookup outage")


def controller(root, stage, quota, checkpoint_name, lookup_health):
    def checkpoint(name, run_id):
        if name == checkpoint_name:
            say({"checkpoint": name, "run_id": run_id})
            if sys.stdin.readline() != "continue\n":
                raise RuntimeError("controller checkpoint interrupted")

    backend_class = UnavailableLookup if lookup_health == "unavailable" else DurableBackend
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    say(reconcile(Ledger(root / "runs"), backend_class(root), manifest, stage,
                  QuotaObservation(quota), checkpoint))


def target(case_copy, run_directory, expected_hash, run_id):
    # A separate OS process records each entry before it creates any output.
    actual_hash = digest(case_copy)
    append_record(run_directory / "target-executions.jsonl", {
        "run_id": run_id, "pid": os.getpid(), "public_case_sha256": actual_hash,
    })
    if actual_hash != expected_hash:
        raise ValueError("public case input differs from the frozen hash")
    asset_dir = run_directory / "assets"
    asset_dir.mkdir()
    summary = asset_dir / "public-case-summary.txt"
    title = case_copy.read_text(encoding="utf-8").splitlines()[0]
    with summary.open("x", encoding="utf-8") as stream:
        stream.write(f"P2 public case {CASE_ID}\n{title}\nInput SHA-256 {actual_hash}\n")
        stream.flush()
        os.fsync(stream.fileno())
    for directory in (asset_dir, run_directory, run_directory.parent):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    append_record(run_directory / "submissions.jsonl", {
        "operation": "submit", "path": "assets/public-case-summary.txt", "sha256": digest(summary),
    })
    say({"checkpoint": "target_started", "run_id": run_id, "pid": os.getpid()})
    if sys.stdin.readline() != "complete\n":
        raise RuntimeError("target completion signal missing")


@contextmanager
def spawn(role, *args):
    with subprocess.Popen(
        [sys.executable, "-B", "-m", MODULE, role, *map(str, args)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True,
    ) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)


def receive(process):
    readable, _, _ = select.select([process.stdout], [], [], 10)
    if not readable:
        raise TimeoutError("subprocess did not reach its checkpoint")
    line = process.stdout.readline()
    if not line:
        _, stderr = process.communicate(timeout=10)
        raise RuntimeError(f"subprocess exited before checkpoint: {stderr}")
    return json.loads(line)


def finish(process, command=None):
    stdout, stderr = process.communicate(command, timeout=10)
    if process.returncode != 0:
        raise RuntimeError(f"subprocess exited with {process.returncode}: {stderr}")
    return json.loads(stdout)


def worker(root, wait_for_job):
    def execute(run_id, assignment, directory):
        with spawn("target", root / "input" / CASE.name, directory, assignment["case_sha256"], run_id) as child:
            event = receive(child)
            say(event)
            action = sys.stdin.readline()
            if action == "terminate\n":
                child.terminate()
            elif action != "complete\n":
                raise RuntimeError("worker received invalid test action")
            child.communicate("complete\n" if action == "complete\n" else None, timeout=10)
            expected = -signal.SIGTERM if action == "terminate\n" else 0
            if child.returncode != expected:
                raise RuntimeError(f"target exited with {child.returncode}, expected {expected}")
        asset = directory / "assets" / "public-case-summary.txt"
        limited = child.returncode == -signal.SIGTERM
        return {
            "study_stage": "P2", "execution_mode": "local_fixture", "target_pid": event["pid"],
            "target_exit_code": child.returncode,
            "stop_reason": "PLAN_LIMIT_REACHED" if limited else "REVIEW_COMPLETED",
            "target_stop_trigger": "P2 test-controller signal" if limited else "target exited normally",
            "usage": {"measurement": "simulated", "total_tokens": None if limited else 12,
                      "last_observed_tokens": 7 if limited else None,
                      "missing_reason": "simulated truncated telemetry" if limited else None},
            "final_submission_file": "assets/public-case-summary.txt",
            "submission_history_file": "submissions.jsonl",
            "assets": [{"path": asset.name, "sha256": digest(asset)}],
        }

    backend = DurableBackend(root)
    deadline = time.monotonic() + 10
    # The worker is a separate process; no command or live handle comes from the runner.
    while True:
        status = backend.work_next(execute)
        if status is not None or not wait_for_job or time.monotonic() >= deadline:
            say(status.result if status else None)
            return
        time.sleep(0.02)


def job_records(backend):
    with closing(sqlite3.connect(f"{backend.path.as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return {row["run_id"]: dict(row) for row in db.execute("SELECT * FROM jobs")}


class DurableBackendTest(unittest.TestCase):
    def exercise(self, root):
        (root / "input").mkdir()
        case_copy = root / "input" / CASE.name
        shutil.copyfile(CASE, case_copy)
        case_copy.chmod(0o444)
        case_hash = digest(case_copy)
        assignments = [
            {"assignment_id": key, "stage": stage, "study_stage": "P2", "phase": phase,
             "method": "A0", "skill_condition": "S0", "case_id": CASE_ID, "case_sha256": case_hash}
            for key, stage, phase in (("p2-before-request", "E1", "analysis"),
                                      ("p2-waiting-quota", "E1", "analysis"),
                                      ("p2-e0-asset-resume", "E0", "preparation"))
        ]
        (root / "manifest.json").write_text(json_text({"assignments": assignments}) + "\n", encoding="utf-8")
        backend = DurableBackend.create(root)
        ledger = Ledger(root / "runs")
        events = []

        def report(event, **content):
            events.append({"event": event, **content})

        def refresh(stage, quota, health="healthy"):
            with spawn("controller", root, stage, quota, "", health) as process:
                rows = finish(process)
            report("reconcile", stage=stage, quota=quota, lookup_health=health, records=rows)
            return rows

        def kill(process, checkpoint, expected_run_id=None):
            event = receive(process)
            self.assertEqual(event["checkpoint"], checkpoint)
            run_id = event["run_id"]
            if expected_run_id is not None:
                self.assertEqual(run_id, expected_run_id)
            process.kill()
            self.assertEqual(process.wait(timeout=10), -signal.SIGKILL)
            report("runner_sigkill", **event, runner_exit_code=process.returncode)
            return run_id

        with spawn("controller", root, "E1", "available", "after_reservation", "healthy") as first:
            first_id = kill(first, "after_reservation")
        self.assertEqual(ledger.stage_records("E1")[0]["state"], "reserved")
        self.assertEqual(job_records(backend), {})
        unavailable, waiting = refresh("E1", "available", "unavailable")
        self.assertEqual((unavailable["run_id"], unavailable["state"]), (first_id, "lookup_retry"))
        second_id = waiting["run_id"]
        for quota in ("insufficient", "unknown"):
            self.assertEqual([r["state"] for r in refresh("E1", quota)], ["waiting_quota"] * 2)
            self.assertEqual(job_records(backend), {})

        with spawn("worker", root, "wait") as process:
            with spawn("controller", root, "E1", "available", "after_acceptance", "healthy") as second:
                event = receive(process)
                self.assertEqual((event["checkpoint"], event["run_id"]), ("target_started", first_id))
                report("target_observed", **event)
                kill(second, "after_acceptance", first_id)
            self.assertEqual(ledger.stage_records("E1")[0]["state"], "waiting_quota")
            monitoring, waiting = refresh("E1", "insufficient")
            self.assertEqual((monitoring["state"], waiting["state"]), ("running", "waiting_quota"))
            self.assertEqual(set(job_records(backend)), {first_id})
            self.assertIsNone(process.poll())
            with spawn("worker", root, "one") as competitor:
                self.assertIsNone(finish(competitor))
            limited = finish(process, "terminate\n")
        report("worker_result_received", run_id=first_id, target_exit_code=limited["target_exit_code"])
        collected, waiting = refresh("E1", "insufficient")
        self.assertEqual(json.loads(collected["result_json"]), limited)
        self.assertEqual(limited["target_exit_code"], -signal.SIGTERM)
        self.assertEqual(waiting["run_id"], second_id)

        with spawn("worker", root, "wait") as process:
            collected, accepted = refresh("E1", "available")
            self.assertEqual(accepted["run_id"], second_id)
            self.assertEqual(receive(process)["run_id"], second_id)
            completed = finish(process, "complete\n")
        self.assertEqual(completed["target_exit_code"], 0)
        self.assertEqual(json.loads(refresh("E1", "unknown")[1]["result_json"]), completed)

        with spawn("worker", root, "wait") as process:
            prepared, = refresh("E0", "available")
            preparation_id = prepared["run_id"]
            self.assertEqual(receive(process)["run_id"], preparation_id)
            preparation = finish(process, "complete\n")
        with spawn("controller", root, "E0", "insufficient", "after_terminal_record", "healthy") as process:
            kill(process, "after_terminal_record", preparation_id)
        saved, = ledger.stage_records("E0")
        self.assertEqual(saved["grading_state"], "awaiting_asset_check")
        self.assertIsNone(saved["asset_checks_json"])
        verified, = refresh("E0", "insufficient")
        self.assertEqual(verified["grading_state"], "pending")
        check, = json.loads(verified["asset_checks_json"])["files"]
        self.assertEqual(check["status"], "verified")
        self.assertEqual(check["actual_sha256"], preparation["assets"][0]["sha256"])

        jobs = job_records(backend)
        self.assertEqual(set(jobs), {first_id, second_id, preparation_id})
        executions = {}
        for run_id, job in jobs.items():
            records = (root / "runs" / run_id / "target-executions.jsonl").read_text(encoding="utf-8")
            executions[run_id] = [json.loads(line) for line in records.splitlines()]
            self.assertEqual((job["starts"], job["state"], len(executions[run_id])), (1, "finished", 1))
            self.assertEqual(executions[run_id][0]["public_case_sha256"], case_hash)
            result = json.loads(job["result_json"])
            self.assertEqual(result["target_pid"], executions[run_id][0]["pid"])
            self.assertEqual(digest(root / "runs" / run_id / result["final_submission_file"]),
                             result["assets"][0]["sha256"])
        evidence = {
            "study_stage": "P2", "execution_mode": "local_fixture",
            "case_id": CASE_ID, "case_sha256": case_hash, "backend_identity": backend.identity,
            "jobs": jobs, "target_executions": executions, "events": events,
        }
        (root / "evidence.json").write_text(json_text(evidence) + "\n", encoding="utf-8")

    def test_controller_interruptions_with_independent_worker(self):
        with tempfile.TemporaryDirectory(prefix="p2-recovery-", dir="/tmp") as temporary:
            self.exercise(Path(temporary))

    def test_interrupted_worker_does_not_relaunch_claim(self):
        with tempfile.TemporaryDirectory(prefix="p2-recovery-", dir="/tmp") as temporary:
            root = Path(temporary)
            backend = DurableBackend.create(root)
            manifest = {"assignments": [{"assignment_id": "p2-uncertain-worker", "stage": "E1",
                                         "study_stage": "P2"}]}
            accepted, = reconcile(Ledger(root / "runs"), backend, manifest, "E1", QuotaObservation("available"))
            run_id = accepted["run_id"]

            def interrupt(*args):
                raise RuntimeError("worker stopped after claim")

            with self.assertRaisesRegex(RuntimeError, "worker stopped"):
                backend.work_next(interrupt)
            reopened = DurableBackend(root)
            self.assertIsNone(reopened.work_next(interrupt))
            self.assertEqual(reopened.lookup(run_id).state, "running")
            self.assertEqual(job_records(reopened)[run_id]["starts"], 1)

    def test_preflight_rejection_leaves_accepted_job_unclaimed(self):
        with tempfile.TemporaryDirectory(prefix="p2-recovery-", dir="/tmp") as temporary:
            backend = DurableBackend.create(Path(temporary))
            run_id = str(uuid.uuid4())
            assignment = {"assignment_id": "p2-preflight", "study_stage": "P2"}
            backend.accept(run_id, assignment)

            def reject(candidate_id, candidate_assignment):
                self.assertEqual((candidate_id, candidate_assignment), (run_id, assignment))
                raise RuntimeError("preflight failed")

            def execute(candidate_id, candidate_assignment, directory):
                self.assertEqual((candidate_id, candidate_assignment), (run_id, assignment))
                return {"run_id": candidate_id}

            with self.assertRaisesRegex(RuntimeError, "preflight failed"):
                backend.work_next(execute, before_claim=reject)
            job = job_records(backend)[run_id]
            self.assertEqual((job["state"], job["starts"], job["started_at"]), ("accepted", 0, None))

            def validate(candidate_id, candidate_assignment):
                self.assertEqual((candidate_id, candidate_assignment), (run_id, assignment))

            status = backend.work_next(execute, before_claim=validate)
            self.assertEqual(status.result, {"run_id": run_id})
            self.assertEqual(job_records(backend)[run_id]["starts"], 1)

    def test_preflight_losing_claim_does_not_claim_next_job(self):
        with tempfile.TemporaryDirectory(prefix="p2-recovery-", dir="/tmp") as temporary:
            backend = DurableBackend.create(Path(temporary))
            first_id, second_id = str(uuid.uuid4()), str(uuid.uuid4())
            backend.accept(first_id, {"assignment_id": "p2-first", "study_stage": "P2"})
            backend.accept(second_id, {"assignment_id": "p2-second", "study_stage": "P2"})

            def competing_claim(candidate_id, candidate_assignment):
                self.assertEqual(candidate_id, first_id)
                status = backend.work_next(lambda run_id, *_: {"run_id": run_id})
                self.assertEqual(status.result, {"run_id": first_id})

            def execute(*args):
                self.fail("a lost claim must not execute another job")

            self.assertIsNone(backend.work_next(execute, before_claim=competing_claim))
            jobs = job_records(backend)
            self.assertEqual((jobs[first_id]["state"], jobs[first_id]["starts"]), ("finished", 1))
            self.assertEqual((jobs[second_id]["state"], jobs[second_id]["starts"]), ("accepted", 0))

    def test_serial_admission_checks_existing_jobs_and_preparation_assets(self):
        with tempfile.TemporaryDirectory(prefix="p2-recovery-", dir="/tmp") as temporary:
            root = Path(temporary)
            backend = DurableBackend.create(root)
            ledger = Ledger(root / "runs")
            manifest = {"assignments": [
                {"assignment_id": key, "stage": "P2", "study_stage": "P2", "phase": phase}
                for key, phase in (("a", "analysis"), ("b", "preparation"), ("c", "update"))
            ]}

            def refresh(quota="available"):
                return reconcile(ledger, backend, manifest, "P2", QuotaObservation(quota), new_start_limit=1)

            initial = refresh("insufficient")
            preparation_id = initial[1]["run_id"]
            backend.accept(preparation_id, manifest["assignments"][1])
            self.assertEqual([row["state"] for row in refresh()],
                             ["waiting_launch_slot", "accepted", "waiting_launch_slot"])
            self.assertEqual(set(job_records(backend)), {preparation_id})

            def execute(run_id, assignment, directory):
                asset = directory / "assets" / "summary.txt"
                asset.parent.mkdir()
                asset.write_text("P2 local public fixture", encoding="utf-8")
                return {"assets": [{"path": asset.name, "sha256": digest(asset)}]}

            backend.work_next(execute)
            first, preparation, last = refresh()
            self.assertEqual((first["state"], preparation["state"], last["state"]),
                             ("accepted", "finished", "waiting_launch_slot"))
            check, = json.loads(preparation["asset_checks_json"])["files"]
            self.assertEqual(check["status"], "verified")
            backend.work_next(execute)

            original_lookup = backend.lookup

            def lookup(run_id):
                if run_id == first["run_id"]:
                    raise BackendError("P2 simulated lookup outage")
                return original_lookup(run_id)

            with patch.object(backend, "lookup", side_effect=lookup):
                first, _, last = refresh()
            self.assertEqual((first["state"], last["state"]), ("accepted", "waiting_launch_slot"))
            self.assertIn("simulated lookup outage", first["last_error"])
            self.assertEqual(set(job_records(backend)), {preparation_id, first["run_id"]})
            first, _, last = refresh()
            self.assertEqual((first["state"], last["state"]), ("finished", "accepted"))


if __name__ == "__main__":
    role, *args = sys.argv[1:] or [""]
    if role == "controller":
        controller(Path(args[0]), *args[1:])
    elif role == "worker":
        worker(Path(args[0]), args[1] == "wait")
    elif role == "target":
        target(Path(args[0]), Path(args[1]), *args[2:])
    elif role == "--evidence":
        destination = Path(args[0]).resolve()
        destination.mkdir(parents=True, exist_ok=True)
        DurableBackendTest().exercise(destination)
    else:
        unittest.main()
