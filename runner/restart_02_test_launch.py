"""One isolated Claude Code session for a restart-02 test trial.

Differences from training (restart_02_launch), all decided for the test on 2026-12-13/14:
- a verifier run has no 60-minute stop; a verification call returns after at most `wait_seconds` with a
  running status, wait_verification waits again, and verification_status answers at once;
- verifications run side by side up to a ceiling, and cancel_verification stops one of them (user decision,
  2026-12-14, replacing the first registration's one run at a time without cancellation);
- the trial stops after `trial_seconds` of wall-clock time outside usage-limit pauses (one week; not told to
  the agent; pauses excluded by the user's decision of 2026-12-14);
- a session that reaches the subscription usage limit is paused, then resumed in the same conversation
  with one fixed sentence once the limit has reset; running verifiers continue meanwhile;
- submissions follow the test schema, which adds the conclusion contract_dependent.
"""

import asyncio
from contextlib import suppress
from dataclasses import dataclass, field
import calendar
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import traceback
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from . import claude_launch
from .claude_launch import StreamMonitor, claude_command, isolated_command, parse_line
from .codex_launch import RunEvidence, tool_specs, utc_now, write_json
from .p3_rerun_launch import BOOT_ID
from .restart_01_inputs import file_hash
from .restart_01_submission import referenced_artifact_paths
from .restart_01_tools import MEMORY_BYTES
from .recovery import QuotaObservation
from .restart_02_launch import (
    STREAM_LIMIT, VERIFICATION_KEYS, VERIFY_DENIED, ClaudeSession, Evidence, assess_quota, isolated_environment,
    settle,
)
from .restart_02_test_inputs import (
    CANCEL_OPERATION, MAX_CONCURRENT_VERIFICATIONS, RETRACT_DESCRIPTION, SKILL_DESCRIPTION, STAGE,
    STATUS_OPERATION, SUBMIT_DESCRIPTION, WAIT_OPERATION,
)
RUN_OPERATIONS = (WAIT_OPERATION, STATUS_OPERATION, CANCEL_OPERATION)
RUN_EVENTS = {WAIT_OPERATION: "verification_wait", STATUS_OPERATION: "verification_status",
              CANCEL_OPERATION: "verification_cancel"}
from .restart_02_test_submission import SCHEMA_VERSION, validate_submission
from .submission_feedback import SubmissionFormatError


# The CLI fixed for the test (user decision, 2026-12-14). Training pinned 2.1.339 (claude_launch), which the
# auto-updater removed from the host; the test uses 2.1.346, kept outside the auto-updater's folder.
CLI_PATH = Path.home() / ".local/share/wmv/claude-2.1.346"
CLI_VERSION = "2.1.346"
CLI_SHA256 = "b76dfbed1b73751a5485bb8d44ea15325854909ac82010a77143b6210c220d06"
VERIFY_WAIT_SECONDS = 3600
TRIAL_WALL_SECONDS = 7 * 24 * 3600
LIMITS = {"token_limit": None, "elapsed_seconds": TRIAL_WALL_SECONDS, "elapsed_seconds_disclosed": False,
          "elapsed_seconds_excludes_usage_limit_pauses": True,
          "verification_wait_seconds": VERIFY_WAIT_SECONDS, "verification_time_limit_seconds": None,
          "concurrent_verifications": MAX_CONCURRENT_VERIFICATIONS,
          "tool_cpu_seconds": None, "memory_bytes": MEMORY_BYTES, "swap_limit_bytes": 0}
RESUME_PROMPT = "The usage limit has reset. Continue the trial."
# After a window's reset time, wait a little before checking it; recheck this often while it stays closed.
RESUME_MARGIN_SECONDS = 60
QUOTA_RECHECK_SECONDS = 900
# A pause whose account checks give no answer (expired login, account problem) for this long ends the trial.
UNKNOWN_QUOTA_LIMIT_SECONDS = 24 * 3600
VERIFICATION_ANSWER_KEYS = (*VERIFICATION_KEYS, "elapsed_seconds", "peak_memory_bytes")


# The CLI's own wording when the subscription stops a request (strings of CLI 2.1.346). Training relied on
# HTTP 429 or a refusing rate-limit status only; the wording is a fallback, not yet seen in a real session.
LIMIT_WORDING = re.compile(r"usage limit reached|hit your (session|usage|weekly) limit|out of (extra )?usage",
                           re.IGNORECASE)


