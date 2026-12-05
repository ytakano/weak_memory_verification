"""Build evaluator-side P3c allocation candidates and check public-pilot receipts."""

import argparse
from collections import Counter
import hashlib
import json
import random
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "protocol"
P3 = PROTOCOL / "p3"
METHODS = ("A0", "A1", "A2", "A3")
CONDITIONS = [(method, skill) for method in METHODS for skill in ("S0", "S1")]
COMPONENTS = {"T01", "T02", "T08", "T11"}
STAGE_COUNTS = {("A", "E0"): 160, ("A", "E1"): 1880, ("A", "E2"): 320,
                ("B", "E1"): 48, ("A", "X7"): 235, ("A", "X13"): 15}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_ref(path, checksum):
    if digest(path) != checksum:
        raise ValueError(f"SHA-256 mismatch: {path}")


def verify_evaluator_ref(ref):
    path = (ROOT / ref["path"]).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("evaluator evidence must be inside the repository")
    verify_ref(path, ref["sha256"])


def allocation_id(evaluation, stage, item, replicate, method, skill):
    return f"{evaluation}-{stage}-{item}-R{replicate:02d}-{method}-{skill}"


def build_registration():
    from runner.p3_inputs import PILOT_ORDER_SEED, allocation

    input_path = P3 / "public-inputs.json"
    public = read(input_path)
    public_sha256 = digest(input_path)
    pilot_stages = {}
    for stage, entry in public["stages"].items():
        manifest_path = P3 / f"{stage}-assignments.json"
        manifest = read(manifest_path)
        if manifest != allocation(public, public_sha256, stage):
            raise ValueError(f"assignment content does not match the registered generator: {stage}")
        pilot_stages[stage] = {
            "manifest": {"path": str(manifest_path.relative_to(ROOT)), "sha256": digest(manifest_path)},
            "skill_condition": entry["skill_condition"],
            "components": [component["component"] for component in entry["components"]],
            "phase_counts": {"preparation": 24, "analysis": 48},
        }
    fixed = [
        "plan.md", "protocol/p2/token-limits.json", "protocol/pilot-design/proposal.md",
        "analysis/pilot-design/precision.cpp", "analysis/pilot-design/precision.csv",
        "analysis/pilot-design/sessions.csv", "analysis/pilot-design/evaluation-b.csv",
        "protocol/p3/analysis-settings.json", "adjudication/p3/README.md",
        "protocol/p3/public-inputs.json", "runner/p3_inputs.py",
    ]
    return {
        "schema_version": 1, "protocol_version": "1.7", "id": "P3-preregistration-v1",
        "stage": "before_P3a", "scope": "public_pilot_preregistration",
        "stage_completion": "requires_live_run_and_independent_adjudication",
        "fixed": {path: digest(ROOT / path) for path in fixed},
        "pilot_order_seed": PILOT_ORDER_SEED,
        "allocation": pilot_stages,
        "selection": (
            "Before the first run use the evaluator-selected accepted pair of one violation and "
            "one in-scope non-violation in each component. Development spans three implementation series. "
            "Train spans two: T04 and T09 share an implementation series, and the independent oracle "
            "did not establish a qualifying balanced pair for T16. Reuse each selected pair across "
            "all four methods and both independently prepared assets. Only neutral IDs are distributed."
        ),
        "precision": {
            "target": "family_weighted_confirmed_detection_difference",
            "pointwise_confidence_level": 0.95,
            "meaningful_difference_pp": 10, "maximum_full_width_pp": 20, "width_quantile": 0.9,
            "decision_rule": "All seven primary contrasts must meet the width in all nine scenarios.",
            "seed": 2026120401, "simulated_datasets": 320, "bootstrap_draws_per_dataset": 499,
            "family_logit_sd": [0.20, 0.55, 0.90], "asset_logit_sd": [0.15, 0.40, 0.70],
            "whole_asset_failure_rates_by_asset_scenario": [0.02, 0.07, 0.14],
            "scenario_results": "The three published CSVs reproduce byte-for-byte.",
            "fallback": "Selected-case family-weighted difference and uncertainty as justified by the design.",
        },
        "skill_development_budget": {
            "measurement": "observed_tokens", "maximum_tokens": 75000,
            "draft": {"sessions": 1, "tokens": 40000},
            "public_s1_revision": {"sessions": 1, "tokens": 25000},
            "edit_free_acceptance": {"sessions": 1, "tokens": 10000},
            "revision_basis": (
                "A public S1 record supports a loading, clarity, applicability, operations, "
                "or evidence-handling correction. Record the rationale and new version hash; "
                "keep prior records on their actual version."
            ),
            "additional_S1_replays": 0,
        },
        "conditions": {
            "P3a": "Exclude the evaluated skill from distributed files, metadata and initial history.",
            "P3c": "Use a separate versioned skill manifest after P3b acceptance. Match each run to the actual version and retain read failures as S1.",
        },
    }


