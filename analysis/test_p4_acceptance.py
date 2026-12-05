"""Exercise the E0 review boundary using synthetic run records and the frozen allocation."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from uuid import UUID

from analysis import p4_acceptance as acceptance


class AcceptanceTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        frozen = self.root / acceptance.FROZEN
        frozen.parent.mkdir(parents=True)
        shutil.copyfile(acceptance.ROOT / acceptance.FROZEN, frozen)
        shutil.copyfile(acceptance.ROOT / "plan.md", self.root / "plan.md")
        self.manifest, self.assignments = acceptance.frozen_assignments(self.root)
        self.assignment = next(row for row in self.assignments.values() if row["method"] == "A0")

    def write(self, path, value):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value) if not isinstance(value, str) else value)
        return acceptance.digest(path.read_bytes())

    def terminal_run(self, assignment, *, number=1, withdrawn=False, with_model=False,
                     stop_reason="TASK_MEMORY_LIMIT", retry_of=None, nested=False):
        run_id = str(UUID(int=number))
        directory = Path(acceptance.CONTROL) / "runs" / run_id
        name = "submission-0001.txt"
        asset_id = str(UUID(int=42)) if with_model else None
        fields = {"summary": "notes", "model_asset_id": asset_id}
        checksum = self.write(directory / "assets" / name, {"preparation": fields} if nested else fields)
        asset = {"path": name, "sha256": checksum}
        events = [{"sequence": 1, "operation": "submit", "current_submission": asset}]
        if withdrawn:
            events.append({"sequence": 2, "operation": "withdraw", "current_submission": None})
        self.write(directory / "submissions.jsonl", "".join(json.dumps(event) + "\n" for event in events))
        files = [] if withdrawn else [asset]
        calls = []
        if with_model:
            model = self.write(directory / "assets/model-snapshot.c", "/* synthetic harmless input */")
            files.append({"path": "model-snapshot.c", "sha256": model})
            call = self.write(directory / "verification-0001.json", {
                "model_asset_id": asset_id, "model_asset_files": {"snapshot.c": model},
            })
            calls.append({"path": "verification-0001.json", "sha256": call})
        assignment_id = assignment["assignment_id"]
        delivery = self.manifest["delivery_allowlists"][assignment_id]
        source_sha, = [file["sha256"] for file in delivery["files"]
                       if file["destination"].endswith("/snapshot.c")]
        distribution = {
            "assignment_id": assignment_id, "case_id": assignment["case_id"], "baseline_sha256": source_sha,
            "delivery_sha256": assignment["delivery_sha256"], "frozen_manifest_sha256": acceptance.FROZEN_SHA256,
        }
        distribution_sha = self.write(directory / "inputs.json", distribution)
        manifest_checksum = self.write(directory / "assets-manifest.json", {
            "run_id": run_id, "assignment_id": assignment_id, "files": files,
        })
        specification = {**assignment, "phase": "preparation"}
        submission_path = None if withdrawn else f"assets/{name}"
        resources = {
            "limits": acceptance.LIMITS, "sample_coverage": "unavailable", "elapsed_coverage": "unavailable",
            "elapsed_seconds": None, "trial_cpu_seconds": None, "peak_memory_bytes": None,
            "effective_memory_limit_bytes": None, "effective_swap_limit_bytes": None, "memory_event_deltas": None,
        }
        self.write(directory / "resources.json", resources)
        usage = {
            "last_observed_tokens": None, "last_observed_missing_reason": "no usage",
            "total_tokens": None, "total_missing_reason": "no usage", "provider_raw_records": None,
            "elapsed_seconds": None, "trial_cpu_seconds": None, "peak_memory_bytes": None,
            "memory_limit_bytes": None, "swap_limit_bytes": None, "memory_event_deltas": None,
            "tool_cpu_coverage": "unavailable",
        }
        result = {"stop_reason": stop_reason, "assets": files,
                  "final_submission_file": submission_path, "usage": usage}
        result["record_sha256"] = self.write(directory / "record.json", {
            **specification, "run_id": run_id, "study_stage": "P4", "run_state": "finished",
            "evaluation_group": assignment["evaluation"], "evaluation": {"artifact_accepted": None},
            "retry_of_run_id": retry_of,
            "frozen_manifest_sha256": acceptance.FROZEN_SHA256,
            "effective_limits": acceptance.LIMITS, "stopping_amendment_sha256": acceptance.AMENDMENT_SHA256,
            "resources_file": "resources.json", "usage": usage,
            "source_sha256": source_sha, "baseline_sha256": source_sha,
            "distribution_file": "inputs.json", "distribution_sha256": distribution_sha,
            "verification": {"calls": calls},
            "assets_manifest_file": "assets-manifest.json", "assets_manifest_sha256": manifest_checksum,
            "result": {
                "stop_reason": result["stop_reason"], "submission_history": "submissions.jsonl",
                "final_submission_file": submission_path, "final_submission_sha256": None if withdrawn else checksum,
            },
        })
        ledger = {
            "assignment_id": assignment_id, "run_id": run_id, "state": "finished",
            "assignment_json": json.dumps(specification), "result_json": json.dumps(result),
        }
        return ledger, {**ledger, "starts": 1}, directory

    def review(self, snapshot, status):
        return {
            "snapshot": snapshot, "judge": "fixture independent judge",
            "status": status, "reason": "fixture determination",
            "evidence": [snapshot["bindings"]["submissions"]],
        }

    def test_accept_only_intact_final_and_pin_review(self):
        ledger, job, directory = self.terminal_run(self.assignment, nested=True)
        snapshot = acceptance.snapshot(self.root, self.assignment, ledger, job)
        review = self.review(snapshot, "accepted")
        self.assertTrue(acceptance.decision(self.root, self.manifest, snapshot, review)["reusable"])
        self.write(directory / "assets/submission-0001.txt", "edited after inspection")
        damaged = acceptance.snapshot(self.root, self.assignment, ledger, job)
        self.assertTrue(damaged["asset_problems"])
        with self.assertRaisesRegex(ValueError, "differs"):
            acceptance.decision(self.root, self.manifest, damaged, review)
        with self.assertRaisesRegex(ValueError, "intact"):
            acceptance.decision(self.root, self.manifest, damaged, self.review(damaged, "accepted"))
        self.assertFalse(acceptance.decision(
            self.root, self.manifest, damaged, self.review(damaged, "unverified"))["reusable"])

    def test_withdrawn_submission_and_handoff_requires_every_review(self):
        ledger = {}
        jobs = {}
        retries = {}
        for number, assignment in enumerate(self.assignments.values(), 1):
            original_id = None
            if number == 160:
                original, original_job, directory = self.terminal_run(
                    assignment, number=161, withdrawn=True, stop_reason="INFRASTRUCTURE_ERROR")
                original_id = original["run_id"]
                record = json.loads(original_job["result_json"])
                evidence = acceptance.reference(self.root, directory / "submissions.jsonl")
                approval = json.dumps({
                    "run_id": original_id, "record_sha256": record["record_sha256"],
                    "verified_infrastructure_interruption": True, "prevented_interpretable_run": True,
                    "valid_submission": False, "reason": "fixture interruption before valid submission",
                    "evidence": [{"path": "submissions.jsonl", "sha256": evidence["sha256"]}],
                })
                jobs[original_id] = original_job
            row, job, _ = self.terminal_run(assignment, number=number, withdrawn=True, retry_of=original_id)
            run_id = row["run_id"]
            ledger[run_id], jobs[run_id] = row, job
            if original_id:
                retries[run_id] = {
                    "new_run_id": run_id, "old_run_id": original_id, "assignment_id": assignment["assignment_id"],
                    "original_ledger_row_json": json.dumps(original),
                    "approval_json": approval, "approval_sha256": acceptance.digest(approval.encode()),
                }
            snapshot = acceptance.snapshot(self.root, assignment, row, job, retry_of=original_id)
            self.assertIsNone(snapshot["final_submission"])
            self.assertFalse(snapshot["asset_problems"])
            review = self.review(snapshot, "no_submission")
            decision = acceptance.decision(self.root, self.manifest, snapshot, review)
            if number < 160:
                self.write(f"{acceptance.ADJUDICATION}/{run_id}.json", decision)
        with self.assertRaisesRegex(ValueError, "completion requires all 160"):
            acceptance.handoff(self.root, self.manifest, self.assignments, {}, jobs)
        with self.assertRaisesRegex(ValueError, "missing or invalid file"):
            acceptance.handoff(self.root, self.manifest, self.assignments, ledger, jobs, retries)
        self.write(f"{acceptance.ADJUDICATION}/{run_id}.json", decision)
        handoff = acceptance.handoff(self.root, self.manifest, self.assignments, ledger, jobs, retries)
        self.assertEqual(len(handoff["p5_assignments"]), 1880)
        self.assertEqual(len(handoff["preparation_assignments"]), 160)
        self.assertTrue(all(row["file_manifest"] is None for row in handoff["preparation_assignments"].values()))
        source = handoff["preparation_assignments"][assignment["assignment_id"]]
        self.assertEqual(source["run_id"], run_id)
        self.assertEqual(source["retry_history"][0]["original_run_id"], original_id)
        self.assertEqual(source["retry_history"][0]["original_evidence"]["stop_reason"], "INFRASTRUCTURE_ERROR")
        retries[run_id]["approval_json"] += " "
        with self.assertRaisesRegex(ValueError, "approval"):
            acceptance.handoff(self.root, self.manifest, self.assignments, ledger, jobs, retries)

    def test_reject_mismatched_job(self):
        ledger, job, _ = self.terminal_run(self.assignment)
        job["assignment_json"] = json.dumps({**self.assignment, "replicate": 99})
        with self.assertRaisesRegex(ValueError, "assignment mismatch"):
            acceptance.snapshot(self.root, self.assignment, ledger, job)

    def test_verified_model_required_for_tool_preparation(self):
        assignment = next(row for row in self.assignments.values() if row["method"] == "A1")
        ledger, job, directory = self.terminal_run(assignment, with_model=True)
        snapshot = acceptance.snapshot(self.root, assignment, ledger, job)
        self.assertTrue(acceptance.decision(
            self.root, self.manifest, snapshot, self.review(snapshot, "accepted"))["reusable"])
        (self.root / directory / "verification-0001.json").unlink()
        snapshot = acceptance.snapshot(self.root, assignment, ledger, job)
        self.assertTrue(snapshot["asset_problems"])
        with self.assertRaisesRegex(ValueError, "intact"):
            acceptance.decision(self.root, self.manifest, snapshot, self.review(snapshot, "accepted"))


if __name__ == "__main__":
    unittest.main()
