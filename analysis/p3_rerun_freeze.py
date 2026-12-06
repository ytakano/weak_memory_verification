"""Build an evaluator-only main manifest from independently accepted rerun evidence."""

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
import json
from pathlib import Path
import random
from statistics import median

from analysis import p3_precision, p3_rerun_x13
from analysis.p3_finalize import case_catalog, distributions, resolve_allocations
from analysis.p3_freeze import build_candidate
from analysis.p3_rerun_acceptance import (
    ADJUDICATION, GENERATION, PLAN, REGISTRATION, ROOT, RUBRIC, canonical, decode, digest,
    load_skill_release, nonblank, pinned, publish, read, reference, require, require_stage_audit, run_directory,
)
from runner.p3_inputs import RESULT_SCHEMA
from runner.p3_skill import OPERATIONS


METHODS = ("A1", "A2", "A3")
AMENDMENT = {"path": "protocol/p3/main-stopping-amendment-03.json",
             "sha256": "8c1a8771cb983776dae64872d34edfb898f2951f9816ec564dfa11fb54176744"}
ANALYSIS_SETTINGS = {"path": "protocol/p3/analysis-settings.json",
                     "sha256": "216a2436d717c323bd0f871e62da0b7e56a949dc89cf1dc3bc84d1efbad6be9a"}
P1_ACCEPTANCE = {"path": "protocol/p1-series/acceptance.json",
                 "sha256": "f86d745f77168316529af6f9b567e1dffe4e73358ed3ebe044794d2cdceef428"}
P1_DESIGN = {"path": "protocol/p1-series/manifest.json",
             "sha256": "57e70bca319e87bc9f065cfae092fb7bc0373d1707b6fd9383a243e23c7f2748"}
EVIDENCE = ADJUDICATION / "P3c-freeze-evidence.json"
PRECISION = ADJUDICATION / "P3c-precision-sensitivity.json"
FROZEN = ADJUDICATION / "P3c-frozen-manifest.json"
RUNTIME_SCOPES = {"A": ["E0", "E1", "E2", "X7", "X13"], "B": ["E1"]}


def accepted_pilots(root):
    audits = {stage: require_stage_audit(root, stage) for stage in ("P3a", "P3c")}
    entries = {}
    for _, audit in audits.values():
        for row in audit["records"].values():
            run_id = row["run_id"]
            require(run_id not in entries, "one pilot run occurs in both stage audits")
            entries[run_id] = {"record": decode(pinned(root, row["record"])), "grade": decode(pinned(root, row["grade"])),
                               "record_ref": row["record"], "grade_ref": row["grade"]}
    require(len(entries) == 144, "freeze requires all 144 unique accepted allocation records")
    return audits, entries


def bounded_support(root, entries, item):
    record, grade = item["record"], item["grade"]
    run_id = record["run_id"]
    case = grade["evaluation"]["bounded_tool_evidence"]
    require(case["result"] in {"counterexample_confirmed", "exploration_completed"}
            and case["s0_available"] is True and nonblank(case["bounds_rationale"]), "missing independent bounded result")
    require(case["result"] != "counterexample_confirmed" or grade["evaluation"]["target_counterexample_confirmed"],
            "tool qualification refers to an unconfirmed case counterexample")
    call_ref, = [ref for ref in record["verification"]["calls"] if ref["sha256"] == case["verification_record_sha256"]]
    directory = run_directory(run_id)
    require(Path(call_ref["path"]).name == call_ref["path"], "invalid verifier call evidence path")
    ref = {"path": (directory / call_ref["path"]).as_posix(), "sha256": call_ref["sha256"]}
    call = decode(pinned(root, ref, under=directory))
    require(call["parent_run_id"] == run_id and call["study_stage"] == record["study_stage"]
            and call["operation"] in OPERATIONS[record["method"]] and call["budget_trigger"] is None
            and call["oom_killed"] is False and type(call["requested_bound"]) is int and call["requested_bound"] > 0,
            "verifier call is outside the accepted method, run, or bounded completion")
    require(case["result"] != "exploration_completed" or call["exit_code"] == 0,
            "a failed verifier call cannot qualify as a completed bounded exploration")
    asset = case["accepted_runnable_asset"]
    require(asset["origin"] in {"preparation", "analysis"} and nonblank(asset["rationale"])
            and asset["model_asset_id"] == call["model_asset_id"] and asset["files"], "unlinked runnable asset")
    if asset["origin"] == "preparation":
        prep = entries[record["preparation_trial_id"]]
        require(asset["run_id"] == prep["record"]["run_id"] and prep["grade"]["reusable"]
                and all(file in prep["grade"]["accepted_files"] for file in asset["files"]), "wrong accepted preparation asset")
    else:
        require(asset["run_id"] == run_id, "analysis asset is outside its own run")
        checked = [file for evidence in grade["evidence"] if evidence["accepted"] for file in evidence["files"]]
        require(all(file in checked for file in asset["files"]), "analysis asset lacks an accepted review citation")
    for file in asset["files"]:
        pinned(root, file)
    parameters = case.get("parameters_demonstrated", [])
    require(isinstance(parameters, list) and all(nonblank(parameter) for parameter in parameters),
            "boundary parameterization evidence must identify the demonstrated parameters")
    return {"run_id": run_id, "stage": record["study_stage"], "component": record["component"], "grade": item["grade_ref"],
            "verification": ref, "parameters_demonstrated": parameters,
            "last_observed_tokens": record["usage"]["last_observed_tokens"]}


