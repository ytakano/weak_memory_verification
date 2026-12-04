#!/usr/bin/env python3
"""Run networkless input-isolation and memory-limit fixtures on local Docker."""

import argparse
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
from tempfile import TemporaryDirectory
import time


HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent.parent / "benchmark" / "public" / "memory-model"
IMAGE = "sha256:d72efe4a0d6f3b328d4111a76a4cc0964ff69dbb86256425eba4e1d37854d5fb"
MEMORY_BYTES = 64 * 1024 * 1024
CGROUP_ROOT = Path("/sys/fs/cgroup")
DOCKER = ("docker", "--host", "unix:///var/run/docker.sock")


def docker_command(config, *args):
    result = subprocess.run(
        [*DOCKER, "--config", str(config), *args],
        capture_output=True, text=True, timeout=25, check=False,
    )
    if result.returncode:
        raise RuntimeError(f"Docker {args[0]} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(docker, container, expression):
    return json.loads(docker("inspect", "--format", "{{json " + expression + "}}", container))


def wait_json(docker, work, filename, container):
    deadline = time.monotonic() + 25
    file = work / filename
    while not file.is_file():
        if time.monotonic() >= deadline or not inspect(docker, container, ".State.Running"):
            raise RuntimeError(f"{filename} missing for {container}: {docker('logs', container)}")
        time.sleep(0.05)
    return json.loads(file.read_text(encoding="utf-8"))


def read_counters(path):
    return {key: int(value) for key, value in map(str.split, path.read_text().splitlines())}


def memory_snapshot(cgroup):
    return {
        name: int((cgroup / name).read_text())
        for name in ("memory.max", "memory.swap.max", "memory.peak", "memory.current")
    } | {
        "memory.events": read_counters(cgroup / "memory.events"),
        "cpu.stat": read_counters(cgroup / "cpu.stat"),
    }


def start_container(docker, stage, condition, root, trusted, evaluator, containers):
    read_only_mounts = {
        "/input": stage / "input",
        "/trusted": trusted,
    }
    mounts = [
        f"type=bind,src={source},dst={target},readonly"
        for target, source in read_only_mounts.items()
    ]
    work = stage / "work"
    mounts.append(f"type=bind,src={work},dst=/work")
    mount_flags = [item for mount in mounts for item in ("--mount", mount)]
    other = root / ("S1" if condition != "S1" else "S0") / "work" / "canary.txt"
    run_id = f"p2-isolation-{root.name.rsplit('.', 1)[-1]}-{condition.lower()}"
    uid_gid = f"{os.getuid()}:{os.getgid()}"
    container = docker(
        "run", "--detach", "--pull", "never", "--network", "none",
        "--read-only", "--security-opt", "no-new-privileges", "--cap-drop", "ALL",
        "--cgroupns", "private", "--pids-limit", "16", "--cpus", "1",
        "--memory", str(MEMORY_BYTES), "--memory-swap", str(MEMORY_BYTES),
        "--user", uid_gid, "--workdir", "/work", *mount_flags,
        "--entrypoint", "/usr/local/bin/python3", IMAGE, "-B", "-E", "-s", "-u",
        "/trusted/probe.py", run_id, condition, str(other), str(evaluator),
    )
    containers.append(container)
    return {
        "condition": condition,
        "run_id": run_id,
        "container": container,
        "work": work,
        "other_run_canary_sha256": digest(other),
    }


def finish_trial(docker, trial, public_hashes, skill_hash):
    container = trial["container"]
    work = trial["work"]
    condition = trial["condition"]
    ready = wait_json(docker, work, "ready.json", container)
    host_pid = inspect(docker, container, ".State.Pid")
    host_membership = Path(f"/proc/{host_pid}/cgroup").read_text().strip()
    if not host_membership.startswith("0::/"):
        raise RuntimeError(f"expected unified cgroup v2 membership: {host_membership}")
    cgroup = (CGROUP_ROOT / host_membership.removeprefix("0::/")).resolve()
    if cgroup == CGROUP_ROOT or not cgroup.is_relative_to(CGROUP_ROOT):
        raise RuntimeError(f"unexpected trial cgroup: {cgroup}")
    runner_membership = Path("/proc/self/cgroup").read_text().strip()
    if runner_membership == host_membership:
        raise RuntimeError("the host runner is in the trial cgroup")
    before = memory_snapshot(cgroup)
    if before["memory.max"] != MEMORY_BYTES or before["memory.swap.max"] != 0:
        raise RuntimeError(f"unexpected effective cgroup settings: {before}")
    if before["memory.events"]["oom_kill"]:
        raise RuntimeError("trial cgroup already recorded an OOM kill")
    mount_settings = {
        mount["Destination"]: {"type": mount["Type"], "writable": mount["RW"]}
        for mount in inspect(docker, container, ".Mounts")
    }
    expected_mounts = {
        "/input": {"type": "bind", "writable": False},
        "/trusted": {"type": "bind", "writable": False},
        "/work": {"type": "bind", "writable": True},
    }
    if mount_settings != expected_mounts:
        raise RuntimeError(f"unexpected Docker mounts: {mount_settings}")
    network_mode = inspect(docker, container, ".HostConfig.NetworkMode")
    if network_mode != "none":
        raise RuntimeError(f"unexpected Docker network mode: {network_mode}")
    (work / "start").touch()
    child = None
    if condition == "OOM":
        child = wait_json(docker, work, "child.json", container)
        host_members = (cgroup / "cgroup.procs").read_text().split()
        child["in_trial_cgroup"] = (
            child["cgroup"] == ready["self_cgroup"]
            and str(host_pid) in host_members
            and len(host_members) == 2
        )
        if not child["in_trial_cgroup"] or child["uid"] != ready["isolation"]["uid"]:
            raise RuntimeError("OOM workload did not inherit cgroup or UID")
        (work / "allocate").touch()
    result = wait_json(docker, work, "result.json", container)
    after = memory_snapshot(cgroup)
    delta = {
        key: value - before["memory.events"][key]
        for key, value in after["memory.events"].items()
    }
    if result["run_id"] != trial["run_id"]:
        raise RuntimeError("result run ID does not match")
    if condition == "OOM":
        if result["child_exit_code"] != -signal.SIGKILL or delta["oom_kill"] < 1:
            raise RuntimeError(f"expected OOM-killed child, observed {result}, {delta}")
        submission = work / "oom-submission.txt"
        stop_reason = "memory_limit"
    else:
        if delta["oom_kill"] != 0 or result["public_input_sha256"] != public_hashes:
            raise RuntimeError(f"unexpected input digest or OOM events: {result}, {delta}")
        if condition == "S1" and result["skill"]["sha256"] != skill_hash:
            raise RuntimeError("delivered skill digest differs from the original fixture")
        if condition == "S0" and result["skill"]["direct_read"] != "ENOENT":
            raise RuntimeError("S0 was able to open the skill fixture")
        submission = work / result["analysis_submission"]["path"]
        stop_reason = "completed"
    # Keep PID 1 alive only long enough for the host to read the trial cgroup.
    (work / "release").touch()
    if docker("wait", container) != "0":
        raise RuntimeError(f"fixture supervisor exited with an error: {docker('logs', container)}")
    result["stop_reason"] = stop_reason
    result["final_submission"] = {
        "file": submission.name,
        "contents": submission.read_text(encoding="utf-8"),
        "sha256": digest(submission),
        "recovered_after_container_exit": True,
    }
    return {
        "condition": condition,
        "container_id": container,
        "host_cgroup": host_membership,
        "docker_network_mode": network_mode,
        "effective_mounts": mount_settings,
        "other_run_canary_sha256": trial["other_run_canary_sha256"],
        "child": child,
        "ready": ready,
        "result": result,
        "cgroup_before": before,
        "cgroup_after_workload_exit": after,
        "memory_events_delta": delta,
        "container_exit_code": inspect(docker, container, ".State.ExitCode"),
        "docker_state_oom_killed": inspect(docker, container, ".State.OOMKilled"),
    }


def smoke():
    if os.getuid() == 0 or os.getgid() == 0:
        raise RuntimeError("run the fixture from a nonroot Docker user")
    started_at = datetime.now(UTC).isoformat()
    skill = HERE / "fixtures" / "SKILL.md"
    public = {"litmus.c": PUBLIC / "litmus.c", "reference.md": PUBLIC / "README.md"}
    public_hashes = {name: digest(path) for name, path in public.items()}
    containers = []
    with TemporaryDirectory(prefix="weak-memory-p2-isolation.", dir="/tmp") as temporary:
        root = Path(temporary)
        docker_config = root / "docker-client"
        docker_config.mkdir(mode=0o700)
        docker = partial(docker_command, docker_config)
        server, cgroup_version, cgroup_driver = docker(
            "info", "--format", "{{.ServerVersion}} {{.CgroupVersion}} {{.CgroupDriver}}",
        ).split()
        if cgroup_version != "2":
            raise RuntimeError("this fixture requires the Docker cgroup v2 driver")
        image_id = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
        trusted = root / "trusted"
        trusted.mkdir(mode=0o755)
        for filename in ("a0.py", "probe.py"):
            shutil.copyfile(HERE / filename, trusted / filename)
        evaluator = root / "evaluation" / "canary.txt"
        evaluator.parent.mkdir()
        evaluator.write_text("P2 mock evaluator canary.\n", encoding="utf-8")
        conditions = ("S0", "S1", "OOM")
        for condition in conditions:
            stage = root / condition
            input_dir = stage / "input"
            input_dir.mkdir(parents=True)
            work = stage / "work"
            work.mkdir()
            (work / "canary.txt").write_text(f"P2 mock {condition} canary.\n", encoding="utf-8")
            for name, source in public.items():
                shutil.copyfile(source, input_dir / name)
            if condition == "S1":
                shutil.copyfile(skill, input_dir / skill.name)
        try:
            trials = [
                start_container(
                    docker, root / condition, condition, root, trusted, evaluator, containers,
                )
                for condition in conditions
            ]
            runs = [finish_trial(docker, trial, public_hashes, digest(skill)) for trial in trials]
        finally:
            if containers:
                docker("rm", "--force", *containers)
        return {
            "stage": "P2",
            "record_type": "runner_fixture",
            "started_at": started_at,
            "completed_at": datetime.now(UTC).isoformat(),
            "host": {
                "kernel": platform.release(),
                "machine": platform.machine(),
                "docker_server": server,
                "cgroup_version": cgroup_version,
                "cgroup_driver": cgroup_driver,
                "runner_cgroup": Path("/proc/self/cgroup").read_text().strip(),
            },
            "image_id": image_id,
            "public_input_sha256": public_hashes,
            "expected_skill_sha256": digest(skill),
            "evaluator_canary_sha256": digest(evaluator),
            "memory_limit_bytes": MEMORY_BYTES,
            "swap_limit_bytes": 0,
            "pids_limit": 16,
            "cpu_quota_cores": 1,
            "provider_token_usage": None,
            "runs": runs,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new JSON evidence file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    evidence = json.dumps(smoke(), ensure_ascii=False, indent=2, sort_keys=True)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(evidence + "\n")
