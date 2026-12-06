"""P4 admission and live resource evidence for the fixed App Server transport."""

import asyncio
import json
import tempfile
import time
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from types import SimpleNamespace

from environment.read_codex_quota import stop

from .codex_launch import (
    MODEL, RunEvidence, ServerError, Session, _workspace_match, assess_quota,
    codex_command, codex_environment, observe, utc_now, write_json,
)
from .recovery import QuotaObservation


def quota_evidence(raw):
    """Keep official window observations, including model-specific bucket metadata."""
    default = raw.get("rateLimits") or {}
    buckets = dict(raw.get("rateLimitsByLimitId") or {})
    if default.get("limitId"):
        buckets.setdefault(default["limitId"], default)
    recorded = {}
    for bucket, snapshot in buckets.items():
        if not isinstance(bucket, str) or not isinstance(snapshot, Mapping):
            raise ValueError("invalid quota bucket")
        entry = {field: snapshot.get(field) for field in ("limitId", "limitName", "normalModelSlug",
                 "planType", "rateLimitReachedType", "spendControlReached")}
        for name in ("primary", "secondary"):
            window = snapshot.get(name)
            if window is not None and not isinstance(window, Mapping):
                raise ValueError("invalid quota window")
            entry[name] = ({field: window.get(field) for field in ("usedPercent", "windowDurationMins", "resetsAt")}
                           if window is not None else None)
        recorded[bucket] = entry
    return {
        "observed_at_utc": utc_now(),
        "auth_mode": "chatgpt",
        "model_provider": "openai",
        "rate_limits": recorded,
    }


def save_quota(path, observation):
    buckets = observation.get("rate_limits", {})
    status = assess_quota(observation)
    if (buckets.get("codex") or {}).get("planType") != "pro":
        status = QuotaObservation("unknown")
    elif status.status == "available" and any(
        snapshot.get("spendControlReached") is True for name, snapshot in buckets.items()
        if name == "codex" or MODEL in name or snapshot.get("normalModelSlug") == MODEL
    ):
        status = QuotaObservation("insufficient", status.resets_at)
    windows = []
    for name, snapshot in buckets.items():
        for window_name in ("primary", "secondary"):
            window = snapshot.get(window_name)
            if window and type(window.get("usedPercent")) in (int, float):
                used = window["usedPercent"]
                if 0 <= used <= 100:
                    windows.append({"bucket": name, "window": window_name, "remaining_percent": 100 - used,
                                    "resets_at_unix": window.get("resetsAt")})
    write_json(path, observation | {"status": status.status, "resets_at_utc": status.resets_at,
                                   "minimum_remaining_percent": 20, "windows": windows})
    return status


async def observe_pro_quota(path):
    try:
        observation = await observe()
    except (OSError, RuntimeError, TimeoutError, ValueError, TypeError, AttributeError):
        observation = {"observed_at_utc": utc_now(), "observation_error": "quota_read_failed"}
    return save_quota(path, observation)


async def check_pro_workspace(expected_workspace_id):
    """Check the selected workspace and plan without issuing a model turn."""
    evidence = SimpleNamespace(identity={"study_stage": "P4"}, checkpoint=lambda: None)
    with tempfile.TemporaryDirectory(prefix="wmv-p4-account-") as cwd:
        try:
            proc = await start_server(codex_command(), cwd)
            try:
                session = P4Session(proc, evidence, SimpleNamespace(operations=()), token_limit=None,
                                    deadline=None, resource_stop=lambda: None, shutdown_seconds=3,
                                    drain_seconds=0.25, expected_workspace_id=expected_workspace_id)
                await session.initialize(cwd)
            finally:
                await stop(proc)
        except (EOFError, OSError, ServerError, TimeoutError, TypeError, ValueError, KeyError):
            evidence.identity.setdefault("workspace_match_status",
                                         _workspace_match(expected_workspace_id)["workspace_match_status"])
            evidence.identity["effective_config_checked"] = False
    return dict(evidence.identity)


async def start_server(command, cwd):
    return await asyncio.create_subprocess_exec(
        *command, cwd=cwd, env=codex_environment(), stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True, limit=2 * 1024 * 1024,
    )


