"""Reserve, run, and recover P3-rerun-01 public trials on hx90."""

import argparse
import asyncio
from contextlib import closing, suppress
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from . import p3_inputs, p3_rerun_inputs, p3_rerun_launch, p3_run, p4_run
from .app_usage import TURN_COMPLETED, UsageMonitor
from .codex_launch import CLI_VERSION, EFFORT, MODEL, codex_command, codex_environment, utc_now
from .p2_inputs import REPO
from .p2_resources import SystemTrialScope, TrialScope
from .p3_inputs import digest, load
from .p3_rerun_launch import GENERATION, PHASE_LIMITS
from .p4_run import P4Backend, PreTurnHold, boot_id, publish, recovered_sample, sync_directory
from .recovery import BackendError, Ledger, QuotaObservation, connect, reconcile


ROOT = REPO / "runs/p3-rerun-01"
ADJUDICATION = REPO / "adjudication/p3-rerun-01"
STAGES = ("P3a", "P3c")
AMENDMENT = "protocol/p3/main-stopping-amendment-03.json"
AMENDMENT_SHA256 = "8c1a8771cb983776dae64872d34edfb898f2951f9816ec564dfa11fb54176744"


def registered_plan():
    registration, public = None, None
    pins, assignments = {}, []
    for stage in STAGES:
        registration, public, pilot, pins[stage] = p3_rerun_inputs.load_registered(stage)
        assignments.extend(item | {"generation": GENERATION, "launch_rank": rank}
                           for rank, item in enumerate(pilot["assignments"], 1))
    settings = registration["effective_settings"]
    agent = settings["agent"]
    if (settings["host"] != "hx90" or settings["phases"] != PHASE_LIMITS
            or registration["fixed"][AMENDMENT] != AMENDMENT_SHA256
            or settings["schedule"]["concurrency"] != 1
            or settings["schedule"]["quota_minimum_remaining_percent"] != 20
            or (agent["cli_version"], agent["model"], agent["reasoning_effort"], agent["provider"],
                agent["auth_mode"], agent["agents_per_trial"], agent["fresh_history"], agent["delegation"])
            != (CLI_VERSION, MODEL, EFFORT, "openai", "chatgpt", 1, True, False)
            or agent["workspace"] != {"selector_env": "WMV_P2_WORKSPACE_ID", "plan": "pro"}
            or set(agent["credential_environment_exclude"]) != {"OPENAI_API_KEY", "CODEX_API_KEY"}):
        raise ValueError("registered P3 rerun settings do not match the executable policy")
    binding = {"schema_version": 1, "generation": GENERATION, "pins": pins,
               "stopping_amendment": {"path": AMENDMENT, "sha256": AMENDMENT_SHA256},
               "effective_settings": settings, "assignments": assignments}
    return registration, public, binding


