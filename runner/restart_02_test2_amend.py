"""Amend restart-02's test2 registration.

An amendment records one operator decision about a trial, or takes over runner files that changed:

  --replaced-assignment ID   void a trial hit by a runner, host or infrastructure defect and add its
                             replacement, which runs next
  --acknowledge-run RUN_ID   keep a reviewed trial as the outcome of its assignment (a stop that review found
                             not to be a defect, or a trial whose network log was read and found harmless)
  --void-run RUN_ID          void a trial whose network log shows that it reached a test target's upstream, a
                             package with a target, or a paper; it is not rerun (the case is no longer unseen
                             for that trial) and its record stays
  --refresh-files            take over changed runner or evaluation files (an adapter repair)
  --rebind                   finish an amendment that was cut off before the ledger was bound to it

The earlier registration is kept under operator/ and the amendment names it by SHA-256. Images, filter
rules, cases, contracts, skill, documents, prompts, order and limits are never amended here; a change to any
of them needs `restart_02_test2_run supersede` and a new registration.
"""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path

from . import p3_run
from .codex_launch import utc_now
from .p2_inputs import REPO
from .p3_inputs import load
from .p4_run import publish
from .recovery import QuotaObservation, connect, reconcile
from .restart_01_inputs import file_ref
from .restart_02_test_amend import canonical_sha
from .restart_02_test2_images import ROOT, STAGE
from .restart_02_test2_run import EVALUATION_FILES, databases, is_outcome, scaffold_files, write_slice_ids


REPLACEABLE = {"OPERATOR_STOP", "INFRASTRUCTURE_ERROR", "UNKNOWN", "PLAN_LIMIT_REACHED"}


def reserve(root, manifest):
    backend, ledger = databases(root, manifest, initialize=False)
    rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    write_slice_ids(root, manifest, ledger)
    return {item["assignment_id"]: item["run_id"] for item in rows}


def rebind(root):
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


