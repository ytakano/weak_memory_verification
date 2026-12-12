"""Check restart-02 training grades against the registered terminal records."""
import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATION = "restart-02"
RUNS = f"runs/{GENERATION}/runs"
GRADES = f"adjudication/{GENERATION}/training-grades"
RUBRIC = f"adjudication/{GENERATION}/training-rubric.md"
CONCLUSIONS = {"holds_within_bound", "violation_within_bound", "undetermined"}
SUBMISSION = {"valid", "invalid", "missing", "unverified"}
MAPPING = {"matched", "partial", "unverified"}
COVERAGE = {"full_contract", "partial", "unestablished"}
REFERENCE = {"agrees", "disagrees", "pending", "unavailable"}
APPLICABILITY = {"applicable", "unsupported", "undetermined"}
STATUS = {"not_run", "failed", "incomplete", "completed", "unverified"}
CONTRIBUTION = {"supporting", "diagnostic_only", "none", "unverified"}
KEYS = {"schema_version", "generation", "assignment_id", "run_id", "case_id", "variant", "rubric", "run_record",
        "distribution_manifest", "final_submission", "submission_status", "submitted_conclusion", "source_mapping",
        "independent_conclusion", "coverage", "open_issues", "tool_observation", "reference_comparison", "evidence",
        "resources", "termination", "judge", "graded_at"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pinned(root, reference, allowed):
    """A {path, sha256} reference must stay inside the allowed folders and match the file."""
    path = (root / reference["path"]).resolve(strict=True)
    if not any(path.is_relative_to((root / folder).resolve()) for folder in allowed):
        raise ValueError(f"Reference outside the permitted evidence: {reference['path']}")
    if path.is_symlink() or sha(path) != reference["sha256"]:
        raise ValueError(f"Reference does not match its file: {reference['path']}")


def expected_runs(root):
    """Run ID -> assignment for every counted trial of the registration."""
    import sqlite3
    manifest = json.loads((root / f"runs/{GENERATION}/registration.json").read_bytes())
    void = {item["run_id"] for item in manifest["void_runs"]}
    with sqlite3.connect(root / RUNS / "ledger.sqlite3") as db:
        ids = dict(db.execute("select assignment_id, run_id from runs"))
    return {ids[a["assignment_id"]]: a for a in manifest["assignments"] if ids[a["assignment_id"]] not in void}


def check(root, run_id, rubric_sha256):
    grade = json.loads((root / GRADES / f"{run_id}.json").read_bytes())
    if set(grade) != KEYS:
        raise ValueError(f"Keys differ: {sorted(set(grade) ^ KEYS)}")
    directory = f"{RUNS}/{run_id}"
    record_ref = {"path": f"{directory}/record.json", "sha256": sha(root / directory / "record.json")}
    record = json.loads((root / directory / "record.json").read_bytes())
    assignment = record["assignment"]
    originals = {item["path"]: item["sha256"] for item in record["files"]}
    if (grade["schema_version"] != 1 or grade["generation"] != GENERATION or grade["run_id"] != run_id
            or grade["assignment_id"] != assignment["assignment_id"] or grade["case_id"] != assignment["case_id"]
            or grade["variant"] != assignment.get("variant", "unchanged")):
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
    if status == "valid" and grade["submitted_conclusion"] != record["submission"]["conclusion"]:
        raise ValueError("The submitted conclusion differs from the terminal record")
    if (grade["source_mapping"] not in MAPPING or grade["independent_conclusion"] not in CONCLUSIONS
            or grade["coverage"] not in COVERAGE or not isinstance(grade["open_issues"], list)):
        raise ValueError("Invalid technical judgement fields")
    if grade["independent_conclusion"] == "holds_within_bound" and grade["coverage"] != "full_contract":
        raise ValueError("A holds conclusion needs full contract coverage")
    tool, reference = grade["tool_observation"], grade["reference_comparison"]
    if (tool["applicability"] not in APPLICABILITY or tool["status"] not in STATUS
            or tool["contribution"] not in CONTRIBUTION or not tool["reason"].strip()
            or reference["status"] not in REFERENCE or not reference["reason"].strip()):
        raise ValueError("Invalid tool observation or reference comparison")
    allowed = (directory, f"benchmark/public/restart-01/{assignment['case_id']}",
               f"adjudication/restart-01/reference-cases/{assignment['case_id']}",
               f"runs/{GENERATION}/{assignment.get('distribution', 'distribution')}")
    for item in tool["files"]:
        pinned(root, item, allowed)
    if not grade["evidence"]:
        raise ValueError("No evidence entries")
    for entry in grade["evidence"]:
        if not {"kind", "accepted", "reason", "files", "scope"} <= set(entry) or type(entry["accepted"]) is not bool:
            raise ValueError("Invalid evidence entry")
        for item in entry["files"]:
            pinned(root, item, allowed)
    if not grade["judge"].strip() or datetime.fromisoformat(grade["graded_at"]).utcoffset() != UTC.utcoffset(None):
        raise ValueError("Invalid judge or grading time")
    return grade


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id", nargs="*")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    rubric = sha(ROOT / RUBRIC)
    runs = expected_runs(ROOT)
    failed = 0
    for run_id in (sorted(runs) if args.all else args.run_id):
        try:
            if run_id not in runs:
                raise ValueError("Not a counted trial of the registration")
            check(ROOT, run_id, rubric)
            print(run_id, "ok")
        except FileNotFoundError as error:
            failed += 1
            print(run_id, "MISSING", error.filename)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            failed += 1
            print(run_id, "INVALID", repr(error))
    raise SystemExit(1 if failed else 0)
