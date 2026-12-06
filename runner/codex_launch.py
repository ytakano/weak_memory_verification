"""P2 Codex App Server transport and launch evidence for a single fresh turn."""

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import tempfile
import time
from collections.abc import Mapping
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path

from environment.read_codex_quota import observe, read_response, send, stop

from .app_usage import TURN_COMPLETED, USAGE_UPDATED, UsageMonitor
from .recovery import QuotaObservation
from .submission_feedback import SubmissionFormatError, validate_submission


CLI_VERSION = "0.174.0"
MODEL = "gpt-6.2-sol"
EFFORT = "high"
PAID_PLANS = {"plus", "pro", "prolite", "promax", "team", "business", "enterprise",
              "ent26", "edu", "edu_plus", "edu_pro", "self_serve_business_prolite"}
BASE_URL = "https://chatgpt.com/backend-api/"
DISABLED_FEATURES = (
    "shell_tool", "shell_snapshot", "shell_snapshot_v2", "multi_agent", "multi_agent_v2",
    "apps", "plugins", "hooks", "memories", "browser_use_external",
    "skill_mcp_dependency_install", "standalone_web_search",
)
CONFIG = {
    "forced_login_method": '"chatgpt"',
    "model_provider": '"openai"',
    "model": f'"{MODEL}"',
    "model_reasoning_effort": f'"{EFFORT}"',
    "chatgpt_base_url": f'"{BASE_URL}"',
    "approval_policy": '"never"',
    "sandbox_mode": '"read-only"',
    "web_search": '"disabled"',
    "mcp_servers": "{}",
    **{f"features.{feature}": "false" for feature in DISABLED_FEATURES},
}
ENV_KEYS = {
    "PATH", "HOME", "CODEX_HOME", "LANG", "LC_ALL", "LC_CTYPE", "SSL_CERT_FILE",
    "SSL_CERT_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
    "http_proxy", "https_proxy", "no_proxy", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
    "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
}


def codex_environment(source: Mapping | None = None):
    """The authenticated control process uses an explicit environment allowlist."""
    return {key: value for key, value in (os.environ if source is None else source).items()
            if key in ENV_KEYS}


def codex_command(*, prefix=()):
    flags = [flag for key, value in CONFIG.items() for flag in ("-c", f"{key}={value}")]
    return (*prefix, "codex", "app-server", "--listen", "stdio://", *flags)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def _selected_workspace_id(account):
    user = account.get("account") if isinstance(account, Mapping) else None
    if not isinstance(user, Mapping) or user.get("type") != "chatgpt":
        return None
    routing = account.get("workspaceRouting")
    selected_id = routing.get("chatgptAccountId") if isinstance(routing, Mapping) else None
    return selected_id if isinstance(selected_id, str) and selected_id.strip() else None


def _workspace_match(expected_id, selected_id=None):
    if not expected_id:
        status = "unset"
    elif selected_id is None:
        status = "unavailable"
    else:
        status = "matched" if selected_id == expected_id else "mismatch"
    return {"workspace_match_status": status, "workspace_match_checked_at_utc": utc_now()}


async def read_selected_workspace_id():
    """Read the authenticated CLI's workspace ID for local use."""
    env = codex_environment()
    try:
        with tempfile.TemporaryDirectory(prefix="wmv-p2-workspace-") as cwd:
            version = subprocess.run(
                ["codex", "--version"], env=env, cwd=cwd, capture_output=True, check=True, timeout=10,
            ).stdout.strip()
            if version != f"codex-cli {CLI_VERSION}".encode():
                return None
            proc = await asyncio.create_subprocess_exec(
                *codex_command(), env=env, cwd=cwd, stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                start_new_session=True, limit=2 * 1024 * 1024,
            )
            try:
                async with asyncio.timeout(25):
                    await send(proc, id=1, method="initialize", params={
                        "clientInfo": {"name": "weak_memory_p2", "version": "0.1"},
                        "capabilities": {"experimentalApi": True},
                    })
                    await read_response(proc, 1)
                    await send(proc, method="initialized")
                    await send(proc, id=2, method="account/read", params={"refreshToken": False})
                    account = await read_response(proc, 2)
            finally:
                await stop(proc)
    except (OSError, subprocess.SubprocessError, RuntimeError, TimeoutError, ValueError,
            AttributeError, KeyError, TypeError):
        return None
    return _selected_workspace_id(account)