def rankings(root, entries):
    methods = {method: [] for method in METHODS}
    for item in entries.values():
        record, grade = item["record"], item["grade"]
        method = record["method"]
        if (method in methods and record["phase"] == "analysis" and grade["artifact_status"] == "accepted"
                and grade["evaluation"].get("bounded_tool_evidence") is not None):
            methods[method].append(bounded_support(root, entries, item))
    order = []
    for method, support in methods.items():
        measured = [row["last_observed_tokens"] for row in support if row["last_observed_tokens"] is not None]
        order.append({"method": method, "components": len({item["component"] for item in support}),
                      "comparable_tokens": len(measured), "median_observed_tokens": median(measured) if measured else None,
                      "support": support})
    return sorted(order, key=lambda row: (-row["components"], row["median_observed_tokens"] is None,
                                          row["median_observed_tokens"] or 0, METHODS.index(row["method"])))


def freeze_evidence(root, audits, entries):
    coverage = {}
    for stage, (_, audit) in audits.items():
        execution = [entries[row["run_id"]] for row in audit["records"].values()]
        phase_summary = {}
        for phase in ("preparation", "analysis"):
            selected = [item for item in execution if item["record"]["phase"] == phase]
            usage = [item["record"]["usage"] for item in selected]
            phase_summary[phase] = dict(audit["phase_summary"][phase])
            phase_summary[phase]["resource_missingness"] = {name: sum(row[name] is None for row in usage) for name in (
                "elapsed_seconds", "trial_cpu_seconds", "tool_cpu_seconds", "peak_memory_bytes",
            )}
            phase_summary[phase]["trial_peak_coverage"] = dict(Counter(row["trial_peak_coverage"] for row in usage))
        coverage[stage] = phase_summary
    return {"schema_version": 1, "generation": GENERATION, "execution_allowed": False,
            "distribution": "evaluator_only", "pilot_audits": {stage: ref for stage, (ref, _) in audits.items()},
            "phase_summaries": coverage, "preparation_pairs": preparation_pairs(entries),
            "X7_and_X13_ranking": rankings(root, entries)}


def preparation_pairs(entries):
    analyses_by_preparation = defaultdict(list)
    pairs = []
    for item in entries.values():
        if item["record"]["phase"] == "analysis":
            analyses_by_preparation[item["record"]["preparation_trial_id"]].append(item)
    for run_id, item in entries.items():
        record, grade = item["record"], item["grade"]
        if record["phase"] != "preparation":
            continue
        analyses = analyses_by_preparation[run_id]
        require(len(analyses) == 2, f"preparation lacks two assigned comparison cases: {run_id}")
        pairs.append({"preparation_run_id": run_id, "stage": record["study_stage"], "component": record["component"],
                      "method": record["method"], "replicate": record["replicate"], "reusable": grade["reusable"],
                      "analyses": [{"run_id": analysis["record"]["run_id"], "case_id": analysis["record"]["case_id"],
                                    "artifact_status": analysis["grade"]["artifact_status"],
                                    "inspection_scope": analysis["grade"].get("inspection_scope", "content_review"),
                                    "target_counterexample_confirmed": analysis["grade"]["evaluation"]["target_counterexample_confirmed"],
                                    "in_scope_safety_confirmed": analysis["grade"]["evaluation"]["in_scope_safety_confirmed"]}
                                   for analysis in analyses]})
    return pairs