class TestStreamMonitor(StreamMonitor):
    """The training checks, with the CLI version fixed for the test."""

    def limit_reached(self):
        found = super().limit_reached()
        result = self.result or {}
        if found is None and result.get("is_error") and LIMIT_WORDING.search(str(result.get("result") or "")):
            return "usage_limit_wording"
        return found

    def init_mismatch(self):
        mismatch = set(super().init_mismatch()) - {"claude_code_version"}
        if (self.init or {}).get("claude_code_version") != CLI_VERSION:
            mismatch.add("claude_code_version")
        return sorted(mismatch)


def test_claude_command(prompt, operations, mcp_config, *, resume=None):
    """The training command with session persistence on, so that a paused session can be resumed."""
    command = list(claude_command(prompt, operations, mcp_config, cli=CLI_PATH))
    command.remove("--no-session-persistence")
    if resume is not None:
        # The prompt must stay directly after -p; --resume takes one value and can follow it.
        command[3:3] = ["--resume", resume]
    return tuple(command)


class TestEvidence(Evidence):
    def __init__(self, directory, run_id, broker, arm):
        super().__init__(directory, run_id, broker)
        self.identity.update(stage=STAGE, arm=arm, cli_version=CLI_VERSION, cli_sha256=CLI_SHA256,
                             submission_validation={"version": SCHEMA_VERSION, "schema": "submission-schema.json"})
        self.checkpoint()

    def edit_submission(self, operation, arguments, call_id):
        if operation == "submit":
            text = arguments["text"]
            if len(text.encode()) > 128 * 1024:
                raise SubmissionFormatError("Submit at most 131072 bytes of UTF-8 JSON.")
            payload = validate_submission(text)
            pins, copies = {}, {}
            for name in referenced_artifact_paths(payload):
                try:
                    copies[name] = self.broker.artifact(name).read_bytes()
                except (OSError, PermissionError, ValueError) as error:
                    raise SubmissionFormatError(f"Referenced trial artifact is unavailable: {name}") from error
                pins[name] = hashlib.sha256(copies[name]).hexdigest()
            stem = f"submission-{self.sequence + 1:04d}"
            # The referenced files as they were at submission: the agent may change work/ afterwards.
            for name, data in copies.items():
                target = self.directory / "assets" / f"{stem}-files" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            write_json(self.directory / "assets" / f"{stem}-artifacts.json", pins)
        return RunEvidence.edit_submission(self, operation, arguments, call_id)


@dataclass
class Job:
    run: str
    operation: str
    call_id: str
    started: float
    started_at_utc: str
    task: asyncio.Task = None
    answer: dict = None
    denied: bool = False
    failed: bool = False
    evidence: str = None
    deliveries: list = field(default_factory=list)
    view: object = None  # The route broker of this run alone; cancelling it stops only this run.
    cancel_requested: bool = False
    snapshot: asyncio.Event = None  # Set once the run has copied the work files it uses.


def reset_epoch(rate_limit):
    """The latest reset time among the windows that refused, as epoch seconds, if the provider gave one."""
    if not isinstance(rate_limit, dict):
        return None
    windows = rate_limit.get("unifiedWindows")
    if not isinstance(windows, dict) or not windows:
        windows = {"window": rate_limit}
    resets = [window.get("resetsAt") for window in windows.values()
              if isinstance(window, dict) and not str(window.get("status", "")).startswith("allowed")]
    resets = [value for value in resets if isinstance(value, (int, float))]
    refused = not str(rate_limit.get("status", "")).startswith("allowed")
    if not resets and refused and isinstance(rate_limit.get("resetsAt"), (int, float)):
        # Only a refusing status makes the top-level reset time a reason to wait.
        resets = [rate_limit["resetsAt"]]
    return max(resets) if resets else None


def combined_usage(reports):
    """Sum the per-segment usage of a resumed session; a missing total makes the sum missing."""
    if len(reports) == 1:
        return dict(reports[0])
    combined = dict(reports[-1])
    for key in ("uncached_input_tokens_total", "cache_creation_input_tokens_total",
                "cache_read_input_tokens_total", "input_tokens_total", "output_tokens_total", "total_tokens",
                "total_cost_usd", "turns", "responses", "stream_lines"):
        values = [report.get(key) for report in reports]
        combined[key] = None if any(value is None for value in values) else sum(values)
    missing = [report.get("total_missing_reason") for report in reports if report.get("total_missing_reason")]
    combined["total_missing_reason"] = missing[0] if missing else None
    combined["usage_source"] = "sum_of_segments"
    combined["segments"] = reports
    return combined


