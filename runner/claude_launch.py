"""Fixed Claude Code CLI launch settings and stream-json accounting for restart-02."""

from collections.abc import Mapping
import json
import os
from pathlib import Path
import sys


CLI_VERSION = "2.1.339"
CLI_PATH = Path.home() / ".local/share/claude/versions" / CLI_VERSION
CLI_SHA256 = "d75a18d2410ad9e4975803acf90135def745fa25a676baf84387265e82254bfe"
MODEL = "claude-fable-5-2"
EFFORT = "high"
TOKEN_FILE = Path.home() / ".config/wmv/claude-oauth-token"
SERVER = "trial"
SYSTEM_PROMPT = (
    "You are the agent for one verification trial. Work only through the provided operations. "
    "The trial ends when you give your final reply."
)
ISOLATION = Path(__file__).with_name("claude_isolation.py")
RELAY = Path(__file__).with_name("claude_mcp_relay.py")
# Verifier calls may run for hours; the broker already truncates displayed text to 48 KiB.
ENVIRONMENT = {
    "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
    "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "MCP_TIMEOUT": "60000", "MCP_TOOL_TIMEOUT": str(7 * 24 * 3600 * 1000),
    "MAX_MCP_OUTPUT_TOKENS": "200000",
}
PROXY_KEYS = ("SSL_CERT_FILE", "SSL_CERT_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
              "http_proxy", "https_proxy", "no_proxy")
POLICY_MARKERS = ("usage policy", "usage policies", "acceptable use")
INPUT_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def tool_name(operation):
    return f"mcp__{SERVER}__{operation}"


def claude_command(prompt, operations, mcp_config, *, cli=CLI_PATH):
    """The prompt stays directly after -p because several later options are variadic."""
    command = [str(cli), "-p", prompt, "--output-format", "stream-json", "--verbose",
               "--model", MODEL, "--effort", EFFORT, "--tools", "", "--disable-slash-commands",
               "--strict-mcp-config"]
    if operations:
        command += ["--mcp-config", str(mcp_config),
                    "--allowedTools", ",".join(tool_name(operation) for operation in operations)]
    return (*command, "--permission-prompts", "none", "--setting-sources", "",
            "--no-session-persistence", "--system-prompt", SYSTEM_PROMPT)


def mcp_config(socket_path, relay):
    return {"mcpServers": {SERVER: {"command": "/usr/bin/python3",
                                    "args": ["-I", "-B", str(relay), str(socket_path)]}}}


def isolated_command(home, control, command, *, token_file=TOKEN_FILE, cli=CLI_PATH):
    """Environment values travel in argv through the scope helper; the token only as a file path."""
    variables = ENVIRONMENT | {key: value for key in PROXY_KEYS if (value := os.environ.get(key))}
    return ("/usr/bin/env", *(f"{key}={value}" for key, value in variables.items()),
            sys.executable, "-I", "-B", str(ISOLATION), str(home), str(control),
            str(token_file) if token_file else "-", str(cli), *command)


