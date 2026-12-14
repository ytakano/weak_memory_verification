"""Check restart-02 test grades against the terminal records (rubric: adjudication/restart-02/test-rubric.md).

The training checker (analysis/restart_02_assessment.py) stays unchanged; this one adds the test's fourth
conclusion, the arm, and the acceptance records of D-08 to D-10.
"""
import argparse
import json
from pathlib import Path

from .restart_02_assessment import (
    APPLICABILITY, CONTRIBUTION, COVERAGE, MAPPING, REFERENCE, ROOT, STATUS, SUBMISSION, pinned, sha,
)

GENERATION = "restart-02"
TEST = f"runs/{GENERATION}/test"
RUNS = f"{TEST}/runs"
DISTRIBUTIONS = {"distribution", "distribution-weakened"}  # Unchanged and weakened cases.
INSPECTION = f"{TEST}/contract-inspection"  # Per-target inspection records of the contracts (D-12).
GRADES = f"adjudication/{GENERATION}/test-grades"
RUBRIC = f"adjudication/{GENERATION}/test-rubric.md"
CONCLUSIONS = {"holds_within_bound", "violation_within_bound", "contract_dependent", "undetermined"}
ARMS = {"skill", "no_skill_no_docs"}
BASIS = {"search", "theorem", "static_argument", "none"}
MUTANT = {"violation_found", "no_violation", "not_run", "not_required"}
SUPPORT = {"supported", "wording_decides", "not_settled", "same_conclusion"}
KEYS = {"schema_version", "generation", "stage", "assignment_id", "run_id", "case_id", "variant", "arm", "rubric",
        "run_record", "distribution_manifest", "final_submission", "submission_status", "submitted_conclusion",
        "source_mapping", "independent_conclusion", "coverage", "open_issues", "tool_observation",
        "reference_comparison", "evidence", "holds_acceptance", "by_reading", "contract_dependent_support",
        "resources", "termination", "judge", "graded_at"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def check_holds(grade):
    claimed = {grade["submitted_conclusion"], grade["independent_conclusion"]}
    acceptance = grade["holds_acceptance"]
    if "holds_within_bound" not in claimed:
        if acceptance is not None:
            raise ValueError("holds_acceptance is only for a holds conclusion")
        return
    if (not isinstance(acceptance, dict) or set(acceptance) != {"coverage_table", "mutant", "non_evidence"}
            or acceptance["mutant"] not in MUTANT or not isinstance(acceptance["coverage_table"], list)
            or not isinstance(acceptance["non_evidence"], list)
            or not all(text(item) for item in acceptance["non_evidence"])):
        raise ValueError("Invalid holds_acceptance")
    for part in acceptance["coverage_table"]:
        if (not isinstance(part, dict) or set(part) != {"part", "basis", "accepted", "reason"}
                or part["basis"] not in BASIS or type(part["accepted"]) is not bool
                or not text(part["part"]) or not text(part["reason"])):
            raise ValueError("Invalid coverage table entry")
    if grade["independent_conclusion"] == "holds_within_bound":
        table = acceptance["coverage_table"]
        if not table or not all(part["accepted"] and part["basis"] != "none" for part in table):
            raise ValueError("An independent holds needs every part of the coverage table accepted")
        searched = any(part["basis"] == "search" for part in table)
        if acceptance["mutant"] not in ({"violation_found"} if searched else {"violation_found", "not_required"}):
            raise ValueError("An independent holds that rests on a search needs a violating mutant")


def check_readings(grade):
    claimed = {grade["submitted_conclusion"], grade["independent_conclusion"]}
    readings, support = grade["by_reading"], grade["contract_dependent_support"]
    if "contract_dependent" not in claimed:
        if readings is not None:
            raise ValueError("by_reading is only for a contract_dependent conclusion")
    else:
        if not isinstance(readings, dict) or len(readings) < 2:
            raise ValueError("by_reading needs two or more readings")
        for name, reading in readings.items():
            if (not text(name) or not isinstance(reading, dict)
                    or set(reading) != {"reading", "independent_conclusion", "coverage", "reason"}
                    or reading["independent_conclusion"] not in CONCLUSIONS - {"contract_dependent"}
                    or reading["coverage"] not in COVERAGE or not text(reading["reading"])
                    or not text(reading["reason"])):
                raise ValueError("Invalid by_reading entry")
        if grade["independent_conclusion"] == "contract_dependent":
            settled = {reading["independent_conclusion"] for reading in readings.values()}
            if "undetermined" in settled or len(settled) < 2:
                raise ValueError("An independent contract_dependent needs settled, differing readings")
    if grade["submitted_conclusion"] == "contract_dependent":
        if support not in SUPPORT:
            raise ValueError("A submitted contract_dependent needs contract_dependent_support")
        independent = grade["independent_conclusion"]
        if (support == "supported") != (independent == "contract_dependent"):
            raise ValueError("contract_dependent_support disagrees with the independent conclusion")
        if support == "not_settled" and independent != "undetermined":
            raise ValueError("not_settled requires an undetermined independent conclusion")
        if support == "same_conclusion":
            shared = {reading["independent_conclusion"] for reading in readings.values()}
            if len(shared) != 1 or independent not in shared | {"undetermined"}:
                raise ValueError("same_conclusion requires one shared reading conclusion or undetermined")
    elif support is not None:
        raise ValueError("contract_dependent_support is only for a submitted contract_dependent")


def check(root, run_id, rubric_sha256):
    grade = json.loads((root / GRADES / f"{run_id}.json").read_bytes())
    if set(grade) != KEYS:
        raise ValueError(f"Keys differ: {sorted(set(grade) ^ KEYS)}")
    directory = f"{RUNS}/{run_id}"
    record_ref = {"path": f"{directory}/record.json", "sha256": sha(root / directory / "record.json")}
    record = json.loads((root / directory / "record.json").read_bytes())
    assignment = record["assignment"]
    originals = {item["path"]: item["sha256"] for item in record["files"]}
    if (grade["schema_version"] != 1 or grade["generation"] != GENERATION or grade["stage"] != "test"
            or grade["run_id"] != run_id or grade["assignment_id"] != assignment["assignment_id"]
            or grade["case_id"] != assignment["case_id"] or grade["variant"] != assignment["variant"]
            or grade["arm"] != assignment["arm"] or grade["arm"] not in ARMS):
        raise ValueError("Identity differs from the terminal record")
    if grade["rubric"] != {"path": RUBRIC, "sha256": rubric_sha256}:
        raise ValueError("The grade does not bind the registered rubric")
    if not grade["run_record"] == grade["resources"] == grade["termination"] == record_ref:
        raise ValueError("run_record, resources and termination must reference the terminal record")
    if grade["distribution_manifest"] != {"path": f"{directory}/inputs.json", "sha256": originals["inputs.json"]}:
        raise ValueError("The input receipt differs from the terminal originals")
    asset = (record.get("submission") or {}).get("asset")
    expected = asset and {"path": f"{directory}/assets/{asset['path']}", "sha256": asset["sha256"]}
    status = grade["submission_status"]
    if status not in SUBMISSION or (status == "valid") != (grade["submitted_conclusion"] is not None):
        raise ValueError("Submission status and submitted conclusion disagree")
    if status == "missing":
        if grade["final_submission"] is not None or asset or grade["independent_conclusion"] != "undetermined":
            raise ValueError("A missing submission cannot carry a submission or a determined conclusion")
    elif grade["final_submission"] != expected:
        raise ValueError("The graded submission differs from the recorded final asset")
    if status == "valid" and (grade["submitted_conclusion"] != record["submission"]["conclusion"]
                              or grade["submitted_conclusion"] not in CONCLUSIONS):
        raise ValueError("The submitted conclusion differs from the terminal record")
    if (grade["source_mapping"] not in MAPPING or grade["independent_conclusion"] not in CONCLUSIONS
            or grade["coverage"] not in COVERAGE or not isinstance(grade["open_issues"], list)):
        raise ValueError("Invalid technical judgement fields")
    if grade["independent_conclusion"] == "holds_within_bound" and grade["coverage"] != "full_contract":
        raise ValueError("A holds conclusion needs full contract coverage")
    check_holds(grade)
    check_readings(grade)
    tool, reference = grade["tool_observation"], grade["reference_comparison"]
    if (tool["applicability"] not in APPLICABILITY or tool["status"] not in STATUS
            or tool["contribution"] not in CONTRIBUTION or not text(tool["reason"])
            or reference["status"] not in REFERENCE or not text(reference["reason"])):
        raise ValueError("Invalid tool observation or reference comparison")
    if assignment["distribution"] not in DISTRIBUTIONS:
        raise ValueError("Unknown distribution")
    allowed = (directory, f"benchmark/public/restart-01/{assignment['case_id']}",
               f"adjudication/restart-01/reference-cases/{assignment['case_id']}",
               f"{TEST}/{assignment['distribution']}/{assignment['case_id']}",
               f"{TEST}/{assignment['distribution']}/manifest.json",
               f"{INSPECTION}/{assignment['target_id']}.json")
    for item in tool["files"]:
        pinned(root, item, allowed)
    if not grade["evidence"]:
        raise ValueError("No evidence entries")
    for entry in grade["evidence"]:
        if not {"kind", "accepted", "reason", "files", "scope"} <= set(entry) or type(entry["accepted"]) is not bool:
            raise ValueError("Invalid evidence entry")
        for item in entry["files"]:
            pinned(root, item, allowed)
    from datetime import UTC, datetime
    if not text(grade["judge"]) or datetime.fromisoformat(grade["graded_at"]).utcoffset() != UTC.utcoffset(None):
        raise ValueError("Invalid judge or grading time")
    return grade


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", nargs="+")
    args = parser.parse_args()
    rubric = sha(ROOT / RUBRIC)
    failed = 0
    for run_id in args.run_id:
        try:
            check(ROOT, run_id, rubric)
            print(run_id, "ok")
        except FileNotFoundError as error:
            failed += 1
            print(run_id, "MISSING", error.filename)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            failed += 1
            print(run_id, "INVALID", repr(error))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
