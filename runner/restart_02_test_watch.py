"""Keep restart-02's serial test run going across subscription quota resets between trials.

A usage limit reached inside a trial is handled by the trial itself (pause and resume). This watcher only
restarts the driver when a launch was held for quota. It stops on completion, a safety stop, a trial that
needs review, or any other hold, so those reach the operator.
"""

from datetime import datetime, timezone
import json
import subprocess
import sys
import time

from .restart_02_test_cases import TEST_ROOT


QUOTA_MARGIN_SECONDS = 180
UNKNOWN_WAIT_SECONDS = 1800


def latest_reset(operator):
    records = sorted(operator.glob("quota-*.json"))
    if not records:
        return None
    value = json.loads(records[-1].read_text()).get("resets_at_utc")
    return datetime.fromisoformat(value) if value else None


def main():
    log = TEST_ROOT / "operator" / "watch.jsonl"
    while True:
        run = subprocess.run([sys.executable, "-B", "-m", "runner.restart_02_test_run", "run"],
                             capture_output=True, text=True)
        try:
            outcome = json.loads(run.stdout)
            status = outcome["status"]
            summary = {key: outcome.get(key) for key in ("terminal", "states", "stop_reasons", "reason")}
        except (ValueError, KeyError):
            status, summary = "runner_failed", {"exit_code": run.returncode, "stderr": run.stderr[-2000:]}
        now = datetime.now(timezone.utc)
        entry = {"at_utc": now.isoformat(), "status": status, **summary}
        if status.startswith("provider_quota_"):
            reset = latest_reset(TEST_ROOT / "operator")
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