def amend(root, *, reason, evidence, replaced_assignment=None, acknowledged_run=None, voided_run=None,
          refresh_files=False):
    if sum(item is not None for item in (replaced_assignment, acknowledged_run, voided_run)) > 1:
        raise RuntimeError("One amendment records one decision")
    with p3_run.control_lock(root, "controller"), p3_run.control_lock(root, "worker", blocking=False) as idle:
        if not idle:
            raise RuntimeError("A worker is active")
        path = root / "registration.json"
        manifest, old_sha = load(path)
        amendments = manifest.get("amendments", [])
        number = len(amendments) + 1
        assignments, void, reviewed, change = list(manifest["assignments"]), [], [], {}
        decided = {item["run_id"] for key in ("void_runs", "reviewed_runs") for item in manifest.get(key, [])}
        target = replaced_assignment or acknowledged_run or voided_run
        with closing(connect(root / "runs" / "ledger.sqlite3")) as db:
            if db.execute("SELECT manifest_sha256 FROM binding").fetchone()[0] != canonical_sha(manifest):
                raise RuntimeError("The ledger is not bound to the present registration; run --rebind first")
            finished = db.execute("SELECT COUNT(*) FROM runs WHERE state = 'finished'").fetchone()[0]
            row = db.execute("SELECT assignment_id, run_id, state, result_json FROM runs WHERE assignment_id = ? "
                             "OR run_id = ?", (target, target)).fetchone() if target else None
        if target is not None:
            if row is None or row["state"] != "finished":
                raise RuntimeError("The trial must be terminal")
            if row["run_id"] in decided:
                raise RuntimeError("An earlier amendment already decided this trial")
            result = json.loads(row["result_json"])
            flagged = bool(result.get("network_needs_review"))
            if is_outcome(result) and not flagged:
                raise RuntimeError(f"A trial that ended with {result['stop_reason']} ({result.get('stop_trigger')}) "
                                   "and a clean network log is an outcome as it stands")
            decision = {"run_id": row["run_id"], "assignment_id": row["assignment_id"], "amendment": number,
                        "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger"),
                        "network_needs_review": flagged}
        if replaced_assignment is not None:
            if result["stop_reason"] not in REPLACEABLE:
                raise RuntimeError(f"A trial that ended with {result['stop_reason']} is an outcome and is not rerun")
            index = next(i for i, item in enumerate(assignments) if item["assignment_id"] == replaced_assignment)
            replacement = {key: value for key, value in assignments[index].items() if key != "launch_rank"} | {
                "assignment_id": f"{replaced_assignment.split('/replacement-')[0]}/replacement-{number:02d}",
                "launch_after": replaced_assignment, "replaces_run_id": row["run_id"]}
            assignments.insert(index + 1, replacement)
            void = [decision | {"decision": "voided_and_rerun"}]
            change = {"replaced": decision, "replacement_assignment_id": replacement["assignment_id"]}
        if acknowledged_run is not None:
            reviewed = [decision | {"decision": "kept_as_outcome"}]
            change = {"kept_as_outcome": decision}
        if voided_run is not None:
            if not decision["network_needs_review"]:
                raise RuntimeError("--void-run is for a trial whose network log needs review")
            void = [decision | {"decision": "voided_not_rerun_network"}]
            change = {"voided_for_network": decision}
        names = {reference["path"] for reference in manifest["scaffold"]}
        scaffold = [file_ref(REPO / name, REPO) for name in sorted(names | set(scaffold_files()) if refresh_files
                                                                   else names)]
        evaluation = {name: file_ref(file, REPO) for name, file in EVALUATION_FILES.items()}
        before = {reference["path"]: reference for reference in manifest["scaffold"]}
        changed_scaffold = sorted(new["path"] for new in scaffold if before.get(new["path"]) != new)
        changed_evaluation = sorted(name for name in evaluation if evaluation[name] != manifest["evaluation"][name])
        if (changed_scaffold or changed_evaluation) and not refresh_files:
            raise RuntimeError("Runner or evaluation files changed; name them with --refresh-files and the reason: "
                               f"{changed_scaffold + changed_evaluation}")
        archive = root / "operator" / f"registration-before-amendment-{number:02d}.json"
        publish(archive, manifest)
        amended = manifest | {
            "scaffold": scaffold, "evaluation": evaluation, "assignments": assignments,
            "void_runs": manifest.get("void_runs", []) + void, "reviewed_runs": manifest.get("reviewed_runs", []) + reviewed,
            "amendments": amendments + [{
                "number": number, "at_utc": utc_now(), "reason": reason,
                "previous_registration": file_ref(archive, root) | {"registration_sha256": old_sha},
                "changed_scaffold": changed_scaffold, "changed_evaluation": changed_evaluation,
                "terminal_trials_before": finished, **change,
                "evidence": [file_ref(Path(item).resolve(strict=True), REPO) for item in evidence]}],
        }
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(amended, ensure_ascii=False, indent=1) + "\n")
        with closing(connect(root / "runs" / "ledger.sqlite3")) as db, db:
            db.execute("UPDATE binding SET manifest_sha256 = ?", (canonical_sha(load(temporary)[0]),))
            os.replace(temporary, path)
        manifest, new_sha = load(path)
        outcome = {"amendment": number, "previous_registration_sha256": old_sha, "registration_sha256": new_sha,
                   **{key: amended["amendments"][-1].get(key) for key in (
                       "replacement_assignment_id", "kept_as_outcome", "voided_for_network", "changed_scaffold",
                       "changed_evaluation")}}
        if replaced_assignment is not None:
            outcome["replacement_run_id"] = reserve(root, manifest)[outcome["replacement_assignment_id"]]
        return outcome


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--replaced-assignment")
    parser.add_argument("--acknowledge-run")
    parser.add_argument("--void-run")
    parser.add_argument("--refresh-files", action="store_true")
    parser.add_argument("--rebind", action="store_true")
    parser.add_argument("--reason")
    parser.add_argument("--evidence", nargs="*", default=[])
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    if args.rebind:
        result = rebind(args.root)
    else:
        if not args.reason:
            parser.error("an amendment needs --reason")
        result = amend(args.root, replaced_assignment=args.replaced_assignment, acknowledged_run=args.acknowledge_run,
                       voided_run=args.void_run, reason=args.reason, evidence=args.evidence,
                       refresh_files=args.refresh_files)
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