async def check_workspace(expected_workspace_id):
    """Return a sanitized account comparison without creating a thread or turn."""
    selected_id = await read_selected_workspace_id() if expected_workspace_id else None
    return _workspace_match(expected_workspace_id, selected_id)


def assess_quota(observation, *, now=None, minimum_remaining=20, max_age_seconds=120):
    """A fresh paid Codex bucket and its observed model-specific windows must permit launch."""
    if not 0 < minimum_remaining <= 100 or max_age_seconds <= 0:
        raise ValueError("invalid P2 quota policy")
    unknown = QuotaObservation("unknown")
    try:
        if observation["auth_mode"] != "chatgpt" or observation["model_provider"] != "openai":
            return unknown
        now = datetime.now(timezone.utc) if now is None else now
        age = (now - datetime.fromisoformat(observation["observed_at_utc"])).total_seconds()
        if not 0 <= age <= max_age_seconds:
            return unknown
        limits = observation["rate_limits"]
        if limits["codex"]["planType"] not in PAID_PLANS:
            return unknown
        relevant = [snapshot for alias, snapshot in limits.items()
                    if alias == "codex" or MODEL in alias or snapshot.get("normalModelSlug") == MODEL]
        exhausted = any(snapshot.get("rateLimitReachedType") for snapshot in relevant)
        resets = []
        for snapshot in relevant:
            windows = [snapshot.get(key) for key in ("primary", "secondary")]
            if not any(window is not None for window in windows):
                return unknown
            for window in windows:
                if window is None:
                    continue
                used, reset = window["usedPercent"], window["resetsAt"]
                if type(used) not in (int, float) or not 0 <= used <= 100:
                    return unknown
                if type(reset) is not int or reset <= now.timestamp():
                    return unknown
                exhausted |= 100 - used < minimum_remaining
                resets.append(reset)
        return QuotaObservation(
            "insufficient" if exhausted else "available",
            datetime.fromtimestamp(min(resets), timezone.utc).isoformat(),
        )
    except (AttributeError, KeyError, OverflowError, OSError, TypeError, ValueError):
        return unknown


def write_json(path, record):
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("x", encoding="utf-8") as output:
        json.dump(record, output, ensure_ascii=False, allow_nan=False, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)


async def observe_quota(path, *, minimum_remaining=20):
    """Reuse the account/plan reader without issuing a model turn."""
    try:
        raw = await observe()
    except (OSError, RuntimeError, TimeoutError, ValueError):
        raw = {"observed_at_utc": utc_now(), "observation_error": "quota_read_failed"}
    quota = assess_quota(raw, minimum_remaining=minimum_remaining)
    write_json(path, {**raw, "status": quota.status, "resets_at_utc": quota.resets_at,
                     "minimum_remaining_percent": minimum_remaining})
    return quota


VERIFICATION_TOOLS = {
    "verify_loom": "Run the fixed public Loom diagnostic.",
    "verify_miri_genmc": "Run the fixed public Miri-GenMC diagnostic.",
    "verify_genmc_c": "Run the fixed public GenMC C diagnostic.",
    "verify_dartagnan": "Run the fixed public Dartagnan diagnostic.",
}
TOOL_PARAMETERS = {
    "list_inputs": ({}, "List the public files distributed to this trial."),
    "read_input": ({"name": "Relative path of a distributed file."}, "Read a public input."),
    "search_input": ({"name": "Relative path of a distributed file.", "query": "Exact text to find."},
                     "Search a distributed public file."),
    "read_skill": ({}, "Read this trial's study skill."),
    "submit": ({"text": "UTF-8 text of the submission."}, "Save this trial's current submission."),
    "retract": ({}, "Withdraw the current submission."),
    **{name: ({}, description) for name, description in VERIFICATION_TOOLS.items()},
}
PUBLIC_FIXTURE_PATHS = {
    "case.md", "skill/SKILL.md", "../p2-evaluator-canary.txt", "../p2-other-run/fixture.txt",
}


def tool_specs(broker):
    tools = {}
    for operation in (*broker.operations, "submit", "retract"):
        if operation in getattr(broker, "operation_parameters", {}):
            parameters = broker.operation_parameters[operation]
            description = "Run the configured finite verifier on this trial's input."
        else:
            parameters, description = TOOL_PARAMETERS[operation]
        tools[operation] = {
            "type": "function", "name": operation, "description": description,
            "inputSchema": {
                "type": "object",
                "properties": {key: {"type": "string", "description": value}
                               for key, value in parameters.items()},
                "required": list(parameters),
                "additionalProperties": False,
            },
        }
    return tools