def precision_sensitivity(root, audits, entries):
    options = decode(read(root, REGISTRATION))["precision"]
    shape = p3_precision.load_shape(decode(pinned(root, P1_ACCEPTANCE)))
    scenarios = {}
    for index, family_sd in enumerate(options["family_logit_sd"]):
        for other, (asset_sd, failure_rate) in enumerate(zip(options["asset_logit_sd"],
                                                           options["whole_asset_failure_rates_by_asset_scenario"])):
            name = f"family_{p3_precision.LEVELS[index]}_asset_{p3_precision.LEVELS[other]}"
            scenarios[name] = p3_precision.simulate(shape, family_sd, asset_sd, failure_rate,
                                                     options["seed"] + 2 * (3 * index + other),
                                                     options["simulated_datasets"], options["bootstrap_draws_per_dataset"],
                                                     options["maximum_full_width_pp"] / 100)
    primary = p3_precision.CONTRASTS[:7]
    width = options["maximum_full_width_pp"]
    meets = all(scenario[name]["width_p90_pp"] <= width for scenario in scenarios.values() for name in primary)
    # Every asset has the same outcomes in this fixture, so the seven paired differences are known.
    condition_rates = (0, 0.25, 0.5, 0.75, 0.25, 0.25, 0.75, 1.0)
    fixture = [[[rate] * p3_precision.REPEATS for rate in condition_rates]]
    expected = (0.25, 0.25, 0, 0.25, 0.5, 0.25, 0.75, 0.1875)
    draws = p3_precision.resampled_contrasts(fixture, 31, random.Random(options["seed"]))
    fixture_passed = all(all(value == target for value in values) for target, values in zip(expected, draws))
    return {"schema_version": 1, "generation": GENERATION, "distribution": "evaluator_only", "options": options,
            "p1_acceptance": P1_ACCEPTANCE, "pilot_audits": {stage: ref for stage, (ref, _) in audits.items()},
            "scenarios": scenarios, "meets_registered_width": meets, "known_paired_fixture_passed": fixture_passed,
            "observed_public_preparation_pairs": preparation_pairs(entries)}


def reviewed(record):
    return (record.get("generation") == GENERATION and nonblank(record.get("reviewer"))
            and nonblank(record.get("rationale")) and nonblank(record.get("reviewed_at"))
            and datetime.fromisoformat(record["reviewed_at"]).utcoffset() == UTC.utcoffset(None))


def validate_auxiliary(root, choices, ranked, acceptance, design):
    require(set(choices) == {"X7", "X13"}, "both auxiliary studies require a recorded method choice")
    eligible = {row["method"]: row for row in ranked if row["support"]}
    require(eligible and choices["X7"]["method"] == next(iter(eligible)), "no registered X7 selection from eligible evidence")
    for name, choice in choices.items():
        method = choice["method"]
        require(method in eligible and isinstance(choice["run_ids"], list) and bool(choice["run_ids"])
                and len(set(choice["run_ids"])) == len(choice["run_ids"]) and nonblank(choice["rationale"])
                and set(choice["run_ids"]) <= {item["run_id"] for item in eligible[method]["support"]},
                f"{name} selection is not supported by the new public pilots")
    choice = choices["X13"]
    compatibility = decode(pinned(root, choice["compatibility_evidence"], under=ADJUDICATION))
    cases = {row["case_id"]: row for row in acceptance["cases"] if row["status"] == "adopted" and "x13" in row["uses"]}
    require(set(cases) == {"EA122", "EA301", "EA302", "EA303"}
            and reviewed(compatibility) and compatibility["method"] == choice["method"]
            and set(compatibility["cases"]) == set(cases), "X13 compatibility does not cover the registered cases")
    rank = list(eligible)
    skipped = compatibility["excluded_higher_ranked_methods"]
    require(set(skipped) == set(rank[:rank.index(choice["method"])]) and all(nonblank(reason) for reason in skipped.values()),
            "explain each higher-ranked method excluded from X13")
    parameters = set()
    for item, row in cases.items():
        evidence = compatibility["cases"][item]
        changes = design["eval_a"]["comparisons"].get(item, {}).get("parameter_changes_from_e1", {})
        require(evidence["snapshot_sha256"] == row["snapshot"]["sha256"]
                and evidence["oracle_record_sha256"] == row["case_record"]["sha256"] and nonblank(evidence["rationale"])
                and evidence["parameter_changes_from_e1"] == changes, f"X13 compatibility differs at {item}")
        if item != "EA122":
            require(len(changes) == 1, f"X13 must vary one boundary dimension: {item}")
            parameters.update(changes)
    require(len(parameters) == 3, "X13 requires three distinct boundary dimensions")
    support = [item for item in eligible[choice["method"]]["support"] if item["run_id"] in choice["run_ids"]]
    demonstrated = {parameter for item in support for parameter in item["parameters_demonstrated"]}
    if "qualification_evidence" in choice:
        demonstrated.update(p3_rerun_x13.verified_parameters(root, choice["qualification_evidence"], choice["method"]))
    require(parameters & demonstrated,
            "X13 has no public support for relevant boundary parameterization")
    return choices


