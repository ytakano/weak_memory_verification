"""Use an explicitly delegated systemd user scope for trial resource limits."""

import os
from pathlib import Path
import re
import sys
import time


PHASE_LIMITS = {
    "preparation": {"elapsed_seconds": 7200, "tool_cpu_seconds": 7200, "memory_bytes": 16 * 2**30},
    "analysis": {"elapsed_seconds": 1800, "tool_cpu_seconds": 1800, "memory_bytes": 8 * 2**30},
    "update": {"elapsed_seconds": 2700, "tool_cpu_seconds": 2700, "memory_bytes": 8 * 2**30},
}
CGROUP_FS = Path("/sys/fs/cgroup")
ENTER_CGROUP = """
from pathlib import Path
import os
import sys

with Path(sys.argv[1], 'cgroup.procs').open('w') as out:
    out.write(str(os.getpid()))
os.execvpe(sys.argv[2], sys.argv[2:], os.environ)
"""


def _own_group():
    unified = next(
        line.removeprefix("0::/") for line in Path("/proc/self/cgroup").read_text().splitlines()
        if line.startswith("0::/")
    )
    return CGROUP_FS / unified


def _numbers(path):
    return {key: int(value) for key, value in (line.split() for line in path.read_text().splitlines())}


class TrialScope:
    """Keep the worker outside all trial cgroups it supervises."""

    def __init__(self):
        own = _own_group()
        root = own.parent if own.name == "supervisor" else own
        if not re.fullmatch(r"wmv-p2-[a-zA-Z0-9-]+\.scope", root.name):
            raise RuntimeError("Start the worker in its own delegated wmv-p2 systemd user scope")
        if own == root:
            supervisor = root / "supervisor"
            supervisor.mkdir()
            (supervisor / "cgroup.procs").write_text(str(os.getpid()))
        missing = {"cpu", "memory"} - set((root / "cgroup.controllers").read_text().split())
        if missing:
            raise RuntimeError(f"Trial scope lacks cgroup controllers: {sorted(missing)}")
        (root / "cgroup.subtree_control").write_text("+cpu +memory")
        self.root = root

    def trial(self, run_id, memory_bytes):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", run_id) or memory_bytes <= 0:
            raise ValueError("Invalid P2 run id or memory limit")
        return TrialCgroup(self.root / f"trial-{run_id}", memory_bytes)


class TrialCgroup:
    def __init__(self, path, memory_bytes):
        self.path = path
        path.mkdir()
        try:
            (path / "memory.max").write_text(str(memory_bytes))
            (path / "memory.swap.max").write_text("0")
            self.before = self.snapshot()
            if (self.before["memory_limit_bytes"] != memory_bytes
                    or self.before["effective_memory_limit_bytes"] != memory_bytes
                    or self.before["swap_limit_bytes"] != 0):
                raise RuntimeError("Trial cgroup limits failed read-back")
        except BaseException:
            path.rmdir()
            raise

    def command(self, *command):
        return (sys.executable, "-I", "-B", "-c", ENTER_CGROUP, str(self.path), *command)

    def snapshot(self):
        events = _numbers(self.path / "memory.events")
        configured = int((self.path / "memory.max").read_text())
        effective = configured
        for parent in self.path.parents:
            if parent == CGROUP_FS:
                break
            raw = (parent / "memory.max").read_text().strip()
            if raw != "max":
                effective = min(effective, int(raw))
        return {
            "memory_limit_method": "cgroup_v2",
            "memory_limit_bytes": configured,
            "effective_memory_limit_bytes": effective,
            "swap_limit_bytes": int((self.path / "memory.swap.max").read_text()),
            "peak_memory_bytes": int((self.path / "memory.peak").read_text()),
            "cpu_usage_usec": _numbers(self.path / "cpu.stat")["usage_usec"],
            "memory_events": events,
            "populated": bool(_numbers(self.path / "cgroup.events")["populated"]),
        }

    def kill(self):
        (self.path / "cgroup.kill").write_text("1")

    def recover_after_exit(self):
        snapshot = self.snapshot()
        if snapshot["populated"]:
            self.kill()
            deadline = time.monotonic() + 2
            while snapshot["populated"] and time.monotonic() < deadline:
                time.sleep(0.02)
                snapshot = self.snapshot()
            if snapshot["populated"]:
                raise RuntimeError("Trial cgroup remains populated after its stop request")
        return snapshot

    def remove(self):
        self.path.rmdir()