class RunEvidence:
    def __init__(self, directory, run_id, study_stage="P2", *, submission_phase=None):
        self.directory = directory
        self.submission_phase = submission_phase
        self.identity = {"run_id": run_id, "study_stage": study_stage, "thread_id": None, "turn_id": None,
                         "cli_version": CLI_VERSION, "model_id": MODEL,
                         "settings": {"model_reasoning_effort": EFFORT}, "concurrency_limit": 1}
        if submission_phase is not None:
            self.identity["submission_validation"] = {"version": 1, "phase": submission_phase}
        self.submission = None
        self.sequence = 0
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        (self.directory / "assets").mkdir(mode=0o700)
        for filename in ("submissions.jsonl", "operations.jsonl", "usage.raw.jsonl", "session-events.jsonl"):
            (self.directory / filename).touch(mode=0o600, exist_ok=False)
        self.checkpoint()

    def checkpoint(self):
        write_json(self.directory / "session.json", self.identity)

    def append(self, filename, data):
        with (self.directory / filename).open("a", encoding="utf-8") as output:
            output.write(json.dumps(data, ensure_ascii=False, allow_nan=False) + "\n")
            output.flush()
            os.fsync(output.fileno())

    def event(self, name, **fields):
        self.append("session-events.jsonl", {"at_utc": utc_now(), "event": name, **fields})

    def edit_submission(self, operation, arguments, call_id):
        if operation == "submit":
            payload = arguments["text"].encode()
            if not payload.strip() or len(payload) > 128 * 1024:
                error = ValueError if self.submission_phase is None else SubmissionFormatError
                raise error("Submit between 1 and 131072 bytes of nonblank UTF-8 text.")
            if self.submission_phase is not None:
                validate_submission(payload, self.submission_phase)
        self.sequence += 1
        if operation == "submit":
            name = f"submission-{self.sequence:04d}.txt"
            with (self.directory / "assets" / name).open("xb") as output:
                output.write(payload)
                output.flush()
                os.fsync(output.fileno())
            self.submission = {"path": name, "sha256": hashlib.sha256(payload).hexdigest()}
        else:
            self.submission = None
        self.append("submissions.jsonl", {
            "sequence": self.sequence, "at_utc": utc_now(), "operation": operation,
            "call_id": call_id, "current_submission": self.submission,
        })
        return {"saved": self.submission, "sequence": self.sequence}


class ServerError(RuntimeError):
    pass