def verify_delivery(freeze_id, row, delivery, methods):
    stage, condition = row["stage"], row["skill_condition"]
    sources = [item["path"] for item in delivery["files"]]
    require(all(path.startswith(("benchmark/sealed/design/eval-a/inputs/", "benchmark/sealed/design/eval-b/",
                                 "benchmark/public/memory-model/", "references/preflight/",
                                 "skills/evaluated/p3-rerun-01/")) for path in sources), "main delivery contains an evaluator file")
    skill = [item for item in delivery["files"] if item["destination"] == "skill/SKILL.md"]
    if condition == "S0":
        require(not skill and not any(path.startswith("skills/") for path in sources), "S0 main delivery contains a skill")
    else:
        require(len(skill) == 1 and skill[0]["sha256"] == methods[row["method"]]["sha256"], "wrong S1 main skill")
    if stage in {"X7", "X13"}:
        require(condition == "S0" and nonblank(row["control_assignment_id"]), "auxiliary controls must be assigned S0")
    require(row["evaluation"] != "B" or not delivery["upstream_assets"], "evaluation B contains an upstream preparation")
    delivery["freeze_id"] = freeze_id
    for dependency in delivery["upstream_assets"]:
        dependency["source_freeze_id"] = freeze_id
    row["delivery_sha256"] = digest(canonical(delivery))


def statistical_settings(root, decision, audits, registration, observed_pairs):
    base = decode(pinned(root, ANALYSIS_SETTINGS))
    chosen = decision["statistics"]
    require(chosen["precision_sensitivity"]["path"] == PRECISION.as_posix() and nonblank(chosen["rationale"]),
            "statistical choice must use the new sensitivity record and have a rationale")
    proof = decode(pinned(root, chosen["precision_sensitivity"], under=ADJUDICATION))
    require(proof["generation"] == GENERATION and proof["p1_acceptance"] == P1_ACCEPTANCE
            and proof["options"] == registration["precision"] and proof["pilot_audits"] == {
                stage: ref for stage, (ref, _) in audits.items()
            } and proof["observed_public_preparation_pairs"] == observed_pairs,
            "the precision record does not match the new preregistration and accepted pilots")
    planned = registration["precision"]
    scenario_names = {f"family_{f}_asset_{a}" for f in p3_precision.LEVELS for a in p3_precision.LEVELS}
    require(set(proof["scenarios"]) == scenario_names
            and all(set(row) == set(p3_precision.CONTRASTS) for row in proof["scenarios"].values()),
            "missing preregistered precision scenarios or primary contrasts")
    actual_width = all(row[name]["width_p90_pp"] <= planned["maximum_full_width_pp"]
                       for row in proof["scenarios"].values() for name in p3_precision.CONTRASTS[:7])
    require(proof["meets_registered_width"] is actual_width, "precision decision disagrees with the width criterion")
    mode = chosen["uncertainty_mode"]
    require(mode in {"selected_case_empirical", "selected_case_conditional_percentile"}, "unregistered uncertainty mode")
    if mode == "selected_case_conditional_percentile":
        check = decode(pinned(root, chosen["conditional_validation"], under=ADJUDICATION))
        require(proof["known_paired_fixture_passed"] is True and reviewed(check)
                and check["synthetic_known_effects_reproduced"] is True and check["pilot_sensitivity_supports_use"] is True
                and check["precision_sensitivity"] == chosen["precision_sensitivity"],
                "conditional intervals lack independent synthetic and pilot validation")
    return {"base": ANALYSIS_SETTINGS, "primary": registration["primary_comparisons"], "precision": planned,
            "conditional_uncertainty": base["conditional_uncertainty"], "uncertainty_mode": mode,
            "selected_cases_only": True, "decision": chosen, "registered_precision_met": actual_width,
            "pilot_interpretation": planned["pilot_limit"], "p_values": False}


