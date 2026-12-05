"""Offline tests for P4 reservation, worker admission, and evidence recovery."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import p4_inputs, p4_run
from .codex_launch import RunEvidence
from .recovery import QuotaObservation, reconcile
from .test_app_usage import usage


class FixtureTrial:
    before = {
        "cpu_usage_usec": 100, "memory_events": {"oom": 0, "oom_kill": 0},
        "effective_memory_limit_bytes": 16 * 2**30, "effective_swap_limit_bytes": 0,
    }
    after = {**before, "cpu_usage_usec": 1200100, "peak_memory_bytes": 16384, "populated": False}

    def __init__(self, root):
        self.path = root / "fixture-cgroup"

    def recover_after_exit(self):
        return self.after

    def remove(self):
        pass


class P4RunnerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = p4_inputs.load_frozen()
        cls.frozen_binding = p4_run.binding(cls.manifest)

    def setUp(self):
        workspace = TemporaryDirectory(prefix="wmv-p4-test-")
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        (self.root / "operator" / "runner").mkdir(parents=True)
        self.assignment = next(row for row in self.frozen_binding["assignments"]
                               if row["method"] == "A0" and row["skill_condition"] == "S1")
        self.binding = {**self.frozen_binding, "assignments": [self.assignment]}
        self.backend = p4_run.P4Backend.create(self.root)
        self.ledger = p4_run.P4Ledger(self.root / "runs")
        self.ledger.bind(self.binding, self.backend.identity)
        self.run_id = self.ledger.reserve(self.assignment)["run_id"]
        self.directory = self.root / "runs" / self.run_id

    def admit(self):
        return reconcile(self.ledger, self.backend, self.binding, "E0", QuotaObservation("available"),
                         new_start_limit=1)

    def test_runtime_binding_and_serial_order(self):
        root = self.root / "ranked"
        root.mkdir()
        backend = p4_run.P4Backend.create(root)
        ledger = p4_run.P4Ledger(root / "runs")
        pending = p4_run.controller(root, backend, ledger, self.frozen_binding, "collect")["assignments"]
        self.assertEqual(len(pending), 160)
        self.assertEqual([row["launch_rank"] for row in pending], list(range(1, 161)))
        self.assertTrue(all(backend.lookup(row["run_id"]) is None for row in pending))
        with patch.object(p4_run, "preflight", return_value=(QuotaObservation("available"), {})):
            rows = p4_run.controller(root, backend, ledger, self.frozen_binding, "reconcile")["assignments"]
            repeat = p4_run.controller(root, backend, ledger, self.frozen_binding, "reconcile")["assignments"]
        self.assertEqual(rows, repeat)
        self.assertEqual(rows[0]["assignment_id"], "A-E0-EA004-R03-A3-S0")
        self.assertEqual(rows[0]["state"], "accepted")
        self.assertTrue(all(backend.lookup(row["run_id"]) is None for row in rows[1:]))

    def test_pre_turn_hold_preserves_accepted_run_then_completes_with_retraction(self):
        self.admit()
        trial = FixtureTrial(self.root)

        async def held(**kwargs):
            evidence = RunEvidence(kwargs["run_directory"], kwargs["run_id"], "P4")
            evidence.event("fixture_quota_hold")
            return {"stop_reason": "LAUNCH_HELD", "stop_trigger": "quota_insufficient"}

        async def completed(**kwargs):
            self.assertTrue(kwargs["require_skill_first"])
            self.assertIsNone(kwargs["token_limit"])
            self.assertIsNone(kwargs["elapsed_limit_seconds"])
            self.assertIsNone(kwargs["tool_cpu_limit_seconds"])
            evidence = RunEvidence(kwargs["run_directory"], kwargs["run_id"], "P4")
            kwargs["on_turn_request"]()
            evidence.edit_submission("submit", {"text": '{"summary":"old","model_asset_id":null}'}, "1")
            evidence.edit_submission("retract", {}, "2")
            return {"stop_reason": "UNKNOWN", "usage": {"last_observed_tokens": 19, "elapsed_seconds": 2.5}}

        with (patch.object(p4_run, "require_live_host"),
              patch.object(p4_run, "expected_workspace", return_value="fixture"),
              patch.object(p4_run.TrialScope, "__init__", return_value=None),
              patch.object(p4_run.TrialScope, "trial", return_value=trial),
              patch.object(p4_run.p4_launch, "run_session", side_effect=held) as launch):
            result = p4_run.work(self.root, self.backend, self.ledger, self.manifest, None)
            self.assertEqual(result["reason"], "quota_insufficient")
            self.assertEqual(self.backend.lookup(self.run_id).state, "accepted")
            self.assertFalse(self.directory.exists())
            attempts = self.root / "operator" / "runner" / "pre-turn-attempts" / self.run_id
            self.assertEqual(len(list(attempts.glob("*/session-events.jsonl"))), 1)
            launch.side_effect = completed
            result = p4_run.work(self.root, self.backend, self.ledger, self.manifest, None)
        self.assertEqual(result["status"], "finished")
        record = json.loads((self.directory / "record.json").read_text())
        self.assertEqual(record["run_id"], self.run_id)
        self.assertIsNone(record["result"]["final_submission_file"])
        self.assertTrue((self.directory / "assets" / "submission-0001.txt").exists())
        self.assertEqual(result["result"]["assets"], [])
        self.assertEqual(record["usage"]["trial_cpu_seconds"], 1.2)
        self.assertEqual(record["usage"]["last_observed_tokens"], 19)
        self.assertIsNone(record["usage"]["total_tokens"])

    def test_worker_interruption_recovers_partial_resources_without_relaunch(self):
        self.admit()

        def interrupted(run_id, assignment, directory):
            evidence = RunEvidence(directory, run_id, "P4")
            evidence.identity["thread_id"] = "thread-1"
            evidence.checkpoint()
            evidence.append("usage.raw.jsonl", usage(11, 3))
            p4_run.publish(directory / "run-checkpoint.json", {
                "started_monotonic_seconds": 7, "cgroup_before": FixtureTrial.before,
            })
            p4_run.publish(directory / "turn-request.json", {"run_id": run_id})
            p4_run.publish(directory / "resources.last.json", {
                "monotonic_seconds": 10, "sample": {
                    **FixtureTrial.after, "memory_events": {"oom": 1, "oom_kill": 1},
                },
            })
            verifier = directory / "verification-inputs" / "interrupted-verifier"
            verifier.mkdir(parents=True)
            p4_run.publish(verifier / "input.json", {"model_asset_id": verifier.name})
            p4_run.publish(verifier / "resource-sample.json", {
                "memory_peak_coverage": "last_sample", "last_observed_tool_cpu_seconds": 0.4,
            })
            raise RuntimeError("simulated worker crash")

        with self.assertRaisesRegex(RuntimeError, "simulated worker crash"):
            self.backend.work_next(interrupted)
        p4_run.controller(self.root, self.backend, self.ledger, self.binding, "collect")
        terminal = self.backend.lookup(self.run_id)
        self.assertEqual(terminal.state, "finished")
        self.assertEqual(terminal.result["stop_reason"], "OOM")
        self.assertEqual(terminal.result["usage"]["trial_peak_coverage"], "last_sample")
        self.assertEqual(terminal.result["usage"]["elapsed_seconds"], 3)
        self.assertEqual(terminal.result["usage"]["peak_memory_bytes"], 16384)
        self.assertEqual(terminal.result["usage"]["last_observed_tokens"], 14)
        self.assertIsNone(terminal.result["usage"]["turn_id"])
        self.assertIsNone(terminal.result["usage"]["total_tokens"])
        self.assertEqual(terminal.result["usage"]["tool_cpu_seconds"], 0.4)
        record = json.loads((self.directory / "record.json").read_text())
        invocation = record["verification"]["interrupted_calls"][0]
        self.assertEqual(invocation["memory_peak_coverage"], "last_sample")
        self.assertEqual(invocation["resource_sample_sha256"],
                         p4_run.digest((self.directory / invocation["resource_sample_file"]).read_bytes()))
        self.assertIsNone(self.backend.work_next(interrupted))

    def test_retry_requires_matching_infrastructure_evidence_and_preserves_original(self):
        self.admit()

        def interrupted(run_id, assignment, directory):
            p4_run.publish(directory / "turn-request.json", {"run_id": run_id})
            raise RuntimeError("simulated worker crash")

        with self.assertRaises(RuntimeError):
            self.backend.work_next(interrupted)
        p4_run.controller(self.root, self.backend, self.ledger, self.binding, "collect")
        before = self.backend.lookup(self.run_id)
        old_record = (self.directory / "record.json").read_bytes()
        approval = {
            "run_id": self.run_id, "record_sha256": before.result["record_sha256"],
            "verified_infrastructure_interruption": True, "prevented_interpretable_run": True,
            "valid_submission": False, "reason": "Synthetic infrastructure failure",
            "evidence": [{"path": "turn-request.json", "sha256": "wrong"}],
        }
        approval_path = self.root / "approval.json"
        approval_path.write_text(json.dumps(approval))
        with self.assertRaisesRegex(ValueError, "evidence SHA-256"):
            self.ledger.reserve_retry(self.backend, approval_path)
        approval["evidence"][0]["sha256"] = p4_run.digest((self.directory / "turn-request.json").read_bytes())
        approval_path.write_text(json.dumps(approval))
        replacement = self.ledger.reserve_retry(self.backend, approval_path)
        self.assertNotEqual(replacement, self.run_id)
        self.assertEqual(self.ledger.retry_of(replacement), self.run_id)
        self.assertEqual(self.ledger.reserve_retry(self.backend, approval_path), replacement)
        self.assertEqual((self.directory / "record.json").read_bytes(), old_record)
        self.assertEqual(self.backend.lookup(self.run_id), before)
        self.assertEqual(self.ledger.stage_records("E0")[0]["run_id"], replacement)

    def test_wrapped_and_flat_preparation_archive_the_selected_verifier_model(self):
        model_id = "b011a82f-fda7-4c6e-82f8-8cdeb3f03183"
        data = b"public fixture model\n"
        model_sha = p4_run.digest(data)
        for wrapped in (False, True):
            with self.subTest(wrapped=wrapped):
                directory = self.root / f"submission-{wrapped}"
                evidence = RunEvidence(directory, self.run_id, "P4")
                model = directory / "verification-inputs" / model_id
                model.mkdir(parents=True)
                (model / "model.c").write_bytes(data)
                p4_run.publish(directory / "verification-0001.json", {
                    "model_asset_id": model_id, "model_asset_files": {"model.c": model_sha},
                })
                fields = {"summary": "Public fixture preparation", "model_asset_id": model_id}
                payload = {"preparation": fields} if wrapped else fields
                evidence.edit_submission("submit", {"text": json.dumps(payload)}, "submit-1")
                terminal = p4_run.finish_run(self.run_id, self.assignment, directory, {}, {
                    "stop_reason": "REVIEW_COMPLETED", "usage": {},
                })
                archived = {"path": "model-model.c", "sha256": model_sha}
                self.assertIn(archived, terminal["assets"])
                manifest = json.loads((directory / "assets-manifest.json").read_text())
                self.assertIn(archived, manifest["files"])
                self.assertEqual((directory / "assets" / archived["path"]).read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