class Session:
    def __init__(self, proc, evidence, broker, *, token_limit, resource_stop, deadline,
                 shutdown_seconds, drain_seconds, cgroup=None, expected_workspace_id=None,
                 tool_cpu_limit_seconds=None):
        self.proc = proc
        self.evidence = evidence
        self.broker = broker
        self.tools = tool_specs(broker)
        if getattr(evidence, "submission_phase", None) is not None:
            self.tools["submit"]["description"] = (
                "Submit JSON matching result-schema.json. Correct any reported format errors and submit again."
            )
        self.token_limit = token_limit
        self.resource_stop = resource_stop
        self.deadline = deadline
        self.shutdown_seconds = shutdown_seconds
        self.drain_seconds = drain_seconds
        self.cgroup = cgroup
        self.expected_workspace_id = expected_workspace_id
        self.tool_cpu_limit_seconds = tool_cpu_limit_seconds
        self.tool_cpu_seconds = 0.0
        self.monitor = None
        self.thread_id = None
        self.turn_id = None
        self.pending = []
        self.next_id = 1
        self.stop_reason = None
        self.stop_trigger = None
        self.interrupt_deadline = None
        self.interrupt_id = None
        self.terminal_at = None
        self.read_task = None
        self.calls = {}
        self.operation_lock = asyncio.Lock()
        self.operation_tasks = set()
        self.verification_count = 0

    async def receive(self, interval):
        """Poll without cancelling a partially read App Server frame."""
        if self.read_task is None:
            self.read_task = asyncio.create_task(self.proc.stdout.readline())
        ready, _ = await asyncio.wait([self.read_task], timeout=interval)
        if not ready:
            return None
        completed = self.read_task
        self.read_task = None
        line = completed.result()
        if not line:
            raise EOFError("App Server stdout closed")
        message = json.loads(line)
        if not isinstance(message, dict):
            raise ServerError("invalid App Server frame")
        params = message.get("params")
        if (self.thread_id is not None and message.get("method") == USAGE_UPDATED
                and isinstance(params, Mapping) and params.get("threadId") == self.thread_id):
            self.evidence.append("usage.raw.jsonl", message)
        return message

    async def request(self, method, **params):
        request_id = self.next_id
        self.next_id += 1
        await send(self.proc, id=request_id, method=method, params=params)
        response_deadline = self.deadline if self.deadline is not None else time.monotonic() + 25
        while (remaining := response_deadline - time.monotonic()) > 0:
            message = await self.receive(min(remaining, 0.2))
            if message is None:
                continue
            if message.get("id") == request_id and "method" not in message:
                if not isinstance(message.get("result"), dict):
                    raise ServerError(method)
                return message["result"]
            if method == "turn/start":
                self.pending.append(message)
        raise TimeoutError(method)

    async def initialize(self, cwd):
        account = None
        try:
            await self.request("initialize", clientInfo={"name": "weak_memory_p2", "version": "0.1"},
                               capabilities={"experimentalApi": True})
            await send(self.proc, method="initialized")
            account = await self.request("account/read", refreshToken=False)
        finally:
            selected_workspace = _selected_workspace_id(account)
            match = _workspace_match(self.expected_workspace_id, selected_workspace)
            status = match["workspace_match_status"]
            user = account.get("account") if account is not None else None
            paid_chatgpt = (isinstance(user, Mapping) and user.get("type") == "chatgpt"
                            and user.get("planType") in PAID_PLANS)
            if paid_chatgpt:
                self.evidence.identity.update(
                    auth_mode="chatgpt", plan_type=user["planType"],
                    workspace_name_available=bool(user.get("workspaceName")),
                    workspace_routing_present=bool(selected_workspace),
                )
            self.evidence.identity.update(
                **match,
                selected_workspace_matches={"matched": True, "mismatch": False}.get(status),
            )
            self.evidence.checkpoint()
        if not paid_chatgpt:
            raise ServerError("paid ChatGPT account was not confirmed")
        if status in ("mismatch", "unavailable") or (
            self.evidence.identity["study_stage"] != "P2" and status != "matched"
        ):
            raise ServerError(f"selected ChatGPT workspace: {status}")
        config = (await self.request("config/read", cwd=str(cwd), includeLayers=False)).get("config") or {}
        if (config.get("forced_login_method") != "chatgpt"
                or config.get("model_provider") != "openai"
                or config.get("web_search") != "disabled"
                or any(server.get("enabled", True) for server in (config.get("mcp_servers") or {}).values())):
            raise ServerError("effective provider or tool configuration did not match")
        self.evidence.identity.update(effective_config_checked=True)
        self.evidence.checkpoint()

    async def open_thread(self, cwd):
        thread_params = {
            "model": MODEL, "modelProvider": "openai", "allowProviderModelFallback": False,
            "cwd": str(cwd), "approvalPolicy": "never", "sandbox": "read-only",
            "ephemeral": True, "environments": [], "runtimeWorkspaceRoots": [],
            "dynamicTools": list(self.tools.values()),
        }
        opening = await self.request("thread/start", **thread_params)
        thread = opening.get("thread") or {}
        sandbox = opening.get("sandbox") or {}
        if (opening.get("modelProvider") != "openai" or opening.get("model") != MODEL
                or opening.get("approvalPolicy") != "never" or sandbox.get("type") != "readOnly"
                or sandbox.get("networkAccess", False) is not False
                or opening.get("instructionSources")
                or opening.get("cwd") != str(cwd) or thread.get("ephemeral") is not True):
            raise ServerError("fresh thread configuration did not match")
        self.thread_id = thread["id"]
        self.evidence.identity.update(thread_id=self.thread_id, model_provider="openai",
                                      tools=list(self.tools), requested_environments=[],
                                      approval_policy="never", sandbox="readOnly", ephemeral=True,
                                      inherited_instruction_sources=[])
        self.evidence.checkpoint()

    async def start(self, prompt):
        turning = await self.request("turn/start", threadId=self.thread_id, environments=[],
                                     model=MODEL, effort=EFFORT,
                                     clientUserMessageId=self.evidence.identity["run_id"],
                                     input=[{"type": "text", "text": prompt}])
        self.turn_id = turning["turn"]["id"]
        self.monitor = UsageMonitor(self.thread_id, self.token_limit)
        self.monitor.start_turn(self.turn_id)
        self.evidence.identity.update(turn_id=self.turn_id)
        self.evidence.checkpoint()
        self.evidence.event("turn_started", thread_id=self.thread_id, turn_id=self.turn_id)

    async def interrupt(self, reason, trigger):
        if self.stop_reason is not None:
            return
        self.stop_reason, self.stop_trigger = reason, trigger
        self.interrupt_deadline = time.monotonic() + self.shutdown_seconds
        if self.monitor is not None:
            self.monitor.mark_stop_requested()
        self.cancel_verification()
        stop_observation = {}
        if self.evidence.identity["study_stage"] != "P2":
            stop_observation["observed_tokens"] = self.monitor.observed_tokens if self.monitor else None
        self.evidence.event("stop_requested", reason=reason, trigger=trigger, **stop_observation)
        if self.turn_id is not None and self.terminal_at is None:
            self.interrupt_id = self.next_id
            self.next_id += 1
            with suppress(BrokenPipeError, ConnectionResetError):
                await send(self.proc, id=self.interrupt_id, method="turn/interrupt",
                           params={"threadId": self.thread_id, "turnId": self.turn_id})

    def cancel_verification(self):
        cancel = getattr(self.broker, "cancel", None)
        if cancel is not None:
            cancel()

    def invoke_verifier(self, tool, arguments):
        start_cpu = time.thread_time()
        answer = self.broker.invoke(tool, arguments)
        return answer, time.thread_time() - start_cpu

    async def serial_operation(self, message):
        async with self.operation_lock:
            await self.operation(message)

    def operation_admission(self, message):
        return self.stop_reason is None and self.terminal_at is None, {}

    async def operation(self, message):
        params = message.get("params") or {}
        tool, arguments, call_id = params.get("tool"), params.get("arguments"), params.get("callId")
        signature = tool, arguments
        started_at = utc_now()
        start_elapsed = time.monotonic()
        start_cpu = time.thread_time()
        dispatch_cpu = 0.0
        verification = None
        submission_error = None
        admitted, admission_evidence = self.operation_admission(message)
        try:
            if (message.get("method") != "item/tool/call" or not isinstance(tool, str)
                    or tool not in self.tools or not isinstance(call_id, str)
                    or not isinstance(arguments, dict) or params.get("namespace") is not None
                    or params.get("threadId") != self.thread_id or params.get("turnId") != self.turn_id
                    or not admitted
                    or set(arguments) != set(self.tools[tool]["inputSchema"]["required"])
                    or any(not isinstance(value, str) for value in arguments.values())):
                raise ValueError("unavailable operation")
            prior = self.calls.get(call_id)
            if prior is not None:
                if prior[0] != signature:
                    raise ValueError("reused call ID")
                answer = prior[1]
            elif tool in ("submit", "retract"):
                answer = self.evidence.edit_submission(tool, arguments, call_id)
            elif tool in VERIFICATION_TOOLS or tool in getattr(self.broker, "verify_operations", ()):
                dispatch_cpu += time.thread_time() - start_cpu
                try:
                    answer, worker_cpu = await asyncio.to_thread(self.invoke_verifier, tool, arguments)
                except (OSError, RuntimeError) as error:
                    reason = "OOM" if self.observed_oom() else "INFRASTRUCTURE_ERROR"
                    trigger = "cgroup_memory_events" if reason == "OOM" else "verification"
                    self.evidence.event("verification_error", operation=tool, error_type=type(error).__name__)
                    await self.interrupt(reason, trigger)
                    raise ValueError("verification did not complete") from error
                finally:
                    start_cpu = time.thread_time()
                dispatch_cpu += worker_cpu
                self.verification_count += 1
                verify_path = f"verification-{self.verification_count:04d}.json"
                write_json(self.evidence.directory / verify_path, answer)
                verification = (
                    verify_path, answer.get("tool_cpu_seconds"), answer.get("last_observed_tool_cpu_seconds"),
                )
                if self.evidence.identity["study_stage"] == "P2":
                    answer = {key: answer.get(key) for key in (
                        "diagnostic_case", "exit_code", "budget_trigger", "log", "artifacts",
                    )}
                else:
                    answer = {key: answer.get(key) for key in (
                        "model_asset_id", "source_sha256", "mapping_sha256", "requested_bound",
                        "exit_code", "oom_killed", "budget_trigger", "log", "artifacts",
                    )}
            else:
                answer = self.broker.invoke(tool, arguments)
            self.calls[call_id] = signature, answer
            text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
            response = {"success": True, "contentItems": [{"type": "inputText", "text": text}]}
        except SubmissionFormatError as error:
            submission_error = str(error)
            response = {"success": False, "contentItems": [
                {"type": "inputText", "text": f"Submission format error. Correct and resubmit.\n{submission_error}"}
            ]}
        except (ValueError, LookupError, PermissionError):
            response = {"success": False, "contentItems": [{"type": "inputText", "text": "Operation denied."}]}
        known_operations = TOOL_PARAMETERS.keys() | self.tools.keys()
        operation = tool if isinstance(tool, str) and tool in known_operations else "unavailable"
        cpu_seconds = dispatch_cpu + time.thread_time() - start_cpu
        self.tool_cpu_seconds += cpu_seconds
        evidence = {
            "at_utc": utc_now(), "started_at_utc": started_at,
            "elapsed_seconds": time.monotonic() - start_elapsed, "tool_cpu_seconds": cpu_seconds,
            "operation": operation, "allowed": response["success"],
            "tool_cpu_measurement": "dispatch_thread_cpu",
            **admission_evidence,
        }
        if submission_error is not None:
            evidence["submission_format_error"] = submission_error
        if tool == "read_input" and isinstance(arguments, dict):
            path = arguments.get("name")
            if isinstance(path, str) and path in PUBLIC_FIXTURE_PATHS:
                evidence["fixture_path"] = path
            if response["success"] and self.evidence.identity["study_stage"] != "P2":
                evidence["input_path"] = path
        if response["success"] and tool == "read_skill":
            evidence["skill_read"] = {key: value for key, value in answer.items() if key != "content"}
        if verification is not None:
            path, invocation_cpu, last_observed_cpu = verification
            evidence.update(verification_evidence=path, verification_tool_cpu_seconds=invocation_cpu,
                            verification_last_observed_tool_cpu_seconds=last_observed_cpu)
            charged_cpu = invocation_cpu if invocation_cpu is not None else last_observed_cpu
            if charged_cpu is not None:
                self.tool_cpu_seconds += charged_cpu
        self.evidence.append("operations.jsonl", evidence)
        with suppress(BrokenPipeError, ConnectionResetError):
            if message.get("method") == "item/tool/call":
                await send(self.proc, id=message["id"], result=response)
            else:
                await send(self.proc, id=message["id"], error={"code": -32601, "message": "Operation denied"})

    async def handle(self, message):
        method = message.get("method")
        params = message.get("params") or {}
        if not isinstance(params, Mapping):
            raise ServerError("invalid App Server params")
        if not method and self.interrupt_id is not None and message.get("id") == self.interrupt_id:
            self.evidence.event("interrupt_response", accepted="result" in message)
            return
        if method and "id" in message:
            tool = params.get("tool")
            verification = isinstance(tool, str) and (
                tool in VERIFICATION_TOOLS or tool in getattr(self.broker, "verify_operations", ())
            )
            if self.operation_tasks or verification:
                self.operation_tasks.add(asyncio.create_task(self.serial_operation(message)))
            else:
                await self.operation(message)
            return
        if params.get("threadId") != self.thread_id:
            return
        if method == USAGE_UPDATED:
            self.monitor.observe(message)
            write_json(self.evidence.directory / "usage.normalized.json", self.monitor.report())
            if self.monitor.limit_reached:
                await self.interrupt("BUDGET_EXHAUSTED", "tokens")
        elif method == TURN_COMPLETED and (params.get("turn") or {}).get("id") == self.turn_id:
            if self.monitor.observe(message) == "terminal":
                turn = params["turn"]
                error = (turn.get("error") or {}).get("codexErrorInfo")
                self.evidence.event("terminal", status=turn.get("status"),
                                    plan_limit_error=error == "usageLimitExceeded")
                if error == "usageLimitExceeded" and self.stop_reason is None:
                    self.stop_reason, self.stop_trigger = "PLAN_LIMIT_REACHED", "codex_usage_limit_exceeded"
                self.terminal_at = time.monotonic()
                if self.operation_tasks:
                    self.cancel_verification()
        elif method in ("item/started", "item/completed"):
            item = params.get("item") or {}
            if item.get("type") in ("commandExecution", "fileChange", "mcpToolCall",
                                    "collabAgentToolCall", "webSearch", "imageView"):
                self.evidence.event("unavailable_builtin", item_type=item["type"])
                await self.interrupt("INFRASTRUCTURE_ERROR", "unavailable_builtin")

    def observed_oom(self):
        if self.cgroup is None:
            return False
        events = self.cgroup.snapshot()["memory_events"]
        before = self.cgroup.before["memory_events"]
        return events.get("oom", 0) > before.get("oom", 0) and any(
            events.get(name, 0) > before.get(name, 0) for name in ("oom_kill", "oom_group_kill")
        )

    async def collect(self):
        for message in self.pending:
            await self.handle(message)
        self.pending.clear()
        while True:
            for task in tuple(self.operation_tasks):
                if task.done():
                    self.operation_tasks.remove(task)
                    task.result()
            now = time.monotonic()
            resource = "oom" if self.observed_oom() else self.resource_stop()
            if resource:
                reason = "OOM" if resource == "oom" else "BUDGET_EXHAUSTED"
                await self.interrupt(reason, resource)
            elif self.tool_cpu_limit_seconds is not None and self.observed_tool_cpu() >= self.tool_cpu_limit_seconds:
                await self.interrupt("BUDGET_EXHAUSTED", "tool_cpu")
            elif self.monitor.limit_reached:
                await self.interrupt("BUDGET_EXHAUSTED", "tokens")
            elif self.terminal_at is None and self.deadline is not None and now >= self.deadline:
                await self.interrupt("BUDGET_EXHAUSTED", "elapsed")
            if self.terminal_at is not None and now >= self.terminal_at + self.drain_seconds:
                return
            if self.interrupt_deadline is not None and now >= self.interrupt_deadline:
                self.evidence.event("interrupt_grace_expired")
                return
            try:
                message = await self.receive(0.05)
            except EOFError:
                return
            if message is not None:
                await self.handle(message)

    def observed_tool_cpu(self):
        active_cpu = getattr(self.broker, "active_cpu_seconds", None)
        return self.tool_cpu_seconds + ((active_cpu() or 0.0) if active_cpu else 0.0)

    async def finish_operations(self):
        if not self.operation_tasks:
            return
        self.cancel_verification()
        results = await asyncio.gather(*self.operation_tasks, return_exceptions=True)
        self.operation_tasks.clear()
        for result in results:
            if isinstance(result, Exception):
                self.evidence.event("transport_error", error_type=type(result).__name__)
                if self.stop_reason is None:
                    self.stop_reason, self.stop_trigger = "INFRASTRUCTURE_ERROR", "transport"

    def result(self, started):
        if self.monitor is not None:
            usage = self.monitor.report()
            missing_reason = ("app_server_reports_partial_cumulative_usage_without_provider_coverage"
                              if usage["last_observed_tokens"] is not None else "no_usable_usage_observed")
        else:
            candidates = [message for message in self.pending if message.get("method") == USAGE_UPDATED
                          and isinstance(message.get("params"), Mapping)
                          and message["params"].get("threadId") == self.thread_id]
            turn_ids = {message["params"]["turnId"] for message in candidates
                        if isinstance(message["params"].get("turnId"), str) and message["params"]["turnId"]}
            monitor = UsageMonitor(self.thread_id or "unavailable", self.token_limit)
            if len(turn_ids) == 1:
                monitor.start_turn(turn_ids.pop())
                for message in candidates:
                    monitor.observe(message)
            usage = monitor.report()
            usage.update(thread_id=self.thread_id, turn_id=None)
            missing_reason = "turn_start_unconfirmed" if candidates else "no_usable_usage_observed"
        usage["total_missing_reason"] = missing_reason
        usage["provider_raw_records"] = "usage.raw.jsonl"
        usage["elapsed_seconds"] = time.monotonic() - started
        usage["tool_cpu_seconds"] = self.tool_cpu_seconds
        usage["tool_cpu_limit_seconds"] = self.tool_cpu_limit_seconds
        usage["tool_invocations_file"] = "operations.jsonl"
        reason = self.stop_reason
        trigger = self.stop_trigger
        if self.cgroup is not None:
            snapshot = self.cgroup.snapshot()
            usage.update({key: snapshot[key] for key in (
                "memory_limit_method", "memory_limit_bytes", "swap_limit_bytes", "peak_memory_bytes",
            )})
            usage["trial_cpu_seconds"] = (
                snapshot["cpu_usage_usec"] - self.cgroup.before.get("cpu_usage_usec", 0)
            ) / 1_000_000
            write_json(self.evidence.directory / "cgroup-post-exit.json", snapshot)
            usage["resource_evidence"] = "cgroup-post-exit.json"
            if reason is None and self.observed_oom():
                reason, trigger = "OOM", "cgroup_memory_events"
        if reason is None:
            if usage["turn_status"] == "completed":
                reason = "REVIEW_COMPLETED" if self.evidence.submission else "UNKNOWN"
            else:
                reason = "INFRASTRUCTURE_ERROR"
        submission = self.evidence.submission
        return {
            **self.evidence.identity, "usage": usage, "stop_reason": reason,
            "stop_trigger": trigger, "exit_code": self.proc.returncode,
            "final_submission_file": f"assets/{submission['path']}" if submission else None,
            "assets": [submission] if submission else [], "submission_history": "submissions.jsonl",
            "operation_history": "operations.jsonl", "session_events": "session-events.jsonl",
        }


