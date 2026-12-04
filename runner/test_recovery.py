"""Integration tests with independent controller and mock worker processes."""

import hashlib
import json
import select
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from .mock_backend import MOCK_ASSET, MockBackend
from .recovery import BackendError, Ledger, QuotaObservation, json_text, reconcile


class UnavailableLookupBackend(MockBackend):
    def lookup(self, run_id):
        raise BackendError("test: job lookup unavailable")


def child_main(arguments):
    role, root_path, checkpoint_name, *options = arguments
    root = Path(root_path)

    def checkpoint(name, run_id):
        if name == checkpoint_name:
            print(json_text({"checkpoint": name, "run_id": run_id}), flush=True)
            if sys.stdin.readline() != "continue\n":
                raise RuntimeError("checkpoint did not receive continue")

    if role == "worker":
        run_id, stop_reason = options
        status = MockBackend(root).work(run_id, stop_reason, checkpoint)
        print(json_text(status.result))
        return

    stage, quota, lookup_health = options
    backend_class = UnavailableLookupBackend if lookup_health == "unavailable" else MockBackend
    backend = backend_class(root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    records = reconcile(Ledger(root / "runs"), backend, manifest, stage, QuotaObservation(quota), checkpoint)
    print(json_text(records))


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="weak-memory-p2-", dir="/tmp")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.backend = MockBackend.create(self.root)
        self.ledger = Ledger(self.root / "runs")

    def write_manifest(self, stage, *assignment_ids):
        manifest = {"assignments": [{"assignment_id": key, "stage": stage} for key in assignment_ids]}
        (self.root / "manifest.json").write_text(json_text(manifest), encoding="utf-8")
        return manifest

    def spawn_child(self, role, checkpoint, *options):
        process = subprocess.Popen(
            [sys.executable, "-B", "-m", "runner.test_recovery", "child", role, str(self.root), checkpoint, *options],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.reap_child, process)
        return process

    @staticmethod
    def reap_child(process):
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)
        for stream in (process.stdin, process.stdout, process.stderr):
            stream.close()

    def pause_child(self, role, checkpoint, *options):
        process = self.spawn_child(role, checkpoint, *options)
        readable, _, _ = select.select([process.stdout], [], [], 10)
        self.assertTrue(readable, f"child failed to reach {checkpoint}")
        line = process.stdout.readline()
        if not line:
            _, stderr = process.communicate(timeout=10)
            self.fail(f"child exited before {checkpoint}: {stderr}")
        event = json.loads(line)
        self.assertEqual(event["checkpoint"], checkpoint)
        return process, event["run_id"]

    def kill_at_checkpoint(self, process):
        process.kill()
        self.assertEqual(process.wait(timeout=10), -signal.SIGKILL)

    def finish_child(self, process, resume=False):
        stdout, stderr = process.communicate("continue\n" if resume else None, timeout=10)
        self.assertEqual(process.returncode, 0, stderr)
        return json.loads(stdout)

    def tick(self, stage, quota, lookup_health="healthy"):
        return self.finish_child(self.spawn_child("controller", "", stage, quota, lookup_health))

    def work(self, run_id, stop_reason="REVIEW_COMPLETED"):
        return self.finish_child(self.spawn_child("worker", "", run_id, stop_reason))

    def jobs(self):
        # Query the separate backend database, independently of the ledger and adapter.
        with closing(sqlite3.connect(self.backend.path)) as db:
            db.row_factory = sqlite3.Row
            return {row["run_id"]: dict(row) for row in db.execute("SELECT * FROM jobs")}

    def test_kill_after_reservation_before_request(self):
        self.write_manifest("E1", "mock-unaccepted")
        controller, run_id = self.pause_child("controller", "after_reservation", "E1", "available", "healthy")
        self.kill_at_checkpoint(controller)
        self.assertEqual(self.ledger.stage_records("E1")[0]["state"], "reserved")
        self.assertEqual(self.jobs(), {})

        for quota in ("insufficient", "unknown"):
            waiting, = self.tick("E1", quota)
            self.assertEqual((waiting["run_id"], waiting["state"]), (run_id, "waiting_quota"))
            self.assertEqual(self.jobs(), {})

        accepted, = self.tick("E1", "available")
        self.assertEqual((accepted["run_id"], accepted["state"]), (run_id, "accepted"))
        self.assertEqual(self.jobs()[run_id]["starts"], 0)
        result = self.work(run_id)
        self.assertEqual(self.work(run_id), result)
        finished, = self.tick("E1", "insufficient")
        self.assertEqual(json.loads(finished["result_json"]), result)
        self.assertEqual(finished["grading_state"], "pending")
        job, = self.jobs().values()
        self.assertEqual((job["run_id"], job["starts"], job["state"]), (run_id, 1, "finished"))
        self.assertEqual(json.loads(job["result_json"]), result)

    def test_kill_after_acceptance_before_runner_update(self):
        self.write_manifest("E1", "mock-accepted", "mock-waiting")
        controller, run_id = self.pause_child("controller", "after_acceptance", "E1", "available", "healthy")
        self.kill_at_checkpoint(controller)
        original, = self.ledger.stage_records("E1")
        self.assertEqual((original["run_id"], original["state"]), (run_id, "reserved"))
        self.assertEqual(self.jobs()[run_id]["state"], "accepted")

        worker, worker_id = self.pause_child("worker", "worker_started", run_id, "PLAN_LIMIT_REACHED")
        self.assertEqual(worker_id, run_id)
        monitoring, waiting = self.tick("E1", "insufficient")
        self.assertEqual((monitoring["run_id"], monitoring["state"]), (run_id, "running"))
        self.assertEqual(waiting["state"], "waiting_quota")
        self.assertEqual(set(self.jobs()), {run_id})
        self.assertIsNone(worker.poll())

        result = self.finish_child(worker, resume=True)
        collected, waiting_again = self.tick("E1", "insufficient")
        self.assertEqual(collected["state"], "finished")
        self.assertEqual(json.loads(collected["result_json"]), result)
        self.assertEqual(result["stop_reason"], "PLAN_LIMIT_REACHED")
        self.assertEqual(result["usage"], {"total_tokens": None, "last_observed_tokens": 7})
        submission = self.root / "runs" / run_id / result["final_submission_file"]
        self.assertEqual(submission.read_bytes(), MOCK_ASSET)
        self.assertEqual(waiting_again, waiting)

        original_finished, newly_accepted = self.tick("E1", "available")
        waiting_id = waiting["run_id"]
        self.assertEqual((newly_accepted["run_id"], newly_accepted["state"]), (waiting_id, "accepted"))
        self.assertEqual(original_finished, collected)
        second_result = self.work(waiting_id)
        self.tick("E1", "available")
        jobs = self.jobs()
        self.assertEqual({key: row["starts"] for key, row in jobs.items()}, {run_id: 1, waiting_id: 1})
        self.assertEqual(json.loads(jobs[run_id]["result_json"]), result)
        self.assertEqual(json.loads(jobs[waiting_id]["result_json"]), second_result)

    def test_lookup_failure_never_requests_creation(self):
        self.write_manifest("E1", "mock-lookup-error")
        deferred, = self.tick("E1", "available", "unavailable")
        self.assertEqual(deferred["state"], "lookup_retry")
        self.assertIn("lookup unavailable", deferred["last_error"])
        self.assertEqual(self.jobs(), {})

        accepted, = self.tick("E1", "available")
        run_id = deferred["run_id"]
        self.assertEqual((accepted["run_id"], accepted["state"]), (run_id, "accepted"))
        still_accepted, = self.tick("E1", "insufficient", "unavailable")
        self.assertEqual(still_accepted["state"], "accepted")
        self.assertIn("lookup unavailable", still_accepted["last_error"])
        result = self.work(run_id)
        self.assertEqual(self.jobs()[run_id]["starts"], 1)
        collected, = self.tick("E1", "unknown")
        self.assertEqual(json.loads(collected["result_json"]), result)

    def test_concurrent_controllers_accept_once(self):
        self.write_manifest("E2", "mock-concurrent")
        first, first_id = self.pause_child("controller", "before_acceptance", "E2", "available", "healthy")
        second, second_id = self.pause_child("controller", "before_acceptance", "E2", "available", "healthy")
        self.assertEqual(first_id, second_id)
        self.assertEqual(self.jobs(), {})
        first.stdin.write("continue\n")
        first.stdin.flush()
        second.stdin.write("continue\n")
        second.stdin.flush()
        self.assertEqual(self.finish_child(first), self.finish_child(second))
        job, = self.jobs().values()
        self.assertEqual((job["run_id"], job["state"], job["starts"]), (first_id, "accepted", 0))
        self.work(first_id)
        self.assertEqual(self.jobs()[first_id]["starts"], 1)

    def test_e0_interrupted_before_grading_verifies_saved_assets(self):
        self.write_manifest("E0", "mock-assets")
        accepted, = self.tick("E0", "available")
        run_id = accepted["run_id"]
        result = self.work(run_id)
        controller, checkpoint_id = self.pause_child(
            "controller", "after_terminal_record", "E0", "insufficient", "healthy"
        )
        self.assertEqual(checkpoint_id, run_id)
        self.kill_at_checkpoint(controller)
        saved, = self.ledger.stage_records("E0")
        self.assertEqual(saved["grading_state"], "awaiting_asset_check")
        self.assertIsNone(saved["asset_checks_json"])

        verified, = self.tick("E0", "insufficient")
        self.assertEqual((verified["run_id"], verified["state"], verified["grading_state"]),
                         (run_id, "finished", "pending"))
        self.assertEqual(json.loads(verified["result_json"]), result)
        asset, = result["assets"]
        asset_path = self.root / "runs" / run_id / "assets" / asset["path"]
        expected_hash = hashlib.sha256(asset_path.read_bytes()).hexdigest()
        self.assertEqual(asset["sha256"], expected_hash)
        check, = json.loads(verified["asset_checks_json"])["files"]
        self.assertEqual((check["status"], check["actual_sha256"]), ("verified", expected_hash))

        asset_path.write_bytes(b"changed after export")
        mismatch, = self.tick("E0", "unknown")
        check, = json.loads(mismatch["asset_checks_json"])["files"]
        self.assertEqual(check["status"], "hash_mismatch")
        self.assertEqual(check["expected_sha256"], expected_hash)
        asset_path.unlink()
        missing, = self.tick("E0", "unknown")
        check, = json.loads(missing["asset_checks_json"])["files"]
        self.assertEqual((check["status"], check["actual_sha256"]), ("missing", None))
        self.assertEqual(json.loads(missing["result_json"]), result)
        self.assertEqual(self.jobs()[run_id]["starts"], 1)

    def test_bound_manifest_and_backend_cannot_be_replaced(self):
        manifest = self.write_manifest("E2", "mock-bound")
        first, = self.tick("E2", "available")
        quota = QuotaObservation("available")
        altered = {"assignments": [*manifest["assignments"], {"assignment_id": "extra", "stage": "E2"}]}
        with self.assertRaisesRegex(ValueError, "different frozen manifest"):
            reconcile(self.ledger, self.backend, altered, "E2", quota)
        replacement = MockBackend.create(self.root / "replacement")
        with self.assertRaisesRegex(ValueError, "different frozen manifest or job backend"):
            reconcile(self.ledger, replacement, manifest, "E2", quota)
        self.assertEqual(set(self.jobs()), {first["run_id"]})


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        child_main(sys.argv[2:])
    else:
        unittest.main()
