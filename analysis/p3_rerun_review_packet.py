"""Publish read-only review inputs from retained P3 trial receipts."""

import argparse
import json
from pathlib import Path

from .p3_rerun_acceptance import (
    ADJUDICATION, CONCLUSIONS, GENERATION, PLAN, ROOT, RUBRIC,
    active_inspection, decode, pinned, public_case, publish, publish_metadata_receipt, reference, require, run_directory,
)


OPERATOR_CHECKS = Path("runs/p3-rerun-01/operator/runner/adjudication-recheck.json")
WITNESS_KINDS = {"independently_confirmed_rc11_witness", "independently_reconstructed_rc11_witness"}


def verifier_entries(root, record):
    directory = run_directory(record["run_id"])
    for entry in record["verification"]["calls"]:
        name = Path(entry["path"])
        require(name.name == entry["path"] and name.suffix == ".json", "invalid verifier receipt name")
        stamp = {"path": (directory / name).as_posix(), "sha256": entry["sha256"]}
        call = decode(pinned(root, stamp, under=directory))
        require(call["parent_run_id"] == record["run_id"], "verifier receipt does not belong to this run")
        yield stamp, call


def equivalent_execution(left, right):
    fields = ("operation", "input_route", "requested_bound", "source_sha256", "mapping_sha256", "image_id",
              "pinned_tool_sha256", "exit_code", "oom_killed", "budget_trigger")
    return all(left.get(key) is not None and left[key] == right.get(key) for key in fields[:-1]) and (
        left.get("budget_trigger") is None and right.get("budget_trigger") is None
        and left["oom_killed"] is False
    )


def selected_model(checked, call):
    files = call["model_asset_files"]
    return bool(files) and all(
        checked["files"].get(f"model-{name}", {}).get("sha256") == sha256
        for name, sha256 in files.items()
    )


def prior_witnesses(root, checked):
    record = checked["record"]
    parent_id = record["preparation_trial_id"]
    if not parent_id:
        return []
    parent = active_inspection(root, parent_id, metadata_only=True)
    prior = parent["record"]
    if (prior["phase"] != "preparation" or prior["assignment_id"] != record["preparation_assignment_id"]
            or (prior["case_id"], prior["source_sha256"], prior["reference_memory_model"])
            != (record["case_id"], record["source_sha256"], record["reference_memory_model"])):
        return []
    prior_grade_ref = reference(root, ADJUDICATION / prior["study_stage"] / f"{parent_id}.json")
    grade = decode(pinned(root, prior_grade_ref, under=ADJUDICATION))
    require(grade["generation"] == GENERATION and grade["run_id"] == parent_id
            and grade["record_sha256"] == parent["record_ref"]["sha256"]
            and grade["rubric_sha256"] == RUBRIC["sha256"], "prior grade is not bound to the same preparation")
    if grade["artifact_status"] != "accepted":
        return []
    witnesses = {item for item in (
        (ref["path"], ref["sha256"]) for entry in grade["evidence"]
        if entry["accepted"] and entry["kind"] in WITNESS_KINDS for ref in entry["files"]
    )}
    rechecked = []
    for stamp, call in verifier_entries(root, checked["record"]):
        for old_stamp, old_call in verifier_entries(root, prior):
            if ((old_stamp["path"], old_stamp["sha256"]) in witnesses and selected_model(parent, old_call)
                    and equivalent_execution(call, old_call)):
                rechecked.append({"independent_preparation_grade": prior_grade_ref,
                                  "preparation_execution": old_stamp, "analysis_execution": stamp,
                                  "selected_in_final_asset_manifest": selected_model(checked, call)})
    return rechecked


def build_packet(root, run_id, checks_ref):
    checks = decode(pinned(root, checks_ref, under=OPERATOR_CHECKS.parent))
    require(checks["generation"] == GENERATION and checks["stage"] == "P3a", "wrong operator check generation")
    matches = [item for item in checks["records"] if item["run_id"] == run_id]
    require(len(matches) == 1, "run needs a retained schema check")
    operator = matches[0]
    checked = active_inspection(root, run_id, metadata_only=True)
    record = checked["record"]
    require(record["phase"] == "analysis" and checked["record_ref"] == operator["terminal_record"]
            and record["launch_rank"] == operator["launch_rank"] and operator["record_and_submission_hashes_verified"]
            and type(operator["submission_matches_fixed_schema"]) is bool, "operator check is not tied to this analysis")
    return packet_for(root, checked, checks_ref, operator["prior_inspection_receipt"],
                      operator["submission_matches_fixed_schema"])