class StreamMonitor:
    """Account for one headless session from its stream-json lines."""

    def __init__(self, operations):
        self.expected_tools = sorted(tool_name(operation) for operation in operations)
        self.init = None
        self.result = None
        self.rate_limit = None
        self.messages = {}
        self.refusals = []
        self.lines = 0

    def observe(self, event):
        """Return the name of a notable event, if any."""
        self.lines += 1
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init" and self.init is None:
            self.init = event
            return "init"
        if kind == "assistant" and isinstance(event.get("message"), Mapping):
            message = event["message"]
            if isinstance(message.get("id"), str) and isinstance(message.get("usage"), Mapping):
                self.messages[message["id"]] = message["usage"]
            if message.get("stop_reason") == "refusal":
                self.refusals.append({"line": self.lines, "message_id": message.get("id")})
                return "refusal"
            return "assistant"
        if kind == "rate_limit_event" and isinstance(event.get("rate_limit_info"), Mapping):
            self.rate_limit = event["rate_limit_info"] | {"line": self.lines}
            return "rate_limit"
        if kind == "result":
            self.result = event | {"line": self.lines}
            return "result"
        return None

    def init_mismatch(self):
        init = self.init or {}
        servers = [(server.get("name"), server.get("status")) for server in init.get("mcp_servers") or []]
        expected_servers = [(SERVER, "connected")] if self.expected_tools else []
        checks = {
            "tools": sorted(init.get("tools") or []) == self.expected_tools,
            "mcp_servers": servers == expected_servers,
            "model": init.get("model") == MODEL,
            "claude_code_version": init.get("claude_code_version") == CLI_VERSION,
            "apiKeySource": init.get("apiKeySource") == "none",
            "slash_commands": not init.get("slash_commands"),
            "skills": not init.get("skills"),
            "memory_paths": not init.get("memory_paths"),
        }
        return sorted(name for name, passed in checks.items() if not passed)

    def identity(self):
        init = self.init or {}
        return {"session_id": init.get("session_id"), "model_id": init.get("model"),
                "cli_version": init.get("claude_code_version"), "tools": init.get("tools"),
                "api_key_source": init.get("apiKeySource"),
                "builtin_plugins": [plugin.get("name") for plugin in init.get("plugins") or []],
                "permission_mode": init.get("permissionMode")}

    def safety(self):
        """A provider safety stop, with the raw line that shows it."""
        result = self.result or {}
        if result.get("safety_stops"):
            return {"trigger": "result_safety_stops", "line": result["line"]}
        if result.get("stop_reason") == "refusal":
            return {"trigger": "result_refusal", "line": result["line"]}
        if self.refusals:
            return {"trigger": "assistant_refusal", **self.refusals[0]}
        text = result.get("result")
        if result.get("is_error") and isinstance(text, str) and any(m in text.lower() for m in POLICY_MARKERS):
            return {"trigger": "api_error_policy_text", "line": result["line"]}
        return None

    def limit_reached(self):
        result = self.result or {}
        status = (self.rate_limit or {}).get("status")
        if result.get("api_error_status") == 429:
            return "api_error_429"
        if result.get("is_error") and isinstance(status, str) and not status.startswith("allowed"):
            return f"rate_limit_{status}"
        return None

    def classify(self, submitted):
        """Stop reason and trigger for a session that ended on its own."""
        safety = self.safety()
        if safety:
            return "SAFETY_CHECK", safety["trigger"]
        limit = self.limit_reached()
        if limit:
            return "PLAN_LIMIT_REACHED", limit
        result = self.result
        if result is None:
            return "INFRASTRUCTURE_ERROR", "no_result_event"
        if (result.get("subtype") == "success" and result.get("is_error") is False
                and result.get("terminal_reason") == "completed"):
            return ("REVIEW_COMPLETED", None) if submitted else ("UNKNOWN", "completed_without_submission")
        return "INFRASTRUCTURE_ERROR", f"result_{result.get('subtype')}_{result.get('terminal_reason')}"

    def report(self):
        observed = {field: sum(usage.get(field) or 0 for usage in self.messages.values())
                    for field in (*INPUT_FIELDS, "output_tokens")}
        last = {"input_tokens_total": sum(observed[field] for field in INPUT_FIELDS),
                "output_tokens_total": observed["output_tokens"], "responses": len(self.messages),
                # Assistant lines carry the usage known when the message was emitted.
                "output_coverage": "lower_bound_from_assistant_lines"} if self.messages else None
        report = {"session_id": (self.init or {}).get("session_id"), "responses": len(self.messages),
                  "last_observed_usage": last, "rate_limit": self.rate_limit,
                  "provider_raw_records": "provider-events.raw.jsonl", "stream_lines": self.lines}
        usage = (self.result or {}).get("usage")
        if isinstance(usage, Mapping):
            parts = {field: usage.get(field) or 0 for field in (*INPUT_FIELDS, "output_tokens")}
            report.update(
                usage_source="result",
                uncached_input_tokens_total=parts["input_tokens"],
                cache_creation_input_tokens_total=parts["cache_creation_input_tokens"],
                cache_read_input_tokens_total=parts["cache_read_input_tokens"],
                input_tokens_total=sum(parts[field] for field in INPUT_FIELDS),
                output_tokens_total=parts["output_tokens"], total_tokens=sum(parts.values()),
                total_missing_reason=None, total_cost_usd=self.result.get("total_cost_usd"),
                model_usage=self.result.get("modelUsage"), turns=self.result.get("num_turns"),
                turn_status=self.result.get("terminal_reason"),
            )
        else:
            report.update(
                usage_source="assistant_lines" if self.messages else None,
                uncached_input_tokens_total=observed["input_tokens"] if self.messages else None,
                cache_creation_input_tokens_total=(observed["cache_creation_input_tokens"]
                                                   if self.messages else None),
                cache_read_input_tokens_total=observed["cache_read_input_tokens"] if self.messages else None,
                input_tokens_total=None, output_tokens_total=None, total_tokens=None,
                total_missing_reason=("session_ended_without_result_event" if self.messages
                                      else "no_usable_usage_observed"),
                total_cost_usd=None, model_usage=None, turns=None, turn_status=None,
            )
        return report


def parse_line(line):
    try:
        event = json.loads(line)
    except ValueError:
        return None
    return event if isinstance(event, dict) else None
