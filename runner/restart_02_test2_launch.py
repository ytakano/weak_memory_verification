"""One trial session of restart-02's second test (test2): the CLI in the trial container, supervised.

What this module adds to the earlier stages:
- the CLI runs inside the trial container (docker exec as agent) with the default system prompt and the
  built-in tools; there is no MCP server and no broker;
- the session reads the stream as before (provider-events.raw.jsonl), checks the init event for the arm,
  pauses at a usage limit and resumes the same conversation with the fixed sentence once the provider
  accepts requests again; the container, with any background process, stays up meanwhile;
- operator stop, OOM (the trial slice's memory events) and the one-week limit end the trial by killing the
  container; submissions are served by SubmitService and survive any ending.

`run_trial_session` returns the result and writes it to claude-result.json. Collecting the container
(inventory, diff, exports) and tearing down the network are done by `collect_trial`, which runs after any
ending, also after a failure.
"""

import asyncio
import calendar
from contextlib import suppress
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from .claude_launch import MODEL, StreamMonitor, parse_line
from .codex_launch import utc_now, write_json
from .recovery import QuotaObservation
from .restart_02_launch import GENERATION, STREAM_LIMIT
from .restart_02_test_launch import (
    CLI_VERSION, LIMIT_WORDING, QUOTA_RECHECK_SECONDS, RESUME_MARGIN_SECONDS, RESUME_PROMPT, TRIAL_WALL_SECONDS,
    UNKNOWN_QUOTA_LIMIT_SECONDS, combined_usage, reset_epoch,
)
from .restart_02_test2_images import STAGE
from .restart_02_test2_inputs import (
    ARMS, CONTAINER_CLI, DISALLOWED_TOOLS, EXPECTED_TOOLS, SKILL_NAME, SKILL_PATH, TREATMENT, cli_command,
)
from .restart_02_test2_inventory import build_inventory, stream_tool_calls
from .restart_02_test2_network import summarize
from .restart_02_test2_sandbox import cgroup_snapshot


MEMORY_BYTES = 8 * 2**30
LIMITS = {"token_limit": None, "elapsed_seconds": TRIAL_WALL_SECONDS, "elapsed_seconds_disclosed": False,
          "elapsed_seconds_excludes_usage_limit_pauses": True, "memory_bytes": MEMORY_BYTES, "swap_limit_bytes": 0,
          "memory_scope": "the whole trial container (CLI, every command, every background process)",
          "memory_disclosed_to": ["vanilla_skill_env (environment.md)"]}
OUTCOME_KEYS = ("subtype", "terminal_reason", "stop_reason", "is_error", "api_error_status", "safety_stops",
                "num_turns", "permission_denials")


class Test2Monitor(StreamMonitor):
    """Stream accounting with the init check of test2: built-in tools, no MCP, the arm's skill."""

    def __init__(self, arm, model=MODEL):
        super().__init__(())
        if arm not in ARMS:
            raise ValueError(f"unknown arm {arm}")
        self.arm = arm
        self.model = model

    def limit_reached(self):
        found = super().limit_reached()
        result = self.result or {}
        if found is None and result.get("is_error") and LIMIT_WORDING.search(str(result.get("result") or "")):
            return "usage_limit_wording"
        return found

    def skills(self):
        init = self.init or {}
        names = []
        for item in (init.get("skills") or []) + (init.get("slash_commands") or []):
            name = item.get("name") if isinstance(item, dict) else item
            if isinstance(name, str):
                names.append(name)
        return names

    def init_mismatch(self):
        init = self.init or {}
        tools = init.get("tools") or []
        checks = {
            "model": init.get("model") == self.model,
            "claude_code_version": init.get("claude_code_version") == CLI_VERSION,
            "mcp_servers": not init.get("mcp_servers"),
            "no_mcp_tools": not any(str(tool).startswith("mcp__") for tool in tools),
            "disallowed_tools_absent": not set(DISALLOWED_TOOLS) & set(tools),
            "bash_present": "Bash" in tools,
            "expected_tools": EXPECTED_TOOLS is None or sorted(tools) == sorted(EXPECTED_TOOLS),
            "permission_mode": init.get("permissionMode") in (None, "bypassPermissions"),
            "memory_paths": not init.get("memory_paths"),
            "skill": (SKILL_NAME in self.skills()) == (self.arm == TREATMENT),
        }
        return sorted(name for name, passed in checks.items() if not passed)


