"""Drive restart-01's serial training assignments and preserve terminal originals."""

import argparse
import asyncio
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from . import p3_run
from .codex_launch import CLI_VERSION, codex_command, codex_environment, read_selected_workspace_id, utc_now
from .p2_resources import SystemTrialScope
from .p3_inputs import digest, load
from .p3_rerun_skill import isolated_environment
from .p4_run import P4Backend, PreTurnHold, boot_id, interrupted_result, publish, recovered_sample
from .recovery import BackendError, Ledger, QuotaObservation, connect, reconcile
from .restart_01_inputs import (
    CASES, FIXTURE_ID, GENERATION, LIMITS, MEMORY_BYTES, ROOT, STAGE, baseline_receipt,
    contained_file, distribution_manifest, file_hash, file_ref, registration, stage_case,
    trial_prompt, validate_registration,
)


def operator_directory(root):
    directory = root / "operator"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def databases(root, manifest, *, initialize):
    backend_path = root / P4Backend.database
    ledger_path = root / "runs" / "ledger.sqlite3"
    if not initialize and not (backend_path.is_file() and ledger_path.is_file()):
        raise BackendError("The restart-01 registration has no original reservation ledger or job store")
    backend = P4Backend(root) if backend_path.is_file() else P4Backend.create(root)
    ledger = Ledger(root / "runs")
    ledger.bind(manifest, backend.identity)
    if initialize:
        reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    return backend, ledger


def open_slice(run_id):
    trial = SystemTrialScope.trial(run_id, MEMORY_BYTES)
    snapshot = trial.before
    if snapshot["effective_swap_limit_bytes"] != 0:
        raise PreTurnHold("The trial slice must disable swap")
    cpu = trial.path / "cpu.max"
    if cpu.read_text().split()[0] != "max" or (trial.path / "pids.max").read_text().strip() != "max":
        raise PreTurnHold("The dedicated slice imposes a CPU or process limit")
    if snapshot["cpu_usage_usec"] or snapshot["peak_memory_bytes"] or any(snapshot["memory_events"].values()):
        raise PreTurnHold("The reserved trial slice has prior activity and cannot provide a fresh peak")
    return trial


def verify_host():
    if socket.gethostname().split(".", 1)[0] != "hx90":
        raise PreTurnHold("Restart-01's registered host is hx90")
    version = subprocess.run(["codex", "--version"], env=codex_environment(), check=True,
                             capture_output=True, text=True, timeout=10)
    if version.stdout.strip() != f"codex-cli {CLI_VERSION}":
        raise PreTurnHold(f"Restart-01 requires Codex CLI {CLI_VERSION}")


def account_preflight(root):
    from .restart_01_launch import check_account

    verify_host()
    selected = asyncio.run(read_selected_workspace_id())
    if not selected:
        raise PreTurnHold("The CLI's selected ChatGPT workspace could not be determined")
    operator = operator_directory(root)
    binding = operator / "workspace-binding.json"
    workspace_hash = digest(selected.encode())
    if binding.exists() and load(binding)[0]["workspace_sha256"] != workspace_hash:
        raise PreTurnHold("The selected workspace changed after the first restart-01 preflight")
    account, quota = asyncio.run(check_account(selected, p3_run.observation_path(operator, "quota")))
    publish(p3_run.observation_path(operator, "workspace"), account | {"generation": GENERATION})
    if (account.get("workspace_match_status") != "matched" or account.get("auth_mode") != "chatgpt"
            or account.get("effective_config_checked") is not True):
        raise PreTurnHold("The selected workspace did not pass the fixed CLI account preflight")
    publish(binding, {"generation": GENERATION, "workspace_sha256": workspace_hash})
    return selected, quota


