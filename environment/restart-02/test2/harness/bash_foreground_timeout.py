"""PreToolUse hook of restart-02's second test (test2), the same in both arms.

The CLI runs with BASH_DEFAULT_TIMEOUT_MS=2000000000, which sets two defaults of CLI 2.1.346 at once: how long
a background command without a `timeout` argument may run (normally 600000 ms), and how long a command moved
from the foreground to the background may go on after the move (also 600000 ms). It would also make a foreground
command without a `timeout` argument wait up to 2000000000 ms before it is moved to the background (normally
120000 ms). This hook keeps the foreground side as in a plain CLI: a foreground Bash call that gives no
`timeout` gets `timeout: 120000`, so it is moved to the background after 2 minutes, as without the setting.
Every other call is left as it is (no output).

Runs as `/usr/bin/python3 -I -S <this file>`; reads the hook input on stdin, writes the decision on stdout.
"""

import json
import sys

FOREGROUND_TIMEOUT_MS = 120000  # the CLI's own default for a foreground command


def decision(event):
    if event.get("tool_name") != "Bash":
        return None
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict) or tool_input.get("timeout") is not None or tool_input.get("run_in_background"):
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                   "updatedInput": dict(tool_input, timeout=FOREGROUND_TIMEOUT_MS)}}


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    result = decision(event) if isinstance(event, dict) else None
    if result is not None:
        sys.stdout.write(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