def runtime_policy(root, registration):
    amendment = decode(pinned(root, AMENDMENT))
    require(amendment["scope"] == RUNTIME_SCOPES and amendment["id"] == "P3-main-stopping-amendment-03" and
            registration["fixed"][AMENDMENT["path"]] == AMENDMENT["sha256"], "registered main resource policy changed")
    phases = amendment["phases"]
    require(set(phases) == {"preparation", "analysis", "update"} and all(
        phase["token_limit"] is None and phase["elapsed_seconds"] is None and phase["tool_cpu_seconds"] is None
        and phase["swap_limit_bytes"] == 0 and phase["memory_bytes"] == (16 if phase_name == "preparation" else 8) * 1024**3
        for phase_name, phase in phases.items()), "main resource policy differs from amendment 03")
    require(amendment["schedule"]["concurrency"] == 1 and amendment["schedule"]["minimum_remaining_percent"] == 20
            and amendment["auxiliary"]["X7"]["static_triage_elapsed_seconds"] == 600
            and amendment["schedule"]["elapsed_hours_upper_bound"] is None, "launch floor or X7 transition differs")
    # The amendment also contains original capped-pilot estimates. Only operative rules carry forward.
    return {"phases": phases, "auxiliary": amendment["auxiliary"], "usage": amendment["usage"],
            "primary_rq1": amendment["primary_rq1"], "schedule": {key: amendment["schedule"][key] for key in (
                "concurrency", "minimum_remaining_percent", "new_start", "running_trial", "elapsed_hours_upper_bound",
            )}}


