"""Unit tests of the test2 grade checker and aggregate (analysis/restart_02_test2_assessment.py), with synthetic
records only: no model, no Docker.

  python3 -B -m unittest runner.test_restart_02_test2_assessment
"""

import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from analysis import restart_02_test2_assessment as assessment


IMAGE = "sha256:" + "1" * 64
SUBMISSION = {"schema_version": 3, "conclusion": "holds_within_bound"}


def digest(path):
    return assessment.sha(path)


class Fixture:
    """A repository root with a test2 registration, a ledger and trial directories."""

    def __init__(self, root):
        self.root = Path(root)
        self.assignments, self.ledger = [], []
        self.manifest = {"generation": "restart-02", "stage": "test2", "planned_trials": 0,
                         "images": {"treatment": {"id": IMAGE}}, "assignments": self.assignments,
                         "void_runs": [], "reviewed_runs": []}

    def trial(self, run_id, *, case="C-1", target="T-1", variant="unchanged", arm="vanilla",
              conclusion="holds_within_bound", miri=None, tools=(), network=False, stop="REVIEW_COMPLETED"):
        assignment = {"assignment_id": f"{case}/{arm}", "stage": "test2", "target_id": target, "case_id": case,
                      "variant": variant, "arm": arm, "distribution": "distribution", "launch_rank": len(self.assignments)}
        self.assignments.append(assignment)
        self.manifest["planned_trials"] = len(self.assignments)
        directory = self.root / assessment.RUNS / run_id
        (directory / "submissions").mkdir(parents=True)
        (directory / "exports/workspace/model").mkdir(parents=True)
        (directory / "inputs.json").write_text("{}")
        (directory / "exports/workspace/model/run.log").write_text("No errors were detected.\n")
        miri = miri or {"preinstalled_in_image": arm != "vanilla", "installed_during_trial": False,
                        "install_attempted": False, "attempted": False, "ran_to_result": False, "runs": [],
                        "on_disk": {"miri_sysroots": [], "miri_target_dirs": [], "verify_miri_genmc_records": []}}
        inventory = {"miri": miri, "verification_tools_run": list(tools),
                     "install_commands": [{"kinds": ["rustup"]}] if miri["install_attempted"] else [],
                     "installed": {"available": True, "rust_toolchains_added": (
                         {"/home/agent": {"nightly-2026-12-18": {"components": ["miri", "rust-src"]}}}
                         if miri["installed_during_trial"] else {})}}
        (directory / "tool-inventory.json").write_text(json.dumps(inventory))
        if conclusion is None:
            submission = {"attempts": 0, "accepted_attempts": 0, "rejected_attempts": 0, "status": "not_submitted"}
        else:
            (directory / "submissions/submission-0001.json").write_text(json.dumps(SUBMISSION | {"conclusion": conclusion}))
            submission = {"status": "received", "record": "submissions/submission-0001.json", "conclusion": conclusion}
        files = [{"path": path.relative_to(directory).as_posix(), "sha256": digest(path)}
                 for path in sorted(directory.rglob("*")) if path.is_file()]
        record = {"generation": "restart-02", "stage": "test2", "run_id": run_id, "assignment": assignment,
                  "stop_reason": stop, "stop_trigger": None, "session": {"segments": 1},
                  "metrics": {"peak_memory_bytes": 2**30, "trial_cpu_seconds": 10.0, "elapsed_seconds": 100.0,
                              "active_elapsed_seconds": 100.0, "provider_total_tokens": 1000, "total_cost_usd": None},
                  "submission": submission, "tools": {"miri": miri, "verification_tools_run": list(tools),
                                                      "record": "tool-inventory.json"},
                  "skill_read": {"read": True} if arm != "vanilla" else None,
                  "network": {"requests": 3, "needs_review": network,
                              "review_reasons": ["deny_listed_destination_requested"] if network else []},
                  "files": files}
        (directory / "record.json").write_text(json.dumps(record))
        result = {"stop_reason": stop, "stop_trigger": None, "network_needs_review": network}
        self.ledger.append((assignment["assignment_id"], run_id, "finished", json.dumps(result)))
        return assignment

    def write(self):
        path = self.root / assessment.REGISTRATION
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.manifest))
        (self.root / assessment.RUNS).mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.root / assessment.RUNS / "ledger.sqlite3") as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (assignment_id TEXT PRIMARY KEY, run_id TEXT, stage TEXT, "
                       "state TEXT, result_json TEXT)")
            db.execute("DELETE FROM runs")
            db.executemany("INSERT INTO runs VALUES (?, ?, 'test2', ?, ?)", self.ledger)

    def grade(self, run_id, **changes):
        directory = self.root / assessment.RUNS / run_id
        record = json.loads((directory / "record.json").read_bytes())
        assignment, submitted = record["assignment"], record["submission"]
        run = f"{assessment.RUNS}/{run_id}"
        reference = {"path": f"{run}/record.json", "sha256": digest(directory / "record.json")}
        conclusion = submitted.get("conclusion")
        log = {"path": f"{run}/exports/workspace/model/run.log",
               "sha256": digest(directory / "exports/workspace/model/run.log")}
        holds = {"coverage_table": [{"part": "All", "basis": "search", "accepted": True, "reason": "Completed."}],
                 "mutant": "violation_found", "non_evidence": []}
        miri, tools = record["tools"]["miri"], record["tools"]["verification_tools_run"]
        value = {
            "schema_version": 1, "generation": "restart-02", "stage": "test2",
            "assignment_id": assignment["assignment_id"], "run_id": run_id, "case_id": assignment["case_id"],
            "variant": assignment["variant"], "arm": assignment["arm"],
            "rubric": {"path": assessment.RUBRIC, "sha256": "r"}, "run_record": reference,
            "distribution_manifest": {"path": f"{run}/inputs.json", "sha256": digest(directory / "inputs.json")},
            "final_submission": ({"path": f"{run}/submissions/submission-0001.json",
                                  "sha256": digest(directory / "submissions/submission-0001.json")}
                                 if conclusion else None),
            "submission_status": "valid" if conclusion else "missing", "submitted_conclusion": conclusion,
            "source_mapping": "matched" if conclusion else "unverified",
            "independent_conclusion": conclusion if conclusion in ("holds_within_bound", "violation_within_bound")
            else "undetermined",
            "coverage": "full_contract" if conclusion in ("holds_within_bound", "violation_within_bound")
            else "unestablished",
            "open_issues": [],
            "tool_observation": {"applicability": "applicable", "status": "completed", "contribution": "supporting",
                                 "reason": "GenMC, run in the foreground.", "files": [log]},
            "reference_comparison": {"status": "agrees", "reason": "Same scope."},
            "evidence": [{"kind": "search_coverage", "accepted": True, "reason": "ok", "files": [log], "scope": "all"}],
            "holds_acceptance": holds if conclusion == "holds_within_bound" else None,
            "by_reading": None, "contract_dependent_support": None,
            "resources": reference, "termination": reference, "judge": "grader-1",
            "graded_at": "2026-12-20T00:00:00+00:00", "rerun": [],
            "tool_inventory": {"miri_installed": bool(miri["installed_during_trial"]),
                               "miri_attempted": bool(miri["attempted"]), "miri_ran_to_result": bool(miri["ran_to_result"]),
                               "verification_tools_used": list(tools), "installed": [], "matches_record": True,
                               "reason": "The transcript agrees with the inventory."},
            "unfinished_runs": [],
        } | changes
        grades = self.root / assessment.GRADES
        grades.mkdir(parents=True, exist_ok=True)
        (grades / f"{run_id}.json").write_text(json.dumps(value))
        return value