def provider_open(rate_limit):
    """Whether the provider accepts requests again: every reported window is allowed. Resuming a paused trial
    uses this, not the launch thresholds, so that a trial does not wait for a window that still admits it."""
    if not isinstance(rate_limit, dict):
        return QuotaObservation("unknown")
    windows = rate_limit.get("unifiedWindows")
    if not isinstance(windows, dict) or not windows:
        windows = {"window": rate_limit}
    statuses = [window.get("status") if isinstance(window, dict) else None for window in windows.values()]
    if any(not isinstance(status, str) for status in statuses):
        return QuotaObservation("unknown")
    if all(status.startswith("allowed") for status in statuses):
        return QuotaObservation("available")
    reset = reset_epoch(rate_limit)
    return QuotaObservation("insufficient", None if reset is None else
                            time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(reset)))


async def check_account(scratch, quota_path, *, token_file=claude_launch.TOKEN_FILE, admission=True):
    """A no-tool session with the test's CLI confirms the login and reads the quota windows.

    admission=True applies the launch thresholds; False asks only whether the provider accepts requests."""
    with isolated_environment(scratch) as (home, control, _):
        command = isolated_command(home, control, claude_command("Reply with the single word OK.", (), None,
                                                                 cli=CLI_PATH),
                                   token_file=token_file, cli=CLI_PATH)
        proc = await asyncio.create_subprocess_exec(
            *command, cwd=control, env={"PATH": "/usr/bin:/bin"}, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=STREAM_LIMIT,
        )
        monitor = TestStreamMonitor(())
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
        "observed_at_utc": utc_now(), "exit_code": proc.returncode, "init_mismatch": mismatch,
        "preflight_stop_reason": reason, "preflight_stop_trigger": trigger, "provider": usage.get("provider"),
        "accepted": not mismatch and reason == "REVIEW_COMPLETED" and usage.get("provider") == "firstParty",
    }
    judge = assess_quota if admission else provider_open
    quota = judge(monitor.rate_limit) if account["accepted"] else QuotaObservation("unknown")
    write_json(quota_path, {"observed_at_utc": account["observed_at_utc"], "account": account,
                            "rate_limit": monitor.rate_limit, "status": quota.status,
                            "resets_at_utc": quota.resets_at})
    return account, quota


def session_tools(broker):
    """Every operation the agent sees, with the test's descriptions; registered by its digest."""
    tools = tool_specs(broker)
    for operation, description in broker.operation_descriptions.items():
        tools[operation]["description"] = description
    tools["submit"]["description"] = SUBMIT_DESCRIPTION
    tools["retract"]["description"] = RETRACT_DESCRIPTION
    if "read_skill" in tools:
        tools["read_skill"]["description"] = SKILL_DESCRIPTION
    return tools


