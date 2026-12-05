"""Run and reconcile the frozen evaluation A preparation assignments on hx90."""

import argparse
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from uuid import uuid4

from . import p3_run, p4_inputs, p4_launch
from .app_usage import USAGE_UPDATED, UsageMonitor
from .codex_launch import CLI_VERSION, codex_command, codex_environment, utc_now, write_json
from .durable_backend import DurableBackend
from .p2_inputs import REPO
from .p2_resources import CGROUP_FS, SystemTrialScope, TrialCgroup, TrialScope
from .p3_inputs import digest, load
from .recovery import BackendError, Ledger, QuotaObservation, connect, reconcile


FROZEN_SHA256 = "6e03914026efee954eb9b36b34e5ce89b61980b0266577af5d7a94fdf02c8064"
AMENDMENT = "protocol/p3/main-stopping-amendment-03.json"
AMENDMENT_SHA256 = "8c1a8771cb983776dae64872d34edfb898f2951f9816ec564dfa11fb54176744"
LIMITS = {
    "token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
    "memory_bytes": 16 * 2**30, "swap_limit_bytes": 0,
}
MIN_QUOTA = 20
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")


def binding(manifest):
    amendment, sha = load(REPO / AMENDMENT)
    amendment_ref = {"path": AMENDMENT, "sha256": AMENDMENT_SHA256}
    if (sha != AMENDMENT_SHA256 or manifest["main_stopping_amendment"] != amendment_ref
            or amendment["phases"]["preparation"] != LIMITS
            or manifest["runtime_limits_by_phase"]["preparation"] != LIMITS
            or manifest["schedule"]["concurrency"] != 1
            or manifest["schedule"]["minimum_remaining_percent"] != MIN_QUOTA
            or manifest["execution_allowed"] is not False or manifest["distribution"] != "evaluator_only"):
        raise ValueError("frozen P4 stopping policy or execution boundary differs")
    return {
        "study_stage": "P4", "evaluation": "A", "stage": "E0", "phase": "preparation",
        "frozen_manifest_sha256": FROZEN_SHA256, "stopping_amendment": amendment_ref,
        "authorization": "User request to carry out the A/E0 scope documented in prompt.md",
        "authorization_prompt_sha256": digest((REPO / "prompt.md").read_bytes()),
        "effective_limits": LIMITS, "quota_minimum_remaining_percent": MIN_QUOTA,
        "concurrency": 1, "assignments": p4_inputs.validated_assignments(manifest),
    }


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def publish(path, record):
    """Publish an immutable JSON record and recover an interrupted atomic write."""
    if path.is_file():
        if load(path)[0] != record:
            raise ValueError(f"Conflicting P4 record: {path}")
        return
    path.with_suffix(path.suffix + ".tmp").unlink(missing_ok=True)
    write_json(path, record)
    sync_directory(path.parent)


class P4Backend(DurableBackend):
    def release_unissued_turn(self, run_id, directory, reason):
        """Keep the accepted job and UUID when no model request can have reached the provider."""
        if (directory / "turn-request.json").exists():
            raise BackendError("Cannot release a P4 job after an attempted turn request")
        if directory.exists():
            attempts = self.root / "operator" / "runner" / "pre-turn-attempts" / run_id
            attempts.mkdir(parents=True, exist_ok=True)
            publish(directory / "pre-turn-hold.json", {"run_id": run_id, "reason": reason})
            destination = attempts / uuid4().hex
            directory.rename(destination)
            sync_directory(attempts)
            sync_directory(directory.parent)
        with closing(self._connect()) as db, db:
            changed = db.execute("""
                UPDATE jobs SET state = 'accepted', starts = 0, started_at = NULL
                WHERE run_id = ? AND state = 'running'
            """, (run_id,)).rowcount
            if changed != 1:
                raise BackendError("The P4 pre-turn job is no longer claimed")

    def _execute(self, row, execute):
        try:
            return super()._execute(row, execute)
        except PreTurnHold as held:
            run_id = row["run_id"]
            self.release_unissued_turn(run_id, self.root / "runs" / run_id, str(held))
            raise


class PreTurnHold(RuntimeError):
    pass


