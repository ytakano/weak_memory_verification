"""Summarize verified public pilots for the evaluator's P3c freeze review."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
from statistics import median

from analysis.p3_freeze import (
    METHODS, ROOT, STAGE_COUNTS, check_pilot, digest, read, verify_evaluator_ref,
    verify_ref,
)


P3 = ROOT / "protocol/p3"
P2_LIMITS = ROOT / "protocol/p2/token-limits.json"
GRADES = ROOT / "adjudication/p3"
STAGES = ("P3a", "P3c")


def phase_summary(records, phase):
    assigned = [item for item in records if item["record"]["phase"] == phase]
    used = [item for item in assigned if item["record"]["usage"]["last_observed_tokens"] is not None]
    reached = [item for item in used if item["record"]["usage"]["last_observed_tokens"]
               >= item["record"]["usage"]["token_limit"]]
    overruns = [item for item in used if item["record"]["usage"]["observed_token_overrun"] > 0]
    elapsed = [item["record"]["usage"]["elapsed_seconds"] for item in assigned
               if item["record"]["usage"].get("elapsed_seconds") is not None]
    maximum = max((item["record"]["usage"]["last_observed_tokens"] for item in used), default=None)
    return {
        "assigned": len(assigned), "observed": len(used),
        "definitive_total_obtained": sum(item["record"]["usage"]["total_tokens"] is not None
                                        for item in assigned),
        "terminal_reasons": dict(Counter(item["record"]["result"]["stop_reason"]
                                         for item in assigned)),
        "stop_triggers": dict(Counter(item["record"]["result"].get("stop_trigger") or "none"
                                      for item in assigned)),
        "independent_artifact_status": dict(Counter(item["grade"]["artifact_status"]
                                                    for item in assigned)),
        "reached_count": len(reached),
        "reached_share_assigned": len(reached) / len(assigned),
        "reached_run_ids": [item["record"]["run_id"] for item in reached],
        "maximum_observed_tokens": maximum,
        "maximum_observed_run_ids": [item["record"]["run_id"] for item in used
                                     if item["record"]["usage"]["last_observed_tokens"] == maximum],
        "overrun_tokens_by_run_id": {item["record"]["run_id"]: item["record"]["usage"]
                                    ["observed_token_overrun"] for item in overruns},
        "median_elapsed_seconds": median(elapsed) if elapsed else None,
        "elapsed_seconds_observed": len(elapsed),
    }


def skill_summary(records):
    assigned = [item["record"] for item in records if item["record"]["study_stage"] == "P3c"]
    return {
        "versions_by_method": {
            method: sorted({run["skill"]["version"] for run in assigned if run["method"] == method})
            for method in METHODS
        },
        "by_phase": {
            phase: dict(Counter(
                "matched_late"
                if item["skill"]["read_status"] == "matched" and not item["skill"]["read_first"]
                else item["skill"]["read_status"]
                for item in assigned if item["phase"] == phase
            )) for phase in ("preparation", "analysis")
        },
        "missing_or_late_run_ids": [item["run_id"] for item in assigned
                                    if not item["skill"]["read_first"]],
        "exact_read_tokens_obtained": sum(item["skill"]["read_tokens"] is not None for item in assigned),
        "estimated_read_tokens_obtained": sum(
            item["skill"]["estimated_read_tokens"] is not None for item in assigned
        ),
        "application_by_method": {
            method: {
                "verification_calls_recorded_by_run_id": {
                    run["run_id"]: len(run["verification"]["calls"])
                    for run in assigned if run["method"] == method
                },
                "runs_with_multiple_calls_and_unaccepted_output": [
                    row["record"]["run_id"] for row in records
                    if row["record"]["study_stage"] == "P3c" and row["record"]["method"] == method
                    and len(row["record"]["verification"]["calls"]) > 1
                    and row["grade"]["artifact_status"] != "accepted"
                ],
            } for method in METHODS
        },
        "application_interpretation": "Multiple verifier calls and an unaccepted final output "
                                     "flag a case for reviewing candidate effort and handoff. "
                                     "The counts do not identify whether the effort was required.",
    }


def quota_summary(run_roots):
    windows = defaultdict(list)
    observation_count = 0
    for run_root in run_roots:
        for path in sorted(run_root.parent.glob("quota-*.json")):
            observation = read(path)
            if observation.get("status") not in {"available", "insufficient"}:
                continue
            observation_count += 1
            time = datetime.fromisoformat(observation["observed_at_utc"])
            for alias, limits in observation["rate_limits"].items():
                if alias != "codex" and "gpt-6.2-sol" not in alias and (
                    limits.get("normalModelSlug") != "gpt-6.2-sol"
                ):
                    continue
                for field in ("primary", "secondary"):
                    window = limits.get(field)
                    if window is None:
                        continue
                    key = str(limits.get("limitId")), alias, field, window["resetsAt"]
                    windows[key].append((time, window["usedPercent"], path))
    changes = []
    for entries in windows.values():
        ordered = sorted(entries)
        for before, after in zip(ordered, ordered[1:]):
            if before[0] < after[0] and before[1] <= after[1]:
                changes.append((after[1] - before[1], before[2], after[2]))
    increase, source, target = max(changes, default=(0, None, None))
    recommended = max(20, math.ceil(2 * increase))
    return {
        "concurrency": 1, "observation_count": observation_count,
        "comparable_adjacent_pairs": len(changes),
        "largest_adjacent_drawdown_pp": increase if changes else None,
        "largest_drawdown_evidence": [
            {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}
            for path in (source, target) if path is not None
        ],
        "conditional_minimum_remaining_percent": recommended,
        "feasible_floor": recommended <= 100,
    }


def eligible_tools(records, *, verified_audits=False):
    results = []
    for method in METHODS[1:]:
        supporting = []
        preparations = {row["record"]["run_id"]: row for row in records
                        if row["record"]["phase"] == "preparation"
                        and row["record"]["method"] == method
                        and row["grade"]["artifact_status"] == "accepted"}
        for row in records:
            run, grade = row["record"], row["grade"]
            if run["method"] != method or run["phase"] != "analysis" or grade["artifact_status"] != "accepted":
                continue
            evidence = grade.get("evaluation", {}).get("bounded_tool_evidence")
            if not evidence:
                continue
            asset = evidence["accepted_runnable_asset"]
            expected_asset_run = run["run_id"]
            if asset["origin"] == "preparation":
                preparation = preparations.get(run["preparation_trial_id"])
                if preparation is None:
                    raise ValueError(f"accepted preparation evidence is missing for {run['run_id']}")
                expected_asset_run = preparation["record"]["run_id"]
            if asset["run_id"] != expected_asset_run or asset["origin"] not in {"preparation", "analysis"}:
                raise ValueError(f"accepted runnable asset origin is invalid for {run['run_id']}")
            if not asset["files"] or not asset["rationale"]:
                raise ValueError(f"accepted runnable asset has no evidence for {run['run_id']}")
            attached = {(ref["path"], ref["sha256"])
                        for item in grade["evidence"] for ref in item["files"]}
            if any((ref["path"], ref["sha256"]) not in attached for ref in asset["files"]):
                raise ValueError(f"accepted runnable asset lacks an audited grade file for {run['run_id']}")
            if not verified_audits:
                for ref in asset["files"]:
                    verify_evaluator_ref(ref)
            sha256 = evidence["verification_record_sha256"]
            call = next((entry for entry in run["verification"]["calls"] if entry["sha256"] == sha256), None)
            if call is None or Path(call["path"]).name != call["path"]:
                raise ValueError(f"bounded verifier evidence is missing for {run['run_id']}")
            if not verified_audits:
                call_path = row["record_path"].parent / call["path"]
                verify_ref(call_path, sha256)
                checked_call = read(call_path)
                if checked_call["parent_run_id"] != run["run_id"] or (
                    checked_call["model_asset_id"] != asset["model_asset_id"]
                ):
                    raise ValueError(f"accepted model asset does not match the verifier record for {run['run_id']}")
            supporting.append({
                "run_id": run["run_id"],
                "preparation_run_id": run["preparation_trial_id"],
                "accepted_asset_run_id": expected_asset_run,
                "accepted_asset_origin": asset["origin"],
                "accepted_model_asset_id": asset["model_asset_id"],
                "component": run["component"],
                "grade_sha256": row["grade_sha256"],
                "verification_record_sha256": sha256,
                "last_observed_tokens": run["usage"]["last_observed_tokens"],
            })
        values = [item["last_observed_tokens"] for item in supporting
                  if item["last_observed_tokens"] is not None]
        results.append({
            "method": method, "eligible_x7": bool(supporting),
            "components": len({item["component"] for item in supporting}),
            "comparable_token_measurements": len(values),
            "median_observed_tokens": median(values) if values else None,
            "support": supporting,
        })
    return sorted(results, key=lambda item: (
        -item["components"],
        (item["median_observed_tokens"] if item["median_observed_tokens"] is not None else math.inf),
        item["method"],
    ))


def x13_oracles(*, verified_audits=False):
    acceptance_path = ROOT / "protocol/p1-series/acceptance.json"
    design_path = ROOT / "protocol/p1-series/manifest.json"
    comparisons = read(design_path)["eval_a"]["comparisons"]
    rows = [row for row in read(acceptance_path)["cases"]
            if row["status"] == "adopted" and "x13" in row["uses"]]
    if {row["case_id"] for row in rows} != {"EA122", "EA301", "EA302", "EA303"}:
        raise ValueError("X13 adopted cases differ from the expected baseline and three variants")
    result = {}
    for row in rows:
        case = row["case_id"]
        if not verified_audits:
            verify_evaluator_ref(row["case_record"])
            verify_evaluator_ref(row["snapshot"])
        result[case] = {
            "oracle_record": row["case_record"], "snapshot": row["snapshot"],
            "comparison": comparisons.get(case), "pre_exposed_at_E0": bool(row["e0_reused_baseline_ids"]),
        }
    return result


def load_verified_audit(stage, manifest_path, audit_ref):
    audit_path = Path(audit_ref["path"])
    verify_ref(audit_path, audit_ref["sha256"])
    audit = read(audit_path)
    expected = {entry["assignment_id"] for entry in read(manifest_path)["assignments"]}
    if (audit["study_stage"] != stage or audit["allocations_sha256"] != digest(manifest_path)
            or audit["status"] != "receipt_check_passed_pending_stage_acceptance"
            or len(expected) != 72 or set(audit["records"]) != expected):
        raise ValueError(f"verified audit does not cover the full registered stage {stage}")
    return audit


def build_evidence(args):
    records = []
    stage_hashes = {}
    verified_audits = getattr(args, "verified_audits", None)
    if verified_audits and set(verified_audits) != set(STAGES):
        raise ValueError("both verified pilot audit references are required")
    roots = (args.p3a_root.resolve(), args.p3c_root.resolve())
    for stage, run_root in zip(STAGES, roots):
        paths = args.skill_manifest if stage == "P3c" else []
        manifest_path = P3 / f"{stage}-assignments.json"
        audit = (
            load_verified_audit(stage, manifest_path, verified_audits[stage]) if verified_audits
            else check_pilot(stage, manifest_path, run_root, GRADES / stage, paths)
        )
        stage_hashes[stage] = audit["allocations_sha256"]
        for info in audit["records"].values():
            run_id = info["run_id"]
            record_path = run_root / run_id / "record.json"
            grade_path = GRADES / stage / f"{run_id}.json"
            verify_ref(record_path, info["record_sha256"])
            verify_ref(grade_path, info["grade_sha256"])
            records.append({
                "record": read(record_path), "grade": read(grade_path),
                "record_path": record_path,
                "grade_sha256": info["grade_sha256"], "record_sha256": info["record_sha256"],
            })
    phases = ("preparation", "analysis")
    caps = read(P2_LIMITS)["phases"]
    combined = {phase: phase_summary(records, phase) for phase in phases}
    requested_caps = {}
    for phase, summary in combined.items():
        maximum = summary["maximum_observed_tokens"]
        if maximum is None:
            raise ValueError(f"no observed usage is available for {phase}")
        requested_caps[phase] = {
            "tokens": math.ceil(2 * maximum / 10000) * 10000,
            "run_ids": summary["maximum_observed_run_ids"],
            "maximum_observed_tokens": maximum,
            "rule": "Double the observed maximum across both pilots, including capped runs, "
                    "and round up to the next multiple of 10,000.",
        }
    requested_caps["update"] = {
        "tokens": caps["update"]["registered_initial_cap_tokens"],
        "run_ids": caps["update"]["run_ids"],
        "rule": "The update stage was not piloted in P3. Carry forward its P2 cap.",
    }
    main_analysis_rows = sum(count for (_, stage), count in STAGE_COUNTS.items()
                             if stage in {"E1", "X7", "X13"})
    elapsed_workload = {}
    for phase, row_count, minutes in (
        ("preparation", STAGE_COUNTS["A", "E0"], 120),
        ("analysis", main_analysis_rows, 30),
        ("update", STAGE_COUNTS["A", "E2"], 45),
    ):
        per_run = combined[phase]["median_elapsed_seconds"] if phase in combined else None
        elapsed_workload[phase] = {
            "rows": row_count, "pilot_median_elapsed_seconds": per_run,
            "hours_at_pilot_median": row_count * per_run / 3600 if per_run is not None else None,
            "hours_at_unchanged_elapsed_limit": row_count * minutes / 60,
        }
    return {
        "schema_version": 1, "status": "evidence_for_evaluator_freeze_review",
        "execution_allowed": False, "distribution": "evaluator_only",
        "pilot_allocation_sha256": stage_hashes,
        "evaluated_skill_manifests_sha256": [digest(path) for path in args.skill_manifest],
        "combined_phase_summary": combined,
        "stage_phase_summary": {
            stage: {phase: phase_summary(
                [row for row in records if row["record"]["study_stage"] == stage], phase
            ) for phase in phases}
            for stage in STAGES
        },
        "registered_p2_token_limits": {phase: caps[phase]["registered_initial_cap_tokens"]
                                       for phase in (*phases, "update")},
        "requested_common_main_caps": requested_caps,
        "X7_static_triage_observed_tokens": requested_caps["analysis"]["tokens"] // 3,
        "cap_interpretation": "A stopped pilot measurement is censored. The caps provide a common "
                              "planning margin; the pilot does not establish completion under a higher cap.",
        "P3c_skill": skill_summary(records), "quota_schedule_evidence": quota_summary(roots),
        "main_elapsed_workload": elapsed_workload,
        "schedule_interpretation": "The pilot median is an execution-time scenario at the old "
                                   "token caps. Reset waits and the run-time effects of larger caps "
                                   "are not established by this estimate.",
        "main_row_counts": {f"{evaluation}/{phase}": count
                            for (evaluation, phase), count in sorted(STAGE_COUNTS.items())},
        "ranked_x7_eligible_evidence": eligible_tools(records, verified_audits=bool(verified_audits)),
        "x13_adopted_oracle_refs": x13_oracles(verified_audits=bool(verified_audits)),
        "evaluator_required": [
            "Review cap pressure, overshoot, and valid early submissions before deciding caps.",
            "Decide final skill version and application after S1 read and outcome review.",
            "For X13 independently attest method compatibility with all three parameter changes.",
            "Sign off on eligible method choices and final per-assignment distributions.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--p3a-root", type=Path, default=ROOT / "runs/p3/P3a/runs")
    parser.add_argument("--p3c-root", type=Path, default=ROOT / "runs/p3/P3c/runs")
    parser.add_argument("--skill-manifest", type=Path, action="append", required=True)
    args = parser.parse_args()
    try:
        result = build_evidence(args)
    except (KeyError, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