class TestSession(ClaudeSession):
    def __init__(self, evidence, broker, cgroup, *, shutdown_seconds, wait_seconds, trial_seconds, quota_check):
        super().__init__(evidence, broker, cgroup, shutdown_seconds=shutdown_seconds)
        self.tools = session_tools(broker)
        self.monitor = TestStreamMonitor(self.tools)
        self.wait_seconds, self.trial_seconds = wait_seconds, trial_seconds
        self.quota_check = quota_check or self.check_quota
        self.jobs = {}
        self.ending = False
        self.stop_errors = 0  # Runs whose stop raised; each may have left a container to the end of the trial.
        self.relay_active = False
        self.segment_reports = []
        self.segment = 0
        self.deadline = None
        self.notice_offset = 0
        self.rehearsed_pauses = 0
        self.invalid_stop_reported = False
        # The trial clock stops during usage-limit pauses: the deadline moves by each pause's length.
        self.paused_since = None
        self.paused_seconds = 0.0

    # --- MCP connection: one at a time, but a resumed CLI connects again -----------------------

    async def serve_relay(self, reader, writer):
        if self.relay_active:
            self.evidence.event("mcp_extra_connection_refused")
            writer.close()
            return
        self.relay_active, self.relay_connected = True, False
        try:
            await super().serve_relay(reader, writer)
        finally:
            self.relay_active = False

    # --- verification as long runs ------------------------------------------------------------

    async def operation(self, request):
        params = request.get("params") or {}
        tool = params.get("name")
        if tool in self.broker.verifier_operations or tool in RUN_OPERATIONS:
            arguments = params.get("arguments")
            return await self.verification_operation(request, tool, {} if arguments is None else arguments)
        return await super().operation(request)

    def start_job(self, tool, arguments, call_id):
        job = Job(run=f"v{len(self.jobs) + 1:04d}", operation=tool, call_id=call_id,
                  started=time.monotonic(), started_at_utc=utc_now(), view=self.broker.verifier_view(tool),
                  snapshot=asyncio.Event())
        # The route brokers copy the work files first and stage the run's inputs next. Marking that step tells
        # when the copy is done; until then the call keeps the operation lock, so no write can meet the copy.
        stage, loop = getattr(job.view, "stage_invocation", None), asyncio.get_running_loop()
        if stage is None:
            job.snapshot.set()
        else:
            def staged(*arguments, **named):
                loop.call_soon_threadsafe(job.snapshot.set)
                return stage(*arguments, **named)
            job.view.stage_invocation = staged
        self.jobs[job.run] = job
        job.task = asyncio.create_task(self.run_job(job, arguments))
        self.evidence.event("verification_started", run=job.run, operation=tool, call_id=call_id,
                            running=[other.run for other in self.running_jobs()])
        return job

    def running_jobs(self):
        return [job for job in self.jobs.values() if job.task is not None and not job.task.done()]

    def invoke_run(self, job, arguments):
        return self.broker.invoke(job.operation, arguments, job.view)

    async def run_job(self, job, arguments):
        """Never raises: the outcome is kept on the job for whichever call delivers it."""
        try:
            answer = await asyncio.to_thread(self.invoke_run, job, arguments)
        except (ValueError, LookupError, PermissionError) as error:
            job.denied = True
            cause = error.__cause__ or error
            frames = traceback.extract_tb(cause.__traceback__)[-4:]
            self.evidence.event("verification_denied", operation=job.operation, call_id=job.call_id, run=job.run,
                                error_type=type(cause).__name__, error=str(cause)[:300],
                                origin=[f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in frames])
            return
        except Exception as error:
            job.failed = True
            oom = self.observed_oom()
            cause = error.__cause__ or error
            frames = traceback.extract_tb(cause.__traceback__)[-4:]
            # Stopping a container can fail when the run ends by itself at that moment. A run that was being
            # stopped on request, or with the trial, has no result either way, so that is not a trial failure.
            stopping = job.cancel_requested or self.ending or self.stop_reason is not None
            self.evidence.event("verification_error", operation=job.operation, call_id=job.call_id, run=job.run,
                                error_type=type(cause).__name__, error=str(cause)[:300], while_stopping=stopping,
                                origin=[f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in frames])
            self.stop_errors += stopping
            if oom or not stopping:
                await self.interrupt("OOM" if oom else "INFRASTRUCTURE_ERROR",
                                     "cgroup_memory_events" if oom else "verification")
            return
        self.verification_count += 1
        job.evidence = f"verification-{self.verification_count:04d}.json"
        write_json(self.evidence.directory / job.evidence, answer | {"run": job.run})
        charged = answer.get("tool_cpu_seconds")
        if charged is None:
            charged = answer.get("last_observed_tool_cpu_seconds")
        if charged is not None:
            self.tool_cpu_seconds += charged
        # A run stopped by cancel_verification says so; so does a run that the end of the trial stopped.
        status = "completed"
        if answer.get("budget_trigger") == "cancelled":
            status = "cancelled" if job.cancel_requested else "stopped"
        job.answer = {"status": status, "run": job.run} | {key: answer.get(key) for key in VERIFICATION_ANSWER_KEYS}
        if job.answer.get("peak_memory_bytes") is None:
            # The run's cgroup is usually gone at the final reading; the last sample taken while it ran stands in.
            job.answer["peak_memory_bytes"] = answer.get("last_observed_peak_memory_bytes")
        if answer.get("budget_trigger") == "time_limit":
            self.evidence.event("verification_time_limit", run=job.run, operation=job.operation,
                                time_limit_seconds=answer.get("time_limit_seconds"))
        self.evidence.event("verification_finished", run=job.run, operation=job.operation, evidence=job.evidence,
                            elapsed_seconds=time.monotonic() - job.started, status=status,
                            budget_trigger=answer.get("budget_trigger"))

    async def wait_unlocked(self, task):
        """Wait for a verifier without holding the operation lock, so other calls are served meanwhile.

        The relay takes operation_lock around each call; it is given back here for the wait and taken again
        before the answer is recorded, also when the wait is cancelled."""
        self.operation_lock.release()
        try:
            await asyncio.wait({task}, timeout=self.wait_seconds)
        finally:
            # The relay releases the lock after this call, so it must be held again whatever happens here.
            reacquire = asyncio.ensure_future(self.operation_lock.acquire())
            cancelled = False
            while not reacquire.done():
                try:
                    await asyncio.shield(reacquire)
                except asyncio.CancelledError:
                    cancelled = True
            if cancelled:
                raise asyncio.CancelledError

    def running_status(self, job):
        peak = None
        with suppress(OSError, KeyError, ValueError):
            peak = self.cgroup.snapshot()["peak_memory_bytes"]
        minutes = round(self.wait_seconds / 60)
        cpu = None
        with suppress(AttributeError, TypeError, ValueError):
            cpu = round(float(job.view.active_cpu), 1)
        return {"status": "running", "run": job.run, "operation": job.operation,
                "elapsed_seconds": round(time.monotonic() - job.started, 1), "run_cpu_seconds": cpu,
                "trial_peak_memory_bytes": peak, "running": [other.run for other in self.running_jobs()],
                "next": (f"Call wait_verification with this run to wait up to {minutes} more minutes, "
                         "verification_status to read its state without waiting, or cancel_verification to "
                         "stop it. Other operations remain available, including further verifications.")}

    async def verification_operation(self, request, tool, arguments):
        call_id = f"mcp-{request['id']}"
        started_at, start_elapsed = utc_now(), time.monotonic()
        extra, allowed = {}, False
        try:
            if (tool not in self.tools or not isinstance(arguments, dict) or self.stop_reason is not None
                    or self.monitor.result is not None
                    or set(arguments) != set(self.tools[tool]["inputSchema"]["required"])
                    or any(not isinstance(value, str) for value in arguments.values())):
                raise ValueError("unavailable operation")
            if tool in RUN_OPERATIONS:
                job = self.jobs.get(arguments["run"])
                if job is None:
                    raise _Answer("Operation denied. No verification of this trial has that run identifier.")
                self.evidence.event(RUN_EVENTS[tool], run=job.run, call_id=call_id, running=not job.task.done(),
                                    elapsed_seconds=time.monotonic() - job.started,
                                    **({"note": arguments["note"][:4000]} if "note" in arguments else {}))
                if tool == CANCEL_OPERATION and not job.task.done():
                    job.cancel_requested = True
                    job.view.cancel()
            elif len(running := self.running_jobs()) >= MAX_CONCURRENT_VERIFICATIONS:
                extra["busy_runs"] = [other.run for other in running]
                raise _Answer(f"Operation denied. {len(running)} verifications are running "
                              f"({', '.join(extra['busy_runs'])}), which is the most that run at the same time. "
                              "Wait for one with wait_verification or stop one with cancel_verification.")
            else:
                job = self.start_job(tool, arguments, call_id)
                copied = asyncio.ensure_future(job.snapshot.wait())
                try:
                    await asyncio.wait({job.task, copied}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    copied.cancel()
            extra["verification_run"] = job.run
            if not job.task.done() and tool != STATUS_OPERATION:
                await self.wait_unlocked(job.task)
            if not job.task.done():
                answer = self.running_status(job)
            elif job.cancel_requested and job.answer is None:
                # Cancelled before its container started, or the stop met the run's own end: nothing to return.
                answer = {"status": "cancelled", "run": job.run}
            elif job.denied:
                raise _Answer(VERIFY_DENIED if self.stop_reason is None else "Operation denied.")
            elif job.failed or job.answer is None:
                raise _Answer("Operation denied.")
            else:
                answer = job.answer
                extra["verification_evidence"] = job.evidence
            job.deliveries.append(call_id)
            extra["verification_status"] = answer["status"]
            text, allowed = json.dumps(answer, ensure_ascii=False), True
        except _Answer as reply:
            text = str(reply)
        except (ValueError, LookupError, PermissionError):
            text = "Operation denied."
        except asyncio.CancelledError:
            # The CLI exited (usage limit, stop) while this call waited; the verifier itself keeps its course.
            self.evidence.append("operations.jsonl", {
                "at_utc": utc_now(), "started_at_utc": started_at, "elapsed_seconds": time.monotonic() - start_elapsed,
                "tool_cpu_seconds": 0.0, "operation": tool, "allowed": False, "call_id": call_id,
                "cancelled": True, **extra})
            raise
        record = {"at_utc": utc_now(), "started_at_utc": started_at,
                  "elapsed_seconds": time.monotonic() - start_elapsed, "tool_cpu_seconds": 0.0,
                  "operation": tool, "allowed": allowed, "tool_cpu_measurement": "verifier_cpu_charged_at_finish",
                  "call_id": call_id, **extra}
        self.evidence.append("operations.jsonl", record)
        return {"content": [{"type": "text", "text": text}], "isError": not allowed}

    # --- supervision ------------------------------------------------------------------------------

    async def check_stops(self):
        try:
            reason = self.operator_stop()
        except (ValueError, OSError) as error:
            # A malformed stop file must not crash a trial that may be paused for days; it is reported once.
            if not self.invalid_stop_reported:
                self.invalid_stop_reported = True
                self.evidence.event("operator_stop_invalid", error=str(error)[:300])
            reason = None
        if reason is not None:
            await self.interrupt("OPERATOR_STOP", reason)
        elif self.observed_oom():
            await self.interrupt("OOM", "cgroup_memory_events")
        elif self.paused_since is None and time.monotonic() >= self.deadline:
            await self.interrupt("TRIAL_TIME_LIMIT", "trial_wall_clock")

    async def supervise(self):
        stream = asyncio.create_task(self.read_stream())
        try:
            while not stream.done():
                self.sample_trial()
                if self.stop_reason is None:
                    await self.check_stops()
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

    def begin_segment(self):
        self.monitor = TestStreamMonitor(self.tools)
        raw = self.evidence.directory / "provider-events.raw.jsonl"
        with raw.open("rb") as lines:
            self.notice_offset = sum(1 for _ in lines)
        self.evidence.event("segment_start", segment=self.segment, raw_line_offset=self.notice_offset)

    def end_segment(self):
        report = self.monitor.report() | {"segment": self.segment, "raw_line_offset": self.notice_offset}
        self.segment_reports.append(report)
        self.evidence.event("segment_end", segment=self.segment, exit_code=self.proc.returncode,
                            limit=self.monitor.limit_reached(), session_id=report["session_id"])

    def usage_limited(self):
        if self.stop_reason is not None or self.monitor.safety() is not None:
            return False
        # A rehearsal treats the end of early segments as a usage limit, to check resumption on the real CLI.
        return self.monitor.limit_reached() is not None or self.segment < self.rehearsed_pauses

    async def check_quota(self):
        with TemporaryDirectory(prefix="wmv-restart-02-test-quota-", dir="/tmp") as scratch:
            path = self.evidence.directory / f"quota-resume-{self.segment:03d}-{int(time.time())}.json"
            _, quota = await check_account(Path(scratch), path, admission=False)
        return quota

    async def pause_for_usage_limit(self):
        """Hold the trial, with its verifiers, until the provider accepts requests again. False if it stopped.

        The trial clock does not run meanwhile; operator stops and OOM still end the trial."""
        self.paused_since = time.monotonic()
        try:
            return await self.hold_until_open()
        finally:
            paused = time.monotonic() - self.paused_since
            self.paused_since = None
            self.paused_seconds += paused
            self.deadline += paused
            self.evidence.event("pause_ended", paused_seconds=paused, trial_paused_seconds=self.paused_seconds)

    async def hold_until_open(self):
        reset = reset_epoch(self.monitor.rate_limit)
        self.evidence.event("paused_for_usage_limit", segment=self.segment, trigger=self.monitor.limit_reached(),
                            resets_at_epoch=reset, rehearsal=self.monitor.limit_reached() is None)
        if reset is not None:
            check_at = reset + RESUME_MARGIN_SECONDS
        elif self.monitor.limit_reached() is None:
            check_at = time.time()  # a rehearsed pause: check at once
        else:
            check_at = time.time() + QUOTA_RECHECK_SECONDS
        unknown_since = None
        while True:
            while time.time() < check_at:
                self.sample_trial()
                await self.check_stops()
                if self.stop_reason is not None:
                    return False
                await asyncio.sleep(min(1.0, max(0.0, check_at - time.time())))
            try:
                quota = await self.quota_check()
            except Exception as error:  # a failed check is retried later; the pause must not end the trial
                self.evidence.event("usage_limit_check_failed", error_type=type(error).__name__,
                                    error=str(error)[:300])
                quota = QuotaObservation("unknown")
            self.evidence.event("usage_limit_check", status=quota.status, resets_at=quota.resets_at)
            if quota.status == "available":
                return True
            if quota.status != "unknown":
                unknown_since = None
            elif unknown_since is None:
                unknown_since = time.monotonic()
            elif time.monotonic() - unknown_since >= UNKNOWN_QUOTA_LIMIT_SECONDS:
                # The account gives no answer for a day; holding the trial longer would only keep verifiers busy.
                await self.interrupt("INFRASTRUCTURE_ERROR", "usage_limit_check_unknown")
                return False
            check_at = time.time() + QUOTA_RECHECK_SECONDS
            if quota.resets_at:
                with suppress(ValueError):
                    reopens = calendar.timegm(time.strptime(quota.resets_at, "%Y-%m-%dT%H:%M:%S+00:00"))
                    check_at = max(time.time() + RESUME_MARGIN_SECONDS, reopens + RESUME_MARGIN_SECONDS)

    async def release_pending_calls(self):
        """Calls the exited CLI left open would hold the operation lock; their verifiers keep running."""
        for task in tuple(self.operation_tasks):
            task.cancel()
        for outcome in await asyncio.gather(*tuple(self.operation_tasks), return_exceptions=True):
            if isinstance(outcome, Exception) and not isinstance(outcome, asyncio.CancelledError):
                self.evidence.event("operation_error", error_type=type(outcome).__name__)

    async def interrupt(self, reason, trigger):
        """Name the verifications the stop cuts short before it cancels them."""
        if self.stop_reason is None:
            running = [job.run for job in self.jobs.values() if job.task is not None and not job.task.done()]
            if running:
                self.evidence.event("verification_running_at_stop", runs=running, reason=reason)
        await super().interrupt(reason, trigger)

    async def finish_operations(self):
        running = [job for job in self.jobs.values() if not job.task.done()]
        if running:
            self.evidence.event("verification_running_at_end", runs=[job.run for job in running])
        self.ending = True
        if self.operation_tasks or running:
            self.broker.cancel()
        await super().finish_operations()
        for outcome in await asyncio.gather(*(job.task for job in self.jobs.values()), return_exceptions=True):
            if isinstance(outcome, Exception):
                self.evidence.event("operation_error", error_type=type(outcome).__name__)

    def result(self, started):
        if self.proc is None:
            # The trial failed before any CLI process started; the base reads the exit code from it.
            self.proc = SimpleNamespace(returncode=None)
        result = super().result(started)
        usage = combined_usage([*self.segment_reports]) if self.segment_reports else result["usage"]
        usage.update(elapsed_seconds=result["usage"]["elapsed_seconds"], tool_cpu_seconds=self.tool_cpu_seconds,
                     tool_invocations_file="operations.jsonl",
                     elapsed_seconds_coverage="monotonic_session_start_to_process_exit")
        notice = result.get("provider_safety_notice")
        if notice is not None:
            notice = notice | {"segment": self.segment, "raw_line": notice["line"] + self.notice_offset}
            self.evidence.identity["provider_safety_notice"] = notice
            self.evidence.checkpoint()
        return result | {"usage": usage, "provider_safety_notice": notice, "segments": len(self.segment_reports),
                         "verification_runs": len(self.jobs), "verification_stop_errors": self.stop_errors,
                         "usage_limit_paused_seconds": self.paused_seconds}


class _Answer(Exception):
    """A refusal whose text the agent should see."""


async def stop_process(session, cgroup, shutdown_seconds, *, whole_trial):
    try:
        await asyncio.wait_for(session.proc.wait(), timeout=shutdown_seconds)
    except TimeoutError:
        if whole_trial:
            with suppress(OSError, RuntimeError, subprocess.SubprocessError):
                cgroup.kill()
        with suppress(ProcessLookupError):
            session.proc.kill()
        await session.proc.wait()


def keep_transcript(home, run_directory):
    """The CLI's persisted conversation, kept with the originals."""
    sessions = home / ".claude" / "projects"
    if sessions.is_dir():
        target = run_directory / "cli-session"
        for path in sorted(sessions.rglob("*.jsonl")):
            destination = target / path.relative_to(sessions)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, destination)