def build_captured_packet(root, run_id):
    checked = active_inspection(root, run_id, metadata_only=True)
    record = checked["record"]
    directory = run_directory(run_id)
    capture_ref = reference(root, directory / "structured-submission.json")
    capture = decode(pinned(root, capture_ref, under=directory))
    stage = record["study_stage"]
    require(stage in {"P3a", "P3c"} and record["phase"] == "analysis"
            and capture["generation"] == GENERATION and capture["study_stage"] == stage
            and capture["phase"] == record["phase"] and capture["run_id"] == run_id
            and capture["record_sha256"] == checked["record_ref"]["sha256"], "wrong structured capture identity")
    submitted = checked["final_submission"]
    schema_ok = capture["submission_matches_fixed_schema"]
    require(capture["submission_sha256"] == (submitted or {}).get("sha256")
            and (type(schema_ok) is bool if submitted else schema_ok is None), "wrong structured submission identity")
    receipt_path = ADJUDICATION / f"{stage}-receipts" / f"{run_id}.json"
    receipt_ref = (reference(root, receipt_path) if (root / receipt_path).exists()
                   else publish_metadata_receipt(root, run_id))
    return packet_for(root, checked, capture_ref, receipt_ref, schema_ok)


def packet_for(root, checked, checks_ref, receipt_ref, schema_ok):
    record = checked["record"]
    run_id = record["run_id"]
    receipt = decode(pinned(root, receipt_ref, under=ADJUDICATION))
    require(receipt["generation"] == GENERATION and receipt["run_id"] == run_id
            and receipt["record"] == checked["record_ref"] and receipt["declared_final_submission"] == checked["final_submission"],
            "prior receipt does not identify the same terminal submission")
    public, _baseline = public_case(root, record)
    conclusion = record["result"].get("agent_conclusion")
    return {
        "schema_version": 1, "generation": GENERATION, "study_stage": record["study_stage"], "run_id": run_id,
        "assignment_id": record["assignment_id"], "launch_rank": record["launch_rank"],
        "objective": "Read-only review of evidence for the fixed bounded public memory-model contract.",
        "review_inputs": ["this packet", "the fixed scoring rubric", "prior checked references as provenance"],
        "allowed_operations": ["read this packet", "verify declared identifiers and SHA-256 references",
                               "record independent judgement on what the structured evidence supports"],
        "trial_record": checked["record_ref"], "metadata_receipt": receipt_ref,
        "operator_schema_check": checks_ref, "fixed_rubric": RUBRIC, "fixed_plan": PLAN,
        "case_id": record["case_id"], "public_contract_snapshot": public,
        "reference_memory_model": record["reference_memory_model"],
        "final_submission": checked["final_submission"],
        "submission_matches_fixed_schema": schema_ok,
        "recorded_conclusion": conclusion if isinstance(conclusion, str) and conclusion in CONCLUSIONS else None,
        "verification": [{"receipt": stamp, "requested_bound": call["requested_bound"],
                          "exit_code": call["exit_code"], "oom_killed": call["oom_killed"],
                          "selected_in_final_asset_manifest": selected_model(checked, call)}
                         for stamp, call in verifier_entries(root, record)],
        "same_case_prior_witnesses": prior_witnesses(root, checked),
        "interpretation": "Status codes and matching hashes bind execution evidence. An independent reviewer determines what "
                          "it establishes about the final submission and the fixed scope.",
        "result_kind": "review_input_only",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_ids", nargs="+")
    parser.add_argument("--captured", action="store_true", help="Use the runner's hash-bound structured submission receipt")
    args = parser.parse_args()
    checks_ref = reference(ROOT, OPERATOR_CHECKS) if not args.captured else None
    for run_id in args.run_ids:
        packet = build_captured_packet(ROOT, run_id) if args.captured else build_packet(ROOT, run_id, checks_ref)
        destination = ADJUDICATION / "evidence" / run_id / "structured-review-input.json"
        print(json.dumps(publish(ROOT, destination, packet), ensure_ascii=False))


if __name__ == "__main__":
    main()
