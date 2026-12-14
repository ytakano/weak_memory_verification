"""A scripted stand-in for the Claude Code CLI in restart-02 test-session checks.

Usage: claude_synthetic_test.py SCENARIO.json <the arguments the real CLI would receive>
Unlike claude_synthetic.py it skips MCP notifications (progress) while waiting for an answer, and it plays
a different script when started with --resume, as the runner does after a usage-limit pause.
"""

import json
import subprocess
import sys
import time
import uuid


def main():
    with open(sys.argv[1], encoding="utf-8") as source:
        scenario = json.load(source)
    arguments = sys.argv[2:]
    resumed = "--resume" in arguments

    def option(name):
        return arguments[arguments.index(name) + 1] if name in arguments else None

    session = option("--resume") if resumed else str(uuid.uuid4())
    part = scenario.get("resume", {}) if resumed else scenario
    count = 0

    def emit(**event):
        sys.stdout.write(json.dumps(event | {"session_id": session}) + "\n")
        sys.stdout.flush()

    relay, tools = None, []
    if option("--mcp-config"):
        with open(option("--mcp-config"), encoding="utf-8") as source:
            (name, server), = json.load(source)["mcpServers"].items()
        relay = subprocess.Popen([server["command"], *server["args"]], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True)

    def send(method, params):
        nonlocal count
        count += 1
        relay.stdin.write(json.dumps({"jsonrpc": "2.0", "id": count, "method": method,
                                      "params": params | {"_meta": {"progressToken": count}}}) + "\n")
        relay.stdin.flush()
        return count

    def collect(ids):
        """Answers to the given requests, in the order they arrive; notifications are counted and skipped."""
        answers, notifications = [], 0
        pending = set(ids)
        while pending:
            message = json.loads(relay.stdout.readline())
            if message.get("id") in pending:
                pending.discard(message["id"])
                answers.append(message | {"notifications": notifications})
            else:
                notifications += 1
        return answers

    def rpc(method, params):
        return collect([send(method, params)])[0]

    if relay is not None:
        rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "synthetic", "version": "0"}})
        tools = [f"mcp__{name}__{tool['name']}" for tool in rpc("tools/list", {})["result"]["tools"]]
    emit(type="system", subtype="init", tools=tools,
         mcp_servers=[{"name": name, "status": "connected"}] if relay else [],
         model=option("--model"), claude_code_version=scenario["version"], apiKeySource="none",
         slash_commands=[], skills=[], plugins=[], memory_paths=None, permissionMode="default")
    emit(type="probe", prompt=option("-p"), resume=option("--resume"),
         persistence_off="--no-session-persistence" in arguments)

    usage = {"input_tokens": 3, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000,
             "output_tokens": 20}
    responses = 0
    for step in part.get("steps", ()):
        if "call" in step:
            responses += 1
            emit(type="assistant", message={"id": f"msg_{session}_{responses}", "stop_reason": None,
                                            "usage": usage, "content": [
                {"type": "tool_use", "name": step["call"], "input": step.get("arguments", {})}]})
            answer = rpc("tools/call", {"name": step["call"], "arguments": step.get("arguments", {})})
            emit(type="user", tool_use_result=answer.get("result"), call=step["call"],
                 notifications=answer["notifications"])
        elif "parallel" in step:
            # Calls issued together, as a CLI may do; the answers are emitted in arrival order.
            ids = {}
            for call in step["parallel"]:
                responses += 1
                emit(type="assistant", message={"id": f"msg_{session}_{responses}", "stop_reason": None,
                                                "usage": usage, "content": [
                    {"type": "tool_use", "name": call["call"], "input": call.get("arguments", {})}]})
                ids[send("tools/call", {"name": call["call"], "arguments": call.get("arguments", {})})] = call
            for answer in collect(list(ids)):
                emit(type="user", tool_use_result=answer.get("result"), call=ids[answer["id"]]["call"],
                     notifications=answer["notifications"])
        elif "sleep" in step:
            time.sleep(step["sleep"])
        elif "exit" in step:
            sys.exit(step["exit"])

    emit(type="rate_limit_event", rate_limit_info=part.get("rate_limit") or {
        "status": "allowed", "rateLimitType": "five_hour", "unifiedWindows": {
            "five_hour": {"utilization": 0.1, "resetsAt": 1900000000, "status": "allowed"},
            "seven_day": {"utilization": 0.1, "resetsAt": 1900000000, "status": "allowed"}}})
    total = {key: value * responses for key, value in usage.items()} | {"output_tokens": 50 * responses}
    emit(**({"type": "result", "subtype": "success", "is_error": False, "terminal_reason": "completed",
             "stop_reason": "end_turn", "api_error_status": None, "safety_stops": 0, "num_turns": responses,
             "permission_denials": [], "result": "done", "usage": total, "total_cost_usd": 0.0,
             "modelUsage": {option("--model"): {"provider": "firstParty"}}}
            | part.get("result", {})))


if __name__ == "__main__":
    main()
