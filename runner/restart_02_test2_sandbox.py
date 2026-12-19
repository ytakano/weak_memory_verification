"""The trial container of restart-02's second test (test2).

One container per trial lives for the whole trial: it is created under the trial's systemd slice with the
8 GiB limit and no swap, attached only to the trial's internal network, and runs `sleep infinity` as PID 1's
child. The CLI runs in it through `docker exec` as the user agent, one exec per conversation segment, so that
a resumed segment finds the same files and background processes. The host passes in the workspace (/work),
the submit socket's folder (/run/submit) and the fixed CLI binary (read-only).
"""

import io
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import time

from .restart_02_test2_images import docker
from .restart_02_test2_inputs import (CLI_ENVIRONMENT, CONTAINER_CLI, CONTAINER_HOME, CONTAINER_HOOK, CONTAINER_WORK,
                                     HOOK_BINARY, HOOK_SHA256)
from .restart_02_test2_submission import CONTAINER_SOCKET_DIRECTORY


LABEL = "wmv.restart-02-test2.run_id"
MEMORY_BYTES = 8 * 2**30
CGROUP_FS = Path("/sys/fs/cgroup")
EXPORT_LIMIT_BYTES = 8 * 2**30
INVENTORY_SCRIPT = Path(__file__).with_name("restart_02_test2_inventory_probe.py")


def _numbers(path):
    return {key: int(value) for key, value in (line.split() for line in path.read_text().splitlines())}


class TrialContainer:
    def __init__(self, name, *, image, workspace, socket_directory, cli_path, cgroup_parent=None,
                 network_arguments=(), run_id=None, memory_bytes=MEMORY_BYTES):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,80}", name):
            raise ValueError("invalid container name")
        self.name = name
        self.image = image
        self.workspace = Path(workspace)
        self.socket_directory = Path(socket_directory)
        self.cli_path = Path(cli_path)
        self.cgroup_parent = cgroup_parent
        self.network_arguments = list(network_arguments)
        self.run_id = run_id or name
        self.memory_bytes = memory_bytes
        self.id = None

    def create(self):
        if not HOOK_BINARY.is_file() or hashlib.sha256(HOOK_BINARY.read_bytes()).hexdigest() != HOOK_SHA256:
            raise ValueError("The Bash hook of test2 is missing or changed")
        arguments = ["run", "--detach", "--init", "--name", self.name, "--hostname", "sandbox",
                     "--label", f"{LABEL}={self.run_id}",
                     "--memory", str(self.memory_bytes), "--memory-swap", str(self.memory_bytes),
                     "--cap-drop", "NET_RAW", "--pids-limit", "65536",
                     "--mount", f"type=bind,src={self.workspace.resolve(strict=True)},dst={CONTAINER_WORK}",
                     "--mount", f"type=bind,src={self.socket_directory.resolve(strict=True)},"
                                f"dst={CONTAINER_SOCKET_DIRECTORY},readonly",
                     "--mount", f"type=bind,src={self.cli_path.resolve(strict=True)},dst={CONTAINER_CLI},readonly",
                     "--mount", f"type=bind,src={HOOK_BINARY.resolve(strict=True)},dst={CONTAINER_HOOK},readonly",
                     *self.network_arguments]
        if self.cgroup_parent:
            arguments += ["--cgroup-parent", self.cgroup_parent]
        arguments += [self.image, "sleep", "infinity"]
        self.id = docker(*arguments).stdout.decode().strip()
        return self

    def inspect(self):
        result = docker("inspect", self.name, check=False)
        if result.returncode:
            return None
        return json.loads(result.stdout)[0]

    def running(self):
        state = (self.inspect() or {}).get("State") or {}
        return bool(state.get("Running"))

    def cgroup_path(self):
        """The container's own cgroup (docker-<id>.scope) on the host."""
        info = self.inspect()
        if not info or not info["State"].get("Pid"):
            return None
        line = next((line for line in Path(f"/proc/{info['State']['Pid']}/cgroup").read_text().splitlines()
                     if line.startswith("0::")), None)
        return CGROUP_FS / line[3:].lstrip("/") if line else None

    def exec_command(self, argv, *, user="agent", environment=None, workdir=CONTAINER_WORK, interactive=False):
        """The docker exec argv for a command in the container. Values travel as -e arguments."""
        command = ["docker", "exec"]
        if interactive:
            command.append("-i")
        command += ["-u", user, "-w", workdir]
        for key, value in (environment or {}).items():
            command += ["-e", f"{key}={value}"]
        return [*command, self.name, *argv]

    def cli_exec(self, argv, token_placeholder):
        environment = CLI_ENVIRONMENT | {"CLAUDE_CODE_OAUTH_TOKEN": token_placeholder}
        return self.exec_command(argv, environment=environment)

    def run_as_root(self, argv, *, input_bytes=None, timeout=600, check=False):
        command = self.exec_command(argv, user="0", workdir="/", interactive=input_bytes is not None)
        return subprocess.run(command, input=input_bytes, capture_output=True, timeout=timeout, check=check)

    def stop_cli(self):
        """Stop the CLI processes only (a stop of the conversation that keeps the container)."""
        return self.run_as_root(["pkill", "-TERM", "-f", f"^{CONTAINER_CLI}( |$)"], timeout=30).returncode

    def processes(self):
        """The container's processes with start time, elapsed seconds, memory and command line, read with ps in
        the container as root (the ps process itself left out)."""
        result = self.run_as_root(["env", "LC_ALL=C", "ps", "-eo", "pid=,ppid=,user=,etimes=,rss=,lstart=,args="],
                                  timeout=60)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or b"").decode("utf-8", "replace")[:300])
        rows = []
        for line in result.stdout.decode("utf-8", "replace").splitlines():
            parts = line.split(None, 10)
            if len(parts) < 11 or parts[10].startswith("ps -eo pid="):
                continue
            rows.append({"pid": int(parts[0]), "ppid": int(parts[1]), "user": parts[2],
                         "elapsed_seconds": int(parts[3]), "rss_kib": int(parts[4]),
                         "started": " ".join(parts[5:10]), "command": parts[10][:2000]})
        return rows

    def kill(self):
        docker("kill", self.name, check=False)

    def remove(self):
        docker("rm", "--force", self.name, check=False)

    def diff(self):
        result = docker("diff", self.name, check=False)
        return result.stdout.decode("utf-8", "replace").splitlines() if result.returncode == 0 else None

    def inventory(self, timeout=600):
        """The probe's view of installed packages, toolchains and new executables (run as root)."""
        result = self.run_as_root(["/usr/bin/python3", "-I", "-"], input_bytes=INVENTORY_SCRIPT.read_bytes(),
                                  timeout=timeout)
        try:
            return json.loads(result.stdout)
        except ValueError:
            return {"error": "inventory_probe_failed", "exit_code": result.returncode,
                    "stderr": result.stderr.decode("utf-8", "replace")[-2000:]}

    def export(self, container_path, destination, *, limit=EXPORT_LIMIT_BYTES, timeout=3600):
        """Copy a folder out of the running container into destination, safely: only regular files and folders
        are written, links are recorded in a list, names that would leave destination are refused, nothing
        keeps setuid bits. Returns a summary."""
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        command = self.exec_command(["tar", "--create", "--file=-", "--one-file-system", "--sparse",
                                     f"--directory={container_path}", "."], user="0", workdir="/")
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        summary = {"source": container_path, "files": 0, "bytes": 0, "links": [], "skipped": [], "truncated": False}
        try:
            with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                for member in archive:
                    name = PurePosixPath(member.name)
                    parts = [part for part in name.parts if part not in (".", "")]
                    if any(part == ".." for part in parts) or name.is_absolute():
                        summary["skipped"].append({"name": member.name[:300], "reason": "unsafe_name"})
                        continue
                    target = destination.joinpath(*parts) if parts else destination
                    if member.isdir():
                        target.mkdir(parents=True, exist_ok=True)
                        target.chmod(0o755)
                    elif member.isreg():
                        if summary["bytes"] + member.size > limit:
                            summary["truncated"] = True
                            summary["skipped"].append({"name": member.name[:300], "reason": "export_limit"})
                            continue
                        target.parent.mkdir(parents=True, exist_ok=True)
                        if target.is_symlink() or target.exists() and not target.is_file():
                            summary["skipped"].append({"name": member.name[:300], "reason": "conflict"})
                            continue
                        source = archive.extractfile(member)
                        with open(target, "wb") as output:
                            shutil.copyfileobj(source, output)
                        target.chmod(0o755 if member.mode & 0o111 else 0o644)
                        summary["files"] += 1
                        summary["bytes"] += member.size
                    elif member.issym() or member.islnk():
                        summary["links"].append({"name": "/".join(parts), "target": member.linkname[:1000],
                                                 "hard": member.islnk()})
                    else:
                        summary["skipped"].append({"name": member.name[:300], "reason": "special_file"})
        except tarfile.TarError as error:
            summary["error"] = f"tar: {error}"[:300]
        finally:
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            summary["tar_exit_code"] = process.returncode
            summary["tar_stderr"] = process.stderr.read().decode("utf-8", "replace")[-2000:]
        if summary["links"]:
            (destination.parent / f"{destination.name}.links.json").write_text(json.dumps(summary["links"], indent=1))
        return summary


