"""Keep restart-02's serial run going across subscription quota resets.

Stops on completion, a safety stop, or any hold other than quota, so those reach the operator.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

from .restart_02_inputs import ROOT


QUOTA_MARGIN_SECONDS = 180
UNKNOWN_WAIT_SECONDS = 1800


def latest_reset(operator):
    records = sorted(operator.glob("quota-*.json"))
    if not records:
        return None
    value = json.loads(records[-1].read_text()).get("resets_at_utc")
    return datetime.fromisoformat(value) if value else None


def main():
    log = ROOT / "operator" / "watch.jsonl"
    while True:
        run = subprocess.run([sys.executable, "-B", "-m", "runner.restart_02", "run"], capture_output=True, text=True)
        try:
            outcome = json.loads(run.stdout)
            status = outcome["status"]
            summary = {key: outcome.get(key) for key in ("terminal", "states", "stop_reasons", "reason")}
        except (ValueError, KeyError):
            status, summary = "runner_failed", {"exit_code": run.returncode, "stderr": run.stderr[-2000:]}
        now = datetime.now(timezone.utc)
        entry = {"at_utc": now.isoformat(), "status": status, **summary}
        if status.startswith("provider_quota_"):
            reset = latest_reset(ROOT / "operator")
            wait = UNKNOWN_WAIT_SECONDS if reset is None else max(
                600, (reset - now).total_seconds() + QUOTA_MARGIN_SECONDS)
            entry["resume_after_seconds"] = round(wait)
        with log.open("a", encoding="utf-8") as output:
            output.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if not status.startswith("provider_quota_"):
            print(json.dumps(entry, ensure_ascii=False, indent=1))
            return 0 if status == "complete" else 1
        time.sleep(wait)


if __name__ == "__main__":
    raise SystemExit(main())
