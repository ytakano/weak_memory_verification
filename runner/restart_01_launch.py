"""One fresh, isolated App Server session for a restart-01 assignment."""

import asyncio
from collections.abc import Mapping
from contextlib import suppress
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

from environment.read_codex_quota import stop

from .app_usage import TURN_COMPLETED
from .codex_launch import MODEL, RunEvidence, Session, assess_quota, codex_command, utc_now, write_json
from .p3_rerun_launch import BOOT_ID, RerunSession, TRANSPORT_ERRORS
from .p4_launch import quota_evidence, start_server
from .recovery import QuotaObservation
from .restart_01_submission import referenced_artifact_paths, validate_submission
from .restart_01_tools import GENERATION, MEMORY_BYTES, digest
from .submission_feedback import SubmissionFormatError


LIMITS = {"token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
          "memory_bytes": MEMORY_BYTES, "swap_limit_bytes": 0}
SAFETY_ERRORS = {"safetyViolation", "safetyPolicyViolation", "contentPolicyViolation", "policyViolation"}


async def read_quota(session, path):
    try:
        observation = quota_evidence(await session.request("account/rateLimits/read"))
    except TRANSPORT_ERRORS:
        observation = {"observed_at_utc": utc_now(), "observation_error": "quota_read_failed"}
    # The comparator in assess_quota requires a positive threshold. The smallest
    # positive float holds only an exhausted window.
    status = assess_quota(observation, minimum_remaining=math.nextafter(0.0, 1.0))
    if status.status == "available" and any(
        snapshot.get("spendControlReached") is True
        for name, snapshot in observation["rate_limits"].items()
        if name == "codex" or MODEL in name or snapshot.get("normalModelSlug") == MODEL
    ):
        status = QuotaObservation("insufficient", status.resets_at)
    write_json(path, observation | {"status": status.status, "resets_at_utc": status.resets_at})
    return status


async def check_account(workspace, quota_path):
    evidence = SimpleNamespace(identity={"study_stage": GENERATION}, checkpoint=lambda: None)
    quota = QuotaObservation("unknown")
    with TemporaryDirectory(prefix="wmv-restart-01-account-") as cwd:
        try:
            proc = await start_server(codex_command(), cwd)
            try:
                session = Session(proc, evidence, SimpleNamespace(operations=()), token_limit=None,
                                  deadline=None, resource_stop=lambda: None, shutdown_seconds=3,
                                  drain_seconds=0.25, expected_workspace_id=workspace)
                await session.initialize(cwd)
                quota = await read_quota(session, quota_path)
            finally:
                await stop(proc)
        except TRANSPORT_ERRORS as error:
            evidence.identity["preflight_error_type"] = type(error).__name__
    return dict(evidence.identity), quota


class RestartEvidence(RunEvidence):
    def __init__(self, directory, run_id, broker):
        super().__init__(directory, run_id, GENERATION)
        self.broker = broker
        self.identity["submission_validation"] = {"version": 1, "schema": "submission-schema.json"}

    def edit_submission(self, operation, arguments, call_id):
        if operation == "submit":
            text = arguments["text"]
            if len(text.encode()) > 128 * 1024:
                raise SubmissionFormatError("Submit at most 131072 bytes of UTF-8 JSON.")
            payload = validate_submission(text)
            pins = {}
            for name in referenced_artifact_paths(payload):
                try:
                    pins[name] = digest(self.broker.artifact(name))
                except (OSError, PermissionError, ValueError) as error:
                    raise SubmissionFormatError(f"Referenced trial artifact is unavailable: {name}") from error
            path = self.directory / "assets" / f"submission-{self.sequence + 1:04d}-artifacts.json"
            write_json(path, pins)
        return super().edit_submission(operation, arguments, call_id)


def explicit_safety_error(message, turn_request_id, thread_id):
    if message.get("id") == turn_request_id and isinstance(message.get("error"), Mapping):
        error = message["error"].get("data")
    else:
        params = message.get("params")
        if (message.get("method") not in {"error", TURN_COMPLETED}
                or not isinstance(params, Mapping) or params.get("threadId") != thread_id):
            return None
        error = (params.get("turn") or {}).get("error") if message.get("method") == TURN_COMPLETED else params.get("error")
    if not isinstance(error, Mapping):
        return None
    code = error.get("codexErrorInfo")
    if isinstance(code, Mapping):
        return next((key for key in code if key in SAFETY_ERRORS), None)
    return code if isinstance(code, str) and code in SAFETY_ERRORS else None


