"""Requalify the eight restart-02 verification routes on public synthetic inputs (no agent)."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from .codex_launch import utc_now
from .p2_resources import SystemTrialScope
from .restart_01_addition_tools import AdditionBroker, OPERATIONS, TOOL_NAMES
from .restart_01_inputs import FIXTURE_ID, file_ref
from .restart_01_tools import IMAGE, MEMORY_BYTES, TOOL_IDS
from .restart_02_fixture import require_clean_scope


GENERATION = "restart-02"
FIRST_TOOL_ROOT = Path("/tmp/weak-memory-p0-tools.KU9CQUIn")
ADDED_TOOL_ROOT = Path("/tmp/wmv-restart-01-addition-tools")


def added_routes(run_directory, tool_root):
    trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
    routes = []
    with TemporaryDirectory(prefix="wmv-restart-02-qualification-", dir="/tmp") as temporary:
        staged = Path(temporary) / "input"
        staged.mkdir()
        public = staged / "fixture.txt"
        public.write_text("Public synthetic qualification fixture.\n", encoding="utf-8")
        delivery = {"fixture": True, "files": [file_ref(public, staged)]}
        for tool_id in TOOL_NAMES:
            row = {"tool_id": tool_id, "status": "unavailable", "checks": []}
            try:
                broker = AdditionBroker(staged, delivery, tool_id, tool_root, trial=trial,
                                        run_directory=run_directory / tool_id)
                row.update(operations=list(broker.operations), asset_pins=broker.preflight())
                for fixture in broker.route.fixtures:
                    broker.invoke("write_work", {"name": fixture["filename"], "text": fixture["text"]})
                    result = broker.invoke(OPERATIONS[tool_id], {
                        "name": fixture["filename"], "model": fixture["model"], "bound": fixture["bound"],
                        "mapping": f"Public synthetic fixture {fixture['name']}"})
                    excerpt = result.pop("log")
                    row["checks"].append({
                        "name": fixture["name"], "model": fixture["model"], "result": result,
                        "expected_exit_code": fixture["exit_code"], "expected_output": fixture["contains"],
                        "passed": (result["exit_code"] == fixture["exit_code"]
                                   and fixture["contains"].casefold() in excerpt.casefold())})
                if row["checks"] and all(check["passed"] for check in row["checks"]):
                    row["status"] = "passed"
                else:
                    row["reason"] = "Public fixture output differed from its expected result"
            except (ImportError, KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                row["reason"] = f"{type(error).__name__}: {error}"
            routes.append(row)
    return routes, trial.before, trial.recover_after_exit()


def qualify(root, first_tool_root=FIRST_TOOL_ROOT, added_tool_root=ADDED_TOOL_ROOT):
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    require_clean_scope()
    directory = root / "operator" / f"tool-qualification-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    directory.mkdir(parents=True, mode=0o700)
    first_path = directory / "first-routes.json"
    first = subprocess.run([sys.executable, "-B", "-m", "runner.test_restart_01_tools", "--slice", FIXTURE_ID,
                            "--tool-root", str(first_tool_root), "--output", str(first_path)],
                           capture_output=True, text=True)
    (directory / "first-routes.log").write_text(first.stdout + first.stderr)
    first_routes = json.loads(first_path.read_text())["routes"] if first_path.is_file() else [
        {"tool_id": tool_id, "status": "unavailable", "reason": f"smoke exited {first.returncode}"}
        for tool_id in TOOL_IDS]
    added, before, after = added_routes(directory / "added-routes", added_tool_root.resolve(strict=True))
    routes = [*first_routes, *added]
    record = {
        "schema_version": 1, "generation": GENERATION, "check": "tool_qualification", "at_utc": utc_now(),
        "fixture_id": FIXTURE_ID, "image_id": IMAGE, "memory_limit_bytes": MEMORY_BYTES,
        "tool_roots": {"first": str(first_tool_root), "added": str(added_tool_root)},
        "first_routes": file_ref(first_path, root) if first_path.is_file() else None,
        "added_cgroup_before": before, "added_cgroup_after": after, "routes": routes,
        "accepted_routes": [route["tool_id"] for route in routes if route["status"] == "passed"],
    }
    (directory / "qualification.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n")
    return {"path": str(directory / "qualification.json"), "accepted_routes": record["accepted_routes"],
            "routes": [{key: route.get(key) for key in ("tool_id", "status", "reason")}
                       | {"checks": [(check.get("name"), check.get("passed")) for check in route.get("checks", [])]}
                       for route in routes]}


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(qualify(Path(__file__).resolve().parents[1] / "runs" / GENERATION), ensure_ascii=False, indent=1))