class RerunLedger(Ledger):
    def __init__(self, directory):
        super().__init__(directory)
        with closing(connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS p3_rerun_retries (
                    old_run_id TEXT PRIMARY KEY,
                    new_run_id TEXT NOT NULL UNIQUE,
                    assignment_id TEXT NOT NULL,
                    original_ledger_row_json TEXT NOT NULL,
                    approval_sha256 TEXT NOT NULL,
                    approval_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def retry_of(self, run_id):
        with closing(connect(self.path)) as db:
            row = db.execute("SELECT old_run_id FROM p3_rerun_retries WHERE new_run_id = ?", (run_id,)).fetchone()
        return row["old_run_id"] if row else None

    def reserve_retry(self, backend, stage, approval_path):
        approval_bytes = approval_path.read_bytes()
        approval, approval_sha = json.loads(approval_bytes), digest(approval_bytes)
        run_id = approval["run_id"]
        if (approval.get("generation") != GENERATION or approval.get("study_stage") != stage
                or approval.get("verified_infrastructure_interruption") is not True
                or approval.get("prevented_interpretable_run") is not True
                or approval.get("valid_submission") is not False
                or not isinstance(approval.get("reason"), str) or not approval["reason"].strip()
                or not isinstance(approval.get("evidence"), list) or not approval["evidence"]):
            raise ValueError("retry requires a documented independent section 14.4 decision")
        with closing(connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute("SELECT * FROM p3_rerun_retries WHERE old_run_id = ?", (run_id,)).fetchone()
            if previous is not None:
                if previous["approval_sha256"] != approval_sha:
                    raise ValueError("a different retry approval was already recorded")
                return previous["new_run_id"]
            current = db.execute("SELECT * FROM runs WHERE run_id = ? AND stage = ?", (run_id, stage)).fetchone()
            if current is None or current["state"] != "finished" or current["assignment_id"] != approval.get("assignment_id"):
                raise ValueError("only the current terminal record for this allocation can be retried")
            status = backend.lookup(run_id)
            if status is None or status.state != "finished" or status.result != json.loads(current["result_json"]):
                raise ValueError("original backend result and terminal ledger disagree")
            original = self.directory / run_id
            record_sha = approval.get("record_sha256")
            if (status.result["stop_reason"] != "INFRASTRUCTURE_ERROR"
                    or status.result.get("final_submission_file") is not None
                    or status.result.get("record_sha256") != record_sha
                    or digest((original / "record.json").read_bytes()) != record_sha):
                raise ValueError("retry approval does not match the original infrastructure stop")
            grade = p3_run.read_optional(ADJUDICATION / stage / f"{run_id}.json")
            if (grade.get("generation") != GENERATION or grade.get("study_stage") != stage
                    or grade.get("run_id") != run_id or grade.get("assignment_id") != current["assignment_id"]
                    or grade.get("record_sha256") != record_sha or grade.get("artifact_status") != "missing"):
                raise ValueError("retry requires the current independent missing-artifact grade")
            for entry in approval["evidence"]:
                relative = Path(entry["path"])
                path = original / relative
                if (relative.is_absolute() or ".." in relative.parts or not path.is_file()
                        or path.resolve() != path or digest(path.read_bytes()) != entry["sha256"]):
                    raise ValueError("retry evidence path or SHA-256 does not verify")
            for other in db.execute("SELECT * FROM runs WHERE stage = ? AND assignment_id != ?",
                                    (stage, current["assignment_id"])):
                assignment = json.loads(other["assignment_json"])
                if (assignment["preparation_assignment_id"] == current["assignment_id"]
                        and backend.lookup(other["run_id"]) is not None):
                    raise ValueError("the preparation attempt is already bound to an admitted analysis")
            new_run_id = str(uuid4())
            db.execute("INSERT INTO p3_rerun_retries VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)", (
                run_id, new_run_id, current["assignment_id"], json.dumps(dict(current), ensure_ascii=False),
                approval_sha, approval_bytes.decode(),
            ))
            db.execute("""
                UPDATE runs SET run_id = ?, reserved_at = CURRENT_TIMESTAMP, state = 'reserved',
                    last_error = NULL, result_json = NULL, grading_state = NULL, asset_checks_json = NULL
                WHERE run_id = ?
            """, (new_run_id, run_id))
            return new_run_id


def open_state(root, binding, *, initialize=False):
    binding_path = root / "binding.json"
    ledger_path = root / "runs/ledger.sqlite3"
    jobs_path = root / P4Backend.database
    if initialize:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        (root / "operator/runner").mkdir(mode=0o700, parents=True, exist_ok=True)
    with p3_run.control_lock(root, "initialization"):
        if binding_path.exists():
            if load(binding_path)[0] != binding or not ledger_path.is_file() or not jobs_path.is_file():
                raise ValueError("the existing generation binding or its original ledger/job store does not verify")
        elif not initialize:
            raise ValueError("initialize the new generation before running commands")
        backend = P4Backend(root) if jobs_path.exists() else P4Backend.create(root)
        ledger = RerunLedger(root / "runs")
        ledger.bind(binding, backend.identity)
        publish(binding_path, binding)
    return backend, ledger


def require_host():
    if socket.gethostname().split(".", 1)[0] != "hx90":
        raise PreTurnHold("live P3 rerun preflight and launch require hx90")
    try:
        p3_run.require_cli_version()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        raise PreTurnHold("could not verify fixed Codex CLI 0.174.0") from error


def expected_workspace(root):
    workspace = os.environ.get("WMV_P2_WORKSPACE_ID")
    evidence = p3_run.read_optional(root / "operator/host/pro-workspace.json")
    if (not workspace or evidence.get("generation") != GENERATION or evidence.get("host") != "hx90"
            or evidence.get("plan_type") != "pro" or evidence.get("workspace_match_status") != "matched"
            or evidence.get("workspace_sha256") != digest(workspace.encode())):
        raise PreTurnHold("designated_pro_workspace_unconfirmed")
    return workspace


def preflight(root, *, workspace_root=None):
    require_host()
    workspace = expected_workspace(workspace_root or root)
    operator = root / "operator/runner"
    quota_path = p3_run.observation_path(operator, "quota")
    workspace_path = p3_run.observation_path(operator, "workspace")
    account, quota = asyncio.run(p3_rerun_launch.account_preflight(workspace, quota_path))
    publish(workspace_path, account | {"generation": GENERATION})
    if not quota_path.is_file():
        publish(quota_path, {"generation": GENERATION, "observed_at_utc": utc_now(), "status": "unknown",
                             "observation_error": account.get("preflight_error_type", "account_quota_unavailable")})
    return quota, {"workspace": str(workspace_path.relative_to(root)),
                   "quota_observation": str(quota_path.relative_to(root)),
                   "workspace_match_status": account.get("workspace_match_status"),
                   "quota_status": quota.status, "resets_at": quota.resets_at}


def verified_skill_release(registration, release_path=None):
    from analysis.p3_rerun_acceptance import load_skill_release

    path = REPO / registration["skill_policy"]["initial_release"]
    if release_path is not None and release_path != path:
        raise ValueError("P3c requires the registered v1 release")
    if not path.is_file():
        raise PreTurnHold("P3b independent skill release is pending")
    verified = load_skill_release(REPO, "v1", "released_for_P3c")
    release, release_sha = load(path)
    if release != verified:
        raise ValueError("the independently accepted release changed during admission")
    return release, {"path": str(path.relative_to(REPO)), "sha256": release_sha,
                     "independent_review": release["independent_review"]}


def require_p3a_acceptance(ledger, binding):
    from analysis.p3_rerun_acceptance import require_stage_audit

    assignments = {row["assignment_id"] for row in binding["assignments"] if row["stage"] == "P3a"}
    rows = ledger.stage_records("P3a")
    if {row["assignment_id"] for row in rows if row["state"] == "finished"} != assignments:
        raise PreTurnHold("P3a has pending public trial outcomes")
    if not (ADJUDICATION / "P3a-audit.json").is_file():
        raise PreTurnHold("P3a has pending independent adjudications")
    require_stage_audit(REPO, "P3a")


def stage_admission(stage, registration, binding, ledger, release_path):
    if stage == "P3c":
        require_p3a_acceptance(ledger, binding)
        return verified_skill_release(registration, release_path)
    passing_to_p3c = (REPO / registration["skill_policy"]["initial_release"]).exists()
    if passing_to_p3c or any(row["state"] in ("accepted", "running", "finished") for row in ledger.stage_records("P3c")):
        raise PreTurnHold("P3a is closed after the independently reviewed skill release")
    return None, None


def prepare_inputs(ledger, assignment, public, staged, release):
    lineage, files = None, {}
    if assignment["phase"] == "analysis":
        from analysis.p3_rerun_acceptance import PreparationPending, load_preparation_handoff

        parent = next((row for row in ledger.stage_records(assignment["stage"])
                       if row["assignment_id"] == assignment["preparation_assignment_id"]), None)
        if parent is None or parent["state"] != "finished":
            raise PreTurnHold("the registered preparation run has no terminal record")
        try:
            lineage, files = load_preparation_handoff(REPO, assignment, parent["run_id"])
        except PreparationPending as error:
            raise PreTurnHold("independent preparation grading is pending") from error
    original = {key: value for key, value in assignment.items() if key not in ("generation", "launch_rank")}
    distribution = p3_rerun_inputs.stage(public, original, staged, release, files)
    return distribution, lineage


def resource_record(directory, checkpoint, result, limits):
    resources = p4_run.resource_record(directory, checkpoint, result) | {"limits": limits}
    coverage = resources["sample_coverage"]
    peak = resources["peak_memory_bytes"]
    complete = coverage in ("after_exit", "recovered_after_exit") and peak is not None
    resources["peak_memory_bytes"] = peak if complete else None
    resources["last_observed_peak_memory_bytes"] = peak
    resources["peak_missing_reason"] = (None if complete else "post_exit_peak_unavailable" if peak is not None
                                         else "no_trial_memory_sample")
    if result.get("usage", {}).get("elapsed_seconds") is None:
        started = checkpoint.get("started_monotonic_seconds")
        ended = next((event.get("monotonic_seconds") for event in p3_run.journal(directory / "session-events.jsonl")
                      if event["event"] == "process_exited"), None)
        if type(started) in (int, float) and type(ended) in (int, float) and ended >= started:
            resources.update(elapsed_seconds=ended - started, elapsed_coverage="through_exit")
    return resources


def invocation_records(directory):
    completed = {}
    for path, call, checksum in p3_run.verification_records(directory):
        archive = directory / "verification-inputs" / call["model_asset_id"]
        completed[archive.name] = (path, checksum, call)
    records, cpu = [], []
    for archive in sorted((directory / "verification-inputs").glob("*/input.json")):
        archive_dir = archive.parent
        sample_path = archive_dir / "resource-sample.json"
        witness = completed.get(archive_dir.name)
        if witness is None:
            witness = ((sample_path, digest(sample_path.read_bytes()), p3_run.read_optional(sample_path))
                       if sample_path.is_file() else (None, None, {}))
        path, checksum, sample = witness
        complete = sample.get("memory_peak_coverage") == "complete" and sample.get("peak_memory_bytes") is not None
        peak = sample.get("peak_memory_bytes") if complete else None
        last = sample.get("last_observed_peak_memory_bytes", peak)
        memory_coverage = "complete" if complete else "last_sample" if last is not None else "missing"
        before, after = (sample.get(name) or {} for name in ("cgroup_before", "cgroup_last_sample"))
        baseline, counters = (entry.get("memory.events", {}) for entry in (before, after))
        delta = {key: value - baseline[key] for key, value in counters.items() if key in baseline}
        seconds = sample.get("tool_cpu_seconds")
        if seconds is None:
            seconds = sample.get("last_observed_tool_cpu_seconds")
        if seconds is not None and archive_dir.name not in completed:
            cpu.append(seconds)
        records.append({
            "model_asset_id": archive_dir.name, "input_file": str(archive.relative_to(directory)),
            "input_sha256": digest(archive.read_bytes()), "evidence_file": str(path.relative_to(directory)) if path else None,
            "evidence_sha256": checksum, "memory_peak_coverage": memory_coverage,
            "memory_peak_bytes": peak, "last_observed_peak_memory_bytes": last,
            "peak_missing_reason": None if complete else "post_exit_peak_unavailable" if sample else "no_verifier_resource_sample",
            "memory_event_deltas": delta or None, "effective_memory_limit_bytes": before.get("memory.max"),
            "effective_swap_limit_bytes": before.get("memory.swap.max"), "oom_killed": sample.get("oom_killed"),
            "tool_cpu_seconds": sample.get("tool_cpu_seconds"), "last_observed_tool_cpu_seconds": seconds,
            "completion": "recorded" if archive_dir.name in completed else "interrupted",
        })
    return records, cpu


def finish_run(run_id, assignment, directory, checkpoint, result):
    from analysis.p3_rerun_acceptance import outcome_schema

    limits = PHASE_LIMITS[assignment["phase"]]
    resources = p3_run.read_optional(directory / "resources.json")
    if not resources:
        resources = resource_record(directory, checkpoint, result, limits)
        publish(directory / "resources.json", resources)
    events = resources["memory_event_deltas"] or {}
    if (result["stop_reason"] in ("INFRASTRUCTURE_ERROR", "UNKNOWN") and events.get("oom", 0) > 0
            and any(events.get(key, 0) > 0 for key in ("oom_kill", "oom_group_kill"))):
        result = result | {"stop_reason": "OOM", "stop_trigger": "cgroup_memory_events"}
    invocations, partial_cpu = invocation_records(directory)
    usage = dict(result.get("usage", {}))
    observed_tool_cpu = usage.get("tool_cpu_seconds")
    if observed_tool_cpu is None:
        observed_tool_cpu = p4_run.tool_cpu_from_journal(directory)
        if observed_tool_cpu is not None:
            usage["tool_cpu_coverage"] = {"dispatch": "recovered_operation_journal",
                                          "excluded_subprocesses": ["host_orchestration_children"]}
    if partial_cpu:
        observed_tool_cpu = (observed_tool_cpu or 0.0) + sum(partial_cpu)
    usage.update(
        token_limit=None, elapsed_limit_seconds=None, tool_cpu_limit_seconds=None, observed_token_overrun=None,
        elapsed_seconds=resources["elapsed_seconds"], elapsed_coverage=resources["elapsed_coverage"],
        trial_cpu_seconds=resources["trial_cpu_seconds"], trial_cpu_coverage=resources["sample_coverage"],
        tool_cpu_seconds=observed_tool_cpu, tool_cpu_missing_reason="no_tool_cpu_sample" if observed_tool_cpu is None else None,
        interrupted_verifier_cpu_observations=len(partial_cpu), memory_limit_bytes=resources["effective_memory_limit_bytes"],
        swap_limit_bytes=resources["effective_swap_limit_bytes"], peak_memory_bytes=resources["peak_memory_bytes"],
        last_observed_peak_memory_bytes=resources["last_observed_peak_memory_bytes"],
        trial_peak_coverage=resources["sample_coverage"], trial_peak_missing_reason=resources["peak_missing_reason"],
        memory_event_deltas=resources["memory_event_deltas"],
        plan_usage_observations_file="quota-before-turn.json" if (directory / "quota-before-turn.json").is_file() else None,
    )
    usage.setdefault("tool_cpu_coverage", {"dispatch": "unavailable", "excluded_subprocesses": ["host_orchestration_children"]})
    usage.setdefault("total_tokens", None)
    usage.setdefault("total_missing_reason", "no_usable_usage_observed")
    usage.setdefault("last_observed_tokens", None)
    usage["last_observed_missing_reason"] = (usage["total_missing_reason"] or "no_usable_usage_observed"
                                              if usage["last_observed_tokens"] is None else None)
    result = result | {"usage": usage}
    record, assets, final_path = p3_run.terminal_evidence(
        run_id, assignment, directory, checkpoint, result, allow_phase_wrapper=True,
    )
    manifest_path = directory / "assets-manifest.json"
    publish(manifest_path, {"generation": GENERATION, "stage": assignment["stage"],
                            "assignment_id": assignment["assignment_id"], "run_id": run_id, "files": assets})
    record.update(effective_limits=limits, stopping_amendment_sha256=AMENDMENT_SHA256,
                  retry_of_run_id=checkpoint.get("retry_of_run_id"), input_pins=checkpoint["input_pins"],
                  assets_manifest_file=manifest_path.name, assets_manifest_sha256=digest(manifest_path.read_bytes()))
    record["agent"].update(scaffold_sha256=checkpoint["scaffold_sha256"], turn_delivery=result.get("turn_delivery"))
    record["skill"].update(release=checkpoint.get("skill_release"), admission=usage.get("skill_read_status"))
    read = next((row["skill_read"] for row in p3_run.journal(directory / "operations.jsonl") if "skill_read" in row), {})
    record["skill"].update(read_bytes=read.get("bytes"), read_observation_scope=(
        "full hash-pinned SKILL.md returned by read_skill" if read else None))
    record["verification"]["invocations"] = invocations
    record_path = directory / "record.json"
    publish(record_path, record)
    record_sha256 = digest(record_path.read_bytes())
    submission_sha256 = record["result"]["final_submission_sha256"]
    matches_schema = None
    if final_path is not None:
        asset = {"path": Path(final_path).name, "sha256": submission_sha256}
        matches_schema = outcome_schema(p3_run.submission_fields(directory, asset), record["phase"])
    publish(directory / "structured-submission.json", {
        "generation": GENERATION, "study_stage": record["study_stage"], "phase": record["phase"],
        "run_id": run_id, "record_sha256": record_sha256, "submission_sha256": submission_sha256,
        "submission_matches_fixed_schema": matches_schema,
    })
    return result | {"usage": record["usage"], "assets": assets, "final_submission_file": final_path,
                     "final_submission_sha256": submission_sha256, "record_sha256": record_sha256}


def recover_result(directory, interruption):
    result = p4_run.interrupted_result(directory, interruption)
    raw_provider = directory / "provider-events.raw.jsonl"
    provider_events = p3_run.journal(raw_provider)
    identity = p3_run.read_optional(directory / "session.json")
    thread_id, turn_id = identity.get("thread_id"), identity.get("turn_id")
    # Terminal evidence may arrive before the turn/start response is written.
    terminal = []
    explicit_rpc_stop = None
    for event in provider_events:
        if event.get("method") == TURN_COMPLETED and thread_id is not None:
            params = event.get("params") or {}
            turn = params.get("turn") or {}
            if params.get("threadId") == thread_id and turn.get("id") is not None:
                terminal.append((turn, event))
        elif isinstance(event.get("error"), dict):
            explicit_rpc_stop = p3_rerun_launch.provider_stop(event["error"].get("data")) or explicit_rpc_stop

    known_ids = {turn["id"] for turn, _ in terminal if isinstance(turn["id"], str)}
    raw_usage = p3_run.journal(directory / "usage.raw.jsonl")
    known_ids.update(event["params"]["turnId"] for event in raw_usage
                     if isinstance(event.get("params"), dict) and event["params"].get("threadId") == thread_id
                     and isinstance(event["params"].get("turnId"), str))
    observed_id = turn_id or (next(iter(known_ids)) if len(known_ids) == 1 else None)
    if thread_id and observed_id:
        monitor = UsageMonitor(thread_id)
        monitor.start_turn(observed_id)
        for observation in raw_usage:
            monitor.observe(observation)
        for turn, observation in terminal:
            if turn["id"] == observed_id:
                monitor.observe(observation)
        usage = result.get("usage", {}) | monitor.report() | {"turn_id": turn_id, "total_tokens": None,
            "total_missing_reason": "app_server_reports_partial_cumulative_usage_without_provider_coverage"
            if monitor.observed_tokens is not None else "no_usable_usage_observed"}
        usage["tokens_at_stop_request"] = result.get("usage", {}).get("tokens_at_stop_request")
        result["usage"] = usage

    if result["stop_reason"] == "INFRASTRUCTURE_ERROR":
        matching = [turn for turn, _ in terminal if turn["id"] == observed_id]
        for turn in matching:
            reason = p3_rerun_launch.provider_stop(turn.get("error"))
            if reason:
                result.update(stop_reason=reason[0], stop_trigger=reason[1])
                break
            if turn.get("status") == "completed":
                current = p3_run.final_submission(directory)
                valid = p3_run.found_asset(directory, current) is not None
                result.update(stop_reason="REVIEW_COMPLETED" if valid else "UNKNOWN", stop_trigger=None)
                break
        else:
            if explicit_rpc_stop:
                result.update(stop_reason=explicit_rpc_stop[0], stop_trigger=explicit_rpc_stop[1])
            else:
                run_id = identity.get("run_id", directory.name)
                reason = p3_rerun_launch.operator_stop(directory, run_id)
                if reason is not None:
                    result.update(stop_reason="OPERATOR_STOP", stop_trigger=reason)
    result["turn_delivery"] = "confirmed" if turn_id else "observed" if observed_id else "unconfirmed"
    result.setdefault("usage", {})["provider_terminal_events"] = raw_provider.name if raw_provider.is_file() else None
    return result


def recover(root, backend, ledger, public, binding):
    with p3_run.control_lock(root, "worker", blocking=False) as inactive:
        if not inactive:
            return
        for stage in STAGES:
            for row in ledger.stage_records(stage):
                if row["state"] == "finished":
                    continue
                run_id = row["run_id"]
                try:
                    status = backend.lookup(run_id)
                except BackendError:
                    continue
                if status is None:
                    continue
                directory = root / "runs" / run_id
                marker = p3_run.read_optional(directory / "turn-request.json")
                if marker and (marker.get("generation") != GENERATION or marker.get("run_id") != run_id
                               or marker.get("assignment_id") != row["assignment_id"]):
                    raise ValueError("durable turn request does not match its reserved allocation")
                if status.state == "accepted" and row["state"] == "running":
                    if marker:
                        raise BackendError("an accepted job already has a durable turn request")
                    with closing(connect(ledger.path)) as db, db:
                        db.execute("UPDATE runs SET state = 'accepted' WHERE run_id = ? AND state = 'running'", (run_id,))
                if status.state != "running":
                    continue
                checkpoint = p3_run.read_optional(directory / "run-checkpoint.json")
                sample, coverage, observed = recovered_sample(checkpoint, directory)
                if coverage in ("live_cgroup", "recovered_live_cgroup") and sample["populated"]:
                    if coverage == "recovered_live_cgroup":
                        last = directory / "resources.last.json"
                        last.with_suffix(".json.tmp").unlink(missing_ok=True)
                        p3_rerun_launch.write_json(last, {"monotonic_seconds": observed, "sample": sample,
                                                          "observer": "controller_recovery"})
                    continue
                if not marker:
                    hold = p3_run.read_optional(directory / "pre-turn-hold.json")
                    backend.release_unissued_turn(run_id, directory, hold.get("reason", "worker_interrupted_before_turn_request"))
                    continue
                assignment = json.loads(row["assignment_json"])
                if not checkpoint:
                    checkpoint = {"generation": GENERATION, "source": p3_inputs.case_for(public, assignment),
                                  "token_limit": None, "input_pins": binding["pins"][stage], "scaffold_sha256": None,
                                  "retry_of_run_id": ledger.retry_of(run_id)}
                starts = p3_run.journal(directory / "session-events.jsonl")
                started = next((event for event in starts if event["event"] == "session_start"), {})
                if started.get("boot_id") == checkpoint.get("boot_id") and started.get("monotonic_seconds") is not None:
                    checkpoint["started_monotonic_seconds"] = started["monotonic_seconds"]
                result_path = directory / "codex-result.json"
                result = p3_run.read_optional(result_path)
                if not result:
                    result = recover_result(directory, "worker_interrupted_after_turn_request")
                    publish(result_path, result)
                backend.finish(run_id, finish_run(run_id, assignment, directory, checkpoint, result))


def work(root, backend, ledger, registration, public, binding, stage, tool_root, release_path,
         *, workspace_root=None, prepare_delivery=None):
    from .p3_rerun_skill import isolated_environment

    require_host()
    workspace = expected_workspace(workspace_root or root)
    release, release_ref = stage_admission(stage, registration, binding, ledger, release_path)
    trial = None
    directory = None
    with TemporaryDirectory(prefix="wmv-p3-rerun-") as temporary:
        scratch = Path(temporary)
        staged = scratch / "input"
        distribution = broker = checkpoint = prompt = None

        def admit(run_id, assignment):
            nonlocal trial, directory, distribution, broker, checkpoint, prompt
            row = next((row for row in ledger.stage_records(stage) if row["run_id"] == run_id), None)
            if row is None or json.loads(row["assignment_json"]) != assignment or assignment["stage"] != stage:
                raise PreTurnHold("the next durable job is reserved for another stage")
            method, phase = assignment["method"], assignment["phase"]
            limits = PHASE_LIMITS[phase]
            if method != "A0" and tool_root is None:
                raise PreTurnHold("fixed_verifier_tool_root_required")
            directory = root / "runs" / run_id
            if directory.exists():
                raise PreTurnHold("run_directory_exists_collect_before_work")
            if prepare_delivery is None:
                distribution, preparation = prepare_inputs(ledger, assignment, public, staged, release)
                prompt = p3_inputs.prompt(assignment)
            else:
                distribution, preparation, prompt = prepare_delivery(assignment, staged, release)
            broker = p3_run.broker_class("trial", "InputBroker")(staged, distribution)
            try:
                if method == "A0":
                    trial = TrialScope().trial(run_id, limits["memory_bytes"])
                else:
                    trial = SystemTrialScope.trial(run_id, limits["memory_bytes"])
                    broker = p3_run.broker_class("p4_verifiers", "P4VerificationBroker")(
                        broker, method, tool_root, trial=trial, limits={
                            "memory_bytes": limits["memory_bytes"], "wall_seconds": None, "cpu_seconds": None,
                        }, assignment=assignment, input_root=staged, run_directory=directory,
                    )
                    broker.preflight()
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                raise PreTurnHold(f"cgroup_or_verifier_preflight_{type(error).__name__}") from error
            if (trial.before["effective_memory_limit_bytes"] != limits["memory_bytes"]
                    or trial.before["effective_swap_limit_bytes"] != limits["swap_limit_bytes"]):
                raise PreTurnHold("effective_cgroup_limits_do_not_match")
            checkpoint = {"generation": GENERATION, "run_id": run_id, "assignment_id": assignment["assignment_id"],
                          "source": p3_inputs.case_for(public, assignment), "preparation": preparation,
                          "token_limit": None, "effective_limits": limits, "input_pins": binding["pins"][stage],
                          "skill_release": release_ref, "prompt_sha256": digest(prompt.encode()),
                          "scaffold_sha256": digest(Path(__file__).read_bytes()),
                          "transport_sha256": digest(Path(p3_rerun_launch.__file__).read_bytes()),
                          "cgroup_path": str(trial.path), "cgroup_before": trial.before, "boot_id": boot_id(),
                          "retry_of_run_id": ledger.retry_of(run_id)}

        def execute(run_id, assignment, directory):
            checkpoint["started_monotonic_seconds"] = time.monotonic()
            publish(directory / "run-checkpoint.json", checkpoint)
            publish(directory / "inputs.json", distribution)
            with (directory / "prompt.txt").open("x", encoding="utf-8") as output:
                output.write(prompt)
                output.flush()
                os.fsync(output.fileno())
            sync_directory(directory)

            def turn_request():
                publish(directory / "turn-request.json", {"generation": GENERATION, "run_id": run_id,
                        "assignment_id": assignment["assignment_id"], "requested_at_utc": utc_now()})

            marker = directory / "turn-request.json"
            try:
                model = scratch / "model"
                model.mkdir(mode=0o700)
                with isolated_environment(model) as (control, environment, prefix):
                    # The systemd scope helper restores the host HOME before dropping privileges.
                    # Reapply the dedicated model environment inside the trial cgroup.
                    variables = ("HOME", "CODEX_HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "PATH")
                    command = ("/usr/bin/env", *(f"{key}={environment[key]}" for key in variables),
                               *codex_command(prefix=prefix))

                    async def start_isolated(command, cwd):
                        return await asyncio.create_subprocess_exec(
                            *command, cwd=cwd, env=environment, stdin=asyncio.subprocess.PIPE,
                            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                            start_new_session=True, limit=2 * 1024 * 1024,
                        )

                    result = asyncio.run(p3_rerun_launch.run_session(
                        run_id=run_id, run_directory=directory, cwd=control, command=command, prompt=prompt,
                        broker=broker, cgroup=trial, expected_workspace_id=workspace, study_stage=stage,
                        phase=assignment["phase"], require_skill_first=assignment["skill_condition"] == "S1",
                        on_turn_request=turn_request, server_launcher=start_isolated,
                    ))
            except (OSError, RuntimeError, ValueError) as error:
                if not marker.is_file():
                    raise PreTurnHold(f"launch_failure_before_turn_{type(error).__name__}") from error
                result = p3_run.read_optional(directory / "codex-result.json")
                if not result:
                    result = recover_result(directory, f"launch_failure_{type(error).__name__}")
                    publish(directory / "codex-result.json", result)
            if not marker.is_file():
                raise PreTurnHold(result.get("stop_trigger") or "no_turn_request")
            if result["stop_reason"] == "LAUNCH_HELD":
                raise RuntimeError("a launch hold cannot contain a durable turn request")
            return finish_run(run_id, assignment, directory, checkpoint, result)

        try:
            status = backend.work_next(execute, before_claim=admit)
        except PreTurnHold as hold:
            return {"status": "worker_waiting", "reason": str(hold), "run_id": directory.name if directory else None}
        finally:
            if trial is not None:
                with suppress(FileNotFoundError):
                    trial.recover_after_exit()
                    trial.remove()
    return {"status": status.state, "result": status.result} if status else {"status": "no_accepted_job"}


def controller(root, backend, ledger, registration, public, binding, stage, action, release_path=None, approval=None):
    with p3_run.control_lock(root, "controller"):
        recover(root, backend, ledger, public, binding)
        quota, inspection = QuotaObservation("unknown"), None
        if action == "retry":
            with p3_run.control_lock(root, "worker", blocking=False) as inactive:
                if not inactive:
                    raise PreTurnHold("retry waits for the existing worker to finish")
                stage_admission(stage, registration, binding, ledger, release_path)
                return {"generation": GENERATION, "study_stage": stage, "status": "retry_reserved",
                        "run_id": ledger.reserve_retry(backend, stage, approval)}
        if action == "reconcile":
            try:
                stage_admission(stage, registration, binding, ledger, release_path)
                quota, inspection = preflight(root)
            except PreTurnHold as hold:
                inspection = {"quota_status": "held_preflight", "reason": str(hold)}
                publish(p3_run.observation_path(root / "operator/runner", "controller-hold"), inspection)
        rows = reconcile(ledger, backend, binding, stage, quota, new_start_limit=1)
    by_id = {row["assignment_id"]: row for row in rows}
    return {"generation": GENERATION, "study_stage": stage, "preflight": inspection, "assignments": [
        {"assignment_id": item["assignment_id"], "phase": item["phase"], "method": item["method"],
         "launch_rank": item["launch_rank"], **{key: by_id[item["assignment_id"]][key]
                                             for key in ("run_id", "state", "grading_state", "last_error")}}
        for item in binding["assignments"] if item["stage"] == stage
    ]}


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=("init", "preflight", "collect", "reconcile", "work", "retry"))
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--tool-root", type=Path)
    parser.add_argument("--skill-release", type=Path, help="Explicit path to the registered P3c skill release")
    parser.add_argument("--approval", type=Path, help="Independent section 14.4 retry decision")
    args = parser.parse_args()
    if (args.action == "retry") != (args.approval is not None) or (args.skill_release and args.stage != "P3c"):
        parser.error("--approval is required only for retry, and --skill-release is only for P3c")
    root = args.root.resolve()
    if root != ROOT:
        parser.error("the public runner requires the dedicated runs/p3-rerun-01 generation root")
    release_path = args.skill_release.resolve() if args.skill_release else None
    try:
        registration, public, binding = registered_plan()
        backend, ledger = open_state(root, binding, initialize=args.action == "init")
        if args.action == "preflight":
            with p3_run.control_lock(root, "controller"):
                output = preflight(root)[1]
        elif args.action == "work":
            with p3_run.control_lock(root, "worker", blocking=False) as inactive:
                if not inactive:
                    raise PreTurnHold("the existing generation worker is active")
                output = work(root, backend, ledger, registration, public, binding, args.stage, args.tool_root, release_path)
        else:
            operation = "collect" if args.action == "init" else args.action
            output = controller(root, backend, ledger, registration, public, binding, args.stage, operation,
                                release_path, args.approval)
    except PreTurnHold as hold:
        output = {"status": "held_preflight", "reason": str(hold)}
    except (BackendError, OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")
    if output.get("status") in ("worker_waiting", "held_preflight") and (root / "operator/runner").is_dir():
        publish(p3_run.observation_path(root / "operator/runner", "worker-hold"), output)
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
