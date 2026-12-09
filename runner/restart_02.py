"""Drive restart-02's serial Claude training assignments and preserve terminal originals."""

import argparse
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory
import time

from . import p3_run
from .codex_launch import utc_now
from .p2_inputs import REPO
from .p2_resources import SystemTrialScope
from .p3_inputs import digest, load
from .p4_run import PreTurnHold, boot_id, publish, recovered_sample
from .recovery import BackendError, QuotaObservation, connect, reconcile
from .restart_01 import (
    accepted_submission, databases, normalized_metrics, open_slice, operator_directory, original_files, overview,
)
from .restart_01_tools import recover_tool_invocations
from .restart_02_fixture import require_clean_scope
from .restart_02_inputs import (
    FIXTURE_ID, GENERATION, MEMORY_BYTES, OPERATIONS, ROOT, STAGE, TOOL_LABELS, broker_for, documentation,
    file_hash, file_ref, inheritance, registration, schema_digest, stage_case, trial_prompt, validate_registration,
)
from .restart_02_launch import check_account, run_session
from .restart_01_submission import schema_bytes


RESULT = "claude-result.json"
USAGE_FIELDS = ("uncached_input_tokens_total", "cache_creation_input_tokens_total",
                "cache_read_input_tokens_total", "total_cost_usd", "usage_source", "responses", "turns")
ENVIRONMENT_SOURCE = """#include <assert.h>
#include <stdatomic.h>
int main(void) {
    atomic_int example = 0;
    atomic_store_explicit(&example, 7, memory_order_seq_cst);
    assert(atomic_load_explicit(&example, memory_order_seq_cst) == 7);
    return 0;
}
"""
ENVIRONMENT_CONTRACT = """# Public environment check

Check that the only load returns 7 in source/example.c. The initial value is zero. One participant performs
one sequentially consistent store followed by one sequentially consistent load. The reference model is any
model the assigned tool offers; with a single participant every model gives the same executions. The finite
boundary is this single store and load. There are no external contracts.
"""


def account_preflight(root):
    """Confirm host, CLI, model and login, and read the subscription windows, before each launch."""
    if socket.gethostname().split(".", 1)[0] != "hx90":
        raise PreTurnHold("Restart-02's registered host is hx90")
    operator = operator_directory(root)
    with TemporaryDirectory(prefix="wmv-restart-02-account-", dir="/tmp") as scratch:
        account, quota = asyncio.run(check_account(Path(scratch), p3_run.observation_path(operator, "quota")))
    publish(p3_run.observation_path(operator, "account"), account)
    if not account["accepted"]:
        raise PreTurnHold("The fixed CLI, model or subscription login did not pass the account preflight")
    return quota


def metrics_for(directory, checkpoint, result):
    usage = result.get("usage") or {}
    return normalized_metrics(directory, checkpoint, result) | {key: usage.get(key) for key in USAGE_FIELDS}


def interrupted_result(directory, reason):
    """Rebuild a result from the originals when the worker died before writing one."""
    session = p3_run.read_optional(directory / "session.json")
    usage = p3_run.read_optional(directory / "usage.normalized.json")
    events = p3_run.journal(directory / "session-events.jsonl")
    stop = next((event for event in events if event["event"] == "stop_requested"), {})
    if usage:
        usage.update(total_tokens=None, total_missing_reason="worker_interrupted_before_final_usage")
    return {**session, "usage": usage, "stop_reason": stop.get("reason", "INFRASTRUCTURE_ERROR"),
            "stop_trigger": stop.get("trigger", reason),
            "turn_delivery": "confirmed" if session.get("session_id") else "unconfirmed"}


def finalize(run_id, assignment, directory, checkpoint, result):
    record_path = directory / "record.json"
    if record_path.is_file():
        record, sha = load(record_path)
        if record["run_id"] != run_id or record["assignment"] != assignment:
            raise ValueError("Existing restart-02 terminal record has different identity")
        return result_from_record(record, sha)
    metrics = metrics_for(directory, checkpoint, result)
    stop_reason, stop_trigger = result.get("stop_reason", "UNKNOWN"), result.get("stop_trigger")
    notice = result.get("provider_safety_notice")
    if notice and stop_reason in {"INFRASTRUCTURE_ERROR", "UNKNOWN"}:
        stop_reason, stop_trigger = "SAFETY_CHECK", notice.get("trigger")
    events = metrics["memory_event_deltas"] or {}
    if stop_reason in {"UNKNOWN", "INFRASTRUCTURE_ERROR"} and (events.get("oom_kill", 0)
                                                             or events.get("oom_group_kill", 0)):
        stop_reason, stop_trigger = "OOM", "cgroup_memory_events"
    record = {
        "generation": GENERATION, "run_id": run_id, "assignment": assignment,
        "registration_sha256": checkpoint.get("registration_sha256"),
        "stop_reason": stop_reason, "stop_trigger": stop_trigger,
        "session": {key: result.get(key) for key in
                    ("session_id", "cli_version", "model_id", "turn_delivery", "provider_safety_notice",
                     "provider_result", "exit_code")},
        "metrics": metrics, "submission": accepted_submission(directory), "files": original_files(directory),
    }
    publish(record_path, record)
    return result_from_record(record, file_hash(record_path))


