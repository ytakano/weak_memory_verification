"""Exercise the restart-01 submission contract with synthetic evidence."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from analysis.restart_01_assessment import ASSESSMENT_RECEIPT, METRIC_FIELDS, RUBRIC, load_training_grade

from .restart_01_submission import (
    SubmissionFormatError,
    referenced_artifact_paths,
    schema_bytes,
    validate_submission,
)


def fixture_submission():
    log = "tools/synthetic-call/output.log"
    return {
        "schema_version": 1,
        "conclusion": "holds_within_bound",
        "summary": "Both synthetic participants finish within the fixture bound.",
        "property": "At most one participant records success.",
        "memory_model": "SC",
        "initial_state": "The shared marker is initially 0.",
        "bounds": {"participants": 2, "attempts_per_participant": 1},
        "assumptions": ["Each participant calls the fixture operation once."],
        "external_contracts": [],
        "source_mapping": [
            {"path": "source/fixture.c", "locator": "try_mark", "explanation": "The model checks this shared update."},
        ],
        "tool": {"applicability": "applicable", "status": "completed", "rationale": "The fixture has finite SC semantics."},
        "commands": [{
            "argv": ["verifier-fixture", "work/model.c"], "cwd": ".", "role": "assigned_tool",
            "exit_code": 0, "outcome": "The fixture search completed.", "logs": [log],
        }],
        "evidence": [{
            "kind": "search_coverage", "summary": "The log reports the complete fixture scope.", "artifacts": [log],
        }],
        "artifacts": [{"path": "work/model.c", "kind": "model"}, {"path": log, "kind": "log"}],
        "limitations": ["The fixture excludes repeated attempts."],
    }


class Restart01SubmissionTest(unittest.TestCase):
    def test_schema_and_complete_submission(self):
        payload = fixture_submission()
        schema = json.loads(schema_bytes())
        self.assertEqual(set(schema["required"]), set(payload))
        self.assertEqual(validate_submission(json.dumps(payload).encode("utf-8")), payload)
        self.assertEqual(referenced_artifact_paths(payload), ("work/model.c", "tools/synthetic-call/output.log"))

    def test_partial_tool_result_remains_a_valid_submission(self):
        payload = fixture_submission()
        payload["conclusion"] = "undetermined"
        payload["tool"]["status"] = "incomplete"
        payload["commands"][0]["exit_code"] = None
        payload["evidence"] = []
        self.assertEqual(validate_submission(json.dumps(payload)), payload)

    def test_static_with_no_tool_invocation(self):
        payload = fixture_submission()
        payload["tool"] = {"applicability": "unsupported", "status": "not_run", "rationale": "Unsupported fixture language."}
        payload["commands"] = []
        payload["evidence"] = [{"kind": "static_argument", "summary": "The update is indivisible.", "artifacts": []}]
        payload["artifacts"] = []
        self.assertEqual(validate_submission(json.dumps(payload)), payload)

    def test_shared_diagnostic_and_correction(self):
        payload = fixture_submission()
        invalid = deepcopy(payload)
        del invalid["source_mapping"][0]["locator"]
        invalid["tool"]["status"] = "applied"
        invalid["commands"][0]["exit_code"] = True
        with self.assertRaises(SubmissionFormatError) as error:
            validate_submission(json.dumps(invalid))
        self.assertIn("$.source_mapping[0].locator is required", str(error.exception))
        self.assertIn("$.tool.status must be one of", str(error.exception))
        self.assertIn("$.commands[0].exit_code must be integer or null", str(error.exception))
        self.assertEqual(validate_submission(json.dumps(payload)), payload)

    def test_paths_reject_ambiguous_locations(self):
        for path in ("/work/model.c", "/", "../model.c", "work/../model.c", "work/./model.c", "work/",
                     "work//model.c", "work\\model.c", "work/model.c\n", "work/\x00model.c"):
            with self.subTest(path=path):
                payload = fixture_submission()
                payload["artifacts"][0]["path"] = path
                with self.assertRaisesRegex(SubmissionFormatError, r"\$\.artifacts\[0\]\.path"):
                    validate_submission(json.dumps(payload))
        payload = fixture_submission()
        payload["commands"][0]["cwd"] = ".\n"
        with self.assertRaisesRegex(SubmissionFormatError, r"\$\.commands\[0\]\.cwd"):
            validate_submission(json.dumps(payload))

    def test_preserves_references_outside_the_explicit_artifact_list(self):
        payload = fixture_submission()
        payload["artifacts"] = []
        payload["evidence"][0]["artifacts"] += ["work/coverage.txt"]
        self.assertEqual(referenced_artifact_paths(payload), ("tools/synthetic-call/output.log", "work/coverage.txt"))

    def test_malformed_json_reports_failure(self):
        for data in ('{"a":1,"a":2}', '{"bounds":{"rounds":NaN}}', '{"bounds":{"rounds":1e400}}',
                     '{"summary":"\\ud800"}', '{"bounds":}', b"\xff"):
            with self.subTest(data=data):
                with self.assertRaises(SubmissionFormatError):
                    validate_submission(data)

    def test_phase_wrappers_and_extra_fields_are_invalid(self):
        payload = fixture_submission()
        with self.assertRaisesRegex(SubmissionFormatError, "unexpected field 'analysis'"):
            validate_submission(json.dumps({"analysis": payload}))
        payload["tool"]["details"] = "unexpected"
        with self.assertRaisesRegex(SubmissionFormatError, "unexpected field 'details'"):
            validate_submission(json.dumps(payload))


class Restart01GradeBindingTest(unittest.TestCase):
    def setUp(self):
        workspace = self.enterContext(TemporaryDirectory())
        self.root = Path(workspace)
        directory = "runs/restart-01/runs/synthetic"
        self.contract = self.store("runs/restart-01/distribution/synthetic-case/contract.md", "Synthetic contract")
        assignment = {"assignment_id": "synthetic-assignment", "case_id": "synthetic-case",
                      "source_sha256": "0" * 64, "contract_sha256": self.contract["sha256"]}
        distribution = self.store(f"{directory}/inputs.json", assignment | {
            "files": [{"path": "contract.md", "sha256": self.contract["sha256"]}],
        })
        submission = self.store(f"{directory}/assets/submission.json", fixture_submission())
        self.terminal = self.store(f"{directory}/record.json", {
            "generation": "restart-01", "run_id": "synthetic", "assignment": assignment,
            "metrics": dict.fromkeys(sorted(METRIC_FIELDS)), "stop_reason": "COMPLETED",
            "files": [{"path": "inputs.json", "sha256": distribution["sha256"]},
                      {"path": "assets/submission.json", "sha256": submission["sha256"]}],
            "submission": {"status": "received", "conclusion": "holds_within_bound",
                           "asset": {"path": "submission.json", "sha256": submission["sha256"]}},
        })
        self.rubric = self.store(RUBRIC, "Synthetic fixture rubric")
        self.grade_path = "adjudication/restart-01/training/synthetic.json"
        self.grade = {
            "schema_version": 1, "generation": "restart-01", "run_id": "synthetic",
            "assignment_id": "synthetic-assignment", "case_id": "synthetic-case",
            "rubric": self.rubric, "run_record": self.terminal,
            "distribution_manifest": distribution, "final_submission": submission,
            "resources": self.terminal, "termination": self.terminal,
            "submission_status": "valid", "submitted_conclusion": "holds_within_bound",
            "independent_conclusion": "undetermined", "source_mapping": "partial", "coverage": "partial",
            "open_issues": ["A fixture branch remains to be checked."],
            "evidence": [{"kind": "fixture", "accepted": True, "reason": "One branch is covered.", "files": [submission]}],
            "tool_observation": {"applicability": "applicable", "status": "completed", "contribution": "diagnostic_only",
                                 "reason": "A branch is covered.", "files": [submission]},
            "reference_comparison": {"status": "pending", "reason": "Synthetic reference comparison pending."},
            "judge": "fixture reviewer", "graded_at": "2026-12-06T00:00:00Z",
        }

    def store(self, name, payload):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps(payload).encode("utf-8")
        path.write_bytes(data)
        return {"path": name, "sha256": sha256(data).hexdigest()}

    def load_grade(self, **overrides):
        expected = {"expected_record_sha256": self.terminal["sha256"], "expected_rubric_sha256": self.rubric["sha256"]}
        return load_training_grade(self.root, self.grade_path, **(expected | overrides))

    def test_grade_binds_original_record_and_keeps_open_issues(self):
        grade_ref = self.store(self.grade_path, self.grade)
        checked = self.load_grade()
        self.assertEqual(checked["grade"], grade_ref)
        self.assertEqual(checked["assessment"]["open_issues"], self.grade["open_issues"])
        with self.assertRaisesRegex(ValueError, "registered terminal record"):
            self.load_grade(expected_record_sha256="0" * 64)
        with self.assertRaisesRegex(ValueError, "registered restart-01 rubric"):
            self.load_grade(expected_rubric_sha256="0" * 64)

    def test_safety_grade_requires_full_contract_coverage(self):
        self.grade["source_mapping"] = "matched"
        self.grade["independent_conclusion"] = "holds_within_bound"
        self.store(self.grade_path, self.grade)
        with self.assertRaisesRegex(ValueError, "coverage of the full contract"):
            self.load_grade()

    def test_grade_cannot_relabel_terminal_submission(self):
        self.grade["submitted_conclusion"] = "undetermined"
        self.store(self.grade_path, self.grade)
        with self.assertRaisesRegex(ValueError, "conclusion differs from the terminal original"):
            self.load_grade()
        self.grade.update(submitted_conclusion=None, submission_status="missing", final_submission=None)
        self.store(self.grade_path, self.grade)
        with self.assertRaisesRegex(ValueError, "terminal submission state"):
            self.load_grade()

    def test_grade_requires_tool_observation_and_terminal_resource_refs(self):
        self.grade["termination"] = self.rubric
        self.store(self.grade_path, self.grade)
        with self.assertRaisesRegex(ValueError, "Resources and termination"):
            self.load_grade()
        self.grade["termination"] = self.terminal
        self.grade["tool_observation"]["status"] = "not-actually-an-enum-value"
        self.store(self.grade_path, self.grade)
        with self.assertRaisesRegex(ValueError, "Tool observation requires"):
            self.load_grade()

    def test_grade_excludes_private_held_out_and_other_run_evidence(self):
        for path in ("adjudication/restart-01/private-fixture.md", "benchmark/sealed/restart-01/held-out/contract.md",
                     "runs/restart-01/runs/unrelated/work/model.c"):
            with self.subTest(path=path):
                ref = self.store(path, "Synthetic out-of-scope evidence")
                self.grade["evidence"][0]["files"] = [ref]
                self.store(self.grade_path, self.grade)
                with self.assertRaisesRegex(ValueError, "outside the pinned training inputs or run originals"):
                    self.load_grade()
        self.grade["evidence"][0]["files"] = [self.contract]
        self.store(self.grade_path, self.grade)
        self.assertEqual(self.load_grade()["assessment"]["evidence"][0]["files"], [self.contract])

    def test_grade_accepts_only_registered_reference_material_for_its_case(self):
        case = "synthetic-case"
        archived = self.store(f"benchmark/public/restart-01/{case}/contract.md", "Synthetic archived contract")
        model = self.store(f"benchmark/public/restart-01/{case}/model.json", "Synthetic archived model")
        evidence = self.store(f"adjudication/restart-01/reference-cases/{case}/evidence.md", "Synthetic archived evidence")
        receipt = self.store(ASSESSMENT_RECEIPT, {"distribution": {"cases": [{
            "target_id": "synthetic-target", "case_id": case, "source_sha256": "0" * 64,
            "contract_sha256": self.contract["sha256"], "archived_contract": archived,
            "archived_models": [model], "archived_evidence": evidence,
        }]}, "source_to_reference": {"cases": [{"target_id": "synthetic-target", "status": "matched"}]}})
        self.grade["evidence"][0]["files"] = [evidence]
        self.store(self.grade_path, self.grade)
        with self.assertRaisesRegex(ValueError, "outside the pinned training inputs or run originals"):
            self.load_grade()
        checked = self.load_grade(expected_assessment_preflight_sha256=receipt["sha256"])
        self.assertEqual(checked["assessment"]["evidence"][0]["files"], [evidence])


if __name__ == "__main__":
    unittest.main()
