"""Keep restart-02's serial test2 run going across subscription quota resets between trials.

A usage limit reached inside a trial is handled by the trial itself (pause and resume). This watcher only
restarts the driver when a launch was held for quota. It stops on completion, a trial that needs review
(including a network log to read), or any other hold, so that those reach the operator.

  python3 -B -m runner.restart_02_test2_watch
"""

from datetime import datetime, timezone
import json
import subprocess
import sys
import time

from .restart_02_test2_images import ROOT
from .restart_02_test_watch import QUOTA_MARGIN_SECONDS, UNKNOWN_WAIT_SECONDS, latest_reset


def main():
    log = ROOT / "operator" / "watch.jsonl"
    while True:
        run = subprocess.run([sys.executable, "-B", "-m", "runner.restart_02_test2_run", "run"],
                             capture_output=True, text=True)
        try:
            outcome = json.loads(run.stdout)
            status = outcome["status"]
            summary = {key: outcome.get(key) for key in ("terminal", "states", "stop_reasons", "reason", "needs_review")}
        except (ValueError, KeyError):
            status, summary = "runner_failed", {"exit_code": run.returncode, "stderr": run.stderr[-2000:]}
        now = datetime.now(timezone.utc)
        entry = {"at_utc": now.isoformat(), "status": status, **summary}
        wait = None
        if status.startswith("provider_quota_"):
            reset = latest_reset(ROOT / "operator")
            wait = UNKNOWN_WAIT_SECONDS if reset is None else max(600, (reset - now).total_seconds() + QUOTA_MARGIN_SECONDS)
            entry["resume_after_seconds"] = round(wait)
        with log.open("a", encoding="utf-8") as output:
            output.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if wait is None:
            print(json.dumps(entry, ensure_ascii=False, indent=1))
            return 0 if status == "complete" else 1
        time.sleep(wait)


if __name__ == "__main__":
    raise SystemExit(main())
