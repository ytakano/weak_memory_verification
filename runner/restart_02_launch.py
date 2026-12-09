"""One fresh, isolated Claude Code session for a restart-02 assignment."""

import asyncio
from contextlib import contextmanager, suppress
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import traceback

from . import claude_launch
from .claude_launch import StreamMonitor, claude_command, isolated_command, parse_line
from .codex_launch import TOOL_PARAMETERS, VERIFICATION_TOOLS, tool_specs, utc_now, write_json
from .p3_rerun_launch import BOOT_ID
from .recovery import QuotaObservation
from .restart_01_launch import RestartEvidence
from .restart_01_tools import MEMORY_BYTES
from .submission_feedback import SubmissionFormatError


GENERATION = "restart-02"
LIMITS = {"token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
          "memory_bytes": MEMORY_BYTES, "swap_limit_bytes": 0}
PROTOCOL_VERSION = "2025-06-18"
STREAM_LIMIT = 64 * 2**20
VERIFICATION_KEYS = ("model_asset_id", "source_sha256", "mapping_sha256", "requested_bound",
                     "exit_code", "oom_killed", "budget_trigger", "log", "artifacts")
VERIFY_DENIED = (
    "Operation denied. Check that name is an existing file relative to the work area with the suffix the "
    "operation expects, that model is one of the listed modes, that bound is a positive integer, and that "
    "mapping is not empty."
)
# Hold new launches once either subscription window has used this fraction.
# Launch admission by window (user decisions, 2026-12-09): 0.8 for the five-hour window, 0.95 otherwise.
QUOTA_MAX_UTILIZATION = 0.95
QUOTA_WINDOW_MAX_UTILIZATION = {"five_hour": 0.8}
# Claude Code aborts an MCP call after 1800 s without a response or progress; model checkers run longer.
PROGRESS_SECONDS = 60


class Evidence(RestartEvidence):
    def __init__(self, directory, run_id, broker):
        super().__init__(directory, run_id, broker)
        del self.identity["thread_id"], self.identity["turn_id"]
        self.identity.update(
            study_stage=GENERATION, generation=GENERATION, agent="claude-code-headless",
            cli_version=claude_launch.CLI_VERSION, model_id=claude_launch.MODEL,
            settings={"effort": claude_launch.EFFORT}, session_id=None,
        )
        self.checkpoint()


@contextmanager
def isolated_environment(scratch):
    """A private home and a read-only control directory holding the MCP relay and its config."""
    home, control = scratch / "home", scratch / "control"
    for directory in (home, home / "tmp", control):
        directory.mkdir(mode=0o700)
    relay = control / "mcp_relay.py"
    shutil.copyfile(claude_launch.RELAY, relay)
    socket_path = home / "trial.sock"
    write_json(control / "mcp.json", claude_launch.mcp_config(socket_path, relay))
    yield home, control, socket_path


def assess_quota(rate_limit, *, maximum=QUOTA_MAX_UTILIZATION, by_window=QUOTA_WINDOW_MAX_UTILIZATION):
    """Classify the provider's latest subscription windows for launch admission."""
    if not isinstance(rate_limit, dict):
        return QuotaObservation("unknown")
    windows = rate_limit.get("unifiedWindows")
    if not isinstance(windows, dict) or not windows:
        windows = {rate_limit.get("rateLimitType") or "window": rate_limit}
    blocked = []
    for name, window in windows.items():
        status, used = window.get("status"), window.get("utilization")
        if not isinstance(status, str) or (used is not None and not isinstance(used, (int, float))):
            return QuotaObservation("unknown")
        if not status.startswith("allowed") or (used is not None and used >= by_window.get(name, maximum)):
            blocked.append(window.get("resetsAt"))
    if not blocked:
        return QuotaObservation("available")
    resets = [value for value in blocked if isinstance(value, (int, float))]
    reset = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(max(resets))) if resets else None
    return QuotaObservation("insufficient", reset)


