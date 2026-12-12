"""Amend restart-02's registration after an adapter repair and add a replacement trial.

The earlier registration is kept under operator/ and the amendment names it by SHA-256. The replaced
trial stays in the ledger with its originals; the report excludes it through `void_runs`.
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
from .p4_run import publish
from .recovery import connect, json_text
from .restart_02_inputs import ROOT, SCAFFOLD, file_ref
from .restart_02_launch import QUOTA_MAX_UTILIZATION, QUOTA_WINDOW_MAX_UTILIZATION


def current_added_pins(tool_id):
    """What AdditionBroker.preflight returns, without a trial slice."""
    from .restart_01_addition_tools import route_for
    from .restart_01_tools import CLANG, digest
    from .restart_02_tools import ADDED_TOOL_ROOT
    pins = route_for(tool_id).setup(ADDED_TOOL_ROOT.resolve(strict=True))[2]
    return {**pins, "auxiliary_clang": digest(Path(CLANG))}


def amend(root, *, reason, evidence, replaced_assignment=None, time_limit_run=None, refresh_pins=(),
          add_distribution=None, refresh_distribution=None):
    with p3_run.control_lock(root, "controller"), p3_run.control_lock(root, "worker", blocking=False) as idle:
        if not idle:
            raise RuntimeError("A worker is active")
        path = root / "registration.json"
        manifest, old_sha = load(path)
        amendments = manifest.get("amendments", [])
        number = len(amendments) + 1
        archive = root / "operator" / f"registration-before-amendment-{number:02d}.json"
        publish(archive, manifest)
        assignments, void, change = list(manifest["assignments"]), [], {}
        if replaced_assignment is not None:
            with closing(connect(root / "runs" / "ledger.sqlite3")) as db:
                row = db.execute("SELECT run_id, state, result_json FROM runs WHERE assignment_id = ?",
                                 (replaced_assignment,)).fetchone()
            if row is None or row["state"] != "finished":
                raise RuntimeError("The replaced trial must be terminal")
            stop_reason = json.loads(row["result_json"])["stop_reason"]
            if stop_reason != "OPERATOR_STOP":
                raise RuntimeError(f"The replaced trial ended with {stop_reason}")
            index = next(i for i, item in enumerate(assignments) if item["assignment_id"] == replaced_assignment)
            replacement = assignments[index] | {
                "assignment_id": f"{replaced_assignment.split('/replacement-')[0]}/replacement-{number:02d}",
                "launch_rank": len(assignments), "replaces_run_id": row["run_id"]}
            assignments.insert(index + 1, replacement)
            void = [{"run_id": row["run_id"], "assignment_id": replaced_assignment, "amendment": number}]
            change = {"replaced": {"assignment_id": replaced_assignment, "run_id": row["run_id"],
                                   "stop_reason": stop_reason},
                      "replacement_assignment_id": replacement["assignment_id"]}
        limited = []
        if time_limit_run is not None:
            # Stopped by the operator at the registered verifier time limit, before the runner enforced it.
            # It stays a valid outcome of its assignment, reported as a time-limit stop.
            with closing(connect(root / "runs" / "ledger.sqlite3")) as db:
                row = db.execute("SELECT assignment_id, state, result_json FROM runs WHERE run_id = ?",
                                 (time_limit_run,)).fetchone()
            if row is None or row["state"] != "finished":
                raise RuntimeError("The time-limit trial must be terminal")
            result = json.loads(row["result_json"])
            if result["stop_reason"] != "OPERATOR_STOP":
                raise RuntimeError(f"The time-limit trial ended with {result['stop_reason']}")
            limited = [{"run_id": time_limit_run, "assignment_id": row["assignment_id"], "amendment": number,
                        "recorded_stop_reason": "OPERATOR_STOP", "recorded_stop_trigger": result["stop_trigger"],
                        "reported_stop_reason": "TIME_LIMIT"}]
            change = change | {"time_limit_run": limited[0]}
        with closing(connect(root / "runs" / "ledger.sqlite3")) as db:
            finished = db.execute("SELECT COUNT(*) FROM runs WHERE state = 'finished'").fetchone()[0]
        added = []
        if add_distribution is not None:
            # Further training cases: every registered route over each entry of the added distribution.
            distribution, distribution_sha = load(root / add_distribution / "manifest.json")
            for entry in distribution["entries"]:
                for tool in manifest["tools"]:
                    assignments.append({
                        "assignment_id": f"{entry['neutral_id']}/{tool['tool_id']}", "stage": manifest["stage"],
                        "target_id": entry["target_id"], "case_id": entry["neutral_id"],
                        "tool_id": tool["tool_id"], "source_sha256": entry["source_sha256"],
                        "contract_sha256": entry["contract_sha256"], "launch_rank": len(assignments),
                        "variant": entry["variant"], "distribution": add_distribution})
            added = [{"path": f"{add_distribution}/manifest.json", "sha256": distribution_sha,
                      "variant": distribution["variant"], "amendment": number,
                      "cases": {entry["target_id"]: entry["neutral_id"] for entry in distribution["entries"]}}]
            change = change | {"added_distribution": added[0],
                               "added_assignments": len(distribution["entries"]) * len(manifest["tools"])}
        distributions, rewritten = manifest.get("added_distributions", []), {}
        if refresh_distribution is not None:
            # The added distribution was rebuilt before any of its trials produced a valid outcome.
            # Trials that already ended keep the hashes they ran with; the others take the new ones.
            distribution, distribution_sha = load(root / refresh_distribution / "manifest.json")
            entries = {entry["neutral_id"]: entry for entry in distribution["entries"]}
            with closing(connect(root / "runs" / "ledger.sqlite3")) as db:
                rows = {row["assignment_id"]: row for row in db.execute(
                    "SELECT assignment_id, run_id, state FROM runs")}
            for index, item in enumerate(assignments):
                row = rows.get(item["assignment_id"])
                if item.get("distribution") != refresh_distribution or (row and row["state"] == "finished"):
                    continue
                entry = entries[item["case_id"]]
                assignments[index] = item | {"source_sha256": entry["source_sha256"],
                                             "contract_sha256": entry["contract_sha256"]}
                if row:
                    rewritten[row["run_id"]] = assignments[index]
            listed = f"{refresh_distribution}/manifest.json"
            distributions = [item | {"superseded_by_amendment": number}
                             if item["path"] == listed and "superseded_by_amendment" not in item else item
                             for item in distributions]
            added = [{"path": listed, "sha256": distribution_sha, "variant": distribution["variant"],
                      "amendment": number,
                      "cases": {entry["target_id"]: entry["neutral_id"] for entry in distribution["entries"]}}]
            change = change | {"refreshed_distribution": added[0], "refreshed_assignments": len(rewritten) + (
                1 if "replacement_assignment_id" in change else 0)}
        tools = []
        for tool in manifest["tools"]:
            if tool["tool_id"] in refresh_pins:
                pins = current_added_pins(tool["tool_id"])
                if pins.keys() != tool["asset_pins"].keys():
                    raise RuntimeError("The set of pinned assets changed")
                changed = {key: {"previous": tool["asset_pins"][key], "current": pins[key]}
                           for key in pins if pins[key] != tool["asset_pins"][key]}
                change = change | {"asset_pins": change.get("asset_pins", {}) | {tool["tool_id"]: changed}}
                tool = tool | {"asset_pins": pins}
            tools.append(tool)
        quota = {"quota_max_utilization": QUOTA_MAX_UTILIZATION,
                 "quota_window_max_utilization": QUOTA_WINDOW_MAX_UTILIZATION}
        previous = {key: manifest["agent"].get(key) for key in quota}
        if previous != quota:
            change = change | {"quota": {"previous": previous, "current": quota}}
        amended = manifest | {
            "agent": manifest["agent"] | quota,
            "tools": tools,
            "added_distributions": distributions + added,
            "planned_trials": manifest["planned_trials"] + change.get("added_assignments", 0),
            "scaffold": [file_ref(REPO / "runner" / name, REPO) for name in SCAFFOLD],
            "assignments": assignments,
            "void_runs": manifest.get("void_runs", []) + void,
            "time_limit_runs": manifest.get("time_limit_runs", []) + limited,
            "amendments": amendments + [{
                "number": number, "at_utc": utc_now(), "reason": reason,
                "previous_registration": file_ref(archive, root) | {"registration_sha256": old_sha},
                "changed_scaffold": sorted(
                    new["path"] for old, new in zip(manifest["scaffold"], [
                        file_ref(REPO / "runner" / name, REPO) for name in SCAFFOLD]) if old != new),
                "terminal_trials_before": finished, **change,
                "evidence": [file_ref(Path(item).resolve(strict=True), root) for item in evidence],
            }],
        }
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(amended, ensure_ascii=False, indent=1) + "\n")
        os.replace(temporary, path)
        manifest, new_sha = load(path)
        digest = hashlib.sha256(json_text(manifest).encode()).hexdigest()
        with closing(connect(root / "runs" / "ledger.sqlite3")) as db, db:
            db.execute("UPDATE binding SET manifest_sha256 = ?", (digest,))
            for run_id, item in rewritten.items():
                db.execute("UPDATE runs SET assignment_json = ? WHERE run_id = ? AND state != 'finished'",
                           (json_text(item), run_id))
        with closing(connect(root / "jobs.sqlite3")) as db, db:
            for run_id, item in rewritten.items():
                db.execute("UPDATE jobs SET assignment_json = ? WHERE run_id = ?", (json_text(item), run_id))
        return {"amendment": number, "previous_registration_sha256": old_sha, "registration_sha256": new_sha,
                "replacement_assignment_id": change.get("replacement_assignment_id"),
                "changed_scaffold": amended["amendments"][-1]["changed_scaffold"]}


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replaced-assignment")
    parser.add_argument("--time-limit-run")
    parser.add_argument("--refresh-pins", nargs="*", default=[])
    parser.add_argument("--add-distribution")
    parser.add_argument("--refresh-distribution")
    parser.add_argument("--reason", required=True)
    parser.add_argument("--evidence", nargs="*", default=[])
    args = parser.parse_args()
    print(json.dumps(amend(ROOT, replaced_assignment=args.replaced_assignment, reason=args.reason,
                           evidence=args.evidence, time_limit_run=args.time_limit_run,
                           refresh_pins=tuple(args.refresh_pins),
                           add_distribution=args.add_distribution,
                           refresh_distribution=args.refresh_distribution), ensure_ascii=False, indent=1))
