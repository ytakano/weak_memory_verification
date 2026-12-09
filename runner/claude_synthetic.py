"""A scripted stand-in for the Claude Code CLI: stream-json on stdout, MCP through the real relay.

Usage: claude_synthetic.py SCENARIO.json <the arguments the real CLI would receive>
The scenario lists steps; no model or network is involved.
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
    session = str(uuid.uuid4())
    count = 0

    def emit(**event):
        sys.stdout.write(json.dumps(event | {"session_id": session}) + "\n")
        sys.stdout.flush()

    def option(name):
        return arguments[arguments.index(name) + 1] if name in arguments else None

    relay, tools = None, []
    if option("--mcp-config"):
        with open(option("--mcp-config"), encoding="utf-8") as source:
            (name, server), = json.load(source)["mcpServers"].items()
        relay = subprocess.Popen([server["command"], *server["args"]], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True)

    def rpc(method, params):
        nonlocal count
        count += 1
        relay.stdin.write(json.dumps({"jsonrpc": "2.0", "id": count, "method": method, "params": params}) + "\n")
        relay.stdin.flush()
        return json.loads(relay.stdout.readline())

    if relay is not None:
        rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "synthetic", "version": "0"}})
        tools = [f"mcp__{name}__{tool['name']}" for tool in rpc("tools/list", {})["result"]["tools"]]
        if scenario.get("unknown_method"):
            emit(type="probe", method_error=rpc("resources/list", {}).get("error"))
    emit(type="system", subtype="init", tools=tools,
         mcp_servers=[{"name": name, "status": "connected"}] if relay else [],
         model=scenario.get("model", option("--model")), claude_code_version=scenario["version"],
         apiKeySource="none", slash_commands=[], skills=[], plugins=[], memory_paths=None,
         permissionMode="default")

    usage = {"input_tokens": 3, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000,
             "output_tokens": 20}
    responses = 0
    for step in scenario.get("steps", ()):
        if "call" in step:
            responses += 1
            message = f"msg_{responses}"
            # The real CLI can repeat a message id with updated usage; only the last one counts.
            for _ in range(2 if step.get("repeat_line") else 1):
                emit(type="assistant", message={"id": message, "stop_reason": None, "usage": usage, "content": [
                    {"type": "tool_use", "name": step["call"], "input": step.get("arguments", {})}]})
            answer = rpc("tools/call", {"name": step["call"], "arguments": step.get("arguments", {})})
            emit(type="user", tool_use_result=answer.get("result"), call=step["call"])
        elif "read" in step:
            try:
                with open(step["read"], "rb") as source:
                    source.read(1)
                outcome = "readable"
            except OSError as error:
                outcome = type(error).__name__
            emit(type="probe", path=step["read"], outcome=outcome)
        elif "refuse" in step:
            responses += 1
            emit(type="assistant", message={"id": f"msg_{responses}", "stop_reason": "refusal",
                                            "usage": usage, "content": []})
        elif "sleep" in step:
            time.sleep(step["sleep"])
        elif "allocate" in step:
            block = bytearray(step["allocate"])
            for index in range(0, len(block), 4096):
                block[index] = 1
            time.sleep(step.get("hold", 1))
        elif "exit" in step:
            sys.exit(step["exit"])

    emit(type="rate_limit_event", rate_limit_info=scenario.get("rate_limit") or {
        "status": "allowed", "rateLimitType": "five_hour", "unifiedWindows": {
            "five_hour": {"utilization": 0.1, "resetsAt": 1900000000, "status": "allowed"},
            "seven_day": {"utilization": 0.1, "resetsAt": 1900000000, "status": "allowed"}}})
    total = {key: value * responses for key, value in usage.items()} | {"output_tokens": 50 * responses}
    emit(**({"type": "result", "subtype": "success", "is_error": False, "terminal_reason": "completed",
             "stop_reason": "end_turn", "api_error_status": None, "safety_stops": 0, "num_turns": responses,
             "permission_denials": [], "result": "done", "usage": total, "total_cost_usd": 0.0,
             "modelUsage": {scenario.get("model", option("--model")): {"provider": "firstParty"}}}
            | scenario.get("result", {})))


if __name__ == "__main__":
    main()