async def check_account(scratch, quota_path, *, token_file=claude_launch.TOKEN_FILE):
    """A no-tool session confirms the fixed CLI, model and login, and reads the quota windows."""
    with isolated_environment(scratch) as (home, control, _):
        command = isolated_command(home, control, claude_command("Reply with the single word OK.", (), None),
                                   token_file=token_file)
        proc = await asyncio.create_subprocess_exec(
            *command, cwd=control, env={"PATH": "/usr/bin:/bin"}, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=STREAM_LIMIT,
        )
        monitor = StreamMonitor(())
        try:
            output, _ = await asyncio.wait_for(proc.communicate(), timeout=180)
        except TimeoutError:
            proc.kill()
            await proc.wait()
            output = b""
        for line in output.splitlines():
            event = parse_line(line)
            if event is not None:
                monitor.observe(event)
    mismatch = monitor.init_mismatch()
    reason, trigger = monitor.classify(True)
    usage = ((monitor.result or {}).get("modelUsage") or {}).get(claude_launch.MODEL) or {}
    account = monitor.identity() | {
        "generation": GENERATION, "observed_at_utc": utc_now(), "exit_code": proc.returncode,
        "init_mismatch": mismatch, "preflight_stop_reason": reason, "preflight_stop_trigger": trigger,
        "provider": usage.get("provider"),
        "accepted": (not mismatch and reason == "REVIEW_COMPLETED" and usage.get("provider") == "firstParty"),
    }
    quota = assess_quota(monitor.rate_limit) if account["accepted"] else QuotaObservation("unknown")
    write_json(quota_path, {"observed_at_utc": account["observed_at_utc"], "rate_limit": monitor.rate_limit,
                            "maximum_utilization": QUOTA_MAX_UTILIZATION,
                            "window_maximum_utilization": QUOTA_WINDOW_MAX_UTILIZATION, "status": quota.status,
                            "resets_at_utc": quota.resets_at})
    return account, quota


def settle(cgroup, *, grace=2.0):
    """Let the relay and scope wind down before the final sample; then stop whatever remains."""
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline and cgroup.snapshot()["populated"]:
        time.sleep(0.05)
    try:
        return cgroup.recover_after_exit()
    except subprocess.CalledProcessError:
        # The scope can disappear between the population check and the stop request.
        return cgroup.recover_after_exit()


