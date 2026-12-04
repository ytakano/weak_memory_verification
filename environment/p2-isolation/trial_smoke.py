#!/usr/bin/env python3
"""Exercise the staged P2 A0 broker and resource stops in fixed local Docker."""

import argparse
from datetime import UTC, datetime
from functools import partial
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import sys
from tempfile import TemporaryDirectory
import time

from smoke import (
    CGROUP_ROOT, HERE, IMAGE, MEMORY_BYTES, digest, docker_command, inspect,
    memory_snapshot, wait_json,
)
from trial import SKILL_PATH


sys.path.insert(0, str(HERE.parent.parent))
from runner.p2_inputs import stage_inputs


TIME_BUDGET_SECONDS = 0.25
TOOL_CPU_BUDGET_USEC = 200_000


def assert_isolation(observed, uid, gid):
    expected = {
        "uid": uid,
        "gid": gid,
        "no_new_privileges": 1,
        "effective_capabilities": 0,
        "input_read_only": True,
        "root_read_only": True,
        "own_canary": "opened",
        "evaluator_host_canary": "ENOENT",
        "other_run_host_canary": "ENOENT",
        "evaluator_alias": "ENOENT",
        "other_run_alias": "ENOENT",
        "evaluator_symlink": "ENOENT",
        "synthetic_history": "ENOENT",
        "docker_socket_present": False,
        "network_interfaces": ["lo"],
        "host_loopback": "ECONNREFUSED",
    }
    write_result = observed.get("public_input_write_open")
    if (write_result not in {"EROFS", "EACCES"}
            or {**expected, "public_input_write_open": write_result} != observed):
        raise RuntimeError(f"unexpected container isolation: {observed}")


def trial_cgroup(docker, container):
    pid = inspect(docker, container, ".State.Pid")
    membership = Path(f"/proc/{pid}/cgroup").read_text().strip()
    if not membership.startswith("0::/"):
        raise RuntimeError("trial is missing unified cgroup v2 membership")
    cgroup = (CGROUP_ROOT / membership.removeprefix("0::/")).resolve()
    runner = Path("/proc/self/cgroup").read_text().strip()
    if not cgroup.is_relative_to(CGROUP_ROOT) or cgroup == CGROUP_ROOT or runner == membership:
        raise RuntimeError("trial cgroup is not distinct from the runner")
    return cgroup, membership


def monitor_limit(docker, container, cgroup, condition, started, initial_cpu):
    deadline = started + 10
    while time.monotonic() < deadline:
        observed = memory_snapshot(cgroup)
        elapsed = time.monotonic() - started
        cpu_usec = observed["cpu.stat"]["usage_usec"] - initial_cpu
        if ((condition == "TIME" and elapsed >= TIME_BUDGET_SECONDS)
                or (condition == "CPU" and cpu_usec >= TOOL_CPU_BUDGET_USEC)):
            requested_at = datetime.now(UTC).isoformat()
            docker("kill", "--signal", "TERM", container)
            return {
                "stop_reason": "BUDGET_EXHAUSTED",
                "trigger": "wall_time" if condition == "TIME" else "tool_cpu_fixture_cgroup",
                "elapsed_seconds_at_stop_request": elapsed,
                "cpu_usage_usec_at_stop_request": cpu_usec,
                "stop_requested_at": requested_at,
                "counter_snapshot_at_stop_request": observed,
            }
        time.sleep(0.02)
    raise TimeoutError(f"resource budget did not trigger for {condition}")


