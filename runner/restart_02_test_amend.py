"""Amend restart-02's test registration.

An amendment records one operator decision about a trial that did not end as an outcome, or takes over
files that changed:

  --replaced-assignment ID   void a trial hit by a runner, host or infrastructure defect and add its
                             replacement, which runs next
  --acknowledge-run RUN_ID   keep a reviewed trial as the outcome of its assignment (a provider safety stop,
                             or a stop that review found not to be a defect)
  --withdraw-arm ARM         take an arm out of the rest of the test: its trials that have not started are
                             not launched, and a trial of it that the operator stopped is voided without a
                             rerun; its trials that already ended keep their records
  --refresh-pins             take over tool files that a host update changed
  --refresh-files            take over changed runner or evaluation files (an adapter repair)
  --rebind                   finish an amendment that was cut off before the ledger was bound to it

The earlier registration is kept under operator/ and the amendment names it by SHA-256. A replaced trial
stays in the ledger with its originals; reports exclude it through `void_runs`. The cases, contracts,
skill, documents, operations, prompts, order and limits are never amended here; a withdrawn arm's trials
leave the launch order, which is otherwise kept, and are listed under `withdrawn_assignments`.
"""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path

from . import p3_run
from .codex_launch import utc_now
from .p2_inputs import REPO
from .p3_inputs import load
from .p4_run import P4Backend, publish
from .recovery import QuotaObservation, connect, json_text, reconcile
from .restart_01_inputs import file_ref
from .restart_02_test_cases import TEST_ROOT
from .restart_02_test_inputs import STAGE
from .restart_02_test_run import (EVALUATION_FILES, current_pins, databases, is_outcome, scaffold_files,
                                   write_slice_ids)


REPLACEABLE = {"OPERATOR_STOP", "INFRASTRUCTURE_ERROR", "UNKNOWN", "PLAN_LIMIT_REACHED"}


def canonical_sha(manifest):
    return hashlib.sha256(json_text(manifest).encode()).hexdigest()


def reserve(root, manifest):
    """Reserve run IDs for every assignment and list them; a replacement needs its slice before the run goes on."""
    backend, ledger = databases(root, manifest, initialize=False)
    rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    write_slice_ids(root, manifest, ledger)
    return {item["assignment_id"]: item["run_id"] for item in rows}


def rebind(root):
    """Bind the ledger to the present registration when it is still bound to the one just before it."""
    with p3_run.control_lock(root, "controller"), p3_run.control_lock(root, "worker", blocking=False) as idle:
        if not idle:
            raise RuntimeError("A worker is active")
        manifest, _ = load(root / "registration.json")
        previous, _ = load(root / manifest["amendments"][-1]["previous_registration"]["path"])
        with closing(connect(root / "runs" / "ledger.sqlite3")) as db, db:
            bound = db.execute("SELECT manifest_sha256 FROM binding").fetchone()[0]
            if bound not in (canonical_sha(manifest), canonical_sha(previous)):
                raise RuntimeError("The ledger is bound to neither the present registration nor the one before it")
            db.execute("UPDATE binding SET manifest_sha256 = ?", (canonical_sha(manifest),))
        reserve(root, manifest)
        return {"rebound": bound != canonical_sha(manifest)}


def withdraw(root, manifest, arm, rows, decided, number):
    """Split the assignments for an arm that leaves the test: what stays, what is not launched, what is voided."""
    if arm not in manifest["arms"]:
        raise RuntimeError(f"The registration has no arm {arm!r}")
    backend = P4Backend(root)
    kept, withdrawn, stopped, ended = [], [], [], []
    for assignment in manifest["assignments"]:
        if assignment["arm"] != arm:
            kept.append(assignment)
            continue
        row = rows.get(assignment["assignment_id"])
        if row is None:
            raise RuntimeError(f"{assignment['assignment_id']} has no reserved run")
        if row["state"] != "finished":
            if row["state"] in ("accepted", "running") or backend.lookup(row["run_id"]) is not None:
                raise RuntimeError(f"{assignment['assignment_id']} was accepted or is running; stop it first")
            withdrawn.append(assignment | {"run_id": row["run_id"], "amendment": number})
            continue
        kept.append(assignment)
        result = json.loads(row["result_json"])
        ending = {"run_id": row["run_id"], "assignment_id": assignment["assignment_id"],
                  "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger")}
        if is_outcome(result) or row["run_id"] in decided:
            ended.append(ending)
        elif result["stop_reason"] == "OPERATOR_STOP":
            stopped.append(ending | {"amendment": number, "decision": "withdrawn_not_rerun"})
        else:
            raise RuntimeError(f"{assignment['assignment_id']} ended with {result['stop_reason']}; decide it first")
    if not withdrawn and not stopped:
        raise RuntimeError(f"The arm {arm!r} has no trial left to withdraw")
    change = {"withdrawn_arm": {
        "arm": arm, "stopped_not_rerun": stopped, "ended_before": ended,
        "not_started": [{"assignment_id": item["assignment_id"], "run_id": item["run_id"]} for item in withdrawn]}}
    return kept, withdrawn, stopped, change


