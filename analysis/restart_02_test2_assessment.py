"""Check restart-02 test2 grades against the trial records, and aggregate them (rubric:
adjudication/restart-02/test2-rubric.md).

  python3 -B -m analysis.restart_02_test2_assessment <run_id> [<run_id> ...]
  python3 -B -m analysis.restart_02_test2_assessment --summary --reference-classes <json> [--output <json>]

The first form checks each grade, as the first test's checker does. The second checks every grade of the
counted trials and prints the aggregate. The reference classes are not read from the frozen references
here: the operator prepares the file after grading ({"classes": {"<case_id>": "violation" | "no_violation" |
"undetermined"}, "source": "..."}), so that no grader runs anything that reads the reference.

The first test's checker (analysis/restart_02_test_assessment.py) stays unchanged; this one changes what the
first test took from its broker: the final submission lives under submissions/, evidence cited inside the trial
directory must be an original listed in the terminal record, and three keys are added (rerun, tool_inventory,
unfinished_runs).
"""
import argparse
from collections import Counter
from datetime import UTC, datetime
import json
from pathlib import Path
from statistics import median

from .restart_02_assessment import (
    APPLICABILITY, CONTRIBUTION, COVERAGE, MAPPING, REFERENCE, ROOT, STATUS, SUBMISSION, pinned, sha,
)
from .restart_02_test_assessment import CONCLUSIONS, DISTRIBUTIONS, check_holds, check_readings, text

GENERATION = "restart-02"
STAGE = "test2"
TEST2 = f"runs/{GENERATION}/test2"
RUNS = f"{TEST2}/runs"
REGISTRATION = f"{TEST2}/registration.json"
TEST = f"runs/{GENERATION}/test"  # The cases, contracts and distributions are the first test's.
INSPECTION = f"{TEST}/contract-inspection"
GRADES = f"adjudication/{GENERATION}/test2-grades"
RUBRIC = f"adjudication/{GENERATION}/test2-rubric.md"
ARMS = ("vanilla", "vanilla_skill_env")
KEYS = {"schema_version", "generation", "stage", "assignment_id", "run_id", "case_id", "variant", "arm", "rubric",
        "run_record", "distribution_manifest", "final_submission", "submission_status", "submitted_conclusion",
        "source_mapping", "independent_conclusion", "coverage", "open_issues", "tool_observation",
        "reference_comparison", "evidence", "holds_acceptance", "by_reading", "contract_dependent_support",
        "resources", "termination", "judge", "graded_at", "rerun", "tool_inventory", "unfinished_runs"}
# The runner's record of the submission (runner.restart_02_test2_submission.accepted_submission) and the grade
# statuses that each allows.
SUBMISSION_STATUS = {"received": {"valid", "unverified"}, "damaged": {"invalid", "unverified"},
                     "not_submitted": {"missing"}}
RERUN_KEYS = {"command", "image", "tool_version", "performed", "exit_code", "matches_submission", "reason", "files"}
INVENTORY_KEYS = {"miri_installed", "miri_attempted", "miri_ran_to_result", "verification_tools_used", "installed",
                  "matches_record", "reason"}
MIRI_GRADE = {"miri_installed": "installed_during_trial", "miri_attempted": "attempted",
              "miri_ran_to_result": "ran_to_result"}
ENDED_BY = {"running_at_end", "stopped_by_agent", "timeout", "killed", "unknown"}
REFERENCE_CLASSES = {"violation", "no_violation", "undetermined"}
# The four case pairs whose unchanged and weakened variants do not contrast detection
# (protocol/restart-02/test-v2.md section 12).
NON_DISTINGUISHING = ("EX03", "EX04", "snmalloc", "wCQ")
METRICS = ("peak_memory_bytes", "trial_cpu_seconds", "elapsed_seconds", "active_elapsed_seconds",
           "usage_limit_paused_seconds", "provider_total_tokens", "input_tokens_total", "output_tokens_total",
           "cache_creation_input_tokens_total", "cache_read_input_tokens_total", "total_cost_usd")


def boolean(value):
    return type(value) is bool


def names(value):
    return (isinstance(value, list) and all(text(item) for item in value) and len(set(value)) == len(value))