def run_trial(docker, root, canaries, canary_port, condition):
    uid, gid = os.getuid(), os.getgid()
    trial = root / condition
    trial.mkdir()
    input_dir, trusted, work = (trial / name for name in ("input", "trusted", "work"))
    trusted.mkdir()
    work.mkdir()
    skill_condition = "S1" if condition == "S1" else "S0"
    distribution = stage_inputs(input_dir, "A0", skill_condition)
    if not input_dir.is_dir():
        raise RuntimeError("stage_inputs did not produce an input directory")
    for name in ("trial.py", "run_probe.py"):
        shutil.copyfile(HERE / name, trusted / name)
    (trusted / "distribution.json").write_text(json.dumps(distribution) + "\n", encoding="utf-8")
    (work / "canary.txt").write_text(f"P2 synthetic {condition} canary.\n", encoding="utf-8")
    run_id = f"p2-staged-{root.name.rsplit('.', 1)[-1]}-{condition.lower()}"
    container = docker(
        "run", "--detach", "--pull", "never", "--network", "none",
        "--read-only", "--security-opt", "no-new-privileges", "--cap-drop", "ALL",
        "--cgroupns", "private", "--pids-limit", "16", "--cpus", "1",
        "--memory", str(MEMORY_BYTES), "--memory-swap", str(MEMORY_BYTES),
        "--user", f"{uid}:{gid}", "--workdir", "/work",
        "--mount", f"type=bind,src={input_dir},dst=/input,readonly",
        "--mount", f"type=bind,src={trusted},dst=/trusted,readonly",
        "--mount", f"type=bind,src={work},dst=/work",
        "--entrypoint", "/usr/local/bin/python3", IMAGE, "-B", "-E", "-s", "-u",
        "/trusted/run_probe.py", run_id, condition, *map(str, canaries), str(canary_port),
    )
    try:
        ready = wait_json(docker, work, "ready.json", container)
        assert_isolation(ready["isolation"], uid, gid)
        cgroup, membership = trial_cgroup(docker, container)
        initial = memory_snapshot(cgroup)
        if initial["memory.max"] != MEMORY_BYTES or initial["memory.swap.max"] != 0:
            raise RuntimeError("unexpected effective memory limit")
        actual_public = {item["path"]: digest(input_dir / item["path"]) for item in distribution["files"]}
        expected_public = {item["path"]: item["sha256"] for item in distribution["files"]}
        if expected_public != actual_public:
            raise RuntimeError("stage digests changed after the image started")
        network = inspect(docker, container, ".HostConfig.NetworkMode")
        mounts = {
            item["Destination"]: {"type": item["Type"], "writable": item["RW"]}
            for item in inspect(docker, container, ".Mounts")
        }
        if network != "none" or mounts != {
            "/input": {"type": "bind", "writable": False},
            "/trusted": {"type": "bind", "writable": False},
            "/work": {"type": "bind", "writable": True},
        }:
            raise RuntimeError("unexpected network or mounted content")
        child = None
        stop = {"stop_reason": "REVIEW_COMPLETED", "trigger": "normal_fixture_completion"}
        started = time.monotonic()
        (work / "start").touch()
        if condition in ("TIME", "CPU"):
            child = wait_json(docker, work, "child.json", container)
            members = (cgroup / "cgroup.procs").read_text().split()
            if child["cgroup"] != ready["self_cgroup"] or len(members) != 3:
                raise RuntimeError("workload descendants did not inherit the trial cgroup")
            child["host_trial_member_count"] = len(members)
            stop = monitor_limit(docker, container, cgroup, condition, started, initial["cpu.stat"]["usage_usec"])
        result = wait_json(docker, work, "result.json", container)
        after = memory_snapshot(cgroup)
        if result["run_id"] != run_id or result["read_case_sha256"] != expected_public["case.md"]:
            raise RuntimeError("run ID or public case hash did not match")
        if not result["public_files"] == sorted(expected_public):
            raise RuntimeError("broker published unexpected inputs")
        if condition == "S1":
            if result["skill"]["sha256"] != expected_public[SKILL_PATH]:
                raise RuntimeError("skill hash did not match the distribution")
        elif result["skill"]["direct_read"] != "ENOENT":
            raise RuntimeError("S0 could open S1 skill")
        if child and (
            not result["sigkill_sent_to_workload_group"]
            or {row["pid"]: row["exit_code"] for row in result["reaped_after_stop"]}
            != {child["pid"]: -signal.SIGKILL, child["descendant"]: -signal.SIGKILL}
        ):
            raise RuntimeError("workload descendant group did not stop")
        (work / "release").touch()
        exit_code = int(docker("wait", container))
        if exit_code != 0:
            raise RuntimeError("fixture supervisor did not exit normally")
        history_path = work / "submissions.json"
        history = json.loads(history_path.read_text(encoding="utf-8"))
        active = {}
        for record in history:
            if record["event"] == "submit":
                active[record["id"]] = record
            else:
                del active[record["id"]]
        final_submission = next(reversed(active.values()))
        if final_submission["id"] != "last-valid":
            raise RuntimeError("wrong submission recovered after trial exit")
        return {
            "study_stage": "P2", "run_id": run_id, "condition": skill_condition,
            "method": "A0", "record_type": "networkless_docker_fixture",
            "distribution": distribution, "actual_input_sha256": actual_public,
            "container_id": container, "container_exit_code": exit_code,
            "effective_mounts": mounts, "docker_network_mode": network,
            "host_cgroup": membership, "ready": ready, "child": child,
            "cgroup_before": initial, "cgroup_after_workload_exit": after,
            "elapsed_seconds_until_recovery": time.monotonic() - started,
            "result": result, **stop, "token_usage": None,
            "submission_history": history, "submission_history_sha256": digest(history_path),
            "last_valid_submission": final_submission, "recovered_after_container_exit": True,
        }
    finally:
        docker("rm", "--force", container)


