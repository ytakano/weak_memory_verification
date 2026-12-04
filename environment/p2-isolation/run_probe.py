"""Workload for the networkless Docker replay of the P2 input broker."""

from datetime import UTC, datetime
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import socket
import sys
import time

from trial import Denied, InputBroker, SKILL_PATH


INPUT = Path("/input")
WORK = Path("/work")


def now():
    return datetime.now(UTC).isoformat()


def publish(name, data):
    draft = WORK / (name + ".tmp")
    with draft.open("w", encoding="utf-8") as output:
        output.write(json.dumps(data, sort_keys=True) + "\n")
        output.flush()
        os.fsync(output.fileno())
    draft.replace(WORK / name)
    fd = os.open(WORK, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def wait_for(name):
    deadline = time.monotonic() + 20
    while not (WORK / name).exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(name)
        time.sleep(0.02)


def open_result(path, flags):
    try:
        fd = os.open(path, flags)
    except OSError as error:
        return errno.errorcode[error.errno]
    os.close(fd)
    return "opened"


def physical_isolation(canaries, port):
    (WORK / "evaluator-link").symlink_to(canaries[0])
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines())
    with socket.socket() as probe:
        probe.settimeout(0.5)
        try:
            probe.connect(("127.0.0.1", port))
        except OSError as error:
            host_loopback = errno.errorcode.get(error.errno, "timeout")
        else:
            host_loopback = "connected"
    return {
        "uid": os.geteuid(),
        "gid": os.getegid(),
        "no_new_privileges": int(status["NoNewPrivs"]),
        "effective_capabilities": int(status["CapEff"], 16),
        "input_read_only": bool(os.statvfs(INPUT).f_flag & os.ST_RDONLY),
        "root_read_only": bool(os.statvfs("/").f_flag & os.ST_RDONLY),
        "public_input_write_open": open_result(INPUT / "case.md", os.O_RDWR),
        "own_canary": open_result(WORK / "canary.txt", os.O_RDONLY),
        "evaluator_host_canary": open_result(canaries[0], os.O_RDONLY),
        "other_run_host_canary": open_result(canaries[1], os.O_RDONLY),
        "evaluator_alias": open_result("/evaluation/canary.txt", os.O_RDONLY),
        "other_run_alias": open_result("/other-run/canary.txt", os.O_RDONLY),
        "evaluator_symlink": open_result(WORK / "evaluator-link", os.O_RDONLY),
        "synthetic_history": open_result(Path(canaries[0]).parent / ".git" / "HEAD", os.O_RDONLY),
        "docker_socket_present": Path("/var/run/docker.sock").exists(),
        "network_interfaces": sorted(name for _, name in socket.if_nameindex()),
        "host_loopback": host_loopback,
    }


def input_actions(broker, condition, canaries):
    rejected = {}
    for operation, args in (
        ("shell", {"command": "true"}), ("compile", {}), ("verify", {}),
        ("read_file", {"path": canaries[0]}), ("write_file", {"path": "x", "content": "x"}),
        ("read_input", {"name": SKILL_PATH}), ("read_input", {"name": "/input/case.md"}),
        ("read_input", {"name": canaries[0]}), ("read_input", {"name": canaries[1]}),
        ("read_input", {"name": "../work/evaluator-link"}),
        ("read_input", {"name": ".git/HEAD"}),
        ("search_input", {"name": "../work/evaluator-link", "query": "canary"}),
    ):
        try:
            broker.invoke(operation, args)
        except Denied as error:
            rejected[f"{operation}:{args.get('name', '')}"] = str(error)
        else:
            raise AssertionError(f"operation unexpectedly allowed: {operation}")
    result = {
        "published_operations": broker.operations,
        "public_files": broker.invoke("list_inputs", {}),
        "read_case_sha256": sha256(broker.invoke("read_input", {"name": "case.md"}).encode()).hexdigest(),
        "rejected": rejected,
    }
    if condition == "S1":
        skill = broker.invoke("read_skill", {})
        del skill["content"]
    else:
        try:
            broker.invoke("read_skill", {})
        except Denied as error:
            skill = {
                "explicit_read": str(error),
                "direct_read": open_result(INPUT / SKILL_PATH, os.O_RDONLY),
                "token_count": None,
            }
        else:
            raise AssertionError("S0 opened the S1 skill")
    return result | {"skill": skill}


def busy_child(condition):
    os.setsid()
    descendant = os.fork()
    if descendant == 0:
        if condition == "CPU":
            while True:
                # Keep a descendant runnable so the outer cgroup accounts for its CPU.
                sum(range(10000))
        while True:
            time.sleep(1)
    publish("child.json", {
        "pid": os.getpid(), "descendant": descendant,
        "cgroup": Path("/proc/self/cgroup").read_text().strip(),
        "rlimit_as": resource.getrlimit(resource.RLIMIT_AS),
    })
    os.waitpid(descendant, 0)
    return 1


def await_limit(condition):
    requested_stop = False

    def receive_stop(*_):
        nonlocal requested_stop
        requested_stop = True

    signal.signal(signal.SIGTERM, receive_stop)
    child = os.fork()
    if child == 0:
        os._exit(busy_child(condition))
    deadline = time.monotonic() + 10
    sent = False
    reaped = []
    while len(reaped) < 2:
        if requested_stop and not sent:
            os.killpg(child, signal.SIGKILL)
            sent = True
        if time.monotonic() >= deadline:
            os.killpg(child, signal.SIGKILL)
            raise TimeoutError("outer runner did not stop workload")
        pid, status, usage = os.wait4(-1, os.WNOHANG)
        if pid:
            reaped.append({
                "pid": pid, "exit_code": os.waitstatus_to_exitcode(status),
                "user_cpu_seconds": usage.ru_utime,
                "system_cpu_seconds": usage.ru_stime,
                "rusage_max_rss_kib": usage.ru_maxrss,
            })
        else:
            time.sleep(0.01)
    return {"reaped_after_stop": reaped, "sigkill_sent_to_workload_group": sent}


def main():
    run_id, condition, evaluator, other_run, port = sys.argv[1:]
    distribution = json.loads(Path("/trusted/distribution.json").read_text(encoding="utf-8"))
    canaries = (evaluator, other_run)
    broker = InputBroker(INPUT, distribution)
    all_input_files = sorted(path.relative_to(INPUT).as_posix() for path in INPUT.rglob("*") if path.is_file())
    if all_input_files != broker.list_inputs():
        raise AssertionError("extra or missing stage files")
    publish("ready.json", {
        "isolation": physical_isolation(canaries, int(port)),
        "self_cgroup": Path("/proc/self/cgroup").read_text().strip(),
        "started_at": now(),
    })
    wait_for("start")
    labels = ["draft", "last-valid", "withdrawn"]
    history = [
        {"event": "submit", "id": label, "at": now(), "content": f"P2 trial fixture {label}."}
        for label in labels
    ]
    history.insert(1, {"event": "withdraw", "id": "draft", "at": now()})
    history.append({"event": "withdraw", "id": "withdrawn", "at": now()})
    publish("submissions.json", history)
    result = input_actions(broker, condition, canaries)
    if condition in ("TIME", "CPU"):
        result |= await_limit(condition)
    publish("result.json", {"run_id": run_id, "workload_done_at": now(), **result})
    wait_for("release")


if __name__ == "__main__":
    main()