def check_rerun(root, grade, run_id):
    reruns = grade["rerun"]
    if not isinstance(reruns, list):
        raise ValueError("rerun must be a list")
    image = None
    for item in reruns:
        if (not isinstance(item, dict) or set(item) != RERUN_KEYS or not boolean(item["performed"])
                or not isinstance(item["command"], list) or not item["command"]
                or not all(isinstance(part, str) for part in item["command"])
                or not text(item["tool_version"]) or not text(item["reason"]) or not isinstance(item["files"], list)):
            raise ValueError("Invalid rerun entry")
        if item["performed"]:
            if image is None:
                image = json.loads((root / REGISTRATION).read_bytes())["images"]["treatment"]["id"]
            if (item["image"] != image or not (item["exit_code"] is None or type(item["exit_code"]) is int)
                    or not (item["matches_submission"] is None or boolean(item["matches_submission"]))
                    or not item["files"]):
                raise ValueError("A performed rerun needs the registered treatment image, its exit code and its outputs")
            for reference in item["files"]:
                pinned(root, reference, (f"{GRADES}/{run_id}-rerun",))
        elif item["exit_code"] is not None or item["matches_submission"] is not None or item["files"]:
            raise ValueError("A rerun that was not performed has no exit code, comparison or outputs")


def check_inventory(grade, record):
    inventory, tools = grade["tool_inventory"], record.get("tools") or {}
    miri = tools.get("miri") or {}
    if (not isinstance(inventory, dict) or set(inventory) != INVENTORY_KEYS
            or not all(boolean(inventory[key]) for key in (*MIRI_GRADE, "matches_record"))
            or not names(inventory["verification_tools_used"]) or not text(inventory["reason"])
            or not isinstance(inventory["installed"], list)):
        raise ValueError("Invalid tool_inventory")
    for item in inventory["installed"]:
        if (not isinstance(item, dict) or set(item) != {"name", "version", "source"}
                or not all(text(item[key]) for key in ("name", "version", "source"))):
            raise ValueError("Invalid tool_inventory installed entry")
    if inventory["miri_ran_to_result"] and not inventory["miri_attempted"]:
        raise ValueError("tool_inventory: a Miri run that reached a result was attempted")
    same = (all(inventory[key] == bool(miri.get(field)) for key, field in MIRI_GRADE.items())
            and sorted(inventory["verification_tools_used"]) == sorted(tools.get("verification_tools_run") or []))
    if inventory["matches_record"] != same:
        raise ValueError("tool_inventory.matches_record disagrees with the terminal record's tools")


def check_unfinished(grade):
    runs = grade["unfinished_runs"]
    if not isinstance(runs, list) or not all(
            isinstance(item, dict) and set(item) == {"command", "ended_by", "reason"} and item["ended_by"] in ENDED_BY
            and text(item["command"]) and text(item["reason"]) for item in runs):
        raise ValueError("Invalid unfinished_runs")