class ClaudeSession:
    """Serve the broker over MCP and follow the CLI's stream until it exits."""

    def __init__(self, evidence, broker, cgroup, *, shutdown_seconds):
        self.evidence, self.broker, self.cgroup = evidence, broker, cgroup
        self.shutdown_seconds = shutdown_seconds
        self.tools = tool_specs(broker)
        self.tools["submit"]["description"] = (
            "Submit JSON matching submission-schema.json. Correct any reported diagnostics and resubmit."
        )
        for operation, description in broker.operation_descriptions.items():
            self.tools[operation]["description"] = description
        self.monitor = StreamMonitor(self.tools)
        self.proc = None
        self.stop_reason = self.stop_trigger = None
        self.kill_deadline = None
        self.operation_lock = asyncio.Lock()
        self.operation_tasks = set()
        self.relay_connected = False
        self.verification_count = 0
        self.tool_cpu_seconds = 0.0
        self.last_snapshot = float("-inf")

    # --- MCP -------------------------------------------------------------------------------

    async def serve_relay(self, reader, writer):
        if self.relay_connected:
            self.evidence.event("mcp_extra_connection_refused")
            writer.close()
            return
        self.relay_connected = True
        self.progress_token_missing = False
        self.evidence.event("mcp_connected")
        send_lock = asyncio.Lock()

        async def send(message):
            async with send_lock:
                with suppress(ConnectionError, RuntimeError):
                    writer.write(json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False).encode() + b"\n")
                    await writer.drain()

        async def keep_alive(token):
            count = 0
            while True:
                await asyncio.sleep(PROGRESS_SECONDS)
                count += 1
                await send({"method": "notifications/progress",
                            "params": {"progressToken": token, "progress": count}})

        async def answer_call(request):
            token = ((request.get("params") or {}).get("_meta") or {}).get("progressToken")
            if token is None and not self.progress_token_missing:
                self.progress_token_missing = True
                self.evidence.event("mcp_progress_token_missing")
            beat = None if token is None else asyncio.create_task(keep_alive(token))
            try:
                async with self.operation_lock:
                    try:
                        result = await self.operation(request)
                    except Exception as error:
                        # Every call gets an answer; otherwise the agent waits on it indefinitely.
                        self.evidence.event("operation_error", error_type=type(error).__name__,
                                            error=str(error)[:300])
                        await self.interrupt("INFRASTRUCTURE_ERROR", "operation")
                        result = {"content": [{"type": "text", "text": "Operation failed."}], "isError": True}
                    await send({"id": request["id"], "result": result})
            finally:
                if beat is not None:
                    beat.cancel()

        try:
            while line := await reader.readline():
                request = parse_line(line)
                if request is None or "id" not in request or "method" not in request:
                    continue
                method = request["method"]
                if method == "initialize":
                    version = (request.get("params") or {}).get("protocolVersion") or PROTOCOL_VERSION
                    await send({"id": request["id"], "result": {
                        "protocolVersion": version, "capabilities": {"tools": {}},
                        "serverInfo": {"name": claude_launch.SERVER, "version": "1"}}})
                elif method == "tools/list":
                    await send({"id": request["id"], "result": {"tools": [
                        {"name": name, "description": spec["description"], "inputSchema": spec["inputSchema"]}
                        for name, spec in self.tools.items()]}})
                elif method == "tools/call":
                    task = asyncio.create_task(answer_call(request))
                    self.operation_tasks.add(task)
                    task.add_done_callback(self.operation_tasks.discard)
                elif method == "ping":
                    await send({"id": request["id"], "result": {}})
                else:
                    self.evidence.event("mcp_unsupported_method", method=str(method)[:80])
                    await send({"id": request["id"], "error": {"code": -32601, "message": "Method not found"}})
        except (ConnectionError, ValueError, asyncio.LimitOverrunError) as error:
            self.evidence.event("mcp_transport_error", error_type=type(error).__name__)
        finally:
            self.evidence.event("mcp_disconnected")
            writer.close()

    def invoke_verifier(self, tool, arguments):
        start = time.thread_time()
        answer = self.broker.invoke(tool, arguments)
        return answer, time.thread_time() - start

    async def operation(self, request):
        """Mirror the App Server operation handling so originals keep the restart-01 format."""
        params = request.get("params") or {}
        tool, arguments = params.get("name"), params.get("arguments")
        arguments = {} if arguments is None else arguments
        call_id = f"mcp-{request['id']}"
        started_at, start_elapsed, start_cpu = utc_now(), time.monotonic(), time.thread_time()
        dispatch_cpu, verification, submission_error = 0.0, None, None
        try:
            if (not isinstance(tool, str) or tool not in self.tools or not isinstance(arguments, dict)
                    or self.stop_reason is not None or self.monitor.result is not None
                    or set(arguments) != set(self.tools[tool]["inputSchema"]["required"])
                    or any(not isinstance(value, str) for value in arguments.values())):
                raise ValueError("unavailable operation")
            if tool in ("submit", "retract"):
                answer = self.evidence.edit_submission(tool, arguments, call_id)
            elif tool in VERIFICATION_TOOLS or tool in getattr(self.broker, "verify_operations", ()):
                dispatch_cpu += time.thread_time() - start_cpu
                try:
                    answer, worker_cpu = await asyncio.to_thread(self.invoke_verifier, tool, arguments)
                except PermissionError:
                    # The broker refuses a missing or unsafe work file this way. It is the agent's
                    # request that failed, not the verifier, so the trial continues.
                    raise
                except (ValueError, LookupError):
                    raise
                except Exception as error:
                    # Includes a Docker command timeout, which is a subprocess error.
                    oom = self.observed_oom()
                    cause = error.__cause__ or error
                    frames = traceback.extract_tb(cause.__traceback__)[-4:]
                    self.evidence.event("verification_error", operation=tool, call_id=call_id,
                                        error_type=type(cause).__name__, error=str(cause)[:300],
                                        origin=[f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in frames])
                    await self.interrupt("OOM" if oom else "INFRASTRUCTURE_ERROR",
                                         "cgroup_memory_events" if oom else "verification")
                    raise ValueError("verification did not complete") from error
                finally:
                    start_cpu = time.thread_time()
                dispatch_cpu += worker_cpu
                self.verification_count += 1
                path = f"verification-{self.verification_count:04d}.json"
                write_json(self.evidence.directory / path, answer)
                verification = path, answer.get("tool_cpu_seconds"), answer.get("last_observed_tool_cpu_seconds")
                answer = {key: answer.get(key) for key in VERIFICATION_KEYS}
                if answer.get("budget_trigger") == "time_limit":
                    # The registered limit for one verifier run was reached: the trial ends here.
                    self.evidence.event("verification_time_limit", operation=tool, call_id=call_id, evidence=path)
                    await self.interrupt("TIME_LIMIT", "verification_time_limit")
            else:
                answer = self.broker.invoke(tool, arguments)
            text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
            allowed = True
        except SubmissionFormatError as error:
            submission_error = str(error)
            text, allowed = f"Submission format error. Correct and resubmit.\n{submission_error}", False
        except (ValueError, LookupError, PermissionError) as error:
            text, allowed = "Operation denied.", False
            if tool in getattr(self.broker, "verify_operations", ()) and self.stop_reason is None:
                text = VERIFY_DENIED
            if isinstance(tool, str) and (tool in VERIFICATION_TOOLS
                                          or tool in getattr(self.broker, "verify_operations", ())):
                # Operator-side diagnosis only: the agent's reply is unchanged.
                cause = error.__cause__ or error
                frames = traceback.extract_tb(cause.__traceback__)[-4:]
                self.evidence.event("verification_denied", operation=tool, call_id=call_id,
                                    error_type=type(cause).__name__, error=str(cause)[:300],
                                    origin=[f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in frames])
        known = TOOL_PARAMETERS.keys() | self.tools.keys()
        cpu_seconds = dispatch_cpu + time.thread_time() - start_cpu
        self.tool_cpu_seconds += cpu_seconds
        record = {"at_utc": utc_now(), "started_at_utc": started_at,
                  "elapsed_seconds": time.monotonic() - start_elapsed, "tool_cpu_seconds": cpu_seconds,
                  "operation": tool if isinstance(tool, str) and tool in known else "unavailable",
                  "allowed": allowed, "tool_cpu_measurement": "dispatch_thread_cpu", "call_id": call_id}
        if submission_error is not None:
            record["submission_format_error"] = submission_error
        if tool == "read_input" and allowed:
            record["input_path"] = arguments.get("name")
        if verification is not None:
            path, invocation_cpu, last_cpu = verification
            record.update(verification_evidence=path, verification_tool_cpu_seconds=invocation_cpu,
                          verification_last_observed_tool_cpu_seconds=last_cpu)
            charged = invocation_cpu if invocation_cpu is not None else last_cpu
            if charged is not None:
                self.tool_cpu_seconds += charged
        self.evidence.append("operations.jsonl", record)
        return {"content": [{"type": "text", "text": text}], "isError": not allowed}

    # --- supervision -----------------------------------------------------------------------

    def observed_oom(self):
        try:
            events, before = self.cgroup.snapshot()["memory_events"], self.cgroup.before["memory_events"]
        except OSError:
            return False
        return events.get("oom", 0) > before.get("oom", 0) and any(
            events.get(name, 0) > before.get(name, 0) for name in ("oom_kill", "oom_group_kill"))

    def sample_trial(self):
        now = time.monotonic()
        if now - self.last_snapshot >= 1:
            self.last_snapshot = now
            with suppress(OSError):
                write_json(self.evidence.directory / "resources.last.json",
                           {"monotonic_seconds": now, "sample": self.cgroup.snapshot()})

    def operator_stop(self):
        path = self.evidence.directory / "operator-stop.json"
        if not path.exists():
            return None
        record = json.loads(path.read_bytes())
        if (record.get("generation") != GENERATION or record.get("run_id") != self.evidence.identity["run_id"]
                or not isinstance(record.get("reason"), str) or not record["reason"].strip()):
            raise ValueError("operator stop request has invalid identity or reason")
        return record["reason"]

    async def interrupt(self, reason, trigger):
        """The CLI runs behind the privileged scope helper, so stopping means stopping its scope."""
        if self.stop_reason is not None:
            return
        self.stop_reason, self.stop_trigger = reason, trigger
        self.kill_deadline = time.monotonic() + self.shutdown_seconds
        cancel = getattr(self.broker, "cancel", None)
        if cancel is not None:
            cancel()
        self.evidence.event("stop_requested", reason=reason, trigger=trigger,
                            observed_responses=len(self.monitor.messages))
        try:
            await asyncio.to_thread(self.cgroup.kill)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            self.evidence.event("scope_stop_failed", error_type=type(error).__name__)

    async def read_stream(self):
        raw = self.evidence.directory / "provider-events.raw.jsonl"
        with raw.open("ab") as output:
            while line := await self.proc.stdout.readline():
                output.write(line if line.endswith(b"\n") else line + b"\n")
                output.flush()
                event = parse_line(line)
                kind = self.monitor.observe(event) if event is not None else None
                if kind == "init":
                    self.evidence.identity.update(self.monitor.identity())
                    self.evidence.checkpoint()
                    mismatch = self.monitor.init_mismatch()
                    self.evidence.event("session_init", session_id=self.monitor.init.get("session_id"),
                                        mismatch=mismatch)
                    if mismatch:
                        await self.interrupt("INFRASTRUCTURE_ERROR", "init_mismatch_" + "_".join(mismatch))
                elif kind == "refusal":
                    self.evidence.event("provider_refusal", line=self.monitor.lines)
                elif kind == "result":
                    result = self.monitor.result
                    self.evidence.event("terminal", subtype=result.get("subtype"),
                                        terminal_reason=result.get("terminal_reason"),
                                        is_error=result.get("is_error"), safety_stops=result.get("safety_stops"))
                if kind in ("assistant", "refusal", "result"):
                    write_json(self.evidence.directory / "usage.normalized.json", self.monitor.report())

    async def supervise(self):
        stream = asyncio.create_task(self.read_stream())
        try:
            while not stream.done():
                self.sample_trial()
                if self.stop_reason is None:
                    reason = self.operator_stop()
                    if reason is not None:
                        await self.interrupt("OPERATOR_STOP", reason)
                    elif self.observed_oom():
                        await self.interrupt("OOM", "cgroup_memory_events")
                elif time.monotonic() >= self.kill_deadline:
                    self.evidence.event("interrupt_grace_expired")
                    with suppress(ProcessLookupError):
                        self.proc.kill()
                    break
                await asyncio.wait([stream], timeout=0.1)
        finally:
            if not stream.done():
                stream.cancel()
            with suppress(asyncio.CancelledError):
                await stream

    async def finish_operations(self):
        if self.operation_tasks:
            cancel = getattr(self.broker, "cancel", None)
            if cancel is not None:
                cancel()
            for outcome in await asyncio.gather(*tuple(self.operation_tasks), return_exceptions=True):
                if isinstance(outcome, Exception):
                    self.evidence.event("operation_error", error_type=type(outcome).__name__)

    def result(self, started):
        usage = self.monitor.report()
        usage.update(elapsed_seconds=time.monotonic() - started, tool_cpu_seconds=self.tool_cpu_seconds,
                     tool_invocations_file="operations.jsonl",
                     elapsed_seconds_coverage="monotonic_session_start_to_process_exit")
        reason, trigger = self.stop_reason, self.stop_trigger
        notice = self.monitor.safety()
        if reason is None:
            reason, trigger = self.monitor.classify(bool(self.evidence.submission))
        if notice is not None:
            notice = notice | {"session_id": usage["session_id"], "raw_path": "provider-events.raw.jsonl"}
            self.evidence.identity["provider_safety_notice"] = notice
            self.evidence.checkpoint()
        submission = self.evidence.submission
        final = self.monitor.result or {}
        return {
            **self.evidence.identity, "usage": usage, "stop_reason": reason, "stop_trigger": trigger,
            "exit_code": self.proc.returncode, "provider_safety_notice": notice,
            "provider_result": {key: final.get(key) for key in (
                "subtype", "terminal_reason", "stop_reason", "is_error", "api_error_status", "safety_stops",
                "num_turns", "permission_denials")} if final else None,
            "turn_delivery": "confirmed" if self.monitor.messages or final else "unconfirmed",
            "final_submission_file": f"assets/{submission['path']}" if submission else None,
            "assets": [submission] if submission else [], "submission_history": "submissions.jsonl",
            "operation_history": "operations.jsonl", "session_events": "session-events.jsonl",
        }