async def run_isolated(*, scratch, run_id, directory, prompt, broker, trial, workspace, mark_turn,
                       synthetic_server=None):
    from .restart_01_launch import run_session

    with isolated_environment(scratch, credentials=synthetic_server is None) as (control, environment, prefix):
        variables = ("HOME", "CODEX_HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "PATH")
        server = (codex_command(prefix=prefix) if synthetic_server is None
                  else (*prefix, sys.executable, "-I", "-B", "-c", synthetic_server))
        command = ("/usr/bin/env", *(f"{key}={environment[key]}" for key in variables),
                   *server)

        async def start_isolated(command, cwd):
            return await asyncio.create_subprocess_exec(
                *command, cwd=cwd, env=environment, stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                start_new_session=True, limit=2 * 1024 * 1024,
            )

        return await run_session(run_id=run_id, run_directory=directory, cwd=control, command=command,
                                 prompt=prompt, broker=broker, cgroup=trial, expected_workspace_id=workspace,
                                 on_turn_request=mark_turn, server_launcher=start_isolated)


def normalized_metrics(directory, checkpoint, result):
    before = p3_run.read_optional(directory / "cgroup-before.json") or checkpoint.get("cgroup_before", {})
    sample, coverage, observed = recovered_sample(checkpoint, directory)
    sample = sample or {}
    usage = result.get("usage", {})
    last_usage = usage.get("last_observed_usage") or {}
    elapsed = usage.get("elapsed_seconds")
    elapsed_coverage = "through_process_exit" if elapsed is not None else "unavailable"
    started = checkpoint.get("started_monotonic_seconds")
    journal = p3_run.journal(directory / "session-events.jsonl")
    starts = [event for event in journal if event["event"] == "session_start"]
    exits = [event for event in journal if event["event"] == "process_exited"]
    if elapsed is None and starts and exits and starts[0].get("boot_id") == checkpoint.get("boot_id"):
        session_start, process_exit = (event.get("monotonic_seconds") for event in (starts[0], exits[-1]))
        if session_start is not None and process_exit is not None and process_exit >= session_start:
            elapsed, elapsed_coverage = process_exit - session_start, "through_process_exit"
    if elapsed is None and started is not None and coverage == "last_sample" and observed is not None:
        elapsed, elapsed_coverage = max(0, observed - started), "through_last_sample"
    start_cpu, end_cpu = before.get("cpu_usage_usec"), sample.get("cpu_usage_usec")
    cpu = (end_cpu - start_cpu) / 1e6 if end_cpu is not None and start_cpu is not None else None
    memory_events = before.get("memory_events", {})
    deltas = {key: value - memory_events[key] for key, value in sample.get("memory_events", {}).items()
              if key in memory_events}
    names = ("input", "output")
    tokens = {name: usage.get(f"{name}_tokens_total") for name in names}
    for name in names:
        if tokens[name] is None:
            tokens[name] = last_usage.get(f"{name}_tokens_total")
    return {
        "peak_memory_bytes": sample.get("peak_memory_bytes"), "trial_cpu_seconds": cpu,
        "elapsed_seconds": elapsed, "observed_input_tokens": tokens["input"],
        "observed_output_tokens": tokens["output"], "provider_total_tokens": usage.get("total_tokens"),
        "provider_total_missing_reason": usage.get("total_missing_reason"),
        "sample_coverage": coverage, "elapsed_coverage": elapsed_coverage,
        "effective_memory_limit_bytes": before.get("effective_memory_limit_bytes"),
        "effective_swap_limit_bytes": before.get("effective_swap_limit_bytes"),
        "memory_event_deltas": deltas or None, "cgroup_before": before or None, "cgroup_sample": sample or None,
    }


def original_files(directory):
    """Hash originals without following any links created by a trial."""
    files = []
    for parent, directories, names in os.walk(directory, followlinks=False):
        parent = Path(parent)
        directories[:] = sorted(name for name in directories if not (parent / name).is_symlink())
        for name in sorted(names):
            path = parent / name
            if path in (directory / "record.json", directory / "record.json.tmp"):
                continue
            info = path.lstat()
            if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                files.append(file_ref(path, directory))
    return files


def accepted_submission(directory):
    from .restart_01_submission import SubmissionFormatError, referenced_artifact_paths, validate_submission

    asset = p3_run.final_submission(directory)
    if not asset:
        status = "retracted" if p3_run.journal(directory / "submissions.jsonl") else "not_submitted"
        return {"status": status}
    raw = p3_run.found_asset(directory, asset)
    if raw is None:
        return {"status": "damaged", "asset": asset}
    try:
        parsed = validate_submission(raw)
    except SubmissionFormatError as error:
        return {"status": "invalid", "asset": asset, "format_error": str(error)}
    pin_path = directory / "assets" / f"{Path(asset['path']).stem}-artifacts.json"
    pins = p3_run.read_optional(pin_path)
    artifacts = []
    for relative in referenced_artifact_paths(parsed):
        parts = Path(relative).parts
        if not ((len(parts) >= 2 and parts[0] == "work") or
                (len(parts) >= 3 and parts[0] == "tools")):
            artifacts.append({"path": relative, "status": "outside_trial_artifacts"})
            continue
        try:
            file = contained_file(directory, relative)
        except ValueError:
            artifacts.append({"path": relative, "status": "unavailable"})
        else:
            if file.stat().st_nlink == 1:
                ref = file_ref(file, directory)
                expected = pins.get(relative)
                status = "present" if ref["sha256"] == expected else (
                    "not_pinned_at_submission" if expected is None else "changed_after_submission"
                )
                artifacts.append(ref | {"status": status, "submission_sha256": expected})
            else:
                artifacts.append({"path": relative, "status": "ambiguous_file_identity"})
    return {"status": "received", "asset": asset, "conclusion": parsed["conclusion"],
            "tool": parsed["tool"], "referenced_files": artifacts}


def finalize(run_id, assignment, directory, checkpoint, result):
    record_path = directory / "record.json"
    if record_path.is_file():
        record, sha = load(record_path)
        if record["run_id"] != run_id or record["assignment"] != assignment:
            raise ValueError("Existing restart-01 terminal record has different identity")
        return result_from_record(record, sha)
    metrics = normalized_metrics(directory, checkpoint, result)
    stop_reason = result.get("stop_reason", "UNKNOWN")
    stop_trigger = result.get("stop_trigger")
    provider_notice = result.get("provider_safety_notice")
    if provider_notice and stop_reason in {"INFRASTRUCTURE_ERROR", "UNKNOWN"}:
        stop_reason, stop_trigger = "SAFETY_CHECK", provider_notice.get("error_code")
    events = metrics["memory_event_deltas"] or {}
    if stop_reason in {"UNKNOWN", "INFRASTRUCTURE_ERROR"} and (events.get("oom_kill", 0)
                                                             or events.get("oom_group_kill", 0)):
        stop_reason, stop_trigger = "OOM", "cgroup_memory_events"
    record = {
        "generation": GENERATION, "run_id": run_id, "assignment": assignment,
        "registration_sha256": checkpoint.get("registration_sha256"),
        "stop_reason": stop_reason, "stop_trigger": stop_trigger,
        "session": {key: result.get(key) for key in
                    ("thread_id", "turn_id", "turn_delivery", "provider_safety_notice")},
        "metrics": metrics, "submission": accepted_submission(directory),
        "files": original_files(directory),
    }
    publish(record_path, record)
    return result_from_record(record, file_hash(record_path))


def result_from_record(record, sha):
    return {"record_sha256": sha, "stop_reason": record["stop_reason"], "stop_trigger": record["stop_trigger"],
            "submission_status": record["submission"]["status"],
            "tool_applicability": (record["submission"].get("tool") or {}).get("applicability"),
            "metrics": record["metrics"]}


def recover(root, backend, ledger):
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
                from .restart_01_tools import recover_tool_invocations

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
            result = p3_run.read_optional(directory / "codex-result.json")
            if not result:
                result = interrupted_result(directory, "worker_interrupted_after_turn_request")
                publish(directory / "codex-result.json", result)
            assignment = json.loads(row["assignment_json"])
            terminal = finalize(run_id, assignment, directory, checkpoint, result)
            backend.finish(run_id, terminal)
            if terminal["stop_reason"] == "SAFETY_CHECK":
                recovered_safety.append(run_id)
    return recovered_safety


def work(root, backend, ledger, manifest, registration_sha, tool_root, workspace):
    from .restart_01_tools import RestartVerificationBroker

    with TemporaryDirectory(prefix="wmv-restart-01-", dir="/tmp") as temporary:
        scratch = Path(temporary)
        staged = scratch / "input"
        model_scratch = scratch / "model"
        model_scratch.mkdir(mode=0o700)
        trial = broker = inputs = None

        def admit(run_id, assignment):
            nonlocal trial, broker, inputs
            directory = ledger.directory / run_id
            if directory.exists():
                raise PreTurnHold("The original run directory already exists. Reconcile before launching.")
            inputs = stage_case(root, assignment, manifest, staged)
            trial = open_slice(run_id)
            broker = RestartVerificationBroker(staged, inputs, assignment["tool_id"], tool_root,
                                               trial=trial, run_directory=directory)
            tool = next(tool for tool in manifest["tools"] if tool["tool_id"] == assignment["tool_id"])
            if broker.preflight() != tool["asset_pins"] or list(broker.operations) != tool["operations"]:
                raise PreTurnHold("The trial tool or permitted operations differ from preregistration")

        def execute(run_id, assignment, directory):
            prompt = trial_prompt(assignment)
            checkpoint = {"generation": GENERATION, "run_id": run_id, "assignment": assignment,
                          "registration_sha256": registration_sha, "prompt_sha256": digest(prompt.encode()),
                          "cgroup_path": str(trial.path), "cgroup_before": trial.before,
                          "boot_id": boot_id(), "started_monotonic_seconds": time.monotonic()}
            publish(directory / "run-checkpoint.json", checkpoint)
            publish(directory / "inputs.json", inputs)
            (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
            marker = directory / "turn-request.json"

            def mark_turn():
                publish(marker, {"generation": GENERATION, "run_id": run_id, "requested_at_utc": utc_now()})

            try:
                result = asyncio.run(run_isolated(
                    scratch=model_scratch, run_id=run_id, directory=directory, prompt=prompt,
                    broker=broker, trial=trial, workspace=workspace, mark_turn=mark_turn,
                ))
            except (RuntimeError, OSError, ValueError) as error:
                if not marker.is_file():
                    raise PreTurnHold(f"launch_failure_before_turn: {type(error).__name__}: {error}") from error
                result = p3_run.read_optional(directory / "codex-result.json")
                if not result:
                    result = interrupted_result(directory, f"launch_failure_{type(error).__name__}")
                    publish(directory / "codex-result.json", result)
            if not marker.is_file():
                raise PreTurnHold(result.get("stop_trigger") or "No turn request was sent")
            if not (directory / "cgroup-post-exit.json").is_file():
                publish(directory / "cgroup-post-exit.json", trial.recover_after_exit())
            return finalize(run_id, assignment, directory, checkpoint, result)

        try:
            return backend.work_next(execute, before_claim=admit)
        finally:
            if trial is not None:
                trial.recover_after_exit()
                trial.remove()


def overview(rows, manifest):
    by_id = {row["assignment_id"]: row for row in rows}
    runs = []
    for assignment in manifest["assignments"]:
        row = by_id[assignment["assignment_id"]]
        run = {"run_id": row["run_id"], "state": row["state"], "last_error": row["last_error"]}
        if row["result_json"]:
            run.update(json.loads(row["result_json"]))
        runs.append(assignment | run)
    counts = Counter(row["state"] for row in runs)
    terminal = [row for row in runs if row["state"] == "finished"]
    metric_names = ("peak_memory_bytes", "trial_cpu_seconds", "elapsed_seconds",
                    "observed_input_tokens", "observed_output_tokens", "provider_total_tokens")
    return {"generation": GENERATION, "tools": len(manifest["tools"]),
            "planned": manifest["planned_trials"], "terminal": counts["finished"],
            "states": dict(counts), "stop_reasons": dict(Counter(row["stop_reason"] for row in terminal)),
            "submissions": dict(Counter(row["submission_status"] for row in terminal)),
            "self_reported_unsupported": sum(row["tool_applicability"] == "unsupported" for row in terminal),
            "missing_measurements": {key: sum(row["metrics"][key] is None for row in terminal)
                                     for key in metric_names}, "runs": runs}


def advance(root, backend, ledger, manifest, sha, tool_root):
    recovered_safety = recover(root, backend, ledger)
    rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    if recovered_safety:
        return "safety_review_needed", rows
    if all(row["state"] == "finished" for row in rows):
        return "complete", rows
    workspace, quota = account_preflight(root)
    if quota.status != "available":
        return f"provider_quota_{quota.status}", rows
    already_finished = {row["run_id"] for row in rows if row["state"] == "finished"}
    rows = reconcile(ledger, backend, manifest, STAGE, quota, new_start_limit=1)
    with p3_run.control_lock(root, "worker"):
        status = work(root, backend, ledger, manifest, sha, tool_root, workspace)
    rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    if status and status.state == "finished" and status.result["stop_reason"] == "SAFETY_CHECK":
        if any(row["state"] == "finished" and row["run_id"] not in already_finished for row in rows):
            return "safety_review_needed", rows
    return status.state if status else "no_accepted_job", rows


def main():
    os.umask(0o077)
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inspect", "fixture-local", "fixture", "register", "collect", "work", "run"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--tool-root", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    operator = operator_directory(root)
    if args.action == "inspect":
        result = {"baseline": baseline_receipt(), "fixture_id": FIXTURE_ID, "targets": CASES}
        if (root / "distribution/manifest.json").is_file():
            manifest, sha = distribution_manifest(root, ready=False)
            result["distribution"] = {"sha256": sha, "entries": [
                {key: entry[key] for key in ("target_id", "status", "blockers")} for entry in manifest["entries"]
            ]}
    elif args.action in {"fixture-local", "fixture"}:
        from .restart_01_fixture import local_preflight, verify_fixture

        if args.action == "fixture-local":
            result = local_preflight(root)
        else:
            if args.tool_root is None:
                parser.error("fixture requires --tool-root")
            try:
                result = verify_fixture(root, args.tool_root.resolve(strict=True))
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                result = {"generation": GENERATION, "status": "preflight_held", "fixture_id": FIXTURE_ID,
                          "at_utc": utc_now(), "reason": str(error)}
                publish(p3_run.observation_path(operator, "fixture-hold"), result)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                raise SystemExit(2) from error
    else:
        with p3_run.control_lock(root, "controller"):
            if args.action == "register":
                registration(root)
            manifest, sha = validate_registration(root, check_scaffold=args.action != "collect")
            backend, ledger = databases(root, manifest, initialize=args.action == "register")
            if args.action in {"work", "run"}:
                if args.tool_root is None:
                    parser.error("work and run require --tool-root")
                tool_root = args.tool_root.resolve(strict=True)
                while True:
                    try:
                        state, rows = advance(root, backend, ledger, manifest, sha, tool_root)
                    except (PreTurnHold, OSError, RuntimeError, subprocess.SubprocessError) as error:
                        state, rows = "held", ledger.stage_records(STAGE)
                        publish(p3_run.observation_path(operator, "hold"), {
                            "generation": GENERATION, "at_utc": utc_now(), "reason": str(error),
                        })
                        result = overview(rows, manifest) | {"status": state, "reason": str(error)}
                        break
                    result = overview(rows, manifest) | {"status": state}
                    if args.action == "work" or state != "finished":
                        break
            else:
                recover(root, backend, ledger)
                rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
                result = overview(rows, manifest)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