def balanced_orders(items, rng):
    """Shuffle blocks, then rotate a shared shuffled condition order per group of eight."""
    blocks = sorted(items)
    rng.shuffle(blocks)
    for offset in range(0, len(blocks), len(CONDITIONS)):
        cycle = CONDITIONS.copy()
        rng.shuffle(cycle)
        starts = list(range(len(cycle)))
        rng.shuffle(starts)
        for block, start in zip(blocks[offset:offset + len(cycle)], starts):
            yield block, cycle[start:] + cycle[:start]


def build_candidate(seed):
    acceptance_path = PROTOCOL / "p1-series" / "acceptance.json"
    design_path = PROTOCOL / "p1-series" / "manifest.json"
    acceptance = read(acceptance_path)
    design = read(design_path)["eval_a"]["comparisons"]
    if acceptance["evaluation_trials_started"]:
        raise ValueError("P1 source records previously started evaluation trials")
    cases = {
        case["case_id"]: case for case in acceptance["cases"]
        if case["status"] == "adopted" and case["split"] in {"test_a", "test_b"}
    }
    groups = {
        use: {item: case for item, case in cases.items() if use in case["uses"]}
        for use in ("baseline", "e1", "e2", "evaluation_b", "x13")
    }
    baselines = {case["target_id"]: item for item, case in groups["baseline"].items()}
    if set(baselines) != COMPONENTS or len(groups["baseline"]) != len(COMPONENTS):
        raise ValueError("P1 baselines do not match the four adopted components")
    stages = [("A", "E0", "baseline", 5), ("A", "E1", "e1", 5),
              ("A", "E2", "e2", 5), ("B", "E1", "evaluation_b", 2)]
    rng = random.Random(seed)
    rows = []
    for evaluation, stage, use, repeats in stages:
        for block, ((item, replicate), order) in enumerate(balanced_orders(
            ((item, trial) for item in groups[use] for trial in range(1, repeats + 1)), rng
        ), 1):
            case = groups[use][item]
            component = case["target_id"]
            if evaluation == "A" and component not in COMPONENTS:
                raise ValueError(f"unknown evaluation A component: {component}")
            for position, (method, skill) in enumerate(order, 1):
                row = {
                    "assignment_id": allocation_id(evaluation, stage, item, replicate, method, skill),
                    "evaluation": evaluation, "stage": stage, "component": component,
                    "replicate": replicate, "method": method, "skill_condition": skill,
                    "case_id": item if stage != "E2" else None,
                    "change_id": item if stage == "E2" else None,
                    "block_id": f"{evaluation}-{stage}-{block:03d}",
                    "block_position": position, "launch_rank": (block - 1) * 8 + position,
                }
                if evaluation == "A" and stage in {"E1", "E2"}:
                    row["preparation_assignment_id"] = allocation_id(
                        "A", "E0", baselines[component], replicate, method, skill
                    )
                if stage == "E2":
                    previous = design[item]["matched_e1_id"]
                    if groups["e1"][previous]["target_id"] != component:
                        raise ValueError(f"change points to an E1 case in another component: {item}")
                    row["prechange_assignment_id"] = allocation_id(
                        "A", "E1", previous, replicate, method, skill
                    )
                rows.append(row)

    base = set(groups["x13"]) & set(groups["e1"])
    if base != {"EA122"}:
        raise ValueError("X13 baseline must be the adopted E1 case EA122")
    supplemental = []
    for stage, items in (("X7", groups["e1"]), ("X13", set(groups["x13"]) - base)):
        choices = [(item, replicate) for item in sorted(items) for replicate in range(1, 6)]
        rng.shuffle(choices)
        for rank, (item, replicate) in enumerate(choices, 1):
            component = cases[item]["target_id"]
            control = item if stage == "X7" else design[item]["matched_e1_id"]
            if control not in groups["e1"] or cases[control]["target_id"] != component:
                raise ValueError(f"supplemental case has no compatible E1 control: {item}")
            row = {
                "allocation_slot_id": f"A-{stage}-{item}-R{replicate:02d}",
                "evaluation": "A", "stage": stage, "component": component,
                "case_id": item, "replicate": replicate, "skill_condition": "S0",
                "launch_rank": rank, "method": None,
                "preparation_baseline_case_id": baselines[component], "control_case_id": control,
            }
            if stage == "X13":
                row["parameter_change"] = design[item]["parameter_changes_from_e1"]
                row["exposed_at_E0"] = bool(cases[item]["e0_reused_baseline_ids"])
            supplemental.append(row)

    counts = Counter((row["evaluation"], row["stage"]) for row in rows + supplemental)
    if counts != STAGE_COUNTS:
        raise ValueError(f"adopted P1 design differs from the registered scope: {dict(counts)}")
    ids = {row["assignment_id"] for row in rows}
    if len(ids) != len(rows):
        raise ValueError("duplicate assignment IDs")
    for row in rows:
        for field in ("preparation_assignment_id", "prechange_assignment_id"):
            if field in row and row[field] not in ids:
                raise ValueError(f"missing assignment for {row[field]}")
    return {
        "schema_version": 1, "protocol_version": "1.7",
        "status": "candidate_pending_p3c_acceptance",
        "execution_allowed": False, "distribution": "evaluator_only",
        "seed": seed, "p1_metadata_sha256": {
            "acceptance": digest(acceptance_path), "comparisons": digest(design_path),
        },
        "counts": {f"{evaluation}/{stage}": n for (evaluation, stage), n in sorted(counts.items())},
        "input_catalog": {
            item: case["inputs"] if "inputs" in case else [case["snapshot"]]
            for item, case in sorted(cases.items())
        },
        "assignments": rows, "supplemental_slots_pending_tool_selection": supplemental,
    }