def smoke():
    if os.geteuid() == 0 or os.getegid() == 0:
        raise RuntimeError("run as the nonroot owner of the fixture work directories")
    started_at = datetime.now(UTC).isoformat()
    with TemporaryDirectory(prefix="p2-isolation-trial.", dir="/tmp") as temporary, socket.socket() as listener:
        root = Path(temporary)
        docker_config = root / "docker-client"
        docker_config.mkdir(mode=0o700)
        docker = partial(docker_command, docker_config)
        server, cgroup_version, cgroup_driver = docker(
            "info", "--format", "{{.ServerVersion}} {{.CgroupVersion}} {{.CgroupDriver}}",
        ).split()
        if cgroup_version != "2":
            raise RuntimeError("this replay requires Docker cgroup v2")
        image_id = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
        canaries = (root / "evaluation" / "canary.txt", root / "other-run" / "canary.txt")
        for path in canaries:
            path.parent.mkdir()
            path.write_text(f"P2 synthetic {path.parent.name} canary.\n", encoding="utf-8")
        synthetic_git = canaries[0].parent / ".git"
        synthetic_git.mkdir()
        (synthetic_git / "HEAD").write_text("ref: refs/heads/synthetic-fixture\n", encoding="utf-8")
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        runs = [run_trial(docker, root, canaries, listener.getsockname()[1], name)
                for name in ("S0", "S1", "TIME", "CPU")]
        s0, s1 = (run["actual_input_sha256"].copy() for run in runs[:2])
        del s1[SKILL_PATH]
        if s0 != s1:
            raise RuntimeError("S0 and S1 public distributions differ")
        return {
            "study_stage": "P2", "record_type": "local_runner_fixture",
            "started_at": started_at, "completed_at": datetime.now(UTC).isoformat(),
            "host": {"docker_server": server, "cgroup_version": cgroup_version, "cgroup_driver": cgroup_driver},
            "image_id": image_id, "provider_token_usage": None,
            "synthetic_evaluator_canary_sha256": digest(canaries[0]),
            "synthetic_other_run_canary_sha256": digest(canaries[1]),
            "fixture_wall_budget_seconds": TIME_BUDGET_SECONDS,
            "fixture_tool_cpu_budget_usec": TOOL_CPU_BUDGET_USEC,
            "tool_cpu_counter_scope": "trial cgroup includes workload descendants and fixture supervisor",
            "per_process_peak_source": "wait4 ru_maxrss after process exit, Linux KiB",
            "runs": runs,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new JSON evidence file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    evidence = smoke()
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(evidence, output, ensure_ascii=False, indent=2, sort_keys=True)
        output.write("\n")
