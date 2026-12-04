"""Extract cumulative usage counters from one authorized Codex session log."""

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID


COUNTERS = (
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)


def observations(log):
    with log.open() as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                if line.endswith("\n"):
                    raise
                # A concurrent log writer can leave the last line incomplete.
                break
            payload = event.get("payload", {})
            if payload.get("type") != "token_count":
                continue
            usage = (payload.get("info") or {}).get("total_token_usage")
            if usage is None:
                continue
            counts = {key: usage.get(key) for key in COUNTERS}
            measured = counts["input_tokens"] + counts["output_tokens"]
            if counts["total_tokens"] != measured:
                raise ValueError("Codex input plus output does not match the reported total")
            yield {"timestamp_utc": event["timestamp"], "counters": counts}


def session_log(identifier):
    thread_id = str(UUID(identifier))
    session_root = Path.home() / ".codex" / "sessions"
    matches = list(session_root.rglob(f"*-{thread_id}.jsonl"))
    if len(matches) != 1:
        raise ValueError(f"Expected one session log for the specified thread, found {len(matches)}")
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--log", type=Path)
    source.add_argument("--thread-id", help="An authorized thread, defaulting to the active thread")
    parser.add_argument("--role", required=True)
    args = parser.parse_args()
    log = args.log or session_log(args.thread_id or os.environ["CODEX_THREAD_ID"])
    latest = None
    for latest in observations(log):
        pass
    report = {
        "role": args.role,
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "session_cumulative",
        "latest_observation": latest,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