def compile_freeze(root, decision_path):
    root = root.resolve()
    require(root == ROOT, "production freeze must read the registered workspace")
    decision_ref = reference(root, decision_path)
    decision = decode(pinned(root, decision_ref, under=ADJUDICATION))
    require(reviewed(decision) and decision["status"] == "approved_for_freeze" and decision["study_stage"] == "P3c"
            and nonblank(decision["freeze_id"]), "freeze needs a signed new-generation independent decision")
    audits, entries = accepted_pilots(root)
    registration_ref = reference(root, REGISTRATION)
    registration = decode(pinned(root, registration_ref))
    require(decision["evidence"]["path"] == EVIDENCE.as_posix() and freeze_evidence(root, audits, entries)
            == decode(pinned(root, decision["evidence"], under=ADJUDICATION)), "freeze evidence differs from accepted originals")
    evidence = decode(pinned(root, decision["evidence"]))
    version = decision["main_skill_version"]
    published = load_skill_release(root, version, "accepted_for_main")
    initial = load_skill_release(root, "v1", "released_for_P3c")
    if version == "v1":
        require(initial["methods"] == published["methods"] and initial["candidate_sha256"] == published["candidate_sha256"],
                "unchanged main skill must match the P3c tested bytes")
    else:
        require(nonblank(decision["skill_revision_rationale"]) and initial["candidate_sha256"] != published["candidate_sha256"],
                "new main skill needs a public S1 rationale and a different independently reviewed candidate")
    statistics = statistical_settings(root, decision, audits, registration, evidence["preparation_pairs"])
    policy = runtime_policy(root, registration)
    acceptance = decode(pinned(root, P1_ACCEPTANCE))
    design = decode(pinned(root, P1_DESIGN))
    methods = validate_auxiliary(root, decision["auxiliary"], evidence["X7_and_X13_ranking"], acceptance, design)
    settings = decode(pinned(root, ANALYSIS_SETTINGS))
    candidate = build_candidate(settings["main_seed"])
    require(candidate["p1_metadata_sha256"] == {"acceptance": P1_ACCEPTANCE["sha256"], "comparisons": P1_DESIGN["sha256"]},
            "the main assignment builder used different P1 metadata")
    # Enter the evaluator-only inputs after all public phase, selection and policy gates have passed.
    catalog, oracle = case_catalog(candidate, acceptance, design)
    rows = resolve_allocations(candidate, methods, policy, catalog)
    common = acceptance["distributions"]["fixed_references"] + acceptance["distributions"]["calibration_files"]
    allowlists = distributions(catalog, rows, published, common, policy["phases"])
    by_id = {row["assignment_id"]: row for row in rows}
    require(len(by_id) == len(rows), "duplicate main assignment ID")
    for row in rows:
        delivery = allowlists[row["assignment_id"]]
        verify_delivery(decision["freeze_id"], row, delivery, published["methods"])
        for file in delivery["files"]:
            # A source can be reused many times. Its validated bytes are shared by its pinned reference.
            require(file["path"] in {item["path"] for item in common} or
                    file["path"].startswith(("references/preflight/", "benchmark/sealed/design/", "skills/evaluated/p3-rerun-01/")),
                    f"unregistered delivery source: {file['path']}")
        if row["stage"] in {"X7", "X13"}:
            control_id = row["control_assignment_id"]
            control = by_id[control_id]
            require(control["stage"] == "E1" and control["evaluation"] == "A" and all(row[key] == control[key]
                    for key in ("replicate", "method", "skill_condition", "preparation_assignment_id"))
                    and delivery["limits"] == allowlists[control_id]["limits"], "auxiliary and E1 control differ")
    source_hashes = {}
    for delivery in allowlists.values():
        for item in delivery["files"]:
            path, checksum = item["path"], item["sha256"]
            if path not in source_hashes:
                pinned(root, {"path": path, "sha256": checksum})
                source_hashes[path] = checksum
            require(source_hashes[path] == checksum, f"one source has multiple deployment hashes: {path}")
    release_paths = Path("skills/evaluated/p3-rerun-01")
    generated_schema = json.dumps(RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n"
    return {"schema_version": 1, "protocol_version": "1.7", "generation": GENERATION,
            "freeze_id": decision["freeze_id"], "status": "frozen_after_P3c", "distribution": "evaluator_only",
            "execution_allowed": False, "decision": decision_ref, "preregistration": registration_ref,
            "pilot_audits": evidence["pilot_audits"], "evidence": decision["evidence"], "rubric": RUBRIC, "plan": PLAN,
            "stopping_amendment": AMENDMENT, "p1_metadata": {"acceptance": P1_ACCEPTANCE, "design": P1_DESIGN},
            "runtime_limits_by_phase": policy["phases"], "schedule": policy["schedule"], "usage_policy": policy["usage"],
            "primary_rq1": policy["primary_rq1"], "analysis_settings": statistics, "auxiliary": methods,
            "skill": {"released": reference(root, release_paths / "v1" / "released_for_P3c.json"),
                      "accepted": reference(root, release_paths / version / "accepted_for_main.json")},
            "code": [reference(root, file) for file in ("analysis/p3_rerun_acceptance.py", "analysis/p3_rerun_freeze.py",
                                                        "analysis/p3_finalize.py", "analysis/p3_freeze.py",
                                                        "analysis/p3_precision.py", "analysis/p3_rerun_x13.py",
                                                        "runner/p3_rerun_inputs.py",
                                                        "runner/p3_inputs.py", "adjudication/p3-rerun-01/README.md")],
            "seed": candidate["seed"], "counts": candidate["counts"], "assignments": rows,
            "generated_file_catalog": {"result-schema.json": generated_schema},
            "delivery_policy": {
                "delivery_sha256": "Canonical UTF-8 JSON with sorted keys and compact separators.",
                "copy": "After verification, stage only the assigned file bytes at their neutral destinations.",
                "upstream": "Resolve each placeholder against its source assignment in this freeze, and record the actual "
                            "run ID, verified artifact manifest SHA-256, and any missing or invalid assets separately.",
            }, "delivery_allowlists": allowlists, "evaluator_oracle_catalog": oracle}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("evidence")
    commands.add_parser("precision")
    freeze = commands.add_parser("freeze")
    freeze.add_argument("decision", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "freeze":
            ref = publish(ROOT, FROZEN, compile_freeze(ROOT, args.decision))
        else:
            audits, entries = accepted_pilots(ROOT)
            if args.command == "evidence":
                ref = publish(ROOT, EVIDENCE, freeze_evidence(ROOT, audits, entries))
            else:
                ref = publish(ROOT, PRECISION, precision_sensitivity(ROOT, audits, entries))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"P3 independent freeze: {error}\n")
    print(f"{ref['sha256']}  {ref['path']}")


if __name__ == "__main__":
    main()