async def run_test_session(*, run_id, run_directory, scratch, prompt, broker, cgroup, arm, on_turn_request=None,
                           command_builder=None, shutdown_seconds=10.0, wait_seconds=VERIFY_WAIT_SECONDS,
                           trial_seconds=TRIAL_WALL_SECONDS, quota_check=None, rehearsed_pauses=0):
    """Run one test trial. command_builder replaces the real CLI in synthetic transport checks.

    rehearsed_pauses > 0 is only for environment checks: the first segments then end as if the usage limit
    had been reached, so that resumption runs on the real CLI. Registered trials use 0.
    """
    run_directory = Path(run_directory)
    if (cgroup is None or cgroup.before["effective_memory_limit_bytes"] != MEMORY_BYTES
            or cgroup.before["effective_swap_limit_bytes"] != 0):
        raise ValueError("the effective trial cgroup memory or swap limit did not match")
    evidence = TestEvidence(run_directory, run_id, broker, arm)
    evidence.identity.update(effective_limits=LIMITS | {"elapsed_seconds": trial_seconds,
                                                        "verification_wait_seconds": wait_seconds},
                             tool_id=broker.tool_id, tool_ids=list(broker.tool_ids),
                             system_prompt_sha256=hashlib.sha256(claude_launch.SYSTEM_PROMPT.encode()).hexdigest())
    evidence.checkpoint()
    (run_directory / "provider-events.raw.jsonl").touch(mode=0o600, exist_ok=False)
    session = TestSession(evidence, broker, cgroup, shutdown_seconds=shutdown_seconds, wait_seconds=wait_seconds,
                          trial_seconds=trial_seconds, quota_check=quota_check)
    session.rehearsed_pauses = rehearsed_pauses
    post_exit = None
    with isolated_environment(Path(scratch)) as (home, control, socket_path):
        server = await asyncio.start_unix_server(session.serve_relay, path=socket_path, limit=STREAM_LIMIT)
        os.chmod(socket_path, 0o600)
        write_json(run_directory / "cgroup-before.json", cgroup.before)
        started = time.monotonic()
        session.deadline = started + trial_seconds
        evidence.event("session_start", monotonic_seconds=started, boot_id=BOOT_ID.read_text().strip())
        if on_turn_request is not None:
            on_turn_request()
        evidence.event("turn_request")
        resume = None
        with (run_directory / "cli-stderr.log").open("xb") as stderr:
            try:
                if command_builder is None and file_hash(CLI_PATH) != CLI_SHA256:
                    raise RuntimeError(f"the fixed CLI {CLI_VERSION} is missing or changed")
                while True:
                    session.begin_segment()
                    text = prompt if resume is None else RESUME_PROMPT
                    inner = test_claude_command(text, tuple(session.tools), control / "mcp.json", resume=resume)
                    command = (isolated_command(home, control, inner, cli=CLI_PATH) if command_builder is None
                               else command_builder(home, control, inner))
                    session.proc = await asyncio.create_subprocess_exec(
                        *cgroup.command(*command), cwd=control, env={"PATH": "/usr/bin:/bin"},
                        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=stderr,
                        start_new_session=True, limit=STREAM_LIMIT,
                    )
                    await session.supervise()
                    await stop_process(session, cgroup, shutdown_seconds, whole_trial=False)
                    session.end_segment()
                    if not session.usage_limited():
                        break
                    # Processes the exited CLI left in its scope would hold trial memory during the pause.
                    try:
                        await asyncio.to_thread(cgroup.kill)
                    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                        evidence.event("scope_stop_failed", error_type=type(error).__name__)
                    resume = (session.monitor.init or {}).get("session_id")
                    if resume is None:
                        evidence.event("resume_unavailable", reason="no_session_id")
                        break
                    await session.release_pending_calls()
                    if not await session.pause_for_usage_limit():
                        break
                    session.segment += 1
                    evidence.event("resumed_after_usage_limit", segment=session.segment, session_id=resume)
            except Exception as error:
                # The terminal record must still be written, also after a failure during a long pause.
                evidence.event("session_error", error_type=type(error).__name__, error=str(error)[:300])
                await session.interrupt("INFRASTRUCTURE_ERROR", "runner")
            finally:
                await session.finish_operations()
                server.close()
                if session.proc is not None and session.proc.returncode is None:
                    await stop_process(session, cgroup, shutdown_seconds, whole_trial=True)
                with suppress(OSError):
                    keep_transcript(home, run_directory)
                try:
                    post_exit = await asyncio.to_thread(settle, cgroup)
                except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                    evidence.event("post_exit_sample_unavailable", error_type=type(error).__name__)
                if post_exit is not None:
                    write_json(run_directory / "cgroup-post-exit.json", post_exit)
                evidence.event("process_exited", exit_code=session.proc.returncode if session.proc else None,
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