def result_from_record(record, sha):
    return {"record_sha256": sha, "stop_reason": record["stop_reason"], "stop_trigger": record["stop_trigger"],
            "submission_status": record["submission"]["status"],
            "tool_applicability": (record["submission"].get("tool") or {}).get("applicability"),
            "metrics": record["metrics"]}


def recover(root, backend, ledger):
    """Finish trials whose worker stopped, without launching anything."""
    recovered_safety = []
    with p3_run.control_lock(root, "worker", blocking=False) as inactive:
        if not inactive:
            return recovered_safety
        for row in ledger.stage_records(STAGE):
            run_id = row["run_id"]
            status = backend.lookup(run_id)
            directory = ledger.directory / run_id
            marker = directory / "turn-request.json"
            if status and status.state == "accepted" and row["state"] == "running":
                if marker.is_file():
                    raise BackendError("An accepted trial already has a durable turn request")
                with closing(connect(ledger.path)) as db, db:
                    db.execute("UPDATE runs SET state = 'accepted' WHERE run_id = ? AND state = 'running'", (run_id,))
            if status is None or status.state != "running":
                continue
            checkpoint = p3_run.read_optional(directory / "run-checkpoint.json")
            sample, coverage, _ = recovered_sample(checkpoint, directory)
            if coverage in ("live_cgroup", "recovered_live_cgroup") and sample["populated"]:
                recovered = recover_tool_invocations(directory, run_id)
                if recovered:
                    publish(p3_run.observation_path(directory, "orphaned-verifiers"), recovered)
                sample, coverage, _ = recovered_sample(checkpoint, directory)
                if coverage in ("live_cgroup", "recovered_live_cgroup") and sample["populated"]:
                    continue
            if not marker.is_file():
                backend.release_unissued_turn(run_id, directory, "worker_interrupted_before_turn_request")
                with closing(connect(ledger.path)) as db, db:
                    db.execute("UPDATE runs SET state = 'accepted' WHERE run_id = ? AND state = 'running'", (run_id,))
                continue
            result = p3_run.read_optional(directory / RESULT)
            if not result:
                result = interrupted_result(directory, "worker_interrupted_after_turn_request")
                publish(directory / RESULT, result)
            terminal = finalize(run_id, json.loads(row["assignment_json"]), directory, checkpoint, result)
            backend.finish(run_id, terminal)
            if terminal["stop_reason"] == "SAFETY_CHECK":
                recovered_safety.append(run_id)
    return recovered_safety