def check_pilot(stage, assignments_path, run_root, grade_root, skill_paths):
    """Validate that every registered pilot row has one terminal run and one receipt."""
    registration = read(P3 / "preregistration.json")
    verify_ref(assignments_path, registration["allocation"][stage]["manifest"]["sha256"])
    assignments = read(assignments_path)
    if assignments["study_stage"] != stage:
        raise ValueError("allocation manifest has the wrong study stage")
    input_path = P3 / "public-inputs.json"
    verify_ref(input_path, assignments["public_inputs_sha256"])
    case_hashes = {
        case["case_id"]: case["sha256"]
        for component in read(input_path)["stages"][stage]["components"]
        for case in component["cases"]
    }
    rubric_hash = digest(ROOT / "adjudication" / "p3" / "README.md")
    expected = {row["assignment_id"]: row for row in assignments["assignments"]}
    if len(expected) != len(assignments["assignments"]) or Counter(
        row["phase"] for row in expected.values()
    ) != {"preparation": 24, "analysis": 48}:
        raise ValueError("pilot manifest must contain 24 preparation and 48 analysis allocations")
    if bool(skill_paths) != (stage == "P3c"):
        raise ValueError("evaluated skill manifests are required for P3c and excluded for P3a")
    skills = {}
    for path in skill_paths:
        for method, skill in read(path)["methods"].items():
            key = method, skill["version"]
            if key in skills and skills[key] != skill:
                raise ValueError(f"conflicting registrations for skill {key}")
            verify_evaluator_ref(skill)
            for ref in skill.get("references", []):
                verify_evaluator_ref(ref)
            skills[key] = skill

    observed = {}
    for record_path in sorted(run_root.glob("*/record.json")):
        record = read(record_path)
        if record.get("study_stage") != stage:
            continue
        assignment_id = record["assignment_id"]
        if assignment_id not in expected or assignment_id in observed:
            raise ValueError(f"extra or duplicate {stage} assignment: {assignment_id}")
        assignment = expected[assignment_id]
        for field in ("phase", "method", "skill_condition", "component", "case_id", "replicate"):
            if record[field] != assignment[field]:
                raise ValueError(f"{field} inconsistent for {assignment_id}")
        run_id = record["run_id"]
        if (run_id != record_path.parent.name or record["run_state"] != "finished"
                or not record["result"].get("stop_reason")):
            raise ValueError(f"invalid run directory or missing terminal stop reason: {assignment_id}")
        skill = record["skill"]
        if stage == "P3a":
            if (skill["activation_mode"] != "absent" or skill["read_status"] != "absent"
                    or any(skill.get(field) for field in ("version", "content_sha256", "loaded_at"))):
                raise ValueError(f"evaluated skill present in S0 run: {assignment_id}")
            read_status = "absent"
        else:
            published = skills[record["method"], skill["version"]]
            expected_refs = {ref["path"]: ref["sha256"] for ref in published.get("references", [])}
            if (skill["activation_mode"] != "explicit" or skill["content_sha256"] != published["sha256"]
                    or skill["reference_hashes"] != expected_refs):
                raise ValueError(f"S1 distribution differs from the registered skill: {assignment_id}")
            read_status = skill["read_status"]
            if read_status not in {"matched", "mismatch", "not_read"}:
                raise ValueError(f"invalid S1 read status: {assignment_id}")
            if read_status == "matched":
                if skill["read_sha256"] != published["sha256"] or not skill["loaded_at"]:
                    raise ValueError(f"recorded S1 read lacks matching version or time: {assignment_id}")
                if not skill["read_first"]:
                    read_status = "matched_after_first_operation"
        if record["distribution_file"] != "inputs.json":
            raise ValueError(f"missing distribution evidence: {assignment_id}")
        verify_ref(record_path.parent / "inputs.json", record["distribution_sha256"])
        usage = record["usage"]
        if usage["total_tokens"] is None and not usage.get("total_missing_reason"):
            raise ValueError(f"missing usage explanation: {assignment_id}")
        if record["source_sha256"] != case_hashes[assignment["case_id"]]:
            raise ValueError(f"run source does not match the registered public input: {assignment_id}")
        observed_tokens = usage.get("last_observed_tokens")
        token_limit = usage["token_limit"]
        expected_overrun = (
            None if observed_tokens is None else max(0, observed_tokens - token_limit)
        )
        if usage["observed_token_overrun"] != expected_overrun:
            raise ValueError(f"wrong observed token overrun: {assignment_id}")
        grade_path = grade_root / f"{run_id}.json"
        grade = read(grade_path)
        for field in ("run_id", "assignment_id", "study_stage", "phase", "case_id", "source_sha256"):
            if grade[field] != record[field]:
                raise ValueError(f"grade {field} inconsistent for {assignment_id}")
        if (
            grade["schema_version"] != 1 or not grade.get("judge") or not grade.get("graded_at")
            or grade["rubric_sha256"] != rubric_hash
            or grade["artifact_status"] not in {"accepted", "rejected", "missing", "not_applicable"}
        ):
            raise ValueError(f"missing independent grading attribution: {assignment_id}")
        final_submission = record["result"].get("final_submission_file")
        if bool(grade["final_submission"]) != bool(final_submission):
            raise ValueError(f"final submission missing from record or grade: {assignment_id}")
        if final_submission:
            verify_evaluator_ref(grade["final_submission"])
            submitted_path = Path(final_submission)
            if not submitted_path.is_absolute():
                local = record_path.parent / submitted_path
                submitted_path = local if local.exists() else ROOT / submitted_path
            verify_ref(submitted_path, grade["final_submission"]["sha256"])
        for evidence in grade["evidence"]:
            for ref in evidence["files"]:
                verify_evaluator_ref(ref)
        observed[assignment_id] = {
            "run_id": run_id, "record_sha256": digest(record_path),
            "grade_sha256": digest(grade_path), "phase": record["phase"],
            "stop_reason": record["result"]["stop_reason"],
            "skill_read_status": read_status,
            "last_observed_tokens": observed_tokens, "token_limit": token_limit,
            "observed_token_overrun": expected_overrun,
            "artifact_status": grade["artifact_status"],
            "preparation_run_id": record["preparation_trial_id"],
        }
    missing = set(expected) - set(observed)
    if missing:
        raise ValueError(f"{stage} has {len(missing)} allocations without terminal graded records")
    for assignment_id, row in observed.items():
        parent = expected[assignment_id]["preparation_assignment_id"]
        expected_run_id = observed[parent]["run_id"] if parent else None
        if row["preparation_run_id"] != expected_run_id:
            raise ValueError(f"preparation source mismatch: {assignment_id}")
    phase_summary = {}
    for phase in ("preparation", "analysis"):
        rows = [row for row in observed.values() if row["phase"] == phase]
        phase_summary[phase] = {
            "assigned": len(rows),
            "artifact_status": dict(Counter(row["artifact_status"] for row in rows)),
            "stop_reasons": dict(Counter(row["stop_reason"] for row in rows)),
            "token_cap_reached_run_ids": [
                row["run_id"] for row in rows
                if row["last_observed_tokens"] is not None
                and row["last_observed_tokens"] >= row["token_limit"]
            ],
            "missing_observed_tokens": sum(row["last_observed_tokens"] is None for row in rows),
            "skill_reads": dict(Counter(row["skill_read_status"] for row in rows)),
        }
    return {
        "study_stage": stage, "allocations_sha256": digest(assignments_path),
        "status": "receipt_check_passed_pending_stage_acceptance",
        "phase_summary": phase_summary, "records": observed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("register")
    candidate = commands.add_parser("candidate")
    candidate.add_argument("--seed", type=int, default=2026120502)
    check = commands.add_parser("check-pilot")
    check.add_argument("stage", choices=("P3a", "P3c"))
    check.add_argument("assignments", type=Path)
    check.add_argument("run_root", type=Path)
    check.add_argument("grade_root", type=Path)
    check.add_argument("--skill-manifest", type=Path, action="append", default=[])
    args = parser.parse_args()
    try:
        if args.command == "register":
            result = build_registration()
        elif args.command == "candidate":
            result = build_candidate(args.seed)
        else:
            result = check_pilot(
                args.stage, args.assignments, args.run_root, args.grade_root, args.skill_manifest
            )
    except (KeyError, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
