"""Aggregate the restart-02 training grades, re-adjudications and terminal records into one report."""
import hashlib
import json
from collections import Counter
from pathlib import Path

from analysis.restart_02_assessment import GENERATION, GRADES, ROOT, RUBRIC, RUNS, check, expected_runs

REVIEWS = f"adjudication/{GENERATION}/training-readjudication"
REPORT = f"adjudication/{GENERATION}/training-report.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reviews(root):
    """Run ID -> (group, review entry, path reference) for every re-adjudicated trial."""
    found = {}
    for path in sorted((root / REVIEWS).glob("*.json")):
        review = json.loads(path.read_bytes())
        reference = {"path": str(path.relative_to(root)), "sha256": sha(path)}
        for trial in review["trials"]:
            if trial["run_id"] in found:
                raise ValueError(f"Trial re-adjudicated twice: {trial['run_id']}")
            if sha(root / trial["original_grade"]["path"]) != trial["original_grade"]["sha256"]:
                raise ValueError(f"Re-adjudication does not match the grade: {trial['run_id']}")
            found[trial["run_id"]] = (review["group"], trial, reference)
    return found


def build(root=ROOT):
    rubric = sha(root / RUBRIC)
    reviewed = reviews(root)
    trials = []
    for run_id, assignment in sorted(expected_runs(root).items(), key=lambda item: item[1]["launch_rank"]):
        check(root, run_id, rubric)
        grade_path = root / GRADES / f"{run_id}.json"
        grade = json.loads(grade_path.read_bytes())
        record = json.loads((root / RUNS / run_id / "record.json").read_bytes())
        metrics = record["metrics"]
        trial = {
            "run_id": run_id, "assignment_id": assignment["assignment_id"], "target_id": assignment["target_id"],
            "case_id": assignment["case_id"], "tool_id": assignment["tool_id"], "variant": grade["variant"],
            "stop_reason": record["stop_reason"],
            "grade": {"path": str(grade_path.relative_to(root)), "sha256": sha(grade_path)},
            "submission_status": grade["submission_status"], "submitted_conclusion": grade["submitted_conclusion"],
            "independent_conclusion": grade["independent_conclusion"], "coverage": grade["coverage"],
            "source_mapping": grade["source_mapping"], "reference_comparison": grade["reference_comparison"]["status"],
            "tool_observation": {key: grade["tool_observation"][key] for key in ("applicability", "status", "contribution")},
            "metrics": {"elapsed_seconds": metrics["elapsed_seconds"], "trial_cpu_seconds": metrics["trial_cpu_seconds"],
                        "peak_memory_bytes": metrics["peak_memory_bytes"],
                        "observed_input_tokens": metrics["observed_input_tokens"],
                        "observed_output_tokens": metrics["observed_output_tokens"]},
            "readjudication": None,
        }
        if run_id in reviewed:
            group, entry, reference = reviewed[run_id]
            trial["readjudication"] = {"group": group, "record": reference, "changed": entry["changed"],
                                       "by_reading": {name: {key: value[key] for key in
                                                             ("independent_conclusion", "coverage", "submission_supported")}
                                                      for name, value in entry["by_reading"].items()}}
        trials.append(trial)
    if set(reviewed) - {trial["run_id"] for trial in trials}:
        raise ValueError("Re-adjudication names a trial outside the registration")

    def summary(rows):
        return {
            "trials": len(rows),
            "stop_reason": dict(Counter(row["stop_reason"] for row in rows)),
            "submitted": dict(Counter(row["submitted_conclusion"] or "none" for row in rows)),
            "independent": dict(Counter(row["independent_conclusion"] for row in rows)),
            "coverage": dict(Counter(row["coverage"] for row in rows)),
            "reference_comparison": dict(Counter(row["reference_comparison"] for row in rows)),
            "tool_contribution": dict(Counter(row["tool_observation"]["contribution"] for row in rows)),
            "elapsed_seconds_sum": round(sum(row["metrics"]["elapsed_seconds"] for row in rows)),
            "trial_cpu_seconds_sum": round(sum(row["metrics"]["trial_cpu_seconds"] for row in rows)),
            "peak_memory_bytes_max": max(row["metrics"]["peak_memory_bytes"] for row in rows),
            "observed_tokens_sum": sum((row["metrics"]["observed_input_tokens"] or 0)
                                       + (row["metrics"]["observed_output_tokens"] or 0) for row in rows),
        }

    def grouped(key):
        return {name: summary([row for row in trials if row[key] == name]) for name in sorted({row[key] for row in trials})}

    return {"schema_version": 1, "generation": GENERATION,
            "registration": {"path": f"runs/{GENERATION}/registration.json",
                             "sha256": sha(root / f"runs/{GENERATION}/registration.json")},
            "rubric": {"path": RUBRIC, "sha256": rubric},
            "overall": summary(trials), "by_tool": grouped("tool_id"), "by_target": grouped("target_id"),
            "by_variant": grouped("variant"), "trials": trials}


if __name__ == "__main__":
    report = build()
    (ROOT / REPORT).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(REPORT, report["overall"]["trials"])