def skill_reads(stream_paths):
    """How the treatment's skill was read: a Skill tool call naming it, or a file read of SKILL.md."""
    reads = []
    for call in stream_tool_calls(stream_paths):
        data = call["input"]
        text = json.dumps(data, ensure_ascii=False)
        if call["tool"] == "Skill" and SKILL_NAME in text:
            reads.append({"via": "Skill", "tool_use_id": call["id"], "is_error": (call["result"] or {}).get("is_error")})
        elif call["tool"] in ("Read", "Bash", "Grep") and SKILL_PATH.split("/", 1)[1] in text:
            reads.append({"via": call["tool"], "tool_use_id": call["id"],
                          "is_error": (call["result"] or {}).get("is_error")})
    return {"read": any(item["is_error"] is False for item in reads), "reads": reads}


class Trial2Session:
    def __init__(self, *, run_id, directory, arm, container, egress, slice_path, quota_check,
                 shutdown_seconds=10.0, trial_seconds=TRIAL_WALL_SECONDS, command_builder=None, submit_service=None,
                 model=MODEL):
        self.run_id = run_id
        self.model = model
        self.directory = Path(directory)
        self.arm = arm
        self.container = container
        self.egress = egress
        self.slice_path = Path(slice_path) if slice_path else None
        self.quota_check = quota_check
        self.shutdown_seconds = shutdown_seconds
        self.trial_seconds = trial_seconds
        self.command_builder = command_builder
        self.submit_service = submit_service
        self.monitor = Test2Monitor(arm, model)
        self.proc = None
        self.stop_reason = self.stop_trigger = None
        self.kill_deadline = None
        self.segment = 0
        self.segment_reports = []
        self.paused_since = None
        self.paused_seconds = 0.0
        self.deadline = None
        self.before = None
        self.last_snapshot = 0.0
        self.invalid_stop_reported = False
        self.notice_offset = 0
        self.identity = {"generation": GENERATION, "stage": STAGE, "run_id": run_id, "arm": arm,
                         "cli_version": CLI_VERSION, "model_id": model, "session_id": None}

    # --- records ----------------------------------------------------------------------------

    def event(self, kind, **fields):
        with (self.directory / "session-events.jsonl").open("a", encoding="utf-8") as output:
            output.write(json.dumps({"at_utc": utc_now(), "event": kind, **fields}, ensure_ascii=False) + "\n")

    def checkpoint(self):
        write_json(self.directory / "session.json", self.identity)

    # --- supervision ------------------------------------------------------------------------

    def snapshot(self):
        return cgroup_snapshot(self.slice_path) if self.slice_path else None

    def observed_oom(self):
        if self.slice_path is None or self.before is None:
            return False
        try:
            events = self.snapshot()["memory_events"]
        except OSError:
            return False
        before = self.before["memory_events"]
        return any(events.get(name, 0) > before.get(name, 0) for name in ("oom_kill", "oom_group_kill"))

    def sample(self):
        now = time.monotonic()
        if self.slice_path is not None and now - self.last_snapshot >= 1:
            self.last_snapshot = now
            with suppress(OSError):
                write_json(self.directory / "resources.last.json", {"monotonic_seconds": now, "sample": self.snapshot()})

    def operator_stop(self):
        path = self.directory / "operator-stop.json"
        if not path.exists():
            return None
        record = json.loads(path.read_bytes())
        if (record.get("generation") != GENERATION or record.get("run_id") != self.run_id
                or not isinstance(record.get("reason"), str) or not record["reason"].strip()):
            raise ValueError("operator stop request has invalid identity or reason")
        return record["reason"]

    async def interrupt(self, reason, trigger):
        if self.stop_reason is not None:
            return
        self.stop_reason, self.stop_trigger = reason, trigger
        self.kill_deadline = time.monotonic() + self.shutdown_seconds
        self.event("stop_requested", reason=reason, trigger=trigger, observed_responses=len(self.monitor.messages))
        if self.container is not None:
            # What was still running when the trial was stopped, before the container goes (collection comes
            # after the kill in this case).
            try:
                processes = await asyncio.to_thread(self.container.processes)
                write_json(self.directory / "processes-at-end.json",
                           {"at_utc": utc_now(), "taken": f"when the trial was stopped ({reason})",
                            "processes": processes})
            except Exception as error:  # the container may already be gone (for example after an OOM kill)
                self.event("processes_snapshot_failed", error=f"{type(error).__name__}: {error}"[:300])
            await asyncio.to_thread(self.container.kill)

    async def check_stops(self):
        try:
            reason = self.operator_stop()
        except (ValueError, OSError) as error:
            if not self.invalid_stop_reported:
                self.invalid_stop_reported = True
                self.event("operator_stop_invalid", error=str(error)[:300])
            reason = None
        if reason is not None:
            await self.interrupt("OPERATOR_STOP", reason)
        elif self.observed_oom():
            await self.interrupt("OOM", "cgroup_memory_events")
        elif self.paused_since is None and time.monotonic() >= self.deadline:
            await self.interrupt("TRIAL_TIME_LIMIT", "trial_wall_clock")
        elif self.container is not None and self.command_builder is None and not await asyncio.to_thread(
                self.container.running):
            await self.interrupt("INFRASTRUCTURE_ERROR", "container_stopped")

    async def read_stream(self):
        with (self.directory / "provider-events.raw.jsonl").open("ab") as output:
            while line := await self.proc.stdout.readline():
                output.write(line if line.endswith(b"\n") else line + b"\n")
                output.flush()
                event = parse_line(line)
                kind = self.monitor.observe(event) if event is not None else None
                if kind == "init":
                    self.identity.update(self.monitor.identity())
                    self.identity["skills"] = self.monitor.skills()
                    self.checkpoint()
                    mismatch = self.monitor.init_mismatch()
                    self.event("session_init", segment=self.segment, session_id=self.monitor.init.get("session_id"),
                               mismatch=mismatch, tools=self.monitor.init.get("tools"))
                    if mismatch:
                        await self.interrupt("INFRASTRUCTURE_ERROR", "init_mismatch_" + "_".join(mismatch))
                elif kind == "refusal":
                    self.event("provider_refusal", line=self.monitor.lines)
                elif kind == "result":
                    result = self.monitor.result
                    self.event("terminal", segment=self.segment, subtype=result.get("subtype"),
                               terminal_reason=result.get("terminal_reason"), is_error=result.get("is_error"))
                if kind in ("assistant", "refusal", "result"):
                    write_json(self.directory / "usage.normalized.json", self.monitor.report())

    async def supervise(self):
        stream = asyncio.create_task(self.read_stream())
        try:
            while not stream.done():
                self.sample()
                if self.stop_reason is None:
                    await self.check_stops()
                elif time.monotonic() >= self.kill_deadline:
                    self.event("interrupt_grace_expired")
                    with suppress(ProcessLookupError):
                        self.proc.kill()
                    break
                await asyncio.wait([stream], timeout=0.1)
        finally:
            if not stream.done():
                stream.cancel()
            with suppress(asyncio.CancelledError):
                await stream

    # --- usage-limit pause --------------------------------------------------------------------

    def usage_limited(self):
        if self.stop_reason is not None or self.monitor.safety() is not None:
            return False
        return self.monitor.limit_reached() is not None or self.segment < self.rehearsed_pauses

    rehearsed_pauses = 0

    async def pause_for_usage_limit(self):
        self.paused_since = time.monotonic()
        try:
            return await self.hold_until_open()
        finally:
            paused = time.monotonic() - self.paused_since
            self.paused_since = None
            self.paused_seconds += paused
            self.deadline += paused
            self.event("pause_ended", paused_seconds=paused, trial_paused_seconds=self.paused_seconds)

    async def hold_until_open(self):
        reset = reset_epoch(self.monitor.rate_limit)
        self.event("paused_for_usage_limit", segment=self.segment, trigger=self.monitor.limit_reached(),
                   resets_at_epoch=reset, rehearsal=self.monitor.limit_reached() is None)
        if reset is not None:
            check_at = reset + RESUME_MARGIN_SECONDS
        elif self.monitor.limit_reached() is None:
            check_at = time.time()
        else:
            check_at = time.time() + QUOTA_RECHECK_SECONDS
        unknown_since = None
        while True:
            while time.time() < check_at:
                self.sample()
                await self.check_stops()
                if self.stop_reason is not None:
                    return False
                await asyncio.sleep(min(1.0, max(0.0, check_at - time.time())))
            try:
                quota = await self.quota_check(self.segment)
            except Exception as error:  # a failed check is retried; the pause must not end the trial
                self.event("usage_limit_check_failed", error_type=type(error).__name__, error=str(error)[:300])
                quota = QuotaObservation("unknown")
            self.event("usage_limit_check", status=quota.status, resets_at=quota.resets_at)
            if quota.status == "available":
                return True
            if quota.status != "unknown":
                unknown_since = None
            elif unknown_since is None:
                unknown_since = time.monotonic()
            elif time.monotonic() - unknown_since >= UNKNOWN_QUOTA_LIMIT_SECONDS:
                await self.interrupt("INFRASTRUCTURE_ERROR", "usage_limit_check_unknown")
                return False
            check_at = time.time() + QUOTA_RECHECK_SECONDS
            if quota.resets_at:
                with suppress(ValueError):
                    reopens = calendar.timegm(time.strptime(quota.resets_at, "%Y-%m-%dT%H:%M:%S+00:00"))
                    check_at = max(time.time() + RESUME_MARGIN_SECONDS, reopens + RESUME_MARGIN_SECONDS)

    # --- one session ---------------------------------------------------------------------------

    def command(self, prompt, resume):
        argv = cli_command(prompt, resume=resume, model=self.model)
        if self.command_builder is not None:
            return self.command_builder(argv, self)
        return self.container.cli_exec(argv, self.egress.placeholder)

    async def run(self, prompt, on_turn_request=None):
        (self.directory / "provider-events.raw.jsonl").touch(mode=0o600, exist_ok=False)
        self.checkpoint()
        self.before = self.snapshot()
        if self.before is not None:
            write_json(self.directory / "cgroup-before.json", self.before)
        started = time.monotonic()
        self.deadline = started + self.trial_seconds
        self.event("session_start", monotonic_seconds=started)
        if on_turn_request is not None:
            on_turn_request()
        self.event("turn_request")
        resume = None
        with (self.directory / "cli-stderr.log").open("ab") as stderr:
            try:
                while True:
                    self.monitor = Test2Monitor(self.arm, self.model)
                    with (self.directory / "provider-events.raw.jsonl").open("rb") as lines:
                        self.notice_offset = sum(1 for _ in lines)
                    self.event("segment_start", segment=self.segment, raw_line_offset=self.notice_offset)
                    self.proc = await asyncio.create_subprocess_exec(
                        *self.command(prompt if resume is None else RESUME_PROMPT, resume),
                        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=stderr,
                        start_new_session=True, limit=STREAM_LIMIT, env={"PATH": "/usr/bin:/bin"})
                    await self.supervise()
                    try:
                        await asyncio.wait_for(self.proc.wait(), timeout=self.shutdown_seconds)
                    except TimeoutError:
                        with suppress(ProcessLookupError):
                            self.proc.kill()
                        await self.proc.wait()
                    report = self.monitor.report() | {"segment": self.segment, "raw_line_offset": self.notice_offset}
                    self.segment_reports.append(report)
                    self.event("segment_end", segment=self.segment, exit_code=self.proc.returncode,
                               limit=self.monitor.limit_reached(), session_id=report["session_id"])
                    if not self.usage_limited():
                        break
                    resume = (self.monitor.init or {}).get("session_id")
                    if resume is None:
                        self.event("resume_unavailable", reason="no_session_id")
                        break
                    if not await self.pause_for_usage_limit():
                        break
                    self.segment += 1
                    self.event("resumed_after_usage_limit", segment=self.segment, session_id=resume)
            except Exception as error:
                self.event("session_error", error_type=type(error).__name__, error=str(error)[:300])
                await self.interrupt("INFRASTRUCTURE_ERROR", "runner")
            finally:
                if self.proc is not None and self.proc.returncode is None:
                    with suppress(ProcessLookupError):
                        self.proc.kill()
                    await self.proc.wait()
                self.event("process_exited", exit_code=self.proc.returncode if self.proc else None,
                           monotonic_seconds=time.monotonic())
        return self.result(started)

    def result(self, started):
        submitted = bool(self.submit_service and self.submit_service.accepted)
        usage = combined_usage(self.segment_reports) if self.segment_reports else self.monitor.report()
        usage.update(elapsed_seconds=time.monotonic() - started,
                     elapsed_seconds_coverage="monotonic_session_start_to_process_exit")
        reason, trigger = self.stop_reason, self.stop_trigger
        if reason is None:
            reason, trigger = self.monitor.classify(submitted)
        notice = self.monitor.safety()
        if notice is not None:
            notice = notice | {"segment": self.segment, "raw_line": notice["line"] + self.notice_offset}
        final = self.monitor.result or {}
        return {**self.identity, "usage": usage, "stop_reason": reason, "stop_trigger": trigger,
                "exit_code": self.proc.returncode if self.proc else None, "provider_safety_notice": notice,
                "provider_result": {key: final.get(key) for key in OUTCOME_KEYS} if final else None,
                "turn_delivery": "confirmed" if self.segment_reports and any(
                    report.get("responses") for report in self.segment_reports) or final else "unconfirmed",
                "segments": len(self.segment_reports), "usage_limit_paused_seconds": self.paused_seconds,
                "submitted": submitted, "session_events": "session-events.jsonl"}