def clear_workspace(workspace, image):
    """Remove a finished trial's live workspace, which may hold files that root in the container created."""
    workspace = Path(workspace).resolve(strict=True)
    subprocess.run(("docker", "run", "--rm", "--network", "none", "--user", "0", "--mount",
                    f"type=bind,src={workspace.parent},dst=/parent", "--entrypoint", "/bin/rm", image, "-rf",
                    f"/parent/{workspace.name}"), check=True, capture_output=True, timeout=3600)


def containers_of(run_id):
    """Containers of a trial that are still known to Docker (for recovery after a worker stop)."""
    result = docker("ps", "--all", "--quiet", "--filter", f"label={LABEL}={run_id}", check=False)
    return result.stdout.decode().split()


def cgroup_snapshot(path):
    """Memory and CPU of a cgroup folder (the trial slice): limits, peak, events and CPU time."""
    path = Path(path)
    return {"cgroup": str(path), "memory_limit_bytes": _limit(path / "memory.max"),
            "swap_limit_bytes": _limit(path / "memory.swap.max"),
            "peak_memory_bytes": int((path / "memory.peak").read_text()) if (path / "memory.peak").exists() else None,
            "memory_events": _numbers(path / "memory.events"),
            "cpu_usage_usec": _numbers(path / "cpu.stat")["usage_usec"],
            "populated": bool(_numbers(path / "cgroup.events")["populated"]),
            "at_monotonic": time.monotonic()}


def _limit(path):
    raw = path.read_text().strip()
    return None if raw == "max" else int(raw)
