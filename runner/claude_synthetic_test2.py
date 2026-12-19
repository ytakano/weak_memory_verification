#!/usr/bin/env python3
"""A synthetic Claude Code CLI for the test2 unit tests: no model, no network.

It accepts the real argv (cli_command), logs it, and prints stream-json lines like the CLI. Behaviour by
WMV_SYNTHETIC_MODE:
  normal     init, one assistant turn with shell tool calls, a submission over the submit socket, success
  nosubmit   the same without the submission
  limit      the first segment ends at a usage limit (429); a resumed segment (--resume) behaves as normal
  hang       init, then waits until killed
  noresult   init and one assistant message, then exits without a result event
Other variables: WMV_SYNTHETIC_ARGV_LOG (file to append argv to), WMV_SYNTHETIC_SOCKET (submit socket),
WMV_SYNTHETIC_SKILLS (comma-separated skill names in init), WMV_SYNTHETIC_TOOLS (comma-separated tools).
"""

import json
import os
import socket
import sys
import time
import uuid


SUBMISSION = {"schema_version": 3, "conclusion": "undetermined", "summary": "Synthetic.", "property": "P.",
              "memory_model": "SC.", "initial_state": "Zero.", "bounds": {}, "assumptions": [],
              "external_contracts": [], "source_mapping": [],
              "tool": {"applicability": "undetermined", "status": "not_run", "rationale": "Synthetic."},
              "commands": [], "evidence": [], "artifacts": [], "limitations": []}


def emit(event):
    print(json.dumps(event), flush=True)


def submit():
    path = os.environ.get("WMV_SYNTHETIC_SOCKET")
    if not path:
        return None
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(path)
        connection.sendall(json.dumps({"text": json.dumps(SUBMISSION)}).encode() + b"\n")
        connection.shutdown(socket.SHUT_WR)
        answer = b""
        while chunk := connection.recv(65536):
            answer += chunk
    return json.loads(answer)


def main():
    argv = sys.argv[1:]
    if os.environ.get("WMV_SYNTHETIC_ARGV_LOG"):
        with open(os.environ["WMV_SYNTHETIC_ARGV_LOG"], "a") as log:
            log.write(json.dumps(argv) + "\n")
    mode = os.environ.get("WMV_SYNTHETIC_MODE", "normal")
    resume = argv[argv.index("--resume") + 1] if "--resume" in argv else None
    session = resume or str(uuid.uuid4())
    skills = [name for name in os.environ.get("WMV_SYNTHETIC_SKILLS", "").split(",") if name]
    # Default: the tool list pinned from the real CLI (restart_02_test2_inputs.EXPECTED_TOOLS).
    tools = os.environ.get("WMV_SYNTHETIC_TOOLS", "Bash,CronCreate,CronDelete,CronList,Edit,EnterWorktree,ExitWorktree,"
                           "ListAgents,Monitor,NotebookEdit,Read,RemoteTrigger,ReportFindings,ScheduleWakeup,"
                           "SendMessage,Skill,Task,TaskStop,ToolSearch,WebFetch,Write").split(",")
    emit({"type": "system", "subtype": "init", "session_id": session, "model": "claude-fable-5-2",
          "claude_code_version": "2.1.346", "tools": tools, "mcp_servers": [], "permissionMode": "bypassPermissions",
          "skills": skills, "slash_commands": [], "apiKeySource": "none"})
    if mode == "limit" and resume is None:
        emit({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": int(time.time()) - 120}})
        emit({"type": "result", "subtype": "error_during_execution", "is_error": True, "api_error_status": 429,
              "result": "Usage limit reached", "session_id": session})
        return 1
    commands = ["rustup toolchain install nightly --component miri", "cargo +nightly miri test",
                "grep miri notes.txt", "cat /work/.claude/skills/weak-memory-method-selection/SKILL.md"]
    content = [{"type": "tool_use", "id": f"toolu_{index}", "name": "Bash", "input": {"command": command}}
               for index, command in enumerate(commands)]
    emit({"type": "assistant", "message": {"id": f"msg_{uuid.uuid4().hex}", "role": "assistant", "content": content,
                                           "usage": {"input_tokens": 10, "output_tokens": 5}}})
    emit({"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": f"toolu_{index}", "is_error": False, "content": "ok"}
        for index in range(len(commands))]}})
    if mode == "hang":
        while True:
            time.sleep(1)
    if mode == "noresult":
        return 0
    if mode != "nosubmit":
        submit()
    emit({"type": "result", "subtype": "success", "is_error": False, "terminal_reason": "completed",
          "num_turns": 2, "session_id": session, "total_cost_usd": 0.0,
          "usage": {"input_tokens": 10, "output_tokens": 5, "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 0}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