async def run_trial_session(*, run_id, directory, arm, prompt, container, egress, slice_path, submit_service,
                            quota_check, on_turn_request=None, command_builder=None, shutdown_seconds=10.0,
                            trial_seconds=TRIAL_WALL_SECONDS, rehearsed_pauses=0, model=MODEL):
    """Run the conversation of one trial; returns the result (also written to claude-result.json).

    rehearsed_pauses > 0 only in environment checks: the first segments then end as if the usage limit had
    been reached, so that resumption runs on the real CLI."""
    session = Trial2Session(run_id=run_id, directory=directory, arm=arm, container=container, egress=egress,
                            slice_path=slice_path, quota_check=quota_check, shutdown_seconds=shutdown_seconds,
                            trial_seconds=trial_seconds, command_builder=command_builder,
                            submit_service=submit_service, model=model)
    session.rehearsed_pauses = rehearsed_pauses
    if slice_path is not None:
        before = cgroup_snapshot(slice_path)
        if before["memory_limit_bytes"] != MEMORY_BYTES or before["swap_limit_bytes"] != 0:
            raise ValueError("the trial slice's memory or swap limit did not match")
    session.identity["effective_limits"] = LIMITS | {"elapsed_seconds": trial_seconds}
    result = await session.run(prompt, on_turn_request)
    write_json(Path(directory) / "usage.normalized.json", result["usage"])
    write_json(Path(directory) / "claude-result.json", result)
    return result


