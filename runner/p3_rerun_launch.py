"""Fresh App Server sessions under the P3-rerun-01 resource policy."""

import asyncio
from collections.abc import Mapping
from contextlib import suppress
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

from environment.read_codex_quota import stop

from .app_usage import TERMINAL_STATUSES, TURN_COMPLETED
from .codex_launch import RunEvidence, ServerError, codex_command, utc_now, write_json
from .p4_launch import P4Session, quota_evidence, save_quota, start_server
from .recovery import QuotaObservation


GENERATION = "P3-rerun-01"
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")
PHASE_LIMITS = {
    phase: {"token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
            "memory_bytes": memory * 2**30, "swap_limit_bytes": 0}
    for phase, memory in (("preparation", 16), ("analysis", 8))
}
PROVIDER_STOPS = {
    "usageLimitExceeded": ("PLAN_LIMIT_REACHED", "codex_usage_limit_exceeded"),
    "contextWindowExceeded": ("CONTEXT_LIMIT_REACHED", "codex_context_window_exceeded"),
}
TRANSPORT_ERRORS = (EOFError, OSError, ServerError, TimeoutError, TypeError, ValueError, KeyError)
OPERATION_RECEIPT = object()


def provider_stop(error):
    if not isinstance(error, Mapping):
        return None
    kind = error.get("codexErrorInfo")
    return PROVIDER_STOPS.get(kind) if isinstance(kind, str) else None


def operator_stop(directory, run_id):
    path = directory / "operator-stop.json"
    if not path.exists():
        return None
    record = json.loads(path.read_bytes())
    if (record.get("generation") != GENERATION or record.get("run_id") != run_id
            or not isinstance(record.get("reason"), str) or not record["reason"].strip()
            or not isinstance(record.get("requested_at_utc"), str)):
        raise ValueError("operator stop identity or reason is invalid")
    return record["reason"]


class RerunSession(P4Session):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.operation_receipt_count = 0
        self.received_terminal_turns = set()

    async def receive(self, interval):
        message = await super().receive(interval)
        if message is None:
            return None
        params = message.get("params")
        if (message.get("method") == TURN_COMPLETED and isinstance(params, Mapping)
                and self.thread_id is not None and params.get("threadId") == self.thread_id):
            self.evidence.append("provider-events.raw.jsonl", message)
            turn = params.get("turn")
            if (isinstance(turn, Mapping) and isinstance(turn.get("id"), str)
                    and turn.get("status") in TERMINAL_STATUSES):
                self.received_terminal_turns.add(turn["id"])
        elif (message.get("method") == "item/tool/call" and "id" in message and isinstance(params, Mapping)
              and self.thread_id is not None and params.get("threadId") == self.thread_id
              and isinstance(params.get("turnId"), str) and self.turn_id in (None, params["turnId"])):
            # Frames can wait for turn/start acknowledgement as well as the operation lock.
            self.operation_receipt_count += 1
            message[OPERATION_RECEIPT] = {
                "received_at_utc": utc_now(), "receipt_order": self.operation_receipt_count,
                "received_before_terminal": self.terminal_at is None and params["turnId"] not in self.received_terminal_turns,
                "received_before_stop": self.stop_reason is None,
            }
        elif (self.turn_request_id is not None and isinstance(message.get("error"), Mapping)
              and self.turn_request_id == message.get("id")):
            self.evidence.append("provider-events.raw.jsonl", message)
            reason = provider_stop(message["error"].get("data"))
            if reason is not None:
                self.stop_reason, self.stop_trigger = reason
        return message

    def operation_admission(self, message):
        admitted, _ = super().operation_admission(message)
        receipt = message.get(OPERATION_RECEIPT, {})
        if receipt and (message.get("params") or {}).get("tool") in ("submit", "retract"):
            admitted = receipt["received_before_terminal"] and receipt["received_before_stop"]
        return admitted, receipt

    turn_request_id = None

    async def start(self, prompt):
        self.turn_request_id = self.next_id
        await super().start(prompt)

    async def handle(self, message):
        await super().handle(message)
        if message.get("method") != TURN_COMPLETED or self.terminal_at is None or self.stop_reason is not None:
            return
        params = message.get("params") or {}
        turn = params.get("turn") or {}
        if params.get("threadId") == self.thread_id and turn.get("id") == self.turn_id:
            reason = provider_stop(turn.get("error"))
            if reason is not None:
                self.stop_reason, self.stop_trigger = reason

    def observed_oom(self):
        try:
            return super().observed_oom()
        except OSError:
            return False

    async def watch_operator_stop(self):
        while self.terminal_at is None and self.stop_reason is None:
            reason = operator_stop(self.evidence.directory, self.evidence.identity["run_id"])
            if reason is not None:
                await self.interrupt("OPERATOR_STOP", reason)
                return
            await asyncio.sleep(0.1)

    async def collect(self):
        watch = asyncio.create_task(self.watch_operator_stop())
        try:
            await super().collect()
        finally:
            watch.cancel()
            with suppress(asyncio.CancelledError):
                await watch