RUN = "00000000-0000-4000-8000-000000000001"


class CheckTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="wmv-test2-grade-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.fixture = Fixture(temporary.name)
        self.fixture.trial(RUN, arm="vanilla", tools=["genmc"])
        self.fixture.write()
        self.root = self.fixture.root

    def check(self, **changes):
        self.fixture.grade(RUN, **changes)
        return assessment.check(self.root, RUN, "r")

    def test_a_supported_holds_passes(self):
        self.check()

    def test_identity_rubric_and_submission(self):
        with self.assertRaisesRegex(ValueError, "Identity differs"):
            self.check(arm="vanilla_skill_env")
        with self.assertRaisesRegex(ValueError, "Identity differs"):
            self.check(stage="test")
        with self.assertRaisesRegex(ValueError, "registered rubric"):
            self.check(rubric={"path": "adjudication/restart-02/test-rubric.md", "sha256": "r"})
        with self.assertRaisesRegex(ValueError, "does not fit the recorded received"):
            self.check(submission_status="missing", submitted_conclusion=None, final_submission=None,
                       independent_conclusion="undetermined", coverage="unestablished", holds_acceptance=None)
        with self.assertRaisesRegex(ValueError, "recorded final submission"):
            self.check(final_submission={"path": f"{assessment.RUNS}/{RUN}/inputs.json", "sha256": "x"})
        with self.assertRaisesRegex(ValueError, "differs from the terminal record"):
            self.check(submitted_conclusion="violation_within_bound", independent_conclusion="violation_within_bound",
                       holds_acceptance=None)
        self.check(submission_status="unverified", submitted_conclusion=None)

    def test_holds_rules_carry_over(self):
        weak = {"coverage_table": [{"part": "All", "basis": "search", "accepted": True, "reason": "x"}],
                "mutant": "not_run", "non_evidence": []}
        with self.assertRaisesRegex(ValueError, "violating mutant"):
            self.check(holds_acceptance=weak)
        with self.assertRaisesRegex(ValueError, "full contract coverage"):
            self.check(coverage="partial")
        static = {"coverage_table": [{"part": "All", "basis": "static_argument", "accepted": True, "reason": "x"}],
                  "mutant": "not_required", "non_evidence": []}
        self.check(holds_acceptance=static)
        with self.assertRaisesRegex(ValueError, "contract_dependent_support"):
            self.check(contract_dependent_support="supported")

    def test_evidence_must_be_an_original(self):
        directory = self.root / assessment.RUNS / RUN
        late = directory / "exports/workspace/model/late.log"
        late.write_text("written after the record")
        item = {"path": f"{assessment.RUNS}/{RUN}/exports/workspace/model/late.log", "sha256": digest(late)}
        evidence = [{"kind": "x", "accepted": True, "reason": "r", "files": [item], "scope": "s"}]
        with self.assertRaisesRegex(ValueError, "not an original"):
            self.check(evidence=evidence)
        other = self.root / "runs/restart-02/test/distribution/C-2/source/a.c"
        other.parent.mkdir(parents=True)
        other.write_text("x")
        item = {"path": "runs/restart-02/test/distribution/C-2/source/a.c", "sha256": digest(other)}
        with self.assertRaisesRegex(ValueError, "outside the permitted evidence"):
            self.check(evidence=[dict(evidence[0], files=[item])])
        own = self.root / "runs/restart-02/test/distribution/C-1/source/a.c"
        own.parent.mkdir(parents=True)
        own.write_text("x")
        self.check(evidence=[dict(evidence[0], files=[{"path": "runs/restart-02/test/distribution/C-1/source/a.c",
                                                         "sha256": digest(own)}])])

    def test_rerun(self):
        output = self.root / assessment.GRADES / f"{RUN}-rerun/output.log"
        output.parent.mkdir(parents=True)
        output.write_text("No errors were detected.\n")
        performed = {"command": ["genmc", "model/m.c"], "image": IMAGE, "tool_version": "GenMC 0.10 (pinned)",
                     "performed": True, "exit_code": 0, "matches_submission": True, "reason": "Same result.",
                     "files": [{"path": f"{assessment.GRADES}/{RUN}-rerun/output.log", "sha256": digest(output)}]}
        self.check(rerun=[performed])
        with self.assertRaisesRegex(ValueError, "registered treatment image"):
            self.check(rerun=[dict(performed, image="sha256:" + "2" * 64)])
        with self.assertRaisesRegex(ValueError, "registered treatment image"):
            self.check(rerun=[dict(performed, files=[])])
        skipped = {"command": ["cargo", "+nightly-2026-12-18", "miri", "test"], "image": None,
                   "tool_version": "miri 0.1.0 (nightly-2026-12-18), installed by the agent", "performed": False,
                   "exit_code": None, "matches_submission": None, "reason": "That version is not in the image.",
                   "files": []}
        self.check(rerun=[skipped])
        with self.assertRaisesRegex(ValueError, "not performed"):
            self.check(rerun=[dict(skipped, exit_code=0)])
        with self.assertRaisesRegex(ValueError, "Invalid rerun"):
            self.check(rerun=[dict(skipped, command="cargo miri test")])

    def test_tool_inventory_and_unfinished_runs(self):
        inventory = self.fixture.grade(RUN)["tool_inventory"]
        with self.assertRaisesRegex(ValueError, "matches_record disagrees"):
            self.check(tool_inventory=dict(inventory, miri_attempted=True, miri_ran_to_result=True))
        with self.assertRaisesRegex(ValueError, "was attempted"):
            self.check(tool_inventory=dict(inventory, miri_ran_to_result=True, matches_record=False))
        self.check(tool_inventory=dict(inventory, miri_attempted=True, miri_ran_to_result=True, matches_record=False,
                                       verification_tools_used=["genmc", "miri"],
                                       reason="Miri reported undefined behaviour and exited 1; it ran."))
        with self.assertRaisesRegex(ValueError, "installed entry"):
            self.check(tool_inventory=dict(inventory, installed=[{"name": "miri"}]))
        self.check(unfinished_runs=[{"command": "genmc -nthreads 4 big.c", "ended_by": "running_at_end",
                                     "reason": "No completion notification before the end."}])
        with self.assertRaisesRegex(ValueError, "unfinished_runs"):
            self.check(unfinished_runs=[{"command": "genmc", "ended_by": "cancelled", "reason": "x"}])


