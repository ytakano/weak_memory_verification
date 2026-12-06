"""Synthetic checks for the rerun's evidence and generation boundaries."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from analysis import p3_rerun_acceptance as acceptance
from analysis import p3_rerun_freeze as freeze


RUN_ID = "71ce93b0-4d96-4f92-87ce-59a7ecd0db6c"


class AcceptanceTest(unittest.TestCase):
    def setUp(self):
        self.workspace = TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name).resolve()
        self.directory = acceptance.run_directory(RUN_ID)

    def store(self, relative, payload):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload if isinstance(payload, bytes) else json.dumps(payload).encode())
        return acceptance.reference(self.root, relative)

    def test_guide_phase_wrapper_matches_the_same_payload(self):
        memo = {"summary": "static memo", "model_asset_id": None}
        self.assertTrue(acceptance.outcome_schema(memo, "preparation"))
        self.assertTrue(acceptance.outcome_schema({"preparation": memo}, "preparation"))
        self.assertFalse(acceptance.outcome_schema({"preparation": memo, "analysis": {}}, "preparation"))

    def test_metadata_receipt_does_not_open_the_submission_payload(self):
        declared = {"path": "submission-0001.txt", "sha256": "declared"}
        outcome = {"final_submission_file": "assets/submission-0001.txt", "final_submission_sha256": "declared"}
        saved = {declared["path"]: {"path": str(self.directory / "assets" / declared["path"]), "sha256": "declared"}}
        events = [{"sequence": 1, "call_id": "once", "operation": "submit", "current_submission": declared}]
        with patch.object(acceptance, "reference", side_effect=AssertionError("payload was read")):
            self.assertEqual(acceptance.final_submission(self.root, self.directory, events, saved, outcome,
                                                        metadata_only=True), saved[declared["path"]])

    def test_the_last_retraction_leaves_no_submission_even_after_sequence_gap(self):
        first = self.store(self.directory / "assets/submission-0001.txt", b"first")
        events = [
            {"sequence": 1, "call_id": "first", "operation": "submit",
             "current_submission": {"path": "submission-0001.txt", "sha256": first["sha256"]}},
            {"sequence": 3, "call_id": "third", "operation": "retract", "current_submission": None},
        ]
        self.assertIsNone(acceptance.final_submission(self.root, self.directory, events, {}, {}))
        outcome = {"final_submission_file": "assets/submission-0001.txt", "final_submission_sha256": first["sha256"]}
        with self.assertRaisesRegex(ValueError, "terminal submission disagrees"):
            acceptance.final_submission(self.root, self.directory, events, {}, outcome)

    def test_final_unparseable_submission_does_not_resurrect_older_bytes(self):
        files = {name: self.store(self.directory / "assets" / name, data) for name, data in (
            ("submission-0001.txt", b'{"summary":"earlier","model_asset_id":null}'),
            ("submission-0002.txt", b"unparseable"),
        )}
        events = [{"sequence": index, "call_id": str(index), "operation": "submit",
                   "current_submission": {"path": name, "sha256": files[name]["sha256"]}}
                  for index, name in enumerate(files, 1)]
        name = "submission-0002.txt"
        outcome = {"final_submission_file": f"assets/{name}", "final_submission_sha256": files[name]["sha256"]}
        self.assertEqual(acceptance.final_submission(self.root, self.directory, events, {name: files[name]}, outcome),
                         files[name])

    def test_reusable_bytes_require_same_generation_independent_grade(self):
        core = {"generation": acceptance.GENERATION, "component": "T04", "replicate": 1, "method": "A0",
                "skill_condition": "S0"}
        assignment = {**core, "phase": "analysis", "stage": "P3a", "preparation_assignment_id": "preparation"}
        prepared = {**core, "phase": "preparation", "study_stage": "P3a", "assignment_id": "preparation", "run_id": RUN_ID}
        asset = self.store(self.directory / "assets/submission-0001.txt", b"accepted memo")
        manifest = self.store(self.directory / "assets-manifest.json", {
            "generation": acceptance.GENERATION, "stage": "P3a", "assignment_id": "preparation", "run_id": RUN_ID,
            "files": [{"path": "submission-0001.txt", "sha256": asset["sha256"]}],
        })
        record = self.store(self.directory / "record.json", {
            **prepared, "run_state": "finished", "assets_manifest_file": "assets-manifest.json",
            "assets_manifest_sha256": manifest["sha256"], "result": {"stop_reason": "REVIEW_COMPLETED"},
        })
        with self.assertRaises(acceptance.PreparationPending):
            acceptance.load_preparation_handoff(self.root, assignment, RUN_ID)
        grade_path = acceptance.ADJUDICATION / "P3a" / f"{RUN_ID}.json"
        grade = {**prepared, "schema_version": 1, "record_sha256": record["sha256"],
                 "rubric_sha256": acceptance.RUBRIC["sha256"], "judge": "independent",
                 "graded_at": "2026-12-06T00:00:00Z", "artifact_status": "rejected", "reusable": False, "accepted_files": []}
        self.store(grade_path, grade)
        self.assertEqual(acceptance.load_preparation_handoff(self.root, assignment, RUN_ID)[1], {})
        accepted = {**grade, "artifact_status": "accepted", "reusable": True, "accepted_files": [asset]}
        self.store(grade_path, {**accepted, "generation": "P3"})
        with self.assertRaisesRegex(ValueError, "grade does not match"):
            acceptance.load_preparation_handoff(self.root, assignment, RUN_ID)
        self.store(grade_path, accepted)
        self.assertEqual(acceptance.load_preparation_handoff(self.root, assignment, RUN_ID)[1],
                         {"submission-0001.txt": b"accepted memo"})
        self.store(self.directory / "assets/submission-0001.txt", b"changed")
        with self.assertRaisesRegex(ValueError, "asset SHA-256 mismatch"):
            acceptance.load_preparation_handoff(self.root, assignment, RUN_ID)

    def test_public_observations_are_tied_to_a_graded_run(self):
        checked = {"records": {"assignment": {"run_id": RUN_ID, "grade": {"path": "grade.json", "sha256": "digest"}}}}
        approval = {"approved_by": "evaluator", "approved_at": "2026-12-06T00:00:00Z", "observations": [{
            "observation_id": "O1", "run_ids": [RUN_ID], "mechanism": "CAS failure",
            "observation": "A failed CAS returns the observed value.", "applicability": "CAS wrappers",
        }]}
        with patch.object(acceptance, "require_stage_audit", return_value=({"path": "audit.json"}, checked)):
            observed = acceptance.public_observations(self.root, approval)
            self.assertEqual(observed["evaluator_grade_refs"], {RUN_ID: checked["records"]["assignment"]["grade"]})
            approval["observations"][0]["observation"] = "benchmark/sealed/case"
            with self.assertRaisesRegex(ValueError, "must be sanitized"):
                acceptance.public_observations(self.root, approval)

    def test_frozen_delivery_rejects_old_skill_even_if_digest_matches(self):
        row = {"stage": "E1", "skill_condition": "S1", "evaluation": "A", "method": "A0"}
        delivery = {"files": [{"path": "skills/evaluated/v1/A0/SKILL.md", "destination": "skill/SKILL.md",
                               "sha256": "digest"}], "upstream_assets": []}
        with self.assertRaisesRegex(ValueError, "main delivery contains"):
            freeze.verify_delivery("new", row, delivery, {"A0": {"sha256": "digest"}})

    def test_x13_supplement_adds_only_registered_parameter_evidence(self):
        changes = {
            "EA301": {"CONSUMERS": {"from": 2, "to": 3}},
            "EA302": {"POP_LIMIT": {"from": 2, "to": 3}},
            "EA303": {"REUSE": {"from": 1, "to": 0}},
        }
        cases = ("EA122", *changes)
        design = {"eval_a": {"comparisons": {
            case: {"parameter_changes_from_e1": change} for case, change in changes.items()
        }}}
        metadata = {"cases": [
            {"case_id": case, "status": "adopted", "uses": ["x13"],
             "snapshot": {"sha256": case}, "case_record": {"sha256": "oracle-" + case}}
            for case in cases
        ]}
        compatibility = self.store(acceptance.ADJUDICATION / "compatibility.json", {
            "generation": acceptance.GENERATION, "reviewer": "independent", "reviewed_at": "2026-12-06T00:00:00Z",
            "rationale": "four cases", "method": "A1", "excluded_higher_ranked_methods": {},
            "cases": {case: {"snapshot_sha256": case, "oracle_record_sha256": "oracle-" + case,
                             "parameter_changes_from_e1": changes.get(case, {}), "rationale": "compatible"}
                      for case in cases},
        })
        ranked = [{"method": "A1", "support": [{"run_id": RUN_ID, "parameters_demonstrated": []}]}]
        choice = {"method": "A1", "run_ids": [RUN_ID], "rationale": "registered pilot"}
        choices = {"X7": choice, "X13": choice | {"compatibility_evidence": compatibility}}
        with self.assertRaisesRegex(ValueError, "no public support"):
            freeze.validate_auxiliary(self.root, choices, ranked, metadata, design)

        qualification = {"path": "review.json", "sha256": "independent-review"}
        choices["X13"]["qualification_evidence"] = qualification
        with patch.object(freeze.p3_rerun_x13, "verified_parameters", return_value={"CONSUMERS"}) as verify:
            self.assertEqual(freeze.validate_auxiliary(self.root, choices, ranked, metadata, design), choices)
            verify.assert_called_once_with(self.root, qualification, "A1")

        choices["X13"]["run_ids"] = ["unregistered"]
        with self.assertRaisesRegex(ValueError, "not supported by the new public pilots"):
            freeze.validate_auxiliary(self.root, choices, ranked, metadata, design)


if __name__ == "__main__":
    unittest.main()