class P4Ledger(Ledger):
    def __init__(self, directory):
        super().__init__(directory)
        with closing(connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS p4_retries (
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
            row = db.execute("SELECT old_run_id FROM p4_retries WHERE new_run_id = ?", (run_id,)).fetchone()
        return row["old_run_id"] if row is not None else None

    def reserve_retry(self, backend, approval_path):
        approval_bytes = approval_path.read_bytes()
        approval = json.loads(approval_bytes)
        run_id = approval["run_id"]
        if (approval.get("verified_infrastructure_interruption") is not True
                or approval.get("prevented_interpretable_run") is not True
                or approval.get("valid_submission") is not False
                or not isinstance(approval.get("reason"), str) or not approval["reason"].strip()
                or not isinstance(approval.get("evidence"), list) or not approval["evidence"]):
            raise ValueError("P4 retry requires a documented §14.4 infrastructure decision")
        with closing(connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT * FROM runs WHERE run_id = ? AND stage = 'E0'", (run_id,)).fetchone()
            previous = db.execute("SELECT * FROM p4_retries WHERE old_run_id = ?", (run_id,)).fetchone()
            if previous is not None:
                if previous["approval_sha256"] != digest(approval_bytes):
                    raise ValueError("Different retry approval already recorded for this P4 run")
                return previous["new_run_id"]
            if current is None or current["state"] != "finished":
                raise ValueError("Only the current terminal P4 run can be retried")
            status = backend.lookup(run_id)
            if status is None or status.state != "finished" or status.result != json.loads(current["result_json"]):
                raise ValueError("P4 original job and terminal ledger record disagree")
            if (status.result["stop_reason"] != "INFRASTRUCTURE_ERROR"
                    or approval.get("record_sha256") != status.result.get("record_sha256")):
                raise ValueError("P4 retry approval does not match the original infrastructure stop")
            directory = self.directory / run_id
            if digest((directory / "record.json").read_bytes()) != approval["record_sha256"]:
                raise ValueError("P4 retry original record SHA-256 does not verify")
            for evidence in approval["evidence"]:
                relative = Path(evidence["path"])
                path = directory / relative
                if (relative.is_absolute() or ".." in relative.parts or not path.is_file()
                        or path.resolve() != path or digest(path.read_bytes()) != evidence["sha256"]):
                    raise ValueError("P4 retry evidence SHA-256 does not verify")
            new_run_id = str(uuid4())
            db.execute("INSERT INTO p4_retries VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)", (
                run_id, new_run_id, current["assignment_id"], json.dumps(dict(current), ensure_ascii=False),
                digest(approval_bytes), approval_bytes.decode(),
            ))
            db.execute("""
                UPDATE runs SET run_id = ?, reserved_at = CURRENT_TIMESTAMP, state = 'reserved',
                    last_error = NULL, result_json = NULL, grading_state = NULL, asset_checks_json = NULL
                WHERE run_id = ?
            """, (new_run_id, run_id))
            return new_run_id


def boot_id():
    return BOOT_ID.read_text().strip()


def recovered_sample(checkpoint, directory):
    """Inspect a surviving trial cgroup before using a persisted partial sample."""
    sample = p3_run.read_optional(directory / "cgroup-post-exit.json")
    if sample:
        return sample, "after_exit", None
    name = checkpoint.get("cgroup_path")
    if name and checkpoint.get("boot_id") == boot_id():
        path = Path(name)
        if path == CGROUP_FS or not path.is_relative_to(CGROUP_FS) or path.resolve() != path:
            raise ValueError("Invalid P4 cgroup checkpoint path")
        try:
            sample = TrialCgroup.snapshot(SimpleNamespace(path=path))
        except (OSError, ValueError, KeyError):
            # Admission on the same boot can outlive the cgroup if systemd reaped it.
            if (path / "cgroup.events").is_file():
                population = (path / "cgroup.events").read_text().splitlines()
                if "populated 1" in population:
                    return {"populated": True}, "live_cgroup", None
        else:
            return sample, "recovered_live_cgroup" if sample["populated"] else "recovered_after_exit", time.monotonic()
    last = p3_run.read_optional(directory / "resources.last.json")
    if isinstance(last.get("sample"), dict):
        return last["sample"], "last_sample", last.get("monotonic_seconds")
    return None, "unavailable", None


def resource_record(directory, checkpoint, result, *, after_exit=None):
    before = p3_run.read_optional(directory / "cgroup-before.json") or checkpoint.get("cgroup_before", {})
    if after_exit is None:
        sample, coverage, observed = recovered_sample(checkpoint, directory)
    else:
        sample, coverage, observed = after_exit, "after_exit", time.monotonic()
    sample = sample or {}
    counters = sample.get("memory_events", {})
    baseline = before.get("memory_events", {})
    events = {key: value - baseline[key] for key, value in counters.items() if key in baseline}
    start_cpu, end_cpu = before.get("cpu_usage_usec"), sample.get("cpu_usage_usec")
    cpu = (end_cpu - start_cpu) / 1_000_000 if start_cpu is not None and end_cpu is not None else None
    started = checkpoint.get("started_monotonic_seconds")
    usage = result.get("usage", {})
    elapsed = usage.get("elapsed_seconds")
    elapsed_coverage = "through_exit" if elapsed is not None else "unavailable"
    if elapsed is None and observed is not None and started is not None and observed >= started:
        elapsed, elapsed_coverage = observed - started, "through_last_sample" if coverage == "last_sample" else "through_recovery"
    return {
        "limits": LIMITS, "before": before or None, "after_exit": sample if coverage.endswith("after_exit") else None,
        "sample": sample or None, "sample_coverage": coverage, "memory_event_deltas": events or None,
        "elapsed_seconds": elapsed, "elapsed_coverage": elapsed_coverage,
        "trial_cpu_seconds": cpu, "peak_memory_bytes": sample.get("peak_memory_bytes"),
        "effective_memory_limit_bytes": before.get("effective_memory_limit_bytes"),
        "effective_swap_limit_bytes": before.get("effective_swap_limit_bytes"),
    }


def tool_cpu_from_journal(directory):
    total = 0.0
    observed = False
    for row in p3_run.journal(directory / "operations.jsonl"):
        cpu = row.get("tool_cpu_seconds")
        if cpu is not None:
            total += cpu
            observed = True
        cpu = row.get("verification_tool_cpu_seconds")
        if cpu is None:
            cpu = row.get("verification_last_observed_tool_cpu_seconds")
        if cpu is not None:
            total += cpu
            observed = True
    return total if observed else None


def interrupted_result(directory, reason):
    result = p3_run.interrupted_result(directory, reason)
    thread_id = result.get("thread_id")
    if thread_id and not result.get("turn_id"):
        events = p3_run.journal(directory / "usage.raw.jsonl")
        turn_ids = {
            event["params"].get("turnId") for event in events
            if event.get("method") == USAGE_UPDATED and isinstance(event.get("params"), dict)
            and event["params"].get("threadId") == thread_id
            and isinstance(event["params"].get("turnId"), str) and event["params"]["turnId"]
        }
        if len(turn_ids) == 1:
            monitor = UsageMonitor(thread_id)
            monitor.start_turn(turn_ids.pop())
            for event in events:
                monitor.observe(event)
            result["usage"] = monitor.report() | {
                "turn_id": None, "provider_raw_records": "usage.raw.jsonl",
                "total_missing_reason": "turn_start_response_missing_after_worker_interruption",
            }
    return result


def terminal_record(run_id, assignment, directory, checkpoint, result, resources):
    submission = p3_run.final_submission(directory)
    final_path = None
    calls = p3_run.verification_records(directory)
    completed_call_ids = {call.get("model_asset_id") for _, call, _ in calls}
    interrupted_calls = []
    interrupted_cpu = []
    for archive in sorted((directory / "verification-inputs").glob("*/input.json")):
        if archive.parent.name not in completed_call_ids:
            sample_path = archive.with_name("resource-sample.json")
            sample = p3_run.read_optional(sample_path)
            call = {"path": str(archive.relative_to(directory)), "sha256": digest(archive.read_bytes())}
            if sample:
                call.update(
                    resource_sample_file=str(sample_path.relative_to(directory)),
                    resource_sample_sha256=digest(sample_path.read_bytes()),
                    memory_peak_coverage=sample.get("memory_peak_coverage", "missing"),
                )
                cpu = sample.get("tool_cpu_seconds")
                if cpu is None:
                    cpu = sample.get("last_observed_tool_cpu_seconds")
                if cpu is not None:
                    interrupted_cpu.append(cpu)
            else:
                call.update(memory_peak_coverage="missing", missing_reason="no_verifier_observation_record")
            interrupted_calls.append(call)
    fields = p3_run.submission_fields(directory, submission)
    preparation = fields.get("preparation")
    if isinstance(preparation, dict):
        fields = preparation
    assets = p3_run.assets_for_handoff(directory, submission, fields, calls)
    if p3_run.found_asset(directory, submission) is not None:
        final_path = f"assets/{submission['path']}"
    asset_path = directory / "assets-manifest.json"
    publish(asset_path, {"run_id": run_id, "assignment_id": assignment["assignment_id"], "files": assets})

    distribution_path = directory / "inputs.json"
    distribution = p3_run.read_optional(distribution_path)
    operations = p3_run.journal(directory / "operations.jsonl")
    skill = distribution.get("skill") or {}
    actual = next((row["skill_read"] for row in operations if row.get("skill_read")), {})
    matched = bool(actual and actual.get("sha256") == skill.get("content_sha256"))
    skill_first = bool(matched and operations and operations[0]["operation"] == "read_skill")
    source = checkpoint.get("source", {})
    tool_cpu = tool_cpu_from_journal(directory)
    usage = {
        "provider_raw_records": None, "total_tokens": None, "final_usage_evidence": None,
        "total_missing_reason": "no_usable_usage_observed", "last_observed_tokens": None,
        "last_observed_usage": None, "tokens_at_stop_request": None, "observed_token_overrun": None,
        "tool_cpu_seconds": tool_cpu, "tool_cpu_coverage": "operation_journal_partial" if tool_cpu is not None else "unavailable",
        **result.get("usage", {}),
        "token_limit": None, "tool_cpu_limit_seconds": None,
        "elapsed_seconds": resources["elapsed_seconds"], "elapsed_coverage": resources["elapsed_coverage"],
        "trial_cpu_seconds": resources["trial_cpu_seconds"], "trial_cpu_coverage": resources["sample_coverage"],
        "memory_limit_method": "cgroup_v2", "memory_limit_bytes": resources["effective_memory_limit_bytes"],
        "swap_limit_bytes": resources["effective_swap_limit_bytes"], "peak_memory_bytes": resources["peak_memory_bytes"],
        "trial_peak_coverage": resources["sample_coverage"], "memory_event_deltas": resources["memory_event_deltas"],
        "plan_usage_observations_file": "quota-before-turn.json" if (directory / "quota-before-turn.json").is_file() else None,
    }
    usage["last_observed_missing_reason"] = (
        usage.get("total_missing_reason") or "no_usable_usage_observed"
    ) if usage["last_observed_tokens"] is None else None
    if interrupted_cpu:
        usage["tool_cpu_seconds"] = (usage.get("tool_cpu_seconds") or 0) + sum(interrupted_cpu)
        usage["interrupted_verifier_cpu_observations"] = len(interrupted_cpu)
    result_fields = {
        "agent_conclusion": fields.get("conclusion"), "evidence_kind": fields.get("evidence_kind"),
        "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger"),
        "findings_file": final_path, "final_submission_file": final_path,
        "final_submission_sha256": submission["sha256"] if final_path else None,
        "submission_history": "submissions.jsonl" if (directory / "submissions.jsonl").is_file() else None,
    }
    record = {
        **assignment, "study_stage": "P4", "evaluation_group": "A", "protocol_version": "1.7",
        "run_id": run_id, "run_state": "finished", "retry_of_run_id": checkpoint.get("retry_of_run_id"),
        "condition": f"{assignment['method']}-{assignment['skill_condition']}",
        "implementation_series_id": None, "family_id": None, "preparation_trial_id": None,
        "pre_change_analysis_run_id": None, "frozen_manifest_sha256": FROZEN_SHA256,
        "effective_limits": LIMITS, "stopping_amendment_sha256": AMENDMENT_SHA256,
        "source_commit": source.get("source_commit"), "source_language": "C" if source else None,
        "source_sha256": source.get("snapshot_sha256"), "baseline_sha256": distribution.get("baseline_sha256"),
        "property_id": source.get("property_id"), "reference_memory_model": source.get("reference_model"),
        "parameters": source.get("parameters", {}), "bounds": source.get("bounds", {}),
        "assumptions": source.get("assumptions", []),
        "distribution_file": distribution_path.name if distribution else None,
        "distribution_sha256": digest(distribution_path.read_bytes()) if distribution else None,
        "agent": {
            **{key: result.get(key) for key in ("model_id", "settings", "cli_version", "auth_mode", "model_provider", "thread_id", "turn_id")},
            "prompt_sha256": checkpoint.get("prompt_sha256"), "scaffold_commit": checkpoint.get("scaffold_commit"),
                       "concurrency_limit": 1,
        },
        "skill": {
            "version": skill.get("version"), "content_sha256": skill.get("content_sha256"),
            "reference_hashes": skill.get("reference_hashes", {}),
            "activation_mode": "explicit" if assignment["skill_condition"] == "S1" else "absent",
            "loaded_at": actual.get("read_at") if matched else None, "read_sha256": actual.get("sha256"),
            "read_first": skill_first, "read_status": ("matched" if matched else "mismatch" if actual else
                        "not_read" if assignment["skill_condition"] == "S1" else "absent"),
            "access_log": "operations.jsonl" if (directory / "operations.jsonl").is_file() else None,
            "read_tokens": actual.get("token_count"), "estimated_read_tokens": actual.get("estimated_token_count"),
            "read_token_method": actual.get("token_count_method"), "read_bytes": actual.get("bytes"),
            "read_observation_scope": actual.get("observation_scope"),
            "used_reference_paths": sorted({entry["input_path"] for entry in operations
                if entry.get("input_path") in skill.get("reference_hashes", {})}),
            "development_evidence_manifest": skill.get("development_evidence_manifest"),
        },
        "verification": {
            "tool_versions": {key: value for _, call, _ in calls for key, value in call.get("pinned_tool_sha256", {}).items()},
            "exploration_calls_log": "operations.jsonl" if calls else None,
            "calls": [{"path": path.name, "sha256": sha} for path, _, sha in calls],
            "interrupted_calls": interrupted_calls,
            "input_route": calls[-1][1].get("input_route") if calls else "static" if assignment["method"] == "A0" else None,
            "covers_reference": "unknown" if calls else None, "allowed_by_reference": "unknown" if calls else None,
            "coverage_evidence": None, "admissibility_evidence": None, "reference_scope_verified": None,
            "exploration_outcome": "neither" if calls else "not_started",
            "tool_exploration_completed": False if calls else None, "mapping_file": None, "artifact_sha256": None,
        },
        "usage": usage, "result": result_fields, "resources_file": "resources.json",
        "assets_manifest_file": asset_path.name, "assets_manifest_sha256": digest(asset_path.read_bytes()),
        "evaluation": {"artifact_accepted": None, "confirmed_target_bug": None, "false_positive_count": None,
                       "incorrect_safe_claim": None, "adjudication_record": None},
    }
    record_path = directory / "record.json"
    publish(record_path, record)
    return {**result, "usage": usage, "assets": assets, "final_submission_file": final_path,
            "record_sha256": digest(record_path.read_bytes())}


def finish_run(run_id, assignment, directory, checkpoint, result, *, after_exit=None):
    resources_path = directory / "resources.json"
    resources = p3_run.read_optional(resources_path)
    if not resources:
        resources = resource_record(directory, checkpoint, result, after_exit=after_exit)
        publish(resources_path, resources)
    counters = resources.get("memory_event_deltas") or {}
    if (result["stop_reason"] == "INFRASTRUCTURE_ERROR" and counters.get("oom", 0) > 0
            and any(counters.get(key, 0) > 0 for key in ("oom_kill", "oom_group_kill"))):
        result = {**result, "stop_reason": "OOM", "stop_trigger": "cgroup_memory_events"}
    return terminal_record(run_id, assignment, directory, checkpoint, result, resources)


def recover(root, backend, ledger):
    with p3_run.control_lock(root, "worker", blocking=False) as inactive:
        if not inactive:
            return
        for row in ledger.stage_records("E0"):
            if row["state"] == "finished":
                continue
            run_id = row["run_id"]
            try:
                status = backend.lookup(run_id)
            except BackendError:
                continue
            directory = root / "runs" / run_id
            if status is not None and status.state == "accepted" and row["state"] == "running":
                if (directory / "turn-request.json").is_file():
                    raise BackendError("Accepted P4 job has a durable turn request")
                with closing(connect(ledger.path)) as db, db:
                    db.execute("UPDATE runs SET state = 'accepted' WHERE run_id = ? AND state = 'running'", (run_id,))
            if status is None or status.state != "running":
                continue
            checkpoint = p3_run.read_optional(directory / "run-checkpoint.json")
            sample, coverage, observed = recovered_sample(checkpoint, directory)
            if coverage in ("live_cgroup", "recovered_live_cgroup") and sample.get("populated"):
                if coverage == "recovered_live_cgroup":
                    recovery_sample = directory / "resources.last.json"
                    recovery_sample.with_suffix(".json.tmp").unlink(missing_ok=True)
                    write_json(recovery_sample, {"monotonic_seconds": observed, "sample": sample,
                                                 "observer": "controller_recovery"})
                continue
            if not (directory / "turn-request.json").is_file():
                hold = p3_run.read_optional(directory / "pre-turn-hold.json")
                backend.release_unissued_turn(run_id, directory, hold.get("reason", "worker_interrupted_before_turn_request"))
                continue
            result_path = directory / "codex-result.json"
            result = p3_run.read_optional(result_path)
            if not result:
                result = interrupted_result(directory, "worker_interrupted_after_turn_request")
                stop = p3_run.read_optional(directory / "operator-stop.json")
                if stop.get("run_id") == run_id and stop.get("reason") == "user_requested_P4_stop":
                    result.update(stop_reason="OPERATOR_STOP", stop_trigger=stop["reason"],
                                  operator_stop_evidence="operator-stop.json")
                publish(result_path, result)
            assignment = json.loads(row["assignment_json"])
            backend.finish(run_id, finish_run(run_id, assignment, directory, checkpoint, result))


def require_live_host():
    if socket.gethostname().split(".", 1)[0] != "hx90":
        raise PreTurnHold("P4 live preflight and launch require hx90")
    try:
        version = subprocess.run(
            ["codex", "--version"], env=codex_environment(), capture_output=True, text=True, check=True, timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise PreTurnHold("could not verify fixed Codex CLI") from error
    if version != f"codex-cli {CLI_VERSION}":
        raise PreTurnHold(f"P4 requires Codex CLI {CLI_VERSION}")


def expected_workspace(root):
    workspace = os.environ.get("WMV_P2_WORKSPACE_ID")
    if not workspace:
        raise PreTurnHold("designated_pro_workspace_unset")
    workspace_binding = p3_run.read_optional(root / "operator" / "runner" / "workspace-binding.json")
    if workspace_binding and workspace_binding.get("workspace_sha256") != digest(workspace.encode()):
        raise PreTurnHold("designated_pro_workspace_binding_changed")
    return workspace


def preflight(root):
    require_live_host()
    workspace = expected_workspace(root)
    operator = root / "operator" / "runner"
    workspace_path = p3_run.observation_path(operator, "workspace")
    quota_path = p3_run.observation_path(operator, "quota")
    workspace_record = asyncio.run(p4_launch.check_pro_workspace(workspace))
    publish(workspace_path, workspace_record)
    quota = asyncio.run(p4_launch.observe_pro_quota(quota_path))
    matched = (workspace_record["workspace_match_status"] == "matched"
               and workspace_record.get("effective_config_checked") is True
               and workspace_record.get("plan_type") == "pro")
    if matched:
        publish(operator / "workspace-binding.json", {"workspace_sha256": digest(workspace.encode())})
    return quota if matched else QuotaObservation("unknown"), {
        "workspace": str(workspace_path.relative_to(root)), "quota_observation": str(quota_path.relative_to(root)),
        "workspace_match_status": workspace_record["workspace_match_status"],
        "quota_status": quota.status if matched else "held_workspace", "resets_at": quota.resets_at,
    }


def work(root, backend, ledger, manifest, tool_root):
    require_live_host()
    workspace = expected_workspace(root)
    trial = None
    directory = None
    with TemporaryDirectory(prefix="wmv-p4-e0-") as scratch_name:
        scratch = Path(scratch_name)
        cwd = scratch / "control"
        cwd.mkdir()
        staged = scratch / "input"
        broker = distribution = checkpoint = prompt = None

        def admit(run_id, assignment):
            nonlocal trial, broker, distribution, checkpoint, directory, prompt
            row = next((row for row in ledger.stage_records("E0") if row["run_id"] == run_id), None)
            if row is None or json.loads(row["assignment_json"]) != assignment:
                raise BackendError("P4 job does not match the reserved assignment")
            method = assignment["method"]
            if method != "A0" and tool_root is None:
                raise PreTurnHold("fixed_verifier_tool_root_required")
            directory = root / "runs" / run_id
            if directory.exists():
                raise PreTurnHold("run_directory_exists_collect_before_work")
            distribution = p4_inputs.stage(manifest, assignment, staged)
            broker = p4_inputs.input_broker(p3_run.broker_class("trial", "InputBroker"), staged, distribution)
            prompt = p4_inputs.prompt(assignment)
            source = load(staged / "inputs" / "baseline" / assignment["case_id"] / "case.json")[0]
            try:
                if method == "A0":
                    trial = TrialScope().trial(run_id, LIMITS["memory_bytes"])
                else:
                    trial = SystemTrialScope.trial(run_id, LIMITS["memory_bytes"])
                    broker = p3_run.broker_class("p4_verifiers", "P4VerificationBroker")(
                        broker, method, tool_root, trial=trial, limits={
                            "memory_bytes": LIMITS["memory_bytes"], "wall_seconds": None, "cpu_seconds": None,
                        }, assignment=assignment, input_root=staged, run_directory=directory,
                    )
                    broker.preflight()
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                raise PreTurnHold(f"cgroup_or_verifier_preflight: {error}") from error
            if (trial.before["effective_memory_limit_bytes"] != LIMITS["memory_bytes"]
                    or trial.before["effective_swap_limit_bytes"] != 0):
                raise PreTurnHold("effective_cgroup_limits_do_not_match")
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True, timeout=10,
            ).stdout.strip()
            checkpoint = {
                "source": source, "token_limit": None, "prompt_sha256": digest(prompt.encode()),
                "scaffold_commit": commit, "scaffold_sha256": digest(Path(__file__).read_bytes()),
                "cgroup_path": str(trial.path), "cgroup_before": trial.before, "boot_id": boot_id(),
                "retry_of_run_id": ledger.retry_of(run_id),
            }

        def execute(run_id, assignment, directory):
            checkpoint["started_monotonic_seconds"] = time.monotonic()
            publish(directory / "run-checkpoint.json", checkpoint)
            publish(directory / "inputs.json", distribution)
            (directory / "prompt.txt").write_text(prompt, encoding="utf-8")

            def turn_request():
                publish(directory / "turn-request.json", {"run_id": run_id, "requested_at_utc": utc_now()})

            try:
                result = asyncio.run(p4_launch.run_session(
                    run_id=run_id, run_directory=directory, cwd=cwd, command=codex_command(),
                    prompt=prompt, broker=broker, cgroup=trial, token_limit=None, elapsed_limit_seconds=None,
                    tool_cpu_limit_seconds=None, expected_workspace_id=workspace, study_stage="P4",
                    require_skill_first=assignment["skill_condition"] == "S1", on_turn_request=turn_request,
                ))
            except (OSError, RuntimeError) as error:
                if not (directory / "turn-request.json").is_file():
                    raise PreTurnHold(f"launch_failure_before_turn_{type(error).__name__}") from error
                result = interrupted_result(directory, f"launch_failure_{type(error).__name__}")
                publish(directory / "codex-result.json", result)
            if result["stop_reason"] == "LAUNCH_HELD" or not (directory / "turn-request.json").is_file():
                raise PreTurnHold(result.get("stop_trigger") or "no_turn_request")
            after_exit = trial.recover_after_exit()
            return finish_run(run_id, assignment, directory, checkpoint, result, after_exit=after_exit)

        try:
            status = backend.work_next(execute, before_claim=admit)
        except PreTurnHold as hold:
            evidence = {"status": "worker_waiting", "reason": str(hold), "run_id": directory.name if directory else None}
            publish(p3_run.observation_path(root / "operator" / "runner", "worker-hold"), evidence)
            return evidence
        finally:
            if trial is not None:
                trial.recover_after_exit()
                trial.remove()
    return {"status": status.state, "result": status.result} if status else {"status": "no_accepted_job"}


def controller(root, backend, ledger, operation_binding, action):
    quota, inspection = QuotaObservation("unknown"), None
    with p3_run.control_lock(root, "controller"):
        recover(root, backend, ledger)
        if action == "reconcile":
            try:
                quota, inspection = preflight(root)
            except PreTurnHold as hold:
                inspection = {"quota_status": "held_preflight", "reason": str(hold)}
                publish(p3_run.observation_path(root / "operator" / "runner", "controller-hold"), inspection)
        rows = reconcile(ledger, backend, operation_binding, "E0", quota, new_start_limit=1)
    by_id = {row["assignment_id"]: row for row in rows}
    return {"preflight": inspection, "assignments": [
        {"assignment_id": item["assignment_id"], "launch_rank": item["launch_rank"],
         **{key: by_id[item["assignment_id"]][key] for key in ("run_id", "state", "grading_state", "last_error")}}
        for item in operation_binding["assignments"]
    ]}


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=("init", "preflight", "collect", "reconcile", "work", "retry"))
    parser.add_argument("--tool-root", type=Path)
    parser.add_argument("--approval", type=Path, help="Evaluator's verified infrastructure retry decision")
    args = parser.parse_args()
    if (args.action == "retry") != (args.approval is not None):
        parser.error("--approval must be supplied only with retry")
    root = args.root.resolve()
    manifest = p4_inputs.load_frozen()
    operation_binding = binding(manifest)
    binding_path = root / "binding.json"
    if args.action == "init":
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        (root / "operator" / "runner").mkdir(mode=0o700, parents=True, exist_ok=True)
        with p3_run.control_lock(root, "initialization"):
            if binding_path.exists() and (
                not (root / P4Backend.database).is_file() or not (root / "runs" / "ledger.sqlite3").is_file()
            ):
                parser.error("P4 binding exists but its original ledger or job store is missing")
            backend = P4Backend(root) if (root / P4Backend.database).exists() else P4Backend.create(root)
            ledger = P4Ledger(root / "runs")
            ledger.bind(operation_binding, backend.identity)
            publish(binding_path, operation_binding)
    else:
        if not binding_path.is_file() or load(binding_path)[0] != operation_binding:
            parser.error("initialize the P4 root or reconcile its operational binding")
        if not (root / "runs" / "ledger.sqlite3").is_file():
            parser.error("P4 binding exists but its original ledger is missing")
        backend = P4Backend(root)
        ledger = P4Ledger(root / "runs")
        ledger.bind(operation_binding, backend.identity)

    if args.action == "preflight":
        with p3_run.control_lock(root, "controller"):
            try:
                output = preflight(root)[1]
            except PreTurnHold as hold:
                output = {"quota_status": "held_preflight", "reason": str(hold)}
    elif args.action == "work":
        with p3_run.control_lock(root, "worker"):
            try:
                output = work(root, backend, ledger, manifest, args.tool_root)
            except PreTurnHold as hold:
                output = {"status": "worker_waiting", "reason": str(hold)}
                publish(p3_run.observation_path(root / "operator" / "runner", "worker-hold"), output)
    elif args.action == "retry":
        with p3_run.control_lock(root, "controller"):
            if root == (REPO / "runs/p4").resolve() and (REPO / "adjudication/p4/p5-handoff.json").exists():
                parser.error("P4 retries close when the P5 handoff is published")
            output = {"status": "retry_reserved", "run_id": ledger.reserve_retry(backend, args.approval)}
    else:
        output = controller(root, backend, ledger, operation_binding, "collect" if args.action == "init" else args.action)
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
