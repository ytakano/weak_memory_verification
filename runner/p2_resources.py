"""Monitor dedicated systemd scopes and slices from outside a P2 trial."""

import os
from pathlib import Path
import re
import subprocess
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
CHECK_CGROUP = """
from pathlib import Path
import os
import sys

membership = Path('/proc/self/cgroup').read_text().splitlines()
if '0::' + sys.argv[1] not in membership:
    raise SystemExit('P2 CLI is outside its assigned cgroup')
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


def effective_limit(path, name):
    limits = []
    for group in (path, *path.parents):
        if group == CGROUP_FS:
            break
        raw = (group / name).read_text().strip()
        if raw != "max":
            limits.append(int(raw))
    return min(limits, default=None)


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
        return {
            "memory_limit_method": "cgroup_v2",
            "memory_limit_bytes": int((self.path / "memory.max").read_text()),
            "effective_memory_limit_bytes": effective_limit(self.path, "memory.max"),
            "swap_limit_bytes": int((self.path / "memory.swap.max").read_text()),
            "effective_swap_limit_bytes": effective_limit(self.path, "memory.swap.max"),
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


class SystemTrialScope:
    """Use an already started, run-specific slice in Docker's system manager."""

    @staticmethod
    def unit_name(run_id):
        if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", run_id):
            raise ValueError("A system P2 trial requires a canonical lowercase UUID run ID")
        return f"wmvp2{run_id.replace('-', '')}.slice"

    @classmethod
    def trial(cls, run_id, memory_bytes):
        return SystemTrialCgroup(run_id, cls.unit_name(run_id), memory_bytes)


class SystemTrialCgroup(TrialCgroup):
    def __init__(self, run_id, slice_name, memory_bytes):
        self.run_id = run_id
        self.docker_parent = slice_name
        self.cli_unit = slice_name.removesuffix(".slice") + "cli.scope"
        if memory_bytes <= 0:
            raise ValueError("Invalid P2 memory limit")
        control_group = subprocess.run(
            ["systemctl", "--system", "--no-ask-password", "show", "--property=ControlGroup",
             "--value", slice_name], check=True, capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        if control_group != f"/{slice_name}":
            raise RuntimeError("Start the dedicated P2 system slice before opening the trial")
        self.path = CGROUP_FS / slice_name
        if _own_group().is_relative_to(self.path):
            raise RuntimeError("The P2 runner must remain outside the trial slice")
        self.before = self.snapshot()
        if (self.before["populated"] or self.before["memory_limit_bytes"] != memory_bytes
                or self.before["effective_memory_limit_bytes"] != memory_bytes
                or self.before["swap_limit_bytes"] != 0):
            raise RuntimeError("The system P2 trial slice is occupied or its limits do not match")

    def command(self, *command):
        return self._scope_command(self.cli_unit, *command)

    def _scope_command(self, unit, *command):
        payload = (sys.executable, "-I", "-B", "-c", CHECK_CGROUP, f"/{self.docker_parent}/{unit}", *command)
        if os.environ.get("WMV_P2_USE_SCOPE_HELPER") == "1":
            action = "cli" if unit == self.cli_unit else "probe"
            return (*self._helper_command(action), os.environ.get("PATH", os.defpath), "--", *payload)
        return (
            "systemd-run", "--system", "--no-ask-password", "--quiet", "--scope",
            f"--slice={self.docker_parent}", f"--unit={unit}", "--", *payload,
        )

    def _helper_command(self, action):
        return ("/usr/bin/sudo", "-n", "/usr/local/libexec/wmv-p2-scope", action, self.run_id)

    def probe(self):
        """Use a dedicated fixture slice to test scope permission without Codex."""
        if self.snapshot()["populated"]:
            raise RuntimeError("Cannot probe an occupied P2 trial slice")
        probe_unit = self.docker_parent.removesuffix(".slice") + "probe.scope"
        subprocess.run(
            self._scope_command(probe_unit, "/usr/bin/true"),
            check=True, capture_output=True, timeout=10,
        )
        self.remove()

    def check_verifier(self, path):
        if path.parent != self.path or path.name == self.cli_unit:
            raise RuntimeError("Verification process did not enter its trial's separate child cgroup")

    def kill(self):
        cli_group = self.path / self.cli_unit
        if cli_group.exists() and _numbers(cli_group / "cgroup.events")["populated"]:
            command = ("systemctl", "--system", "--no-ask-password", "stop", self.cli_unit)
            if os.environ.get("WMV_P2_USE_SCOPE_HELPER") == "1":
                command = self._helper_command("stop")
            subprocess.run(
                command, check=True, capture_output=True, timeout=10,
            )

    def remove(self):
        if self.snapshot()["populated"]:
            raise RuntimeError("Cannot release a P2 slice with remaining processes")
        # The trusted operator owns the slice lifecycle and can stop it after collection.
