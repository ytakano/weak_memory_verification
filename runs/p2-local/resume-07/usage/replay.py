"""Replay the archived P2 usage records from the repository root."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from runner.app_usage import UsageMonitor


def read_json(path):
    return json.loads(Path(path).read_bytes())


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_bytes().splitlines()]


def check_equal(actual, expected, context):
    if actual != expected:
        raise ValueError(f"Mismatch in {context}")


def main():
    ledger = read_json("protocol/p2/acceptance.json")
    criteria = {criterion["id"]: criterion for criterion in ledger["criteria"]}
    usage_criterion = criteria["usage-completeness"]
    run_ids = usage_criterion["run_ids"]
    previous_path = "runs/p2-local/resume-06/usage/replay.json"
    previous = read_json(previous_path)["runs"]
    check_equal(len(set(run_ids)), 8, "P2 live run count")
    check_equal(set(run_ids), set(previous), "prior replay run IDs")
    manifest = dict(line.split("  ", 1)[::-1] for line in
                    Path("protocol/p2/SHA256SUMS").read_text().splitlines())
    usage_hashes = usage_criterion["artifacts"]

    def verify_artifact(path):
        digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        check_equal(digest, manifest[path], path)
        if path in usage_hashes:
            check_equal(digest, usage_hashes[path], f"acceptance ledger: {path}")
        return {"path": path, "sha256": digest}

    runs = {}
    for run_id in run_ids:
        base = f"runs/p2-live/{run_id}"
        raw_path = f"{base}/usage.raw.jsonl"
        normalized_path = f"{base}/usage.normalized.json"
        result_path = f"{base}/codex-result.json"
        record_path = f"{base}/record.json"
        events_path = f"{base}/session-events.jsonl"
        paths = [raw_path, result_path, record_path, events_path]
        if normalized_path in manifest:
            paths.append(normalized_path)
        artifacts = [verify_artifact(path) for path in paths]
        digests = {artifact["path"]: artifact["sha256"] for artifact in artifacts}
        for artifact in previous[run_id]["artifacts"]:
            check_equal(digests[artifact["path"]], artifact["sha256"], run_id)

        result = read_json(result_path)
        record = read_json(record_path)
        archived_usage = result["usage"]
        check_equal(record["run_id"], run_id, record_path)
        check_equal(result["run_id"], run_id, result_path)
        monitor = UsageMonitor(result["thread_id"], archived_usage["token_limit"])
        monitor.start_turn(result["turn_id"])
        notifications = Counter(monitor.observe(event) for event in read_jsonl(raw_path))
        check_equal(dict(notifications), previous[run_id]["notifications"], raw_path)
        observed = monitor.report()

        # The raw usage stream omits the ordering of terminal and stop events
        # relative to usage notifications. Compare those fields across archives.
        boundary_fields = {
            "turn_status", "tokens_at_stop_request", "tokens_at_turn_completion",
            "observed_finalization_delta_tokens", "finalization_delta_tokens",
        }
        for key in observed.keys() - boundary_fields:
            check_equal(archived_usage[key], observed[key], f"{run_id}.{key}")
        archived_fields = observed.keys() | {"total_missing_reason"}
        normalized = read_json(normalized_path) if normalized_path in paths else archived_usage
        for key in archived_fields:
            check_equal(normalized[key], archived_usage[key], f"{normalized_path}.{key}")
            check_equal(record["usage"][key], archived_usage[key], f"{record_path}.{key}")
        check_equal(observed["total_tokens"], None, f"{run_id}.total_tokens")

        events = read_jsonl(events_path)
        stop_reason = result["stop_reason"]
        stop_trigger = result["stop_trigger"]
        forced_stop = stop_reason == "BUDGET_EXHAUSTED"
        expected_events = ["turn_started", "terminal", "process_exited"]
        if forced_stop:
            expected_events[1:1] = ["stop_requested", "interrupt_response"]
        check_equal([event["event"] for event in events], expected_events, events_path)
        by_name = {event["event"]: event for event in events}
        for key in ("thread_id", "turn_id"):
            check_equal(by_name["turn_started"][key], result[key], f"{events_path}.{key}")
        terminal_status = by_name["terminal"]["status"]
        check_equal(terminal_status, "interrupted" if forced_stop else "completed", events_path)
        check_equal(terminal_status, archived_usage["turn_status"], events_path)
        check_equal(by_name["process_exited"]["exit_code"], result["exit_code"], events_path)
        if forced_stop:
            check_equal(by_name["stop_requested"]["reason"], stop_reason, events_path)
            check_equal(by_name["stop_requested"]["trigger"], stop_trigger, events_path)
            check_equal(by_name["interrupt_response"]["accepted"], True, events_path)
        else:
            check_equal(stop_reason, "REVIEW_COMPLETED", result_path)
        for key in ("stop_reason", "stop_trigger"):
            check_equal(record["result"][key], result[key], f"{record_path}.{key}")

        entry = {
            "assignment_id": record["assignment_id"],
            "phase": record["phase"],
            "method": record["method"],
            "stop_reason": stop_reason,
            "stop_trigger": stop_trigger,
            "notifications": dict(notifications),
        }
        entry.update({key: archived_usage[key] for key in previous[run_id] if key in archived_fields})
        check_equal(entry, {key: value for key, value in previous[run_id].items()
                            if key != "artifacts"}, f"{run_id}: prior replay")
        entry["session_events"] = {
            "turn_status": terminal_status,
            "process_exit_code": result["exit_code"],
            "interrupt_accepted": by_name["interrupt_response"]["accepted"] if forced_stop else None,
        }
        entry["artifacts"] = artifacts
        runs[run_id] = entry

    limits_path = "protocol/p2/token-limits.json"
    normal = {run_id: entry for run_id, entry in runs.items()
              if entry["stop_reason"] == "REVIEW_COMPLETED"}
    check_equal(len(normal), 7, "normal completions")
    budgets = {}
    for phase, limit in read_json(limits_path)["phases"].items():
        candidates = {run_id: entry["last_observed_tokens"] for run_id, entry in normal.items()
                      if entry["phase"] == phase}
        check_equal(list(candidates), limit["run_ids"], phase)
        maximum_run = max(candidates, key=candidates.__getitem__)
        maximum = candidates[maximum_run]
        indicative_cap = (maximum * 5 + 3999) // 4000 * 1000
        check_equal(maximum, limit["maximum_observed_partial_tokens"], phase)
        check_equal(indicative_cap, limit["indicative_cap_tokens"], phase)
        check_equal(limit["registered_initial_cap_tokens"], None, phase)
        budgets[phase] = {
            "run_ids": list(candidates),
            "maximum_observed_run_id": maximum_run,
            "maximum_observed_partial_tokens": maximum,
            "indicative_cap_tokens": indicative_cap,
            "registered_initial_cap_tokens": None,
        }
    report = {
        "study_stage": "P2",
        "execution_mode": "archived_notification_replay",
        "counts_in_pilot_or_evaluation": False,
        "new_live_codex_runs": 0,
        "checks": {
            "replay_command": "PYTHONPATH=. python3 -B runs/p2-local/resume-07/usage/replay.py",
            "archived_notifications": sum(sum(entry["notifications"].values()) for entry in runs.values()),
            "verified_archived_run_artifacts": sum(len(entry["artifacts"]) for entry in runs.values()),
            "normal_completions": len(normal),
            "forced_stops": len(runs) - len(normal),
            "boundary_check": "Compare saved observations and verify terminal state and stop events separately.",
            "inputs": [verify_artifact(previous_path), verify_artifact(limits_path)],
        },
        "runs": runs,
        "budgets": budgets,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