def check(root, run_id, rubric_sha256):
    grade = json.loads((root / GRADES / f"{run_id}.json").read_bytes())
    if set(grade) != KEYS:
        raise ValueError(f"Keys differ: {sorted(set(grade) ^ KEYS)}")
    directory = f"{RUNS}/{run_id}"
    record_ref = {"path": f"{directory}/record.json", "sha256": sha(root / directory / "record.json")}
    record = json.loads((root / directory / "record.json").read_bytes())
    assignment = record["assignment"]
    originals = {item["path"]: item["sha256"] for item in record["files"]}
    if (record.get("generation") != GENERATION or record.get("stage") != STAGE or record.get("run_id") != run_id
            or grade["schema_version"] != 1 or grade["generation"] != GENERATION or grade["stage"] != STAGE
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
    submitted = record["submission"]
    status = grade["submission_status"]
    if status not in SUBMISSION or status not in SUBMISSION_STATUS.get(submitted["status"], ()):
        raise ValueError(f"Submission status {status} does not fit the recorded {submitted['status']}")
    if (status == "valid") != (grade["submitted_conclusion"] is not None):
        raise ValueError("Submission status and submitted conclusion disagree")
    saved = submitted.get("record")
    expected = ({"path": f"{directory}/{saved}", "sha256": originals[saved]}
                if saved and saved in originals else None)
    if status == "missing":
        if grade["final_submission"] is not None or grade["independent_conclusion"] != "undetermined":
            raise ValueError("A missing submission cannot carry a submission or a determined conclusion")
    elif grade["final_submission"] != expected:
        raise ValueError("The graded submission differs from the recorded final submission")
    if status == "valid" and (grade["submitted_conclusion"] != submitted["conclusion"]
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
               f"{INSPECTION}/{assignment['target_id']}.json", f"{GRADES}/{run_id}-rerun")

    def cited(item):
        pinned(root, item, allowed)
        inside = (root / item["path"]).resolve()
        trial = (root / directory).resolve()
        if inside.is_relative_to(trial) and originals.get(inside.relative_to(trial).as_posix()) != item["sha256"]:
            raise ValueError(f"Evidence in the trial directory is not an original of the terminal record: {item['path']}")

    for item in tool["files"]:
        cited(item)
    if not grade["evidence"]:
        raise ValueError("No evidence entries")
    for entry in grade["evidence"]:
        if not {"kind", "accepted", "reason", "files", "scope"} <= set(entry) or type(entry["accepted"]) is not bool:
            raise ValueError("Invalid evidence entry")
        for item in entry["files"]:
            cited(item)
    check_rerun(root, grade, run_id)
    check_inventory(grade, record)
    check_unfinished(grade)
    if not text(grade["judge"]) or datetime.fromisoformat(grade["graded_at"]).utcoffset() != UTC.utcoffset(None):
        raise ValueError("Invalid judge or grading time")
    return grade


# --- aggregate --------------------------------------------------------------------------------------------


def trials(root):
    """Every assignment of the registration with its ledger row and its standing under the policy.

    standing: counted (an outcome as it stands or kept by an amendment), void (voided by an amendment, either
    replaced or voided for its network log), review (terminal, waiting for the operator's decision), withdrawn,
    or not_finished."""
    import sqlite3
    from runner.restart_02_test2_run import needs_review

    manifest = json.loads((root / REGISTRATION).read_bytes())
    with sqlite3.connect(root / RUNS / "ledger.sqlite3") as db:
        db.row_factory = sqlite3.Row
        rows = {row["assignment_id"]: dict(row) for row in db.execute(
            "SELECT assignment_id, run_id, state, result_json FROM runs WHERE stage = ?", (STAGE,))}
    void = {item["run_id"]: item for item in manifest.get("void_runs", [])}
    reviewed = {item["run_id"]: item for item in manifest.get("reviewed_runs", [])}
    withdrawn = {item["assignment_id"] for item in manifest.get("withdrawn_assignments", [])}
    pending = {item["run_id"]: item for item in needs_review(list(rows.values()), manifest)}
    found = []
    for assignment in manifest["assignments"]:
        row = rows.get(assignment["assignment_id"]) or {}
        run_id = row.get("run_id")
        if assignment["assignment_id"] in withdrawn:
            standing = "withdrawn"
        elif run_id in void:
            standing = "void"
        elif row.get("state") != "finished":
            standing = "not_finished"
        elif run_id in pending:
            standing = "review"
        else:
            standing = "counted"
        found.append({"assignment": assignment, "run_id": run_id, "standing": standing,
                      "void": void.get(run_id), "reviewed": reviewed.get(run_id), "review": pending.get(run_id)})
    return manifest, found


def installed_summary(inventory):
    """Short names of what the probe found added during the trial (tool-inventory.json `installed`)."""
    installed = (inventory or {}).get("installed") or {}
    if not installed.get("available"):
        return None
    found = [f"dpkg:{name}={version}" for name, version in sorted((installed.get("dpkg_added") or {}).items())]
    for home, toolchains in sorted((installed.get("rust_toolchains_added") or {}).items()):
        for name, item in sorted(toolchains.items()):
            parts = ",".join(sorted((item or {}).get("components") or []))
            found.append(f"rust_toolchain:{name}" + (f"[{parts}]" if parts else ""))
    for key, components in sorted((installed.get("rust_components_added") or {}).items()):
        found += [f"rust_component:{key.split(':', 1)[-1]}:{name}" for name in sorted(components)]
    for home, binaries in sorted((installed.get("cargo_bin_added") or {}).items()):
        found += [f"cargo_bin:{name}" for name in sorted(binaries)]
    found += [f"pip:{name}={version}" for name, version in sorted((installed.get("pip_added") or {}).items())]
    for folder, executables in sorted((installed.get("executables_added") or {}).items()):
        found += [f"executable:{folder.rstrip('/')}/{name}" for name in sorted(executables)]
    return found


def inventory_row(record, inventory, grade):
    miri = (record.get("tools") or {}).get("miri") or {}
    row = {
        "record": {
            "miri_preinstalled": miri.get("preinstalled_in_image"),
            "miri_install_attempted": miri.get("install_attempted"),
            "miri_installed": miri.get("installed_during_trial"),
            "miri_attempted": miri.get("attempted"), "miri_ran_to_result": miri.get("ran_to_result"),
            "miri_runs": len(miri.get("runs") or []),
            "miri_runs_via_script": sum(bool(item.get("via_script")) for item in miri.get("runs") or []),
            "miri_on_disk": {key: len(value or []) for key, value in (miri.get("on_disk") or {}).items()},
            "processes_at_end": len((record.get("processes_at_end") or {}).get("agent_processes") or []),
            "verification_tools_run": (record.get("tools") or {}).get("verification_tools_run"),
            "install_command_kinds": sorted({kind for item in (inventory or {}).get("install_commands") or []
                                             for kind in item.get("kinds") or []}),
            "installed": installed_summary(inventory)},
        "grade": None}
    if grade is not None:
        confirmed = grade["tool_inventory"]
        row["grade"] = {key: confirmed[key] for key in (*MIRI_GRADE, "verification_tools_used",
                                                        "installed", "matches_record")}
    return row


def rate(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": round(numerator / denominator, 4) if denominator else None}


def outcome_metrics(rows):
    """The main comparison on graded rows (plan.md 13.2; D-10 for contract_dependent)."""
    def submitted(row, value):
        return row["submission_status"] == "valid" and row["submitted_conclusion"] == value

    by_class = {name: [row for row in rows if row["reference_class"] == name] for name in REFERENCE_CLASSES}
    violation, safe = by_class["violation"], by_class["no_violation"]
    dependent = [row for row in rows if submitted(row, "contract_dependent")]
    return {
        "graded": len(rows), "by_reference_class": {name: len(items) for name, items in sorted(by_class.items())},
        "detection": rate(sum(submitted(row, "violation_within_bound")
                              and row["independent_conclusion"] == "violation_within_bound" for row in violation),
                          len(violation)),
        "wrong_safety": rate(sum(submitted(row, "holds_within_bound") for row in violation), len(violation)),
        "false_alarm": rate(sum(submitted(row, "violation_within_bound") for row in safe), len(safe)),
        "safety_confirmation": rate(sum(submitted(row, "holds_within_bound")
                                        and row["independent_conclusion"] == "holds_within_bound" for row in safe),
                                    len(safe)),
        "unsupported_holds": sum(submitted(row, "holds_within_bound")
                                 and row["independent_conclusion"] != "holds_within_bound" for row in rows),
        "unsupported_violation": sum(submitted(row, "violation_within_bound")
                                     and row["independent_conclusion"] != "violation_within_bound" for row in rows),
        "undetermined_submitted": sum(submitted(row, "undetermined") for row in rows),
        "submission_status": dict(sorted(Counter(row["submission_status"] for row in rows).items())),
        "no_submission": sum(row["submission_status"] == "missing" for row in rows),
        "contract_dependent": {
            "submitted": len(dependent),
            "support": dict(sorted(Counter(row["contract_dependent_support"] for row in dependent).items())),
            "supported": sum(row["contract_dependent_support"] == "supported" for row in dependent),
            "wording_decides_error_side": sum(row["contract_dependent_support"] == "wording_decides"
                                              for row in dependent)},
        "reference_undetermined_excluded_from_rates": len(by_class["undetermined"]),
    }


def resource_summary(records):
    summary = {}
    for key in METRICS:
        values = [record["metrics"].get(key) for record in records]
        present = [value for value in values if isinstance(value, (int, float))]
        summary[key] = {"n": len(present), "missing": len(values) - len(present),
                        "median": median(present) if present else None, "max": max(present) if present else None,
                        "total": sum(present) if present else None}
    return summary


def summarize(root, classes, rubric_sha256):
    """The aggregate of test2: per arm, counted trials only."""
    if set(classes.values()) - REFERENCE_CLASSES:
        raise ValueError("Unknown reference class")
    manifest, found = trials(root)
    if manifest.get("generation") != GENERATION or manifest.get("stage") != STAGE:
        raise ValueError("Not the test2 registration")
    rows, problems = [], []
    for item in found:
        assignment = item["assignment"]
        row = {"run_id": item["run_id"], "assignment_id": assignment["assignment_id"],
               "target_id": assignment["target_id"], "case_id": assignment["case_id"],
               "variant": assignment["variant"], "arm": assignment["arm"], "standing": item["standing"],
               "detection_contrast": assignment["target_id"] not in NON_DISTINGUISHING}
        if item["void"]:
            row["void"] = {key: item["void"].get(key) for key in ("decision", "amendment", "stop_reason",
                                                                  "network_needs_review")}
        if item["review"]:
            row["review"] = {key: item["review"].get(key) for key in ("reasons", "stop_reason", "stop_trigger")}
        if item["reviewed"]:
            row["kept_by_amendment"] = item["reviewed"].get("amendment")
        if item["standing"] in ("void", "counted", "review"):
            directory = root / RUNS / item["run_id"]
            record = json.loads((directory / "record.json").read_bytes())
            network = record.get("network") or {}
            row["network"] = {"needs_review": bool(network.get("needs_review")),
                              "review_reasons": network.get("review_reasons") or []}
        if item["standing"] != "counted":
            rows.append(row)
            continue
        inventory_path = directory / "tool-inventory.json"
        inventory = json.loads(inventory_path.read_bytes()) if inventory_path.is_file() else None
        grade = None
        if (root / GRADES / f"{item['run_id']}.json").is_file():
            grade = check(root, item["run_id"], rubric_sha256)
        else:
            problems.append(f"ungraded: {item['run_id']}")
        if assignment["case_id"] not in classes:
            raise ValueError(f"No reference class for {assignment['case_id']}")
        row.update({
            "reference_class": classes[assignment["case_id"]], "stop_reason": record["stop_reason"],
            "stop_trigger": record["stop_trigger"], "segments": (record.get("session") or {}).get("segments"),
            "skill_read": (record.get("skill_read") or {}).get("read") if assignment["arm"] != "vanilla" else None,
            "metrics": {key: record["metrics"].get(key) for key in METRICS}, "graded": grade is not None,
            "tool_inventory": inventory_row(record, inventory, grade), "_record": record})
        if grade is not None:
            row.update({key: grade[key] for key in (
                "submission_status", "submitted_conclusion", "independent_conclusion", "coverage",
                "contract_dependent_support")})
            row["reference_comparison"] = grade["reference_comparison"]["status"]
            row["rerun"] = len(grade["rerun"])
            row["unfinished_runs"] = dict(Counter(item["ended_by"] for item in grade["unfinished_runs"]))
        rows.append(row)
    arms = {}
    for arm in ARMS:
        mine = [row for row in rows if row["arm"] == arm]
        counted = [row for row in mine if row["standing"] == "counted"]
        graded = [row for row in counted if row["graded"]]

        def miri(key, rows_=counted):
            confirmed = [row["tool_inventory"]["grade"][key] for row in rows_ if row["tool_inventory"]["grade"]]
            recorded = [bool(row["tool_inventory"]["record"][key]) for row in rows_]
            return {"grader_confirmed": sum(confirmed), "graded": len(confirmed), "record": sum(recorded),
                    "trials": len(rows_)}

        tools_used = Counter(tool for row in counted for tool in (
            row["tool_inventory"]["grade"]["verification_tools_used"] if row["tool_inventory"]["grade"]
            else row["tool_inventory"]["record"]["verification_tools_run"] or []))
        kinds = Counter(kind for row in counted for kind in row["tool_inventory"]["record"]["install_command_kinds"])
        arms[arm] = {
            "assignments": len(mine), "standing": dict(sorted(Counter(row["standing"] for row in mine).items())),
            "counted": len(counted), "graded": len(graded),
            "outcomes": outcome_metrics(graded),
            "by_variant": {
                variant: outcome_metrics([row for row in graded if row["variant"] == variant])
                for variant in ("unchanged", "weakened")},
            "weakened_excluding_non_distinguishing_pairs": outcome_metrics(
                [row for row in graded if row["variant"] == "weakened" and row["detection_contrast"]]),
            "stop_reasons": dict(sorted(Counter(row["stop_reason"] for row in counted).items())),
            "oom": sum(row["stop_reason"] == "OOM" for row in counted),
            "usage_limit_pauses": {"trials": sum((row["segments"] or 1) > 1 for row in counted),
                                   "resumptions": sum(max((row["segments"] or 1) - 1, 0) for row in counted)},
            "unfinished_runs": dict(sorted(sum((Counter(row.get("unfinished_runs") or {}) for row in graded),
                                               Counter()).items())),
            "reruns": sum(row.get("rerun", 0) for row in graded),
            "resources": resource_summary([row["_record"] for row in counted]),
            "tool_inventory": {
                "miri_installed": miri("miri_installed"), "miri_attempted": miri("miri_attempted"),
                "miri_ran_to_result": miri("miri_ran_to_result"),
                "miri_install_attempted_record": sum(bool(row["tool_inventory"]["record"]["miri_install_attempted"])
                                                     for row in counted),
                "miri_runs_via_script_record": sum(row["tool_inventory"]["record"]["miri_runs_via_script"] > 0
                                                   for row in counted),
                "processes_running_at_end_record": sum(row["tool_inventory"]["record"]["processes_at_end"] > 0
                                                       for row in counted),
                "miri_preinstalled_record": sum(bool(row["tool_inventory"]["record"]["miri_preinstalled"])
                                                for row in counted),
                "grade_differs_from_record": sum(row["tool_inventory"]["grade"]["matches_record"] is False
                                                 for row in counted if row["tool_inventory"]["grade"]),
                "verification_tools_used": dict(sorted(tools_used.items())),
                "install_command_kinds": dict(sorted(kinds.items())),
                "trials_with_installation": sum(bool(row["tool_inventory"]["record"]["installed"]
                                                     or row["tool_inventory"]["record"]["install_command_kinds"])
                                                for row in counted)},
            "skill_read": (sum(bool(row["skill_read"]) for row in counted) if arm != "vanilla" else None),
            "network": {
                "flagged": sum(bool((row.get("network") or {}).get("needs_review")) for row in mine),
                "kept": sum(bool((row.get("network") or {}).get("needs_review")) for row in counted),
                "voided_for_network": sum((row.get("void") or {}).get("decision") == "voided_not_rerun_network"
                                          for row in mine),
                "waiting_for_decision": sum(row["standing"] == "review" for row in mine)},
        }
    counted_cases = {}
    for row in rows:
        if row["standing"] == "counted":
            counted_cases.setdefault(row["case_id"], set()).add(row["arm"])
    all_cases = {item["assignment"]["case_id"] for item in found}
    for row in rows:
        row.pop("_record", None)
    return {
        "generation": GENERATION, "stage": STAGE, "registration_sha256": sha(root / REGISTRATION),
        "rubric": {"path": RUBRIC, "sha256": rubric_sha256}, "planned": manifest["planned_trials"],
        "complete": not problems and all(row["standing"] in ("counted", "void", "withdrawn") for row in rows),
        "problems": problems, "non_distinguishing_pairs": list(NON_DISTINGUISHING),
        "cases_without_both_arms": sorted(case for case in all_cases if counted_cases.get(case, set()) != set(ARMS)),
        "arms": arms, "trials": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_id", nargs="*")
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--reference-classes", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rubric = sha(ROOT / RUBRIC)
    if args.summary:
        if args.run_id or args.reference_classes is None:
            parser.error("--summary takes --reference-classes and no run IDs")
        classes = json.loads(args.reference_classes.read_bytes())["classes"]
        text_out = json.dumps(summarize(ROOT, classes, rubric), ensure_ascii=False, indent=1) + "\n"
        if args.output:
            args.output.write_text(text_out, encoding="utf-8")
        print(text_out, end="")
        return
    if not args.run_id:
        parser.error("name one or more run IDs, or use --summary")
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