async def run_session(*, run_id, run_directory, scratch, prompt, broker, cgroup, on_turn_request=None,
                      command_builder=None, shutdown_seconds=10.0):
    """Run one assignment. command_builder replaces the real CLI in synthetic transport checks."""
    run_directory = Path(run_directory)
    if (cgroup is None or cgroup.before["effective_memory_limit_bytes"] != MEMORY_BYTES
            or cgroup.before["effective_swap_limit_bytes"] != 0):
        raise ValueError("the effective trial cgroup memory or swap limit did not match")
    evidence = Evidence(run_directory, run_id, broker)
    evidence.identity.update(effective_limits=LIMITS, tool_id=broker.tool_id,
                             system_prompt_sha256=hashlib.sha256(
                                 claude_launch.SYSTEM_PROMPT.encode()).hexdigest())
    evidence.checkpoint()
    (run_directory / "provider-events.raw.jsonl").touch(mode=0o600, exist_ok=False)
    session = ClaudeSession(evidence, broker, cgroup, shutdown_seconds=shutdown_seconds)
    post_exit = None
    with isolated_environment(Path(scratch)) as (home, control, socket_path):
        server = await asyncio.start_unix_server(session.serve_relay, path=socket_path, limit=STREAM_LIMIT)
        os.chmod(socket_path, 0o600)
        inner = claude_command(prompt, tuple(session.tools), control / "mcp.json")
        command = (isolated_command(home, control, inner) if command_builder is None
                   else command_builder(home, control, inner))
        write_json(run_directory / "cgroup-before.json", cgroup.before)
        started = time.monotonic()
        evidence.event("session_start", monotonic_seconds=started, boot_id=BOOT_ID.read_text().strip())
        if on_turn_request is not None:
            on_turn_request()
        evidence.event("turn_request")
        with (run_directory / "cli-stderr.log").open("xb") as stderr:
            session.proc = await asyncio.create_subprocess_exec(
                *cgroup.command(*command), cwd=control, env={"PATH": "/usr/bin:/bin"},
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=stderr,
                start_new_session=True, limit=STREAM_LIMIT,
            )
            try:
                await session.supervise()
            finally:
                await session.finish_operations()
                server.close()
                try:
                    await asyncio.wait_for(session.proc.wait(), timeout=shutdown_seconds)
                except TimeoutError:
                    with suppress(OSError, RuntimeError, subprocess.SubprocessError):
                        cgroup.kill()
                    with suppress(ProcessLookupError):
                        session.proc.kill()
                    await session.proc.wait()
                try:
                    post_exit = await asyncio.to_thread(settle, cgroup)
                except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                    evidence.event("post_exit_sample_unavailable", error_type=type(error).__name__)
                if post_exit is not None:
                    write_json(run_directory / "cgroup-post-exit.json", post_exit)
                evidence.event("process_exited", exit_code=session.proc.returncode,
                               monotonic_seconds=time.monotonic())

    result = session.result(started)
    usage = result["usage"]
    if post_exit is not None:
        deltas = {key: value - cgroup.before["memory_events"].get(key, 0)
                  for key, value in post_exit["memory_events"].items()}
        usage.update({key: post_exit[key] for key in ("memory_limit_method", "memory_limit_bytes",
                                                     "swap_limit_bytes", "peak_memory_bytes")})
        usage.update(trial_cpu_seconds=(post_exit["cpu_usage_usec"] - cgroup.before["cpu_usage_usec"]) / 1e6,
                     resource_evidence="cgroup-post-exit.json", memory_event_deltas=deltas,
                     trial_peak_coverage="complete")
        if result["stop_reason"] in {"INFRASTRUCTURE_ERROR", "UNKNOWN"} and deltas.get("oom", 0) > 0 and (
            deltas.get("oom_kill", 0) > 0 or deltas.get("oom_group_kill", 0) > 0
        ):
            result.update(stop_reason="OOM", stop_trigger="cgroup_memory_events")
    write_json(run_directory / "usage.normalized.json", usage)
    write_json(run_directory / "claude-result.json", result)
    return result