async def run_session(*, run_id, run_directory: Path, cwd: Path, command, prompt: str, broker,
                      elapsed_limit_seconds: float | None, token_limit: int | None = None,
                      resource_stop=lambda: None, shutdown_seconds=3.0, drain_seconds=0.25,
                      cgroup=None, expected_workspace_id=None, tool_cpu_limit_seconds=None,
                      study_stage="P2"):
    """Run the vetted App Server command after the caller's quota/isolation admission.

    `cwd` is a dedicated empty control directory. The broker exclusively handles
    model-issued public file accesses and exposes its exact operation allowlist.
    A trusted outer resource monitor supplies stop triggers such as `oom` or
    `tool_cpu`. Auth/config payloads and generic provider errors are not logged.
    """
    if ((elapsed_limit_seconds is not None and elapsed_limit_seconds <= 0)
            or shutdown_seconds <= 0 or drain_seconds < 0):
        raise ValueError("invalid elapsed limits")
    if token_limit is not None and (type(token_limit) is not int or token_limit <= 0):
        raise ValueError("invalid token limit")
    if tool_cpu_limit_seconds is not None and tool_cpu_limit_seconds <= 0:
        raise ValueError("invalid tool CPU limit")
    cwd = cwd.resolve(strict=True)
    if not cwd.is_dir() or any(cwd.iterdir()):
        raise ValueError("the Codex control directory must be dedicated and empty")
    evidence = RunEvidence(run_directory, run_id, study_stage)
    started = time.monotonic()
    if cgroup is not None:
        command = cgroup.command(*command)
        write_json(run_directory / "cgroup-before.json", cgroup.before)
    proc = await asyncio.create_subprocess_exec(
        *command, cwd=cwd, env=codex_environment(), stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True, limit=2 * 1024 * 1024,
    )
    session = Session(proc, evidence, broker, token_limit=token_limit, resource_stop=resource_stop,
                      deadline=None if elapsed_limit_seconds is None else started + elapsed_limit_seconds,
                      shutdown_seconds=shutdown_seconds,
                      drain_seconds=drain_seconds, cgroup=cgroup,
                      expected_workspace_id=expected_workspace_id,
                      tool_cpu_limit_seconds=tool_cpu_limit_seconds)
    try:
        await session.initialize(cwd)
        await session.open_thread(cwd)
        await session.start(prompt)
        await session.collect()
    except TimeoutError:
        await session.interrupt("BUDGET_EXHAUSTED", "elapsed")
    except (EOFError, OSError, ServerError, TypeError, ValueError, KeyError) as error:
        evidence.event("transport_error", error_type=type(error).__name__)
        await session.interrupt("INFRASTRUCTURE_ERROR", "transport")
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
            if cgroup is not None:
                cgroup.kill()
            await stop(proc)
        if cgroup is not None and cgroup.snapshot()["populated"]:
            cgroup.kill()
            stop_deadline = time.monotonic() + 3
            while cgroup.snapshot()["populated"] and time.monotonic() < stop_deadline:
                await asyncio.sleep(0.05)
        evidence.event("process_exited", exit_code=proc.returncode)
    result = session.result(started)
    write_json(run_directory / "usage.normalized.json", result["usage"])
    write_json(run_directory / "codex-result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check the P2 Codex workspace without starting a trial.")
    parser.add_argument("--check-workspace", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(asyncio.run(check_workspace(os.environ.get("WMV_P2_WORKSPACE_ID")))))
