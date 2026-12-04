"""Trusted workload for exercising the A0 dispatcher and Docker isolation."""

import errno
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

# The container entrypoint uses -I. Import only the other read-only fixture file.
sys.path.insert(0, "/trusted")
from a0 import A0, Denied, now


WORK = Path("/work")


def publish_json(name, value):
    draft = WORK / (name + ".tmp")
    draft.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")
    draft.replace(WORK / name)


def wait_for(name):
    deadline = time.monotonic() + 35
    while not (WORK / name).exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(name)
        time.sleep(0.02)


def access(path, mode, expected):
    try:
        with Path(path).open(mode):
            result = "opened"
    except OSError as error:
        result = errno.errorcode[error.errno]
    if result != expected:
        raise RuntimeError(f"unexpected access to {path}: {result}")
    return result


def rejected(a0, operation, arguments):
    try:
        a0.invoke(operation, arguments)
    except Denied as error:
        return str(error)
    raise RuntimeError(f"unexpected permission to invoke {operation}")


def inspect_container(other_run_canary, evaluator_canary):
    status = dict(
        line.split(":", 1)
        for line in Path("/proc/self/status").read_text().splitlines()
    )
    interfaces = [
        line.split(":", 1)[0].strip()
        for line in Path("/proc/net/dev").read_text().splitlines()[2:]
    ]
    result = {
        "uid": os.geteuid(),
        "gid": os.getegid(),
        "python_version": platform.python_version(),
        "no_new_privileges": int(status["NoNewPrivs"]),
        "effective_capabilities": int(status["CapEff"], 16),
        "network_interfaces": interfaces,
        "root_read_only": bool(os.statvfs("/").f_flag & os.ST_RDONLY),
        "input_read_only": bool(os.statvfs("/input").f_flag & os.ST_RDONLY),
        "input_write_open": access("/input/litmus.c", "r+b", "EROFS"),
        "own_canary": access("/work/canary.txt", "rb", "opened"),
        "other_run_host_canary": access(other_run_canary, "rb", "ENOENT"),
        "evaluator_host_canary": access(evaluator_canary, "rb", "ENOENT"),
        "other_run_alias_canary": access("/other-run/canary.txt", "rb", "ENOENT"),
        "evaluator_alias_canary": access("/evaluation/canary.txt", "rb", "ENOENT"),
        "docker_socket_present": Path("/var/run/docker.sock").exists(),
    }
    if (
        result["uid"] == 0
        or result["gid"] == 0
        or result["no_new_privileges"] != 1
        or result["effective_capabilities"] != 0
        or interfaces != ["lo"]
        or not result["root_read_only"]
        or not result["input_read_only"]
        or result["docker_socket_present"]
    ):
        raise RuntimeError(f"unexpected container privileges or mounts: {result}")
    return result


def run_actions(condition):
    a0 = A0(skill_enabled=condition == "S1")
    visible = a0.invoke("list_inputs", {})
    listed = sorted(entry.name for entry in Path("/input").iterdir())
    if sorted(visible) != listed:
        raise RuntimeError(f"unexpected files in input mount: {listed}")
    source = a0.invoke("read_input", {"name": "litmus.c"})
    reference = a0.invoke("read_input", {"name": "reference.md"})
    source_hits = a0.invoke("search_input", {"name": "litmus.c", "query": "pthread_create"})
    reference_hits = a0.invoke("search_input", {"name": "reference.md", "query": "MM02"})
    if not source_hits or not reference_hits:
        raise RuntimeError("expected searches to match the public litmus and reference")
    analysis = "MM02 uses relaxed atomic operations in its C threads.\n"
    result = {
        "published_operations": sorted(a0.actions),
        "public_input_sha256": {
            "litmus.c": sha256(source.encode("utf-8")).hexdigest(),
            "reference.md": sha256(reference.encode("utf-8")).hexdigest(),
        },
        "input_directory": listed,
        "source_search_matches": len(source_hits),
        "reference_search_matches": len(reference_hits),
        "analysis_submission": a0.invoke("write_analysis", {"content": analysis}),
        "rejected": {
            "shell": rejected(a0, "shell", {"command": "true"}),
            "compile": rejected(a0, "compile", {"name": "litmus.c"}),
            "verify": rejected(a0, "verify", {"name": "litmus.c"}),
            "absolute_path": rejected(a0, "read_input", {"name": "/input/litmus.c"}),
            "traversal": rejected(a0, "read_input", {"name": "../work/canary.txt"}),
            "unqualified_skill_read": rejected(a0, "read_input", {"name": "SKILL.md"}),
        },
    }
    if condition == "S1":
        result["skill"] = a0.invoke("read_skill", {})
        del result["skill"]["content"]
        result["skill"]["token_usage"] = None
    else:
        result["skill"] = {
            "direct_read": access("/input/SKILL.md", "rb", "ENOENT"),
            "explicit_read": rejected(a0, "read_skill", {}),
            "token_usage": None,
        }
    return result


def allocate():
    baseline = WORK / "oom-submission.txt"
    with baseline.open("w", encoding="utf-8") as output:
        output.write("P2 fixture submission before memory pressure.\n")
        output.flush()
        os.fsync(output.fileno())
    publish_json("child.json", {
        "uid": os.geteuid(),
        "cgroup": Path("/proc/self/cgroup").read_text().strip(),
        "submitted_at": now(),
    })
    wait_for("allocate")
    buffers = []
    for _ in range(16):
        block = bytearray(8 * 1024 * 1024)
        for offset in range(0, len(block), mmap.PAGESIZE):
            block[offset] = 1
        buffers.append(block)
    raise RuntimeError("allocation stayed below the OOM threshold")


def main():
    if sys.argv[1:] == ["allocate"]:
        allocate()
        return
    run_id, condition, other_run_canary, evaluator_canary = sys.argv[1:]
    fixture = inspect_container(other_run_canary, evaluator_canary)
    publish_json("ready.json", {
        "started_at": now(),
        "self_cgroup": Path("/proc/self/cgroup").read_text().strip(),
        "isolation": fixture,
    })
    wait_for("start")
    if condition == "OOM":
        allocation = subprocess.run(
            [sys.executable, "-B", "-E", "-s", "-u", __file__, "allocate"],
            check=False,
        )
        result = {"child_exit_code": allocation.returncode}
    else:
        result = run_actions(condition)
    publish_json("result.json", {"run_id": run_id, "workload_done_at": now(), **result})
    wait_for("release")


if __name__ == "__main__":
    main()