def read_json_or_none(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def collect_trial(*, directory, arm, container, egress, slice_path, before, inventory_start, result=None):
    """After any ending: stop everything in the container, take the inventory, the diff and the exports, then
    remove the container and the network. Each step is recorded; a failed step does not skip the others."""
    directory = Path(directory)
    steps = {}

    def step(name, function):
        try:
            steps[name] = {"ok": True, "value": function()}
        except Exception as error:  # every later step still runs
            steps[name] = {"ok": False, "error": f"{type(error).__name__}: {error}"[:500]}
        return steps[name].get("value")

    if container is not None:
        # What was still running at the end (for example verification runs), before anything is stopped. A stop
        # of the trial (time limit, OOM, operator) takes the snapshot before it kills the container.
        taken = read_json_or_none(directory / "processes-at-end.json")
        if taken and taken.get("processes") is not None:
            steps["processes_at_end"] = {"ok": True, "value": taken.get("taken")}
        elif not container.running():
            steps["processes_at_end"] = {"ok": True, "value": "container not running at collection; no snapshot"}
            write_json(directory / "processes-at-end.json", {"at_utc": utc_now(), "taken": None,
                                                             "processes": None,
                                                             "note": "the container had stopped before collection"})
        else:
            processes = step("processes_at_end", container.processes)
            write_json(directory / "processes-at-end.json", {"at_utc": utc_now(), "taken": "at collection",
                                                             "processes": processes})
        step("kill", container.kill)
        post = step("cgroup_post_exit", lambda: cgroup_snapshot(slice_path) if slice_path else None)
        if post is not None:
            write_json(directory / "cgroup-post-exit.json", post)
        # A fresh start runs only `sleep infinity`; nothing of the agent runs while the probe reads.
        step("restart_for_collection", lambda: subprocess.run(("docker", "start", container.name), check=True,
                                                              capture_output=True, timeout=120).returncode)
        inventory_end = step("inventory_end", container.inventory)
        write_json(directory / "inventory-end.json", inventory_end)
        diff = step("docker_diff", container.diff)
        (directory / "docker-diff.txt").write_text("\n".join(diff or []) + "\n")
        exports = {}
        for name, path in (("workspace", "/work"), ("home-claude", "/home/agent/.claude"),
                           ("tmp-claude", "/tmp/claude-1000")):
            exports[name] = step(f"export_{name}", lambda path=path, name=name: container.export(
                path, directory / "exports" / name))
        write_json(directory / "exports.json", exports)
        sessions = directory / "exports/home-claude/projects"
        if sessions.is_dir():
            target = directory / "cli-session"
            for path in sorted(sessions.rglob("*.jsonl")):
                destination = target / path.relative_to(sessions)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, destination)
        step("remove", container.remove)
    else:
        inventory_end, diff = None, None
    if egress is not None:
        step("network_stop", egress.stop)
        network = step("network_summary", lambda: summarize(egress.log_path))
        write_json(directory / "network-summary.json", network)
    streams = [directory / "provider-events.raw.jsonl", *sorted((directory / "cli-session").rglob("*.jsonl"))]
    inventory = step("tool_inventory", lambda: build_inventory(
        arm=arm, before=inventory_start, after=inventory_end, docker_diff=diff, stream_paths=streams,
        proxy_log=egress.log_path if egress else directory / "network/requests.jsonl",
        tmp_export=directory / "exports/tmp-claude", workspace_export=directory / "exports/workspace"))
    write_json(directory / "tool-inventory.json", inventory)
    if arm == TREATMENT:
        write_json(directory / "skill-read.json", step("skill_read", lambda: skill_reads(streams)))
    write_json(directory / "collection.json", {key: {"ok": value["ok"], **({"error": value["error"]}
                                                                          if not value["ok"] else {})}
                                               for key, value in steps.items()})
    return steps