def amend(root, *, reason, evidence, replaced_assignment=None, acknowledged_run=None, withdrawn_arm=None,
          refresh_pins=False, refresh_files=False):
    if sum(item is not None for item in (replaced_assignment, acknowledged_run, withdrawn_arm)) > 1:
        raise RuntimeError("One amendment records one decision")
    with p3_run.control_lock(root, "controller"), p3_run.control_lock(root, "worker", blocking=False) as idle:
        if not idle:
            raise RuntimeError("A worker is active")
        path = root / "registration.json"
        manifest, old_sha = load(path)
        amendments = manifest.get("amendments", [])
        number = len(amendments) + 1
        assignments, void, reviewed, withdrawn, change = list(manifest["assignments"]), [], [], [], {}
        decided = {item["run_id"] for key in ("void_runs", "reviewed_runs") for item in manifest.get(key, [])}
        with closing(connect(root / "runs" / "ledger.sqlite3")) as db:
            if db.execute("SELECT manifest_sha256 FROM binding").fetchone()[0] != canonical_sha(manifest):
                raise RuntimeError("The ledger is not bound to the present registration; run --rebind first")
            finished = db.execute("SELECT COUNT(*) FROM runs WHERE state = 'finished'").fetchone()[0]
            row = db.execute("SELECT assignment_id, run_id, state, result_json FROM runs "
                             "WHERE assignment_id = ? OR run_id = ?",
                             (replaced_assignment, acknowledged_run)).fetchone()
            reserved = {item["assignment_id"]: dict(item) for item in db.execute(
                "SELECT assignment_id, run_id, state, result_json FROM runs")}
        if replaced_assignment is not None or acknowledged_run is not None:
            if row is None or row["state"] != "finished":
                raise RuntimeError("The trial must be terminal")
            if row["run_id"] in decided:
                raise RuntimeError("An earlier amendment already decided this trial")
            result = json.loads(row["result_json"])
            if is_outcome(result):
                raise RuntimeError(f"A trial that ended with {result['stop_reason']} "
                                   f"({result.get('stop_trigger')}) is an outcome as it stands")
            decision = {"run_id": row["run_id"], "assignment_id": row["assignment_id"], "amendment": number,
                        "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger")}
        if replaced_assignment is not None:
            if result["stop_reason"] not in REPLACEABLE:
                raise RuntimeError(f"A trial that ended with {result['stop_reason']} is an outcome and is not rerun")
            index = next(i for i, item in enumerate(assignments) if item["assignment_id"] == replaced_assignment)
            replacement = {key: value for key, value in assignments[index].items() if key != "launch_rank"} | {
                "assignment_id": f"{replaced_assignment.split('/replacement-')[0]}/replacement-{number:02d}",
                "launch_after": replaced_assignment, "replaces_run_id": row["run_id"]}
            assignments.insert(index + 1, replacement)
            void = [decision]
            change = {"replaced": decision, "replacement_assignment_id": replacement["assignment_id"]}
        if acknowledged_run is not None:
            reviewed = [decision | {"decision": "kept_as_outcome"}]
            change = {"kept_as_outcome": decision}
        if withdrawn_arm is not None:
            assignments, withdrawn, void, change = withdraw(root, manifest, withdrawn_arm, reserved, decided, number)
        tools, support = manifest["tools"], manifest["support_asset_pins"]
        if refresh_pins:
            pins = current_pins()
            before = {tool["tool_id"]: tool["asset_pins"] for tool in tools} | {"support": support}
            if any(pins[name].keys() != before[name].keys() for name in before) or set(pins) != set(before):
                raise RuntimeError("The set of pinned assets changed")
            change = change | {"asset_pins": {
                name: {key: {"previous": before[name][key], "current": pins[name][key]}
                       for key in pins[name] if pins[name][key] != before[name][key]}
                for name in before if pins[name] != before[name]}}
            tools = [tool | {"asset_pins": pins[tool["tool_id"]]} for tool in tools]
            support = pins["support"]
        # Without --refresh-files only the registered files are compared; a new file is pinned only on request.
        names = {reference["path"] for reference in manifest["scaffold"]}
        scaffold = [file_ref(REPO / name, REPO) for name in sorted(names | set(scaffold_files()) if refresh_files
                                                                   else names)]
        evaluation = {name: file_ref(file, REPO) for name, file in EVALUATION_FILES.items()}
        before = {reference["path"]: reference for reference in manifest["scaffold"]}
        changed_scaffold = sorted(new["path"] for new in scaffold if before.get(new["path"]) != new)
        changed_evaluation = sorted(name for name in evaluation if evaluation[name] != manifest["evaluation"][name])
        if (changed_scaffold or changed_evaluation) and not refresh_files:
            raise RuntimeError(f"Runner or evaluation files changed; name them with --refresh-files and the "
                               f"reason: {changed_scaffold + changed_evaluation}")
        archive = root / "operator" / f"registration-before-amendment-{number:02d}.json"
        publish(archive, manifest)
        amended = manifest | {
            "tools": tools, "support_asset_pins": support, "scaffold": scaffold, "evaluation": evaluation,
            "assignments": assignments, "void_runs": manifest.get("void_runs", []) + void,
            "reviewed_runs": manifest.get("reviewed_runs", []) + reviewed,
            "withdrawn_assignments": manifest.get("withdrawn_assignments", []) + withdrawn,
            "amendments": amendments + [{
                "number": number, "at_utc": utc_now(), "reason": reason,
                "previous_registration": file_ref(archive, root) | {"registration_sha256": old_sha},
                "changed_scaffold": changed_scaffold, "changed_evaluation": changed_evaluation,
                "terminal_trials_before": finished, **change,
                "evidence": [file_ref(Path(item).resolve(strict=True), REPO) for item in evidence],
            }],
        }
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(amended, ensure_ascii=False, indent=1) + "\n")
        # The registration and the ledger's binding change together; --rebind repairs a cut between them.
        with closing(connect(root / "runs" / "ledger.sqlite3")) as db, db:
            db.execute("UPDATE binding SET manifest_sha256 = ?", (canonical_sha(load(temporary)[0]),))
            # A note for whoever reads the ledger; the driver goes by the registration's assignments.
            db.executemany("UPDATE runs SET state = 'withdrawn', last_error = NULL WHERE assignment_id = ? "
                           "AND state NOT IN ('finished', 'accepted', 'running')",
                           [(item["assignment_id"],) for item in withdrawn])
            os.replace(temporary, path)
        manifest, new_sha = load(path)
        outcome = {"amendment": number, "previous_registration_sha256": old_sha, "registration_sha256": new_sha,
                   **{key: amended["amendments"][-1].get(key) for key in (
                       "replacement_assignment_id", "kept_as_outcome", "withdrawn_arm", "changed_scaffold",
                       "changed_evaluation", "asset_pins")}}
        if replaced_assignment is not None:
            outcome["replacement_run_id"] = reserve(root, manifest)[outcome["replacement_assignment_id"]]
        return outcome


if __name__ == "__main__":
    os.umask(0o077)
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--replaced-assignment")
    parser.add_argument("--acknowledge-run")
    parser.add_argument("--withdraw-arm")
    parser.add_argument("--refresh-pins", action="store_true")
    parser.add_argument("--refresh-files", action="store_true")
    parser.add_argument("--rebind", action="store_true")
    parser.add_argument("--reason")
    parser.add_argument("--evidence", nargs="*", default=[])
    args = parser.parse_args()
    if args.rebind:
        result = rebind(TEST_ROOT)
    else:
        if not args.reason:
            parser.error("an amendment needs --reason")
        result = amend(TEST_ROOT, replaced_assignment=args.replaced_assignment,
                       acknowledged_run=args.acknowledge_run, withdrawn_arm=args.withdraw_arm,
                       reason=args.reason, evidence=args.evidence,
                       refresh_pins=args.refresh_pins, refresh_files=args.refresh_files)
    print(json.dumps(result, ensure_ascii=False, indent=1))