def execute_trial(*, run_id, assignment, directory, scratch, staged, inputs, broker, trial, prompt, checkpoint,
                  marker_generation=GENERATION):
    """Launch one prepared assignment and return the session result."""
    publish(directory / "run-checkpoint.json", checkpoint)
    publish(directory / "inputs.json", inputs)
    if (staged / "docs").is_dir():
        shutil.copytree(staged / "docs", directory / "docs")
    (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
    marker = directory / "turn-request.json"

    def mark_turn():
        publish(marker, {"generation": marker_generation, "run_id": run_id, "requested_at_utc": utc_now()})

    try:
        result = asyncio.run(run_session(run_id=run_id, run_directory=directory, scratch=scratch, prompt=prompt,
                                         broker=broker, cgroup=trial, on_turn_request=mark_turn))
    except (RuntimeError, OSError, ValueError) as error:
        if not marker.is_file():
            raise PreTurnHold(f"launch_failure_before_turn: {type(error).__name__}: {error}") from error
        result = p3_run.read_optional(directory / RESULT)
        if not result:
            result = interrupted_result(directory, f"launch_failure_{type(error).__name__}")
            publish(directory / RESULT, result)
    if not (directory / "cgroup-post-exit.json").is_file():
        publish(directory / "cgroup-post-exit.json", trial.recover_after_exit())
    return result


def work(root, backend, ledger, manifest, registration_sha):
    with TemporaryDirectory(prefix="wmv-restart-02-", dir="/tmp") as temporary:
        scratch = Path(temporary)
        staged, session_scratch = scratch / "input", scratch / "session"
        session_scratch.mkdir(mode=0o700)
        trial = broker = inputs = None

        def admit(run_id, assignment):
            nonlocal trial, broker, inputs
            directory = ledger.directory / run_id
            if directory.exists():
                raise PreTurnHold("The original run directory already exists. Reconcile before launching.")
            inputs = stage_case(root, assignment, manifest, staged)
            trial = open_slice(run_id)
            tool_id = assignment["tool_id"]
            broker = broker_for(tool_id, staged, inputs, trial=trial, run_directory=directory)
            tool = next(tool for tool in manifest["tools"] if tool["tool_id"] == tool_id)
            if (broker.preflight() != tool["asset_pins"] or list(broker.operations) != tool["operations"]
                    or schema_digest(broker) != tool["operation_schema_sha256"]):
                raise PreTurnHold("The trial tool or permitted operations differ from preregistration")

        def execute(run_id, assignment, directory):
            prompt = trial_prompt(assignment)
            checkpoint = {"generation": GENERATION, "run_id": run_id, "assignment": assignment,
                          "registration_sha256": registration_sha, "prompt_sha256": digest(prompt.encode()),
                          "cgroup_path": str(trial.path), "cgroup_before": trial.before,
                          "boot_id": boot_id(), "started_monotonic_seconds": time.monotonic()}
            result = execute_trial(run_id=run_id, assignment=assignment, directory=directory,
                                   scratch=session_scratch, staged=staged, inputs=inputs, broker=broker,
                                   trial=trial, prompt=prompt, checkpoint=checkpoint)
            return finalize(run_id, assignment, directory, checkpoint, result)

        try:
            return backend.work_next(execute, before_claim=admit)
        finally:
            if trial is not None:
                trial.recover_after_exit()
                trial.remove()


def advance(root, backend, ledger, manifest, sha):
    recovered_safety = recover(root, backend, ledger)
    rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    if recovered_safety:
        return "safety_review_needed", rows
    if all(row["state"] == "finished" for row in rows):
        return "complete", rows
    quota = account_preflight(root)
    if quota.status != "available":
        return f"provider_quota_{quota.status}", rows
    finished = {row["run_id"] for row in rows if row["state"] == "finished"}
    reconcile(ledger, backend, manifest, STAGE, quota, new_start_limit=1)
    with p3_run.control_lock(root, "worker"):
        status = work(root, backend, ledger, manifest, sha)
    rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    if status and status.state == "finished" and status.result["stop_reason"] == "SAFETY_CHECK":
        if any(row["state"] == "finished" and row["run_id"] not in finished for row in rows):
            return "safety_review_needed", rows
    return status.state if status else "no_accepted_job", rows


def environment_check(root, qualification_path, routes=None):
    """R5: one real session per route on a public synthetic input, in the fixture slice. Not a trial."""
    qualification, _ = load(qualification_path)
    passed = {route["tool_id"]: route for route in qualification["routes"] if route["status"] == "passed"}
    quota = account_preflight(root)
    if quota.status != "available":
        raise PreTurnHold(f"provider_quota_{quota.status}")
    output = operator_directory(root) / f"environment-check-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    output.mkdir(mode=0o700)
    rows = []
    for tool_id in TOOL_LABELS:
        row = {"tool_id": tool_id, "accepted": False}
        rows.append(row)
        if tool_id not in passed:
            row["reason"] = "The route did not pass the tool qualification"
            continue
        if routes is not None and tool_id not in routes:
            row["reason"] = "Not selected in this run"
            continue
        require_clean_scope()
        directory = output / tool_id
        directory.mkdir(mode=0o700)
        with TemporaryDirectory(prefix="wmv-restart-02-environment-", dir="/tmp") as temporary:
            scratch = Path(temporary)
            staged, session_scratch = scratch / "input", scratch / "session"
            session_scratch.mkdir(mode=0o700)
            (staged / "source").mkdir(parents=True)
            (staged / "source/example.c").write_text(ENVIRONMENT_SOURCE, encoding="utf-8")
            (staged / "contract.md").write_text(ENVIRONMENT_CONTRACT, encoding="utf-8")
            (staged / "submission-schema.json").write_bytes(schema_bytes())
            for reference in documentation(tool_id):
                target = staged / reference["destination"]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / reference["path"], target)
            inputs = {"fixture": True, "files": [file_ref(path, staged) for path in sorted(staged.rglob("*"))
                                                 if path.is_file()]}
            trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
            try:
                broker = broker_for(tool_id, staged, inputs, trial=trial, run_directory=directory)
                row["operation_schema_sha256"] = schema_digest(broker)
                if (broker.preflight() != passed[tool_id]["asset_pins"]
                        or list(broker.operations) != passed[tool_id]["operations"]):
                    raise PreTurnHold("Tool pins or operations changed after the qualification")
                assignment = {"case_id": "public-environment-check", "tool_id": tool_id}
                prompt = trial_prompt(assignment)
                checkpoint = {"generation": GENERATION, "run_id": FIXTURE_ID, "assignment": assignment,
                              "prompt_sha256": digest(prompt.encode()), "cgroup_path": str(trial.path),
                              "cgroup_before": trial.before, "boot_id": boot_id(),
                              "started_monotonic_seconds": time.monotonic()}
                result = execute_trial(run_id=FIXTURE_ID, assignment=assignment, directory=directory,
                                       scratch=session_scratch, staged=staged, inputs=inputs, broker=broker,
                                       trial=trial, prompt=prompt, checkpoint=checkpoint)
            except (PreTurnHold, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                row["reason"] = f"{type(error).__name__}: {error}"
                continue
            finally:
                trial.recover_after_exit()
                trial.remove()
        metrics = metrics_for(directory, checkpoint, result)
        submission = accepted_submission(directory)
        operations = p3_run.journal(directory / "operations.jsonl")
        verifier = [item for item in operations if item["operation"] == OPERATIONS[tool_id]]
        window = ((result["usage"].get("rate_limit") or {}).get("unifiedWindows") or {})
        row.update(
            stop=[result["stop_reason"], result["stop_trigger"]], submission=submission["status"],
            conclusion=submission.get("conclusion"), tool=submission.get("tool"),
            operations=len(operations), denied=sum(not item["allowed"] for item in operations),
            verifier_calls=len(verifier), verifier_first_call_allowed=bool(verifier and verifier[0]["allowed"]),
            verifier_completed=sum("verification_evidence" in item for item in verifier),
            format_errors=sum("submission_format_error" in item for item in operations),
            metrics={key: metrics.get(key) for key in (
                "trial_cpu_seconds", "elapsed_seconds", "observed_input_tokens", "observed_output_tokens",
                "provider_total_tokens", "uncached_input_tokens_total", "cache_creation_input_tokens_total",
                "cache_read_input_tokens_total", "total_cost_usd", "turns")},
            utilization_after={name: value.get("utilization") for name, value in window.items()},
            result=file_ref(directory / RESULT, root),
        )
        row["accepted"] = (row["stop"] == ["REVIEW_COMPLETED", None] and row["submission"] == "received"
                           and row["verifier_completed"] > 0 and metrics.get("provider_total_tokens") is not None
                           and metrics.get("trial_cpu_seconds") is not None)
        if not row["accepted"]:
            row["reason"] = "The session did not complete a verifier run and a valid submission"
    record = {"schema_version": 1, "generation": GENERATION, "check": "environment_check", "at_utc": utc_now(),
              "fixture_id": FIXTURE_ID, "qualification": file_ref(qualification_path, root), "routes": rows,
              "accepted_routes": [row["tool_id"] for row in rows if row["accepted"]]}
    publish(output / "environment-check.json", record)
    return record | {"path": str(output / "environment-check.json")}


def main():
    os.umask(0o077)
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inspect", "environment-check", "register", "collect", "work", "run"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--qualification", type=Path)
    parser.add_argument("--environment-check", type=Path)
    parser.add_argument("--routes", nargs="*")
    args = parser.parse_args()
    root = args.root.resolve()
    operator = operator_directory(root)
    if args.action == "inspect":
        result = {"baseline": inheritance(), "fixture_id": FIXTURE_ID, "tools": list(TOOL_LABELS)}
    elif args.action == "environment-check":
        if args.qualification is None:
            parser.error("environment-check requires --qualification")
        result = environment_check(root, args.qualification.resolve(strict=True), args.routes)
    else:
        with p3_run.control_lock(root, "controller"):
            if args.action == "register":
                if args.qualification is None or args.environment_check is None:
                    parser.error("register requires --qualification and --environment-check")
                registration(root, args.qualification.resolve(strict=True),
                             args.environment_check.resolve(strict=True))
            manifest, sha = validate_registration(root, check_scaffold=args.action != "collect")
            backend, ledger = databases(root, manifest, initialize=args.action == "register")
            if args.action in {"work", "run"}:
                while True:
                    try:
                        state, rows = advance(root, backend, ledger, manifest, sha)
                    except (PreTurnHold, OSError, RuntimeError, subprocess.SubprocessError) as error:
                        state, rows = "held", ledger.stage_records(STAGE)
                        publish(p3_run.observation_path(operator, "hold"), {
                            "generation": GENERATION, "at_utc": utc_now(), "reason": str(error)})
                        result = overview(rows, manifest) | {"status": state, "reason": str(error)}
                        break
                    result = overview(rows, manifest) | {"status": state}
                    if args.action == "work" or state != "finished":
                        break
            else:
                recover(root, backend, ledger)
                rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
                result = overview(rows, manifest)
            result["generation"] = GENERATION
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