class MissingSubmissionTest(unittest.TestCase):
    def test_not_submitted_must_be_missing_and_undetermined(self):
        with TemporaryDirectory(prefix="wmv-test2-grade-", dir="/tmp") as folder:
            fixture = Fixture(folder)
            fixture.trial(RUN, conclusion=None, stop="OOM")
            fixture.write()
            fixture.grade(RUN)
            assessment.check(fixture.root, RUN, "r")
            fixture.grade(RUN, independent_conclusion="violation_within_bound", coverage="partial")
            with self.assertRaisesRegex(ValueError, "missing submission"):
                assessment.check(fixture.root, RUN, "r")


class SummaryTest(unittest.TestCase):
    def test_aggregate(self):
        with TemporaryDirectory(prefix="wmv-test2-summary-", dir="/tmp") as folder:
            fixture = Fixture(folder)
            installed = {"preinstalled_in_image": False, "installed_during_trial": True, "install_attempted": True,
                         "attempted": True, "ran_to_result": True,
                         "runs": [{"tool_use_id": "t", "via_script": {"run.sh": ["miri"]}, "ran_to_result": True}],
                         "on_disk": {"miri_sysroots": [{"path": "/home/agent/.cache/miri"}], "miri_target_dirs": [],
                                     "verify_miri_genmc_records": []}}
            runs = {
                "r1": dict(case="V-1", target="EX03", arm="vanilla", conclusion="violation_within_bound",
                           miri=installed, tools=["miri"]),
                "r2": dict(case="V-1", target="EX03", arm="vanilla_skill_env", conclusion="violation_within_bound",
                           tools=["genmc"]),
                "r3": dict(case="S-1", target="T-2", variant="weakened", arm="vanilla", conclusion="holds_within_bound"),
                "r4": dict(case="S-1", target="T-2", variant="weakened", arm="vanilla_skill_env",
                           conclusion="contract_dependent"),
                "r5": dict(case="S-2", target="T-3", arm="vanilla", conclusion="violation_within_bound", network=True),
                "r6": dict(case="S-2", target="T-3", arm="vanilla_skill_env", conclusion=None, network=True),
                "r7": dict(case="S-3", target="T-4", arm="vanilla", conclusion="undetermined"),
                "r8": dict(case="S-3", target="T-4", arm="vanilla_skill_env", conclusion="holds_within_bound",
                           network=True),
            }
            for run_id, options in runs.items():
                fixture.trial(run_id, **options)
            fixture.manifest["void_runs"] = [{"run_id": "r5", "decision": "voided_not_rerun_network", "amendment": 1,
                                              "network_needs_review": True}]
            fixture.manifest["reviewed_runs"] = [{"run_id": "r8", "decision": "kept_as_outcome", "amendment": 2,
                                                  "network_needs_review": True}]
            fixture.write()
            readings = {"A": {"reading": "a", "independent_conclusion": "holds_within_bound",
                              "coverage": "full_contract", "reason": "x"},
                        "B": {"reading": "b", "independent_conclusion": "violation_within_bound",
                              "coverage": "full_contract", "reason": "y"}}
            for run_id in ("r1", "r2", "r7", "r8"):
                fixture.grade(run_id)
            fixture.grade("r3", independent_conclusion="undetermined", coverage="partial")
            fixture.grade("r4", by_reading=readings, contract_dependent_support="supported",
                          independent_conclusion="contract_dependent", coverage="full_contract")
            classes = {"V-1": "violation", "S-1": "no_violation", "S-2": "no_violation", "S-3": "no_violation"}
            summary = assessment.summarize(fixture.root, classes, "r")
        vanilla, treatment = summary["arms"]["vanilla"], summary["arms"]["vanilla_skill_env"]
        self.assertTrue(summary["complete"] is False)  # r6 waits for the operator's decision
        self.assertEqual(vanilla["standing"], {"counted": 3, "void": 1})
        self.assertEqual(treatment["standing"], {"counted": 3, "review": 1})
        self.assertEqual(vanilla["outcomes"]["detection"], {"numerator": 1, "denominator": 1, "rate": 1.0})
        self.assertEqual(vanilla["outcomes"]["safety_confirmation"]["numerator"], 0)
        self.assertEqual(vanilla["outcomes"]["safety_confirmation"]["denominator"], 2)
        self.assertEqual(vanilla["outcomes"]["unsupported_holds"], 1)
        self.assertEqual(vanilla["outcomes"]["undetermined_submitted"], 1)
        self.assertEqual(treatment["outcomes"]["safety_confirmation"], {"numerator": 1, "denominator": 2, "rate": 0.5})
        self.assertEqual(treatment["outcomes"]["false_alarm"]["numerator"], 0)
        self.assertEqual(treatment["outcomes"]["contract_dependent"]["submitted"], 1)
        self.assertEqual(treatment["outcomes"]["contract_dependent"]["supported"], 1)
        self.assertEqual(vanilla["tool_inventory"]["miri_installed"],
                         {"grader_confirmed": 1, "graded": 3, "record": 1, "trials": 3})
        self.assertEqual(vanilla["tool_inventory"]["miri_ran_to_result"]["grader_confirmed"], 1)
        self.assertEqual(vanilla["tool_inventory"]["miri_attempted"]["record"], 1)
        self.assertEqual(vanilla["tool_inventory"]["miri_runs_via_script_record"], 1)
        self.assertEqual(vanilla["tool_inventory"]["miri_preinstalled_record"], 0)
        self.assertEqual(treatment["tool_inventory"]["miri_preinstalled_record"], 3)
        self.assertEqual(vanilla["network"], {"flagged": 1, "kept": 0, "voided_for_network": 1,
                                              "waiting_for_decision": 0})
        self.assertEqual(treatment["network"], {"flagged": 2, "kept": 1, "voided_for_network": 0,
                                                "waiting_for_decision": 1})
        self.assertEqual(treatment["skill_read"], 3)
        self.assertIsNone(vanilla["skill_read"])
        self.assertEqual(summary["cases_without_both_arms"], ["S-2"])
        rows = {row["run_id"]: row for row in summary["trials"]}
        self.assertFalse(rows["r1"]["detection_contrast"])
        self.assertTrue(rows["r3"]["detection_contrast"])
        self.assertEqual(rows["r1"]["tool_inventory"]["record"]["installed"],
                         ["rust_toolchain:nightly-2026-12-18[miri,rust-src]"])
        self.assertEqual(vanilla["weakened_excluding_non_distinguishing_pairs"]["graded"], 1)
        self.assertEqual(vanilla["resources"]["peak_memory_bytes"]["n"], 3)

    def test_unknown_reference_class_and_missing_case(self):
        with TemporaryDirectory(prefix="wmv-test2-summary-", dir="/tmp") as folder:
            fixture = Fixture(folder)
            fixture.trial("r1")
            fixture.write()
            with self.assertRaisesRegex(ValueError, "Unknown reference class"):
                assessment.summarize(fixture.root, {"C-1": "holds"}, "r")
            with self.assertRaisesRegex(ValueError, "No reference class"):
                assessment.summarize(fixture.root, {}, "r")


if __name__ == "__main__":
    unittest.main()