class P4Session(Session):
    def __init__(self, *args, require_skill_first=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.skill_read_status = "pending" if require_skill_first else "not_applicable"
        self.operation_count = 0
        self.last_snapshot = float("-inf")

    async def initialize(self, cwd):
        await super().initialize(cwd)
        if self.evidence.identity.get("plan_type") != "pro":
            raise ServerError("the registered ChatGPT Pro plan was not confirmed")

    async def admit_turn(self):
        try:
            observation = quota_evidence(await self.request("account/rateLimits/read"))
        except (EOFError, OSError, ServerError, TimeoutError, ValueError, TypeError, AttributeError):
            observation = {"observed_at_utc": utc_now(), "observation_error": "quota_read_failed"}
        quota = save_quota(self.evidence.directory / "quota-before-turn.json", observation)
        if quota.status != "available":
            self.stop_reason, self.stop_trigger = "LAUNCH_HELD", f"quota_{quota.status}"

    async def operation(self, message):
        params = message.get("params") or {}
        tool = params.get("tool")
        belongs_to_turn = (message.get("method") == "item/tool/call"
                           and params.get("threadId") == self.thread_id
                           and params.get("turnId") == self.turn_id)
        awaiting_skill = self.skill_read_status in ("pending", "failed_or_late")
        if belongs_to_turn and awaiting_skill and tool != "read_skill":
            message = message | {"params": params | {"namespace": "p4_skill_not_read"}}
        await super().operation(message)
        if belongs_to_turn and awaiting_skill:
            operation = self.calls.get(params.get("callId")) if isinstance(params.get("callId"), str) else None
            if tool == "read_skill" and operation and operation[0][0] == "read_skill":
                self.skill_read_status = "first" if self.operation_count == 0 else "late"
            else:
                self.skill_read_status = "failed_or_late"
            self.evidence.event("skill_admission", status=self.skill_read_status)
        if belongs_to_turn:
            self.operation_count += 1

    async def handle(self, message):
        await super().handle(message)
        params = message.get("params") or {}
        if message.get("method") == "turn/completed" and self.terminal_at is not None:
            turn = params.get("turn") or {}
            if params.get("threadId") == self.thread_id and turn.get("id") == self.turn_id:
                error = (turn.get("error") or {}).get("codexErrorInfo")
                if error == "contextWindowExceeded" and self.stop_reason is None:
                    self.stop_reason, self.stop_trigger = "CONTEXT_LIMIT_REACHED", "codex_context_window_exceeded"

    def sample_trial(self):
        now = time.monotonic()
        if self.cgroup is not None and now - self.last_snapshot >= 1:
            self.last_snapshot = now
            try:
                sample = self.cgroup.snapshot()
            except OSError:
                return
            write_json(self.evidence.directory / "resources.last.json",
                       {"monotonic_seconds": now, "sample": sample})

    def result(self, started):
        result = super().result(started)
        usage = result["usage"]
        operations = self.evidence.directory / "operations.jsonl"
        calls = [json.loads(line) for line in operations.read_text().splitlines()]
        measured = [call for call in calls if "verification_evidence" in call]
        usage["tool_cpu_coverage"] = {
            "dispatch": "completed_broker_operations_only",
            "excluded_subprocesses": ["pdftotext_and_host_orchestration_children"],
            "verifier_complete": sum(call["verification_tool_cpu_seconds"] is not None for call in measured),
            "verifier_partial": sum(call["verification_tool_cpu_seconds"] is None
                                    and call["verification_last_observed_tool_cpu_seconds"] is not None
                                    for call in measured),
            "verifier_missing": sum(call["verification_tool_cpu_seconds"] is None
                                    and call["verification_last_observed_tool_cpu_seconds"] is None
                                    for call in measured),
        }
        usage["skill_read_status"] = self.skill_read_status
        usage["elapsed_seconds_coverage"] = "monotonic_session_start_to_process_exit"
        return result


async def run_session(*, run_id, run_directory, cwd, command, prompt, broker, cgroup,
                      expected_workspace_id, require_skill_first=False, on_turn_request=None,
                      elapsed_limit_seconds=None, token_limit=None, tool_cpu_limit_seconds=None,
                      study_stage="P4", shutdown_seconds=3.0, drain_seconds=0.25):
    if study_stage != "P4" or any(limit is not None for limit in
                                  (elapsed_limit_seconds, token_limit, tool_cpu_limit_seconds)):
        raise ValueError("P4 requires amendment 03")
    cwd = cwd.resolve(strict=True)
    if not cwd.is_dir() or any(cwd.iterdir()):
        raise ValueError("the Codex control directory must be dedicated and empty")
    if cgroup is None or cgroup.before["effective_memory_limit_bytes"] != 16 * 2**30 or (
        cgroup.before["effective_swap_limit_bytes"] != 0
    ):
        raise ValueError("P4 requires the 16 GiB trial cgroup with swap disabled")

    evidence = RunEvidence(run_directory, run_id, study_stage, submission_phase="preparation")
    started = time.monotonic()
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    evidence.event("session_start", monotonic_seconds=started, boot_id=boot_id)
    write_json(run_directory / "cgroup-before.json", cgroup.before)
    proc = await start_server(cgroup.command(*command), cwd)
    session = P4Session(proc, evidence, broker, token_limit=None, deadline=None, resource_stop=lambda: None,
                        shutdown_seconds=shutdown_seconds, drain_seconds=drain_seconds, cgroup=cgroup,
                        expected_workspace_id=expected_workspace_id, require_skill_first=require_skill_first)
    session.resource_stop = session.sample_trial
    requested = False
    try:
        await session.initialize(cwd)
        await session.open_thread(cwd)
        await session.admit_turn()
        if session.stop_reason is None:
            if on_turn_request is not None:
                on_turn_request()
            requested = True
            evidence.event("turn_request", thread_id=session.thread_id)
            await session.start(prompt)
            await session.collect()
    except (EOFError, OSError, ServerError, TimeoutError, TypeError, ValueError, KeyError) as error:
        evidence.event("transport_error", error_type=type(error).__name__)
        if requested:
            await session.interrupt("INFRASTRUCTURE_ERROR", "transport")
        else:
            session.stop_reason, session.stop_trigger = "LAUNCH_HELD", "account_preflight"
    finally:
        await session.finish_operations()
        if session.read_task is not None:
            session.read_task.cancel()
            with suppress(asyncio.CancelledError):
                await session.read_task
        if proc.stdin is not None:
            proc.stdin.close()
        try:
            await asyncio.wait_for(proc.wait(), timeout=0.5)
        except TimeoutError:
            cgroup.kill()
            await stop(proc)
        cgroup.recover_after_exit()
        evidence.event("process_exited", exit_code=proc.returncode)
    result = session.result(started)
    write_json(run_directory / "usage.normalized.json", result["usage"])
    write_json(run_directory / "codex-result.json", result)
    return result
