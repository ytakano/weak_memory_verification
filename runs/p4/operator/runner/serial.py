"""Supervise the existing P4 runner from the hx90 operator shell."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4


ROOT = Path("runs/p4")
OPERATOR = ROOT / "operator/runner"
RUNNER = [sys.executable, "-B", "-m", "runner.p4_run", str(ROOT)]
TOOLS = "/tmp/weak-memory-p0-tools.KU9CQUIn"


def event(name, **fields):
    print(json.dumps({"at_utc": datetime.now(timezone.utc).isoformat(), "event": name, **fields}), flush=True)


def snapshot(action):
    call = subprocess.run([*RUNNER, action], check=True, capture_output=True, text=True)
    return json.loads(call.stdout)


def work(row):
    unit = f"wmv-p2-p4-{os.getpid()}-{row['launch_rank']}-{uuid4().hex[:8]}"
    log = OPERATOR / f"worker-{unit}.json"
    command = ["systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}", "-p", "Delegate=yes",
               *RUNNER, "work", "--tool-root", TOOLS]
    with log.open("x", encoding="utf-8") as output:
        call = subprocess.run(command, stdout=output, stderr=subprocess.STDOUT,
                              env={**os.environ, "WMV_P2_USE_SCOPE_HELPER": "1"})
    if call.returncode:
        return {"status": "worker_error", "worker_log": str(log), "exit_code": call.returncode}
    return json.loads(log.read_bytes()) | {"worker_log": str(log)}


def supervise():
    if not os.environ.get("WMV_P2_WORKSPACE_ID"):
        raise SystemExit("Set the registered Pro workspace in this shell")
    while True:
        collected = snapshot("collect")
        pending = [row for row in collected["assignments"] if row["state"] != "finished"]
        if not pending:
            event("all_terminal", finished=len(collected["assignments"]))
            return 0
        if any(row["state"] == "running" for row in pending):
            event("monitoring_existing_job", run_id=pending[0]["run_id"])
            time.sleep(30)
            continue
        inspected = snapshot("reconcile")
        preflight = inspected["preflight"] or {}
        accepted = [row for row in inspected["assignments"] if row["state"] == "accepted"]
        if preflight.get("quota_status") != "available":
            event("new_launch_held", next_assignment=pending[0]["assignment_id"], **preflight)
            if preflight.get("quota_status") in ("held_workspace", "held_preflight"):
                return 2
            time.sleep(60)
            continue
        if [row["run_id"] for row in accepted] != [pending[0]["run_id"]]:
            event("durable_job_requires_review", accepted=accepted, next_row=pending[0])
            return 2
        row, = accepted
        event("worker_start", assignment_id=row["assignment_id"], run_id=row["run_id"])
        result = work(row)
        snapshot("collect")
        outcome = result.get("result") or {}
        event("worker_returned", run_id=row["run_id"], status=result["status"],
              reason=outcome.get("stop_reason", result.get("reason")), worker_log=result["worker_log"])
        if result["status"] != "finished":
            if result.get("reason") in ("quota_unknown", "quota_insufficient"):
                time.sleep(60)
                continue
            return 2
        if outcome.get("stop_reason") == "INFRASTRUCTURE_ERROR":
            return 2


if __name__ == "__main__":
    raise SystemExit(supervise())