class RestartSession(RerunSession):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tools["submit"]["description"] = (
            "Submit JSON matching submission-schema.json. Correct any reported diagnostics and resubmit."
        )
        for operation, description in self.broker.operation_descriptions.items():
            self.tools[operation]["description"] = description

    async def initialize(self, cwd):
        await Session.initialize(self, cwd)

    async def admit_turn(self):
        quota = await read_quota(self, self.evidence.directory / "quota-before-turn.json")
        if quota.status != "available":
            self.stop_reason, self.stop_trigger = "LAUNCH_HELD", f"quota_{quota.status}"

    async def receive(self, interval):
        message = await super().receive(interval)
        if message is None:
            return None
        params = message.get("params")
        if (self.thread_id and message.get("method") == "error"
                and isinstance(params, Mapping) and params.get("threadId") == self.thread_id):
            self.evidence.append("provider-events.raw.jsonl", message)
        code = explicit_safety_error(message, self.turn_request_id, self.thread_id)
        if code and self.stop_reason is None:
            notice = {"error_code": code, "thread_id": self.thread_id, "turn_id": self.turn_id,
                      "request_id": message.get("id"), "raw_path": "provider-events.raw.jsonl"}
            self.evidence.identity["provider_safety_notice"] = notice
            self.evidence.event("provider_safety_stop", **notice)
            self.evidence.checkpoint()
            if message.get("method") == "error":
                await self.interrupt("SAFETY_CHECK", code)
            else:
                self.stop_reason, self.stop_trigger = "SAFETY_CHECK", code
        return message

    async def watch_operator_stop(self):
        evidence = self.evidence
        path = evidence.directory / "operator-stop.json"
        while self.terminal_at is None and self.stop_reason is None:
            if path.exists():
                record = json.loads(path.read_bytes())
                if (record.get("generation") != GENERATION or record.get("run_id") != evidence.identity["run_id"]
                        or not isinstance(record.get("reason"), str) or not record["reason"].strip()):
                    raise ValueError("operator stop request has invalid identity or reason")
                await self.interrupt("OPERATOR_STOP", record["reason"])
                return
            await asyncio.sleep(0.1)


async def run_session(*, run_id, run_directory, cwd, command, prompt, broker, cgroup,
                      expected_workspace_id, on_turn_request=None, server_launcher=start_server,
                      shutdown_seconds=3.0, drain_seconds=0.25):
    cwd = Path(cwd).resolve(strict=True)
    run_directory = Path(run_directory)
    if not cwd.is_dir() or any(cwd.iterdir()):
        raise ValueError("the Codex control directory must be dedicated and empty")
    if (cgroup is None or cgroup.before["effective_memory_limit_bytes"] != MEMORY_BYTES
            or cgroup.before["effective_swap_limit_bytes"] != 0):
        raise ValueError("the effective trial cgroup memory or swap limit did not match")
    evidence = RestartEvidence(run_directory, run_id, broker)
    evidence.identity.update(generation=GENERATION, effective_limits=LIMITS, tool_id=broker.tool_id)
    evidence.checkpoint()
    (run_directory / "provider-events.raw.jsonl").touch(mode=0o600, exist_ok=False)
    started = time.monotonic()
    evidence.event("session_start", monotonic_seconds=started, boot_id=BOOT_ID.read_text().strip())
    write_json(run_directory / "cgroup-before.json", cgroup.before)
    proc = await server_launcher(cgroup.command(*command), cwd)
    session = RestartSession(proc, evidence, broker, token_limit=None, deadline=None, resource_stop=lambda: None,
                             shutdown_seconds=shutdown_seconds, drain_seconds=drain_seconds, cgroup=cgroup,
                             expected_workspace_id=expected_workspace_id)
    session.resource_stop = session.sample_trial
    requested = False
    post_exit = None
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
            post_exit = cgroup.recover_after_exit()
        except OSError as error:
            evidence.event("post_exit_sample_unavailable", error_type=type(error).__name__)
        if post_exit is not None:
            write_json(run_directory / "cgroup-post-exit.json", post_exit)
        evidence.event("process_exited", exit_code=proc.returncode, monotonic_seconds=time.monotonic())

    session.cgroup = None
    result = session.result(started)
    result["turn_delivery"] = "confirmed" if session.turn_id else "unconfirmed" if requested else "not_requested"
    usage = result["usage"]
    if post_exit is not None:
        deltas = {key: value - cgroup.before["memory_events"].get(key, 0)
                  for key, value in post_exit["memory_events"].items()}
        usage.update({key: post_exit[key] for key in ("memory_limit_method", "memory_limit_bytes", "swap_limit_bytes",
                                                     "peak_memory_bytes")})
        usage.update(trial_cpu_seconds=(post_exit["cpu_usage_usec"] - cgroup.before["cpu_usage_usec"]) / 1e6,
                     resource_evidence="cgroup-post-exit.json", memory_event_deltas=deltas, trial_peak_coverage="complete")
        if result["stop_reason"] in {"INFRASTRUCTURE_ERROR", "UNKNOWN"} and deltas.get("oom", 0) > 0 and (
            deltas.get("oom_kill", 0) > 0 or deltas.get("oom_group_kill", 0) > 0
        ):
            result.update(stop_reason="OOM", stop_trigger="cgroup_memory_events")
    usage["provider_terminal_events"] = "provider-events.raw.jsonl"
    write_json(run_directory / "usage.normalized.json", usage)
    write_json(run_directory / "codex-result.json", result)
    return result
