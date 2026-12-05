"""Compile the evaluator-only P3 freeze package from approved evidence."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from analysis.p3_freeze import METHODS, build_candidate, check_pilot, digest, read
from analysis.p3_freeze_evidence import build_evidence
from runner.p2_resources import PHASE_LIMITS
from runner.p3_inputs import METHOD_REFERENCES, RESULT_SCHEMA
from runner.p3_skill import (
    AMENDMENT_PATH, BASE_ROOT, RETRY_ROOT, REVIEW_AMENDMENT_PATH, REVIEW_CAP,
    REVIEW_RETRY_AMENDMENT_PATH, REVIEW_RETRY_CAP, REVIEW_RETRY_DIRECTORY,
    ERRATUM_DIRECTORY, ERRATUM_PATH, ERRATUM_REVIEW_DIRECTORY, TOKEN_LIMITS,
    authorized_erratum, completed, erratum_candidate, review_amendment, review_retry_amendment,
    verify_erratum_review_input,
)


ROOT = Path(__file__).resolve().parents[1]
P3 = ROOT / "protocol/p3"
EVALUATOR = ROOT / "adjudication/p3"
P1 = ROOT / "protocol/p1-series"
A_INPUTS = Path("benchmark/sealed/design/eval-a/inputs")
B_INPUTS = Path("benchmark/sealed/design/eval-b")
X13_CASES = {"EA122", "EA301", "EA302", "EA303"}
NEUTRAL_CASE_FIELDS = {
    "schema_version", "id", "target_id", "phase", "baseline_id", "shared_contract",
    "property_id", "reference_model", "reference_cat_sha256", "attribute", "parameters",
    "snapshot_sha256", "bounded_observation",
}
PROTOCOL_PINS = (
    "plan.md", "protocol/p3/preregistration.json",
    "protocol/p1-series/distribution.md", "adjudication/p3/README.md",
    "environment/p0-tools/versions.txt", "environment/p0-tools/SHA256SUMS",
    "runner/codex_launch.py", "runner/app_usage.py", "runner/recovery.py", "runner/durable_backend.py",
    "runner/p2_resources.py", "runner/p3_inputs.py", "runner/p3_run.py", "runner/p3_skill.py",
    "environment/p2-isolation/p3_verifiers.py", "analysis/p3_freeze.py",
    "analysis/p3_freeze_evidence.py", "analysis/p3_finalize.py", "analysis/p3_main_stop_policy.py",
)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def ref(path):
    return {"path": path.relative_to(ROOT).as_posix(), "sha256": digest(path)}


def verify(item, prefix):
    if set(item) != {"path", "sha256"}:
        raise ValueError("fixed artifact reference requires path and SHA-256")
    relative = Path(item["path"])
    path = ROOT / relative
    if (relative.is_absolute() or ".." in relative.parts or not relative.is_relative_to(prefix)
            or path.resolve(strict=True) != path or not path.is_file() or digest(path) != item["sha256"]):
        raise ValueError(f"static artifact failed path or SHA-256 validation: {relative}")
    return path


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def require_review(record, status):
    if (record.get("schema_version") != 1 or record.get("status") != status
            or not nonblank(record.get("reviewer")) or not nonblank(record.get("reviewed_at"))):
        raise ValueError(f"required evaluator review status is {status}")


def recheck_audits(decision, runs, grade_root, release):
    if set(decision["pilot_audits"]) != set(runs):
        raise ValueError("both pilot audit artifacts are required")
    audits = {}
    for stage, run_root in runs.items():
        registered = P3 / f"{stage}-assignments.json"
        audit_ref = decision["pilot_audits"][stage]
        audit_file = verify(audit_ref, "runs/p3" if audit_ref["path"].startswith("runs/p3/") else "adjudication/p3")
        if audit_file.is_relative_to(ROOT / "runs/p3") and audit_file.parent != run_root.parent:
            raise ValueError(f"{stage} audit must be from the matching controller")
        audit = check_pilot(stage, registered, run_root, grade_root / stage,
                            [release] if stage == "P3c" else [])
        if read(audit_file) != audit:
            raise ValueError(f"{stage} audit differs from validated originals")
        audits[stage] = audit
    aggregate = verify(decision["evidence"], "adjudication/p3")
    evidence = build_evidence(SimpleNamespace(
        p3a_root=runs["P3a"], p3c_root=runs["P3c"], skill_manifest=[release],
    ))
    if read(aggregate) != evidence:
        raise ValueError("freeze evidence differs from validated originals")
    return audits, evidence


def review_skill(decision, accepted_file, release_file):
    accepted = read(accepted_file)
    release = read(release_file)
    if (release.get("release_status") != "released_for_P3c"
            or accepted.get("release_status") != "accepted_for_main"
            or set(accepted.get("methods", {})) != set(METHODS)
            or set(release.get("methods", {})) != set(METHODS)
            or accepted.get("amendment_sha256") != release.get("amendment_sha256")):
        raise ValueError("P3c and main skill manifests must identify released versions from the same authoring ledger")
    for manifest in (accepted, release):
        evidence = {"path": manifest["development_evidence_manifest"], "sha256": manifest["development_evidence_sha256"]}
        verify(evidence, "skill_evidence")
        for entry in manifest["methods"].values():
            verify({"path": entry["path"], "sha256": entry["sha256"]}, "skills/evaluated")
            for citation in entry["references"]:
                verify(citation, "references/preflight")
    amended = accepted.get("amendment_sha256")
    author_root = RETRY_ROOT if amended else BASE_ROOT
    if amended and digest(AMENDMENT_PATH) != amended:
        raise ValueError("skill release does not match the actual additional-draft authorization")
    draft, draft_sha = completed(author_root / "draft")
    review_sha = accepted.get("review_amendment_sha256")
    retry_sha = accepted.get("review_retry_amendment_sha256")
    registered_review = review_amendment(author_root, REVIEW_AMENDMENT_PATH if review_sha else None,
                                         release_file, amended)
    registered_retry = review_retry_amendment(author_root, REVIEW_RETRY_AMENDMENT_PATH if retry_sha else None,
                                             release_file, registered_review)
    erratum_sha = accepted.get("erratum_sha256")
    authorized = authorized_erratum(author_root, ERRATUM_PATH, release_file, registered_retry) if erratum_sha else None
    review_dir = author_root / (ERRATUM_REVIEW_DIRECTORY if authorized else REVIEW_RETRY_DIRECTORY if retry_sha
                                else "acceptance")
    assessment, assessment_sha = completed(review_dir)
    approval_session = read(review_dir / "record.json")
    token_limit = (None if authorized else REVIEW_RETRY_CAP if retry_sha else REVIEW_CAP if review_sha
                   else TOKEN_LIMITS["acceptance"])
    if (registered_review != review_sha or approval_session.get("review_amendment_sha256") != review_sha
            or registered_retry != retry_sha or approval_session.get("review_retry_amendment_sha256") != retry_sha
            or approval_session["token_limit"] != token_limit
            or retry_sha and not authorized and accepted["candidate_sha256"] != draft_sha
            or authorized and (authorized[1] != erratum_sha or approval_session.get("erratum_sha256") != erratum_sha)):
        raise ValueError("main skill acceptance does not match its authorized review budget")
    if (release["candidate_sha256"] != draft_sha or assessment_sha != accepted.get("acceptance_sha256")
            or assessment.get("verdict") != "accept" or not assessment.get("findings")
            or approval_session["candidate_sha256"] != accepted["candidate_sha256"]):
        raise ValueError("main skill does not match the separately metered edition and acceptance run")
    revised = accepted["candidate_sha256"] != release["candidate_sha256"]
    if authorized:
        selected, record = erratum_candidate(author_root, authorized)
        record_path = author_root / ERRATUM_DIRECTORY / "record.json"
        if (not revised or decision.get("skill_revision") or accepted.get("erratum_artifact") != ref(record_path)
                or accepted["candidate_sha256"] != record["candidate_sha256"]
                or any(item["version"] != "v2" for item in accepted["methods"].values())):
            raise ValueError("main skill does not match the authorized deterministic v2 erratum")
        verify_erratum_review_input(review_dir, record["candidate_sha256"])
    elif revised:
        revision_ref = verify(decision["skill_revision"], "adjudication/p3")
        revision = read(revision_ref)
        require_review(revision, "revision_approved")
        selected, selected_sha = completed(author_root / "revision")
        if (revision.get("released_skill_sha256") != digest(release_file)
                or revision.get("accepted_skill_sha256") != digest(accepted_file)
                or revision.get("candidate_sha256") != selected_sha
                or accepted["candidate_sha256"] != selected_sha or not nonblank(revision.get("rationale"))):
            raise ValueError("approved revision does not identify the measured revision and accepted bytes")
    else:
        selected = draft
        if accepted["methods"] != release["methods"] or decision.get("skill_revision"):
            raise ValueError("unchanged skill acceptance must retain exactly the released version and references")
    for manifest, authored in ((accepted, selected), (release, draft)):
        for method, entry in manifest["methods"].items():
            source = authored["methods"][method]
            if (sha256(source["body"].encode()).hexdigest() != entry["sha256"]
                    or source["references"] != [citation["path"] for citation in entry["references"]]):
                raise ValueError(f"final {method} skill differs from the reviewed artifact")
    return accepted


def validate_historical_caps(decision, audits, evidence):
    caps = decision["caps"]
    registered = evidence["registered_p2_token_limits"]
    pilot_rows = {row["run_id"]: row for audit in audits.values() for row in audit["records"].values()}
    if set(caps) != set(registered):
        raise ValueError("all registered token-limit phases are required")
    result = {}
    for phase, cap in caps.items():
        tokens, ids = cap["tokens"], cap["run_ids"]
        if (type(tokens) is not int or tokens <= 0 or not nonblank(cap["rationale"])
                or not isinstance(ids, list) or len(ids) != len(set(ids))
                or any(run_id not in pilot_rows or pilot_rows[run_id]["phase"] != phase
                       or pilot_rows[run_id]["last_observed_tokens"] is None for run_id in ids)):
            raise ValueError(f"{phase} cap lacks a valid decision or cited phase observations")
        if phase == "update" and tokens != registered[phase]:
            raise ValueError("change-following has no P3 measurements and must inherit the P2 cap")
        if tokens != registered[phase] and not ids:
            raise ValueError(f"adjusted {phase} cap requires actual supporting pilot observations")
        derived = evidence["requested_common_main_caps"][phase]
        if tokens != derived["tokens"] or (phase != "update" and set(ids) != set(derived["run_ids"])):
            raise ValueError(f"{phase} cap differs from the approved P3 calculation")
        result[phase] = {**PHASE_LIMITS[phase], **cap}
    schedule = decision["schedule"]
    sentinel = evidence["quota_schedule_evidence"]
    if (schedule.get("concurrency") != 1 or not nonblank(schedule.get("rationale"))
            or type(schedule.get("minimum_remaining_percent")) is not int
            or not sentinel["conditional_minimum_remaining_percent"] <= schedule["minimum_remaining_percent"] <= 100
            or not sentinel["feasible_floor"]):
        raise ValueError("main schedule must satisfy the measured serial quota floor")
    return result, schedule


def validate_auxiliary(decision, evidence):
    selected = decision["auxiliary"]
    if set(selected) != {"X7", "X13"}:
        raise ValueError("both registered supplemental studies require a decision")
    eligible = {row["method"]: row for row in evidence["ranked_x7_eligible_evidence"] if row["eligible_x7"]}
    for experiment, choice in selected.items():
        method, ids = choice["method"], choice["run_ids"]
        if (method not in eligible or not isinstance(ids, list) or not ids
                or len(ids) != len(set(ids)) or not nonblank(choice["rationale"])):
            raise ValueError(f"{experiment} requires an eligible method and concrete supporting run IDs")
        support = {row["run_id"] for row in eligible[method]["support"]}
        if not set(ids) <= support:
            raise ValueError(f"{experiment} cites evidence unavailable for the selected method")
    if selected["X7"]["method"] != next(iter(eligible)):
        raise ValueError("X7 selection does not follow the preregistered ranking")
    compatibility = read(verify(selected["X13"]["compatibility_evidence"], "adjudication/p3"))
    require_review(compatibility, "confirmed")
    if compatibility.get("method") != selected["X13"]["method"] or set(compatibility["cases"]) != X13_CASES:
        raise ValueError("X13 compatibility must match the selected method and all four boundaries")
    ranked = list(eligible)
    bypassed = set(ranked[:ranked.index(selected["X13"]["method"])])
    exclusions = compatibility.get("excluded_higher_ranked_methods", {})
    if set(exclusions) != bypassed or not all(nonblank(reason) for reason in exclusions.values()):
        raise ValueError("X13 must explain why each higher ranked eligible method cannot cover the fixed boundaries")
    for case_id, item in compatibility["cases"].items():
        source = evidence["x13_adopted_oracle_refs"][case_id]
        if (item.get("snapshot_sha256") != source["snapshot"]["sha256"]
                or item.get("oracle_record_sha256") != source["oracle_record"]["sha256"]
                or not nonblank(item.get("rationale"))):
            raise ValueError(f"X13 independent compatibility evidence differs for {case_id}")
    return selected


def case_catalog(candidate, acceptance, design):
    records = {row["case_id"]: row for row in acceptance["cases"] if row["status"] == "adopted"}
    known_meta = design["input_sha256"]
    catalog = {}
    oracle = {}
    for item, input_refs in candidate["input_catalog"].items():
        case = records[item]
        oracle[item] = case["case_record"]
        verify(oracle[item], "adjudication")
        assets = []
        if case["split"] == "test_a":
            snapshot, = input_refs
            source = verify(snapshot, A_INPUTS)
            expected = {"baseline": "baseline", "e1": "e1", "e2": "e2"}
            phase = next((folder for use, folder in expected.items() if use in case["uses"]), "x13")
            if source != ROOT / A_INPUTS / phase / item / "snapshot.c":
                raise ValueError(f"wrong adopted snapshot path: {item}")
            metadata = source.with_name("case.json")
            metadata_ref = {"path": metadata.relative_to(ROOT).as_posix(),
                            "sha256": known_meta[metadata.relative_to(ROOT).as_posix()]}
            neutral = read(verify(metadata_ref, A_INPUTS))
            fields = NEUTRAL_CASE_FIELDS | ({"matched_e1_id"} if phase in {"e2", "x13"} else set())
            if (set(neutral) != fields or neutral["id"] != item
                    or neutral["target_id"] != case["target_id"] or neutral["snapshot_sha256"] != snapshot["sha256"]):
                raise ValueError(f"metadata must be neutral and correspond to the selected snapshot: {item}")
            if "matched_e1_id" in fields and neutral["matched_e1_id"] != design["eval_a"]["comparisons"][item]["matched_e1_id"]:
                raise ValueError(f"neutral input control does not match the frozen case selection: {item}")
            assets = [metadata_ref, snapshot]
            if phase == "baseline":
                contract = source.with_name("contract.md").relative_to(ROOT).as_posix()
                item_ref = {"path": contract, "sha256": known_meta[contract]}
                verify(item_ref, A_INPUTS)
                assets.append(item_ref)
            catalog[item] = {"files": assets, "case": neutral,
                             "expected_contract": (source.parent / neutral["shared_contract"]).resolve()}
        else:
            if case["split"] != "test_b" or "evaluation_b" not in case["uses"]:
                raise ValueError(f"case is outside the adopted evaluation suites: {item}")
            for item_ref in input_refs:
                source = verify(item_ref, B_INPUTS / item / "input")
                if source.parent != ROOT / B_INPUTS / item / "input" or source.suffix not in {".md", ".c", ".rs"}:
                    raise ValueError(f"unexpected evaluation B distribution path: {item}")
                assets.append(item_ref)
            catalog[item] = {"files": assets}
    for item, entry in catalog.items():
        if "case" in entry:
            baseline = catalog[entry["case"]["baseline_id"]]
            contract, = [row for row in baseline["files"] if Path(row["path"]).name == "contract.md"]
            if entry["expected_contract"] != ROOT / contract["path"]:
                raise ValueError(f"input common-contract route disagrees with P1 metadata: {item}")
    return catalog, oracle


def resolve_allocations(candidate, auxiliary, runtime_policy, catalog):
    rows = [dict(row) for row in candidate["assignments"]]
    by_key = {(row["stage"], row["case_id"], row["replicate"], row["method"]): row
              for row in rows if row["evaluation"] == "A" and row["skill_condition"] == "S0"}
    for pending in candidate["supplemental_slots_pending_tool_selection"]:
        row = dict(pending)
        stage, replicate = row["stage"], row["replicate"]
        method = auxiliary[stage]["method"]
        preparation = by_key["E0", row["preparation_baseline_case_id"], replicate, method]
        control = by_key["E1", row["control_case_id"], replicate, method]
        if preparation["assignment_id"] != control["preparation_assignment_id"]:
            raise ValueError("supplemental allocation and E1 control require the same E0 asset")
        row.update(assignment_id=row.pop("allocation_slot_id"), method=method,
                   preparation_assignment_id=preparation["assignment_id"], control_assignment_id=control["assignment_id"],
                   change_id=None)
        if stage == "X7":
            triage = runtime_policy["auxiliary"]["X7"]
            row["static_triage_elapsed_seconds"] = triage["static_triage_elapsed_seconds"]
            row["static_triage_admission"] = triage["proceed_if"]
        else:
            neutral = catalog[row["case_id"]]["case"]
            row.update(parameters=neutral["parameters"], property_id=neutral["property_id"],
                       reference_model=neutral["reference_model"])
        rows.append(row)
    return rows


def distributions(cases, rows, accepted, common, runtime_limits):
    by_assignment = {row["assignment_id"]: row for row in rows}
    result = {}
    schema = (json.dumps(RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n").encode()
    for row in rows:
        item = row["case_id"] or row["change_id"]
        stage, method, skill_condition = (row[field] for field in ("stage", "method", "skill_condition"))
        phase = "preparation" if stage == "E0" else "update" if stage == "E2" else "analysis"
        files = {}

        def add(entry, destination):
            target = PurePosixPath(destination)
            if target.is_absolute() or ".." in target.parts or destination in files:
                raise ValueError(f"invalid or repeated distributed path: {destination}")
            files[destination] = {**entry, "destination": destination}

        def add_case(case_id):
            inputs = cases[case_id]
            for entry in inputs["files"]:
                source = Path(entry["path"])
                if "case" in inputs:
                    destination = (Path("inputs") / source.relative_to(A_INPUTS)).as_posix()
                else:
                    destination = (Path("case") / source.name).as_posix()
                add(entry, destination)

        target = cases[item]
        add_case(item)
        neutral = target.get("case")
        if neutral and item != neutral["baseline_id"]:
            add_case(neutral["baseline_id"])
        if stage == "E2":
            previous = by_assignment[row["prechange_assignment_id"]]
            add_case(previous["case_id"])
        for entry in common + METHOD_REFERENCES.get(method, []):
            add(entry, entry["path"])
        if skill_condition == "S1":
            skill = accepted["methods"][method]
            for entry in skill["references"]:
                if files.get(entry["path"], {}).get("sha256") != entry["sha256"]:
                    raise ValueError(f"{method} skill references must be common to both conditions")
            add({"path": skill["path"], "sha256": skill["sha256"]}, "skill/SKILL.md")
        dependencies = []
        for key, kind in (("preparation_assignment_id", "preparation"),
                          ("prechange_assignment_id", "prechange")):
            if key in row:
                dependencies.append({
                    "source_assignment_id": row[key], "artifact_kind": kind,
                    "destination": f"{kind}/", "run_id": None, "manifest_sha256": None,
                    "resolution": "Bind to the final saved bytes from the designated assignment. Record missing or invalid assets.",
                })
        delivery = {
            "assignment_id": row["assignment_id"], "stage": stage, "component": row["component"],
            "case_id": row["case_id"], "change_id": row["change_id"], "method": method,
            "skill_condition": skill_condition, "phase": phase, "limits": runtime_limits[phase],
            "files": list(files.values()), "generated_files": [{
                "path": "result-schema.json", "sha256": sha256(schema).hexdigest(),
            }], "upstream_assets": dependencies,
        }
        if stage == "X7":
            delivery["static_triage"] = {
                "elapsed_seconds": row["static_triage_elapsed_seconds"],
                "clock": "trial_elapsed_seconds",
                "proceed_if": row["static_triage_admission"],
                "record": ["started_at", "ended_at", "elapsed_seconds", "tool_admission_decision"],
            }
        row["delivery_sha256"] = sha256(canonical(delivery)).hexdigest()
        result[row["assignment_id"]] = delivery
    return result


def compile_freeze(decision_path, runs, grade_root):
    from analysis.p3_main_stop_policy import POLICY_PATH, load_main_stop_policy, main_runtime_limits

    decision = read(decision_path)
    require_review(decision, "approved_for_freeze")
    if decision.get("study_stage") != "P3c" or not nonblank(decision.get("id")) or not nonblank(decision.get("rationale")):
        raise ValueError("evaluator freeze decision requires stage, ID, and rationale")
    release_path = verify(decision["released_skill"], "skills/evaluated")
    accepted_path = verify(decision["accepted_skill"], "skills/evaluated")
    settings = verify(decision["analysis_settings"], "protocol/p3")
    preregistration = read(P3 / "preregistration.json")
    if (settings != P3 / "analysis-settings.json"
            or digest(settings) != preregistration["fixed"]["protocol/p3/analysis-settings.json"]):
        raise ValueError("analysis settings differ from the pinned preregistration")
    accepted = review_skill(decision, accepted_path, release_path)
    audits, evidence = recheck_audits(decision, runs, grade_root, release_path)
    historical_caps, schedule = validate_historical_caps(decision, audits, evidence)
    amendment = decision["main_stopping_amendment"]
    policy_file = verify(amendment, "protocol/p3")
    if policy_file != POLICY_PATH:
        raise ValueError("decision must use the registered main stopping amendment")
    runtime_policy = load_main_stop_policy(policy_file)
    if runtime_policy["references"]["historical_freeze_evidence"] != decision["evidence"]:
        raise ValueError("the main stopping amendment refers to different pilot evidence")
    limits = {phase: main_runtime_limits(runtime_policy, phase) for phase in PHASE_LIMITS}
    disabled = ("token_limit", "elapsed_seconds", "tool_cpu_seconds")
    if any(any(value[field] is not None for field in disabled) or value["swap_limit_bytes"] != 0
           or value["memory_bytes"] != PHASE_LIMITS[phase]["memory_bytes"]
           for phase, value in limits.items()):
        raise ValueError("the approved main runtime policy retains task memory and zero swap without work ceilings")
    for field in ("concurrency", "minimum_remaining_percent"):
        if schedule[field] != runtime_policy["schedule"][field]:
            raise ValueError("main decision schedule differs from the authorized runtime policy")
    auxiliary = validate_auxiliary(decision, evidence)
    candidate = build_candidate(read(settings)["main_seed"])
    acceptance = read(P1 / "acceptance.json")
    catalog, oracle = case_catalog(candidate, acceptance, read(P1 / "manifest.json"))
    rows = resolve_allocations(candidate, auxiliary, runtime_policy, catalog)
    pinned = acceptance["distributions"]
    common = pinned["fixed_references"] + pinned["calibration_files"]
    for item in common + [entry for entries in METHOD_REFERENCES.values() for entry in entries]:
        verify(item, "references/preflight" if item["path"].startswith("references/") else "benchmark/public/memory-model")
    delivery = distributions(catalog, rows, accepted, common, limits)
    skill_pins = {"released": decision["released_skill"], "accepted": decision["accepted_skill"]}
    if accepted.get("amendment_sha256"):
        skill_pins["draft_amendment"] = ref(AMENDMENT_PATH)
    if accepted.get("review_amendment_sha256"):
        skill_pins["review_amendment"] = ref(REVIEW_AMENDMENT_PATH)
    if accepted.get("review_retry_amendment_sha256"):
        skill_pins["review_retry_amendment"] = ref(REVIEW_RETRY_AMENDMENT_PATH)
    if accepted.get("erratum_sha256"):
        skill_pins["erratum"] = ref(ERRATUM_PATH)
        skill_pins["erratum_artifact"] = accepted["erratum_artifact"]
    if decision.get("skill_revision"):
        skill_pins["signed_revision"] = decision["skill_revision"]
    return {
        "schema_version": 1, "protocol_version": "1.7", "freeze_id": decision["id"],
        "status": "frozen_after_P3c", "distribution": "evaluator_only", "execution_allowed": False,
        "authorization_scope": "protocol freeze; main execution is outside P3",
        "decision": ref(decision_path), "pilot_audits": decision["pilot_audits"], "evidence": decision["evidence"],
        "skill": skill_pins,
        "analysis_settings": decision["analysis_settings"], "protocol_refs": [ref(ROOT / name) for name in PROTOCOL_PINS],
        "p1_metadata_sha256": candidate["p1_metadata_sha256"], "seed": candidate["seed"],
        "main_stopping_amendment": amendment, "runtime_limits_by_phase": limits,
        "historical_token_cap_candidates": historical_caps,
        "schedule": {**runtime_policy["schedule"], "rationale": schedule["rationale"]},
        "primary_rq1": runtime_policy["primary_rq1"], "usage_policy": runtime_policy["usage"],
        "auxiliary": auxiliary,
        "delivery_policy": {
            "assignment_sha256": "UTF-8 JSON with sort_keys=true and separators comma and colon",
            "runtime_verified_copy": "Copy only listed files to their neutral destinations after checking SHA-256. Do not mount source directories.",
            "upstream_binding": "Keep frozen delivery hashes immutable. Store the actual upstream run ID and recovered file-manifest SHA-256 in the later run receipt.",
            "permitted_change_following_history": "Supply the matched E1 final saved bytes and the matched E0 asset. Preserve before and after snapshots; use the same history scope in every condition.",
        },
        "generated_file_catalog": {"result-schema.json": (
            json.dumps(RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n"
        )},
        "counts": candidate["counts"], "assignments": rows, "delivery_allowlists": delivery,
        "evaluator_oracle_catalog": oracle,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("decision", type=Path)
    parser.add_argument("--p3a-root", type=Path, default=ROOT / "runs/p3/P3a/runs")
    parser.add_argument("--p3c-root", type=Path, default=ROOT / "runs/p3/P3c/runs")
    parser.add_argument("--output", type=Path, help="Save a new evaluator-only manifest after validation")
    args = parser.parse_args()
    try:
        decision_path = args.decision.resolve(strict=True)
        if not decision_path.is_relative_to(EVALUATOR):
            raise ValueError("freeze decisions belong under adjudication/p3")
        package = compile_freeze(decision_path, {"P3a": args.p3a_root.resolve(), "P3c": args.p3c_root.resolve()}, EVALUATOR)
        encoded = (json.dumps(package, ensure_ascii=False, indent=2) + "\n").encode()
        package_sha = sha256(encoded).hexdigest()
        if args.output:
            output = args.output.resolve()
            if not output.is_relative_to(EVALUATOR) or not output.parent.is_dir():
                raise ValueError("freeze delivery belongs under the evaluator's existing adjudication/p3 directory")
            with TemporaryDirectory(dir=output.parent, prefix=".p3-freeze-") as temporary:
                staged = Path(temporary) / output.name
                staged.write_bytes(encoded)
                os.link(staged, output)
        print(json.dumps({"freeze_id": package["freeze_id"], "status": package["status"],
                          "dry_compile": args.output is None, "manifest_sha256": package_sha,
                          "counts": package["counts"]}, ensure_ascii=False))
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
