"""Exercise P3 with public snapshots, a fake App Server and no service account."""

import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from . import p3_inputs, p3_run
from .codex_launch import run_session, write_json
from .durable_backend import DurableBackend
from .recovery import Ledger, QuotaObservation, reconcile
from .test_codex_launch import SYNTHETIC_WORKSPACE_ID


def public_allocations(stage):
    public, checksum = p3_inputs.load(p3_inputs.PUBLIC_INPUTS)
    return public, p3_inputs.allocation(public, checksum, stage)


class PilotTest(unittest.TestCase):
    def test_frozen_allocations_bind_one_preparation_to_two_distinct_analyses(self):
        for stage in p3_inputs.STAGES:
            with self.subTest(stage=stage):
                _, pilot = public_allocations(stage)
                stored, _ = p3_inputs.load(p3_inputs.PUBLIC_INPUTS.parent / f"{stage}-assignments.json")
                self.assertEqual(stored, pilot)
                prep, analysis = pilot["assignments"][:24], pilot["assignments"][24:]
                self.assertEqual(len(analysis), 48)
                self.assertTrue(all(row["phase"] == "preparation" for row in prep))
                for parent in prep:
                    fan_out = [row for row in analysis if row["preparation_assignment_id"] == parent["assignment_id"]]
                    self.assertEqual(len(fan_out), 2)
                    self.assertEqual(len({row["case_id"] for row in fan_out}), 2)

    def test_public_s0_and_synthetic_s1_isolation_and_skill_binding(self):
        input_broker = p3_run.broker_class("trial", "InputBroker")
        for stage in p3_inputs.STAGES:
            public, pilot = public_allocations(stage)
            assignment = next(row for row in pilot["assignments"] if row["method"] == "A0")
            with self.subTest(stage=stage), TemporaryDirectory(prefix="wmv-p3-test-") as scratch:
                root = Path(scratch)
                skill = {"version": "synthetic", "path": "skills/evaluated/SKILL.md",
                         "sha256": p3_inputs.digest(b"Synthetic skill")}
                real_pinned = p3_inputs.pinned_bytes

                def fixture_bytes(entry, prefix):
                    return b"Synthetic skill" if entry == skill else real_pinned(entry, prefix)

                with patch.object(p3_inputs, "pinned_bytes", side_effect=fixture_bytes):
                    distribution = p3_inputs.stage(
                        public, assignment, root / "stage", {"methods": {"A0": skill}}, {},
                    )
                broker = input_broker(root / "stage", distribution)
                self.assertEqual("read_skill" in broker.operations, stage == "P3c")
                self.assertIn("case.md", broker.list_inputs())
                with self.assertRaises(PermissionError):
                    broker.read_input("../synthetic-evaluator.json")
                with self.assertRaises(PermissionError):
                    broker.read_input("skill/SKILL.md")
                if stage == "P3c":
                    self.assertEqual(broker.read_skill()["sha256"], skill["sha256"])

    def test_worker_recovery_uses_same_run_and_retains_usage_and_preparation(self):
        public, pilot = public_allocations("P3a")
        assignment = pilot["assignments"][0]
        cap = 65000
        with TemporaryDirectory(prefix="wmv-p3-test-") as scratch:
            root = Path(scratch)
            backend = DurableBackend.create(root)
            ledger = Ledger(root / "runs")
            rows = reconcile(ledger, backend, pilot, "P3a", QuotaObservation("available"), new_start_limit=1)
            run_id = next(row["run_id"] for row in rows if row["state"] == "accepted")

            def crash(run_id, claimed, directory):
                write_json(directory / "run-checkpoint.json", {
                    "source": p3_inputs.case_for(public, assignment), "token_limit": cap,
                })
                write_json(directory / "session.json", {"thread_id": "t", "turn_id": "u"})
                (directory / "usage.raw.jsonl").write_text(json.dumps({
                    "method": "thread/tokenUsage/updated", "params": {
                        "threadId": "t", "turnId": "u",
                        "tokenUsage": {"total": {"inputTokens": 4, "outputTokens": 3}},
                    },
                }) + "\n")
                assets = directory / "assets"
                assets.mkdir()
                body = b'{"summary":"public finite test"}'
                (assets / "current.txt").write_bytes(body)
                (directory / "submissions.jsonl").write_text(json.dumps(
                    {"current_submission": {"path": "current.txt", "sha256": p3_inputs.digest(body)}}
                ) + "\n")
                raise RuntimeError("synthetic worker interruption")

            with self.assertRaisesRegex(RuntimeError, "synthetic"):
                backend.work_next(crash)
            with p3_run.control_lock(root, "worker"):
                p3_run.recover(root, backend, ledger, pilot, public, {"preparation": cap})
                self.assertEqual(backend.lookup(run_id).state, "running")
            p3_run.recover(root, backend, ledger, pilot, public, {"preparation": cap})
            reconcile(ledger, backend, pilot, "P3a", QuotaObservation("unknown"), new_start_limit=1)
            self.assertEqual(backend.lookup(run_id).state, "finished")
            analysis = next(row for row in pilot["assignments"]
                            if row["preparation_assignment_id"] == assignment["assignment_id"])
            lineage, files = p3_run.inherited_assets(root, ledger, analysis)
            self.assertEqual(lineage["run_id"], run_id)
            self.assertIn("current.txt", files)
            record = p3_run.read_optional(root / "runs" / run_id / "record.json")
            self.assertEqual(record["usage"]["last_observed_tokens"], 7)
            self.assertIsNone(record["usage"]["total_tokens"])
            self.assertEqual(record["result"]["stop_reason"], "INFRASTRUCTURE_ERROR")

    def test_a0_fresh_transport_needs_matched_workspace(self):
        with TemporaryDirectory(prefix="wmv-p3-test-") as scratch:
            root = Path(scratch)
            cwd = root / "control"
            cwd.mkdir()
            run_id = str(uuid4())
            input_broker = p3_run.broker_class("trial", "InputBroker")
            public, pilot = public_allocations("P3a")
            assignment = next(row for row in pilot["assignments"] if row["method"] == "A0")
            distribution = p3_inputs.stage(public, assignment, root / "stage", None, {})
            broker = input_broker(root / "stage", distribution)
            command = (
                sys.executable, "-B", "-c",
                f"import sys; sys.path.insert(0, {str(p3_run.REPO)!r}); "
                "from runner.test_codex_launch import fake_app_server; "
                f"fake_app_server('tokens', {run_id!r})",
            )
            result = asyncio.run(run_session(
                run_id=run_id, run_directory=root / "trial", cwd=cwd, command=command,
                prompt=p3_inputs.prompt(assignment), broker=broker, elapsed_limit_seconds=10,
                token_limit=10, expected_workspace_id=SYNTHETIC_WORKSPACE_ID, study_stage="P3a",
            ))
            self.assertEqual(result["study_stage"], "P3a")
            self.assertEqual(result["stop_reason"], "BUDGET_EXHAUSTED")
            self.assertEqual(result["usage"]["last_observed_tokens"], 22)
            self.assertEqual(result["usage"]["observed_token_overrun"], 12)
            self.assertIn("final_submission_file", result)
            self.assertIsNotNone(result["final_submission_file"])
            denied = asyncio.run(run_session(
                run_id=str(uuid4()), run_directory=root / "unset", cwd=cwd, command=command,
                prompt=p3_inputs.prompt(assignment), broker=broker, elapsed_limit_seconds=10,
                token_limit=10, study_stage="P3a",
            ))
            self.assertEqual(denied["workspace_match_status"], "unset")
            self.assertIsNone(denied["thread_id"])


if __name__ == "__main__":
    unittest.main()