async def account_preflight(workspace, quota_path):
    """Check the designated account and all applicable quota windows without a model turn."""
    evidence = SimpleNamespace(identity={"study_stage": GENERATION}, checkpoint=lambda: None)
    quota = QuotaObservation("unknown")
    with TemporaryDirectory(prefix="wmv-p3-rerun-account-") as cwd:
        try:
            proc = await start_server(codex_command(), cwd)
            try:
                session = RerunSession(proc, evidence, SimpleNamespace(operations=()), token_limit=None,
                                       deadline=None, resource_stop=lambda: None, shutdown_seconds=3,
                                       drain_seconds=0.25, expected_workspace_id=workspace)
                await session.initialize(cwd)
                quota = save_quota(quota_path, quota_evidence(await session.request("account/rateLimits/read")))
            finally:
                await stop(proc)
        except TRANSPORT_ERRORS as error:
            evidence.identity["preflight_error_type"] = type(error).__name__
    return dict(evidence.identity), quota


async def run_session(*, run_id, run_directory, cwd, command, prompt, broker, cgroup,
                      expected_workspace_id, study_stage, phase, require_skill_first=False,
                      on_turn_request=None, server_launcher=start_server,
                      elapsed_limit_seconds=None, token_limit=None, tool_cpu_limit_seconds=None,
                      shutdown_seconds=3.0, drain_seconds=0.25):
    if (study_stage not in ("P3a", "P3b", "P3c") or phase not in PHASE_LIMITS
            or study_stage == "P3b" and phase != "preparation"
            or any(limit is not None for limit in (elapsed_limit_seconds, token_limit, tool_cpu_limit_seconds))):
        raise ValueError("the P3 rerun requires amendment 03 with a registered stage and phase")
    cwd = cwd.resolve(strict=True)
    if not cwd.is_dir() or any(cwd.iterdir()):
        raise ValueError("the Codex control directory must be dedicated and empty")
    limits = PHASE_LIMITS[phase]
    if (cgroup is None or cgroup.before["effective_memory_limit_bytes"] != limits["memory_bytes"]
            or cgroup.before["effective_swap_limit_bytes"] != limits["swap_limit_bytes"]):
        raise ValueError("the effective trial cgroup memory or swap limit does not match the registered phase")

    evidence = RunEvidence(run_directory, run_id, study_stage)
    evidence.identity.update(generation=GENERATION, phase=phase, effective_limits=limits)
    evidence.checkpoint()
    (run_directory / "provider-events.raw.jsonl").touch(mode=0o600, exist_ok=False)
    started = time.monotonic()
    evidence.event("session_start", monotonic_seconds=started, boot_id=BOOT_ID.read_text().strip())
    write_json(run_directory / "cgroup-before.json", cgroup.before)
    proc = await server_launcher(cgroup.command(*command), cwd)
    session = RerunSession(proc, evidence, broker, token_limit=None, deadline=None, resource_stop=lambda: None,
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
    except TRANSPORT_ERRORS as error:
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
            try:
                cgroup.kill()
            finally:
                await stop(proc)
        try:
            final = cgroup.recover_after_exit()
        except OSError as error:
            final = None
            evidence.event("post_exit_sample_unavailable", error_type=type(error).__name__)
        if final is not None:
            write_json(run_directory / "cgroup-post-exit.json", final)
        evidence.event("process_exited", exit_code=proc.returncode, monotonic_seconds=time.monotonic())

    # The process may have exited after systemd removed its cgroup. Normalize usage
    # separately so resource missingness cannot erase a terminal session result.
    session.cgroup = None
    result = session.result(started)
    result["turn_delivery"] = "confirmed" if session.turn_id else "unconfirmed" if requested else "not_requested"
    if final is not None:
        deltas = {key: count - cgroup.before["memory_events"].get(key, 0)
                  for key, count in final["memory_events"].items()}
        resource_usage = {key: final[key] for key in (
            "memory_limit_method", "memory_limit_bytes", "swap_limit_bytes", "peak_memory_bytes",
        )}
        resource_usage["trial_cpu_seconds"] = (final["cpu_usage_usec"] - cgroup.before["cpu_usage_usec"]) / 1e6
        result["usage"].update(resource_usage, resource_evidence="cgroup-post-exit.json",
                               memory_event_deltas=deltas, trial_peak_coverage="complete")
        if (result["stop_reason"] in ("INFRASTRUCTURE_ERROR", "UNKNOWN") and deltas.get("oom", 0) > 0
                and any(deltas.get(key, 0) > 0 for key in ("oom_kill", "oom_group_kill"))):
            result.update(stop_reason="OOM", stop_trigger="cgroup_memory_events")
    result["usage"]["provider_terminal_events"] = "provider-events.raw.jsonl"
    write_json(run_directory / "usage.normalized.json", result["usage"])
    write_json(run_directory / "codex-result.json", result)
    return result
