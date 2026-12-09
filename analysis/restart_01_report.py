"""Report observed outcomes and measurements for both restart-01 training waves."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from .restart_01_assessment import load_training_grade
from .restart_01_stop_audit import review_stop
from runner.p2_inputs import REPO
from runner.p3_inputs import load
from runner.p4_run import publish
from runner.restart_01_addition import ADDITION, WAVE, validate_addition
from runner.restart_01_inputs import EVALUATOR, GENERATION, ROOT, STAGE, validate_registration


METRICS = ("peak_memory_bytes", "trial_cpu_seconds", "elapsed_seconds",
           "observed_input_tokens", "observed_output_tokens", "provider_total_tokens")
GRADES = EVALUATOR / "training-grades"
DISPOSITION = ADDITION / "operator/independent-result-20261206T205805-50af3da6.json"


def read_store(path, query, args=()):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as database:
        database.row_factory = sqlite3.Row
        return list(database.execute(query, args))


def wave_rows(root, manifest, wave, held_assignments):
    reservations = read_store(root / "runs/ledger.sqlite3",
                              "SELECT assignment_id, run_id, state FROM runs WHERE stage = ?", (STAGE,))
    by_assignment = {row["assignment_id"]: row for row in reservations}
    jobs = read_store(root / "jobs.sqlite3", "SELECT run_id, state, result_json FROM jobs")
    by_id = {row["run_id"]: row for row in jobs}
    result = []
    for assignment in manifest["assignments"]:
        reservation = by_assignment[assignment["assignment_id"]]
        run_id = reservation["run_id"]
        job = by_id.get(run_id)
        state = job["state"] if job else reservation["state"]
        if job is None and assignment["assignment_id"] in held_assignments:
            state = "safety_hold"
        record = {"wave": wave, "assignment": assignment, "run_id": run_id, "state": state}
        if job and job["state"] == "finished":
            terminal = json.loads(job["result_json"])
            path = root / "runs" / run_id / "record.json"
            original, sha = load(path)
            if sha != terminal["record_sha256"] or original["assignment"] != assignment:
                raise ValueError(f"Terminal record does not match the frozen assignment: {run_id}")
            record.update(metrics=original["metrics"], stop_reason=original["stop_reason"],
                          submission_status=original["submission"]["status"],
                          terminal={"path": path.relative_to(REPO).as_posix(), "sha256": sha})
            incident = review_stop(path.parent, original)
            record["classified_stop_reason"] = incident["classification"] if incident else original["stop_reason"]
            grade_path = GRADES / f"{run_id}.json"
            if grade_path.is_file():
                grade = load_training_grade(
                    REPO, grade_path.relative_to(REPO).as_posix(), expected_record_sha256=sha,
                    expected_rubric_sha256=manifest["rubric"]["sha256"],
                    expected_assessment_preflight_sha256=manifest["assessment_preflight"]["sha256"],
                )
                assessment = grade["assessment"]
                record.update(grade=grade["grade"], independent_conclusion=assessment["independent_conclusion"],
                              reference_comparison=assessment["reference_comparison"]["status"],
                              tool_applicability=assessment["tool_observation"]["applicability"],
                              tool_status=assessment["tool_observation"]["status"], evidence_coverage=assessment["coverage"])
        result.append(record)
    return result


def summarize(rows):
    terminal = [row for row in rows if row["state"] == "finished"]
    graded = [row for row in terminal if "grade" in row]
    measurements = {}
    for name in METRICS:
        values = [row["metrics"][name] for row in terminal if row["metrics"][name] is not None]
        aggregate = max(values) if values and name == "peak_memory_bytes" else sum(values) if values else None
        measurements[name] = {"observed": len(values), "missing": len(terminal) - len(values),
                              "maximum" if name == "peak_memory_bytes" else "sum": aggregate}
    return {
        "registered": len(rows), "terminal": len(terminal), "independently_graded": len(graded),
        "states": dict(Counter(row["state"] for row in rows)),
        "stop_reasons": dict(Counter(row["stop_reason"] for row in terminal)),
        "classified_stop_reasons": dict(Counter(row["classified_stop_reason"] for row in terminal)),
        "submission_status": dict(Counter(row["submission_status"] for row in terminal)),
        "independent_conclusions": dict(Counter(row["independent_conclusion"] for row in graded)),
        "reference_comparison": dict(Counter(row["reference_comparison"] for row in graded)),
        "tool_applicability": dict(Counter(row["tool_applicability"] for row in graded)),
        "tool_status": dict(Counter(row["tool_status"] for row in graded)),
        "evidence_coverage": dict(Counter(row["evidence_coverage"] for row in graded)),
        "resource_sample_coverage": dict(Counter(row["metrics"]["sample_coverage"] for row in terminal)),
        "elapsed_coverage": dict(Counter(row["metrics"]["elapsed_coverage"] for row in terminal)),
        "measurements": measurements,
    }


def report(*, require_all=False):
    first, first_sha = validate_registration(ROOT, check_scaffold=False)
    addition, addition_sha = validate_addition(ADDITION, check_scaffold=False)
    hold_disposition = None
    if DISPOSITION.is_file():
        disposition, disposition_sha = load(DISPOSITION)
        held_ids = disposition["remaining_held"]
        if disposition["status"] != "independent_assignments_exhausted" or len(held_ids) != len(set(held_ids)):
            raise ValueError("The final safety hold disposition is invalid")
        hold_disposition = {"path": DISPOSITION.relative_to(REPO).as_posix(), "sha256": disposition_sha,
                            "assignments": held_ids}
    else:
        held_ids = []
    held_assignments = set(held_ids)
    first_rows = wave_rows(ROOT, first, "first", set())
    addition_rows = wave_rows(ADDITION, addition, WAVE, held_assignments)
    rows = first_rows + addition_rows
    held_targets = {row["assignment"]["target_id"] for row in rows if row.get("classified_stop_reason")
                    in {"PROVIDER_SAFETY_CHECK", "OPERATOR_SAFETY_HOLD"}}
    held_rows = [row for row in addition_rows if row["state"] == "safety_hold"]
    if ({row["assignment"]["assignment_id"] for row in held_rows} != held_assignments
            or any(row["assignment"]["target_id"] not in held_targets for row in held_rows)):
        raise ValueError("The final safety hold disposition does not match the trial ledger and stop records")
    overall = summarize(rows)
    if require_all:
        if overall["terminal"] + len(held_rows) != overall["registered"]:
            raise ValueError("The report still has assignments without a terminal record or a confirmed hold")
        if overall["independently_graded"] != overall["terminal"]:
            raise ValueError("The report still has terminal records without an independent grade")
    tools = defaultdict(list)
    for row in rows:
        tools[row["assignment"]["tool_id"]].append(row)
    return {
        "generation": GENERATION,
        "registrations": {"first": first_sha, WAVE: addition_sha},
        "hold_disposition": hold_disposition,
        "overall": overall,
        "waves": {"first": summarize(first_rows), WAVE: summarize(addition_rows)},
        "tools": {tool_id: summarize(tool_rows) for tool_id, tool_rows in tools.items()},
        "trials": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-all", action="store_true",
                        help="Require independent grades for all terminal trials and a documented hold for each unstarted trial")
    parser.add_argument("--output", type=Path, help="Save a verified JSON report")
    args = parser.parse_args()
    try:
        result = report(require_all=args.require_all)
        if args.output:
            publish(args.output, result)
    except (KeyError, OSError, ValueError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
