"""Run original additional assignments outside the reviewed safety holds."""

import json
import os
import subprocess

from analysis.restart_01_stop_audit import PROVIDER_SAFETY_CODES, audit

from . import restart_01_launch
from .p3_run import control_lock, observation_path
from .p4_run import publish
from .recovery import QuotaObservation, reconcile
from .restart_01 import account_preflight, databases, operator_directory, recover
from .restart_01_addition import ADDITION, TOOL_ROOT, validate_addition, work
from .restart_01_inputs import GENERATION, ROOT, STAGE, validate_registration


def pending_rows(rows):
    return [row for row in rows if row["state"] != "finished"]


def run_independent():
    manifest, sha = validate_addition(ADDITION, check_scaffold=True)
    first, _ = validate_registration(ROOT, check_scaffold=False)
    first_backend, first_ledger = databases(ROOT, first, initialize=False)
    backend, ledger = databases(ADDITION, manifest, initialize=False)
    operator = operator_directory(ADDITION)
    with control_lock(ROOT, "controller", blocking=False) as first_idle, control_lock(
        ADDITION, "controller", blocking=False
    ) as addition_idle:
        if not first_idle or not addition_idle:
            return {"status": "another_controller_is_active"}
        first_rows = first_ledger.stage_records(STAGE)
        if len(first_rows) != len(first["assignments"]) or any(
            (job := first_backend.lookup(row["run_id"])) is None or job.state != "finished" for row in first_rows
        ):
            return {"status": "first_wave_incomplete"}
        while True:
            recover(ADDITION, backend, ledger)
            rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
            remaining = pending_rows(rows)
            review = audit()
            held_targets = set(review["held_target_ids"])
            if not held_targets:
                return {"status": "no_reviewed_safety_holds"}
            held = {row["assignment_id"] for row in remaining
                    if json.loads(row["assignment_json"])["target_id"] in held_targets}
            eligible = {row["assignment_id"]: row["run_id"] for row in remaining if row["assignment_id"] not in held}
            if not eligible:
                return {"status": "independent_assignments_exhausted", "remaining_held": sorted(held)}
            if any(backend.lookup(row["run_id"]) is not None for row in remaining):
                return {"status": "existing_nonterminal_job_needs_review", "remaining_held": sorted(held)}
            assignment = next(entry for entry in manifest["assignments"] if entry["assignment_id"] in eligible)
            run_id = eligible[assignment["assignment_id"]]
            workspace, quota = account_preflight(ADDITION)
            if quota.status != "available":
                return {"status": f"provider_quota_{quota.status}", "remaining_held": sorted(held)}
            publish(observation_path(operator, "independent-admission"), {
                "generation": GENERATION, "run_id": run_id, "assignment": assignment["assignment_id"],
                "held_target_ids": sorted(held_targets), "held_assignments": sorted(held),
                "provider_safety_codes": sorted(PROVIDER_SAFETY_CODES),
            })
            ledger.observe_job(run_id, backend.accept(run_id, assignment))
            with control_lock(ADDITION, "worker"):
                job = work(ADDITION, backend, ledger, manifest, sha, TOOL_ROOT, workspace)
            if job is None:
                return {"status": "no_accepted_job"}
            print(json.dumps({"run_id": run_id, "assignment": assignment["assignment_id"],
                              "state": job.state, "stop_reason": job.result["stop_reason"]}), flush=True)
            after = audit()
            if any(row["run_id"] == run_id and row["classification"] == "PROVIDER_SAFETY_CHECK"
                   for row in after["incidents"]):
                return {"status": "new_provider_safety_stop", "run_id": run_id}


def main():
    os.umask(0o077)
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    restart_01_launch.SAFETY_ERRORS |= PROVIDER_SAFETY_CODES
    try:
        status = run_independent()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        status = {"status": "held", "reason": str(error)}
    publish(observation_path(operator_directory(ADDITION), "independent-result"), status)
    print(json.dumps(status, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