STATE_ROOT = Path.home() / ".local/state/wmv/restart-02-test2"


def execute_trial(*, run_id, directory, arm, prompt, stage, image, proxy_image, slice_name, quota_check,
                  on_turn_request=None, command_builder=None, rehearsed_pauses=0, token_file=None,
                  rules=None, trial_seconds=TRIAL_WALL_SECONDS, shutdown_seconds=10.0, name=None, state_root=None,
                  model=MODEL):
    """Set up one trial's network, workspace, submit service and container; run the session; collect.

    stage(workspace) fills the fresh workspace folder. slice_name is the trial's systemd slice (None only in
    checks that do not need one). Returns (result, collection steps)."""
    from .restart_02_test2_network import RULES, Egress
    from .restart_02_test2_sandbox import CGROUP_FS, TrialContainer
    from .restart_02_test2_submission import SubmitService
    from .restart_02_test_launch import CLI_PATH
    from .claude_launch import TOKEN_FILE

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # Short: the submit socket's path must stay within the 107 bytes of a unix socket address.
    state = Path(state_root or STATE_ROOT) / run_id.replace("-", "")[:20]
    state.mkdir(mode=0o700, parents=True, exist_ok=False)
    workspace, sockets, private = state / "work", state / "submit", state / "private"
    private.mkdir(mode=0o700)
    stage(workspace)
    name = name or "wmvt2-" + run_id.replace("-", "")[:24]
    egress = Egress(name, directory / "network", private, proxy_image=proxy_image, rules=rules or RULES,
                    token_file=token_file or TOKEN_FILE)
    service = SubmitService(sockets, workspace, directory / "submissions",
                            on_event=lambda kind, **fields: None)
    container = None
    slice_path = CGROUP_FS / slice_name if slice_name else None
    result, steps, inventory_start = None, {}, None
    try:
        egress.start()
        service.start()
        container = TrialContainer(name, image=image, workspace=workspace, socket_directory=sockets, cli_path=CLI_PATH,
                                   cgroup_parent=slice_name, network_arguments=egress.container_arguments(),
                                   run_id=run_id).create()
        write_json(directory / "container.json", {"name": container.name, "id": container.id, "image": image,
                                                  "cgroup_parent": slice_name, "proxy_image": proxy_image})
        inventory_start = container.inventory()
        write_json(directory / "inventory-start.json", inventory_start)
        result = asyncio.run(run_trial_session(
            run_id=run_id, directory=directory, arm=arm, prompt=prompt, container=container, egress=egress,
            slice_path=slice_path, submit_service=service, quota_check=quota_check, on_turn_request=on_turn_request,
            command_builder=command_builder, shutdown_seconds=shutdown_seconds, trial_seconds=trial_seconds,
            rehearsed_pauses=rehearsed_pauses, model=model))
    finally:
        service.stop()
        steps = collect_trial(directory=directory, arm=arm, container=container, egress=egress, slice_path=slice_path,
                              before=None, inventory_start=inventory_start, result=result)
        # The live workspace may hold files that root created in the container; the export keeps the content.
        with suppress(Exception):
            from .restart_02_test2_sandbox import clear_workspace
            clear_workspace(workspace, image)
        shutil.rmtree(private, ignore_errors=True)
        with suppress(OSError):
            shutil.rmtree(sockets, ignore_errors=True)
            state.rmdir()
    return result, steps
