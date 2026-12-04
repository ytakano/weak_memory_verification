"""Fixed public verification calls in dedicated networkless Docker cgroups."""

import argparse
from datetime import UTC, datetime
from functools import partial
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
from uuid import uuid4

from p0_recheck import FIXED, P0_BINARY_PATH, VERSIONS, digest
from smoke import CGROUP_ROOT, docker_command, inspect, memory_snapshot, wait_json
from trial import Denied


IMAGE = "sha256:602eb6fb314b5fafad376a32ab55194e535e533dec6552f82b70d7ac0e554b1c"
OPERATIONS = {
    "A1": ("verify_loom",),
    "A2": ("verify_miri_genmc", "verify_genmc_c"),
    "A3": ("verify_dartagnan",),
}
DIAGNOSTICS = {
    "verify_loom": "MM03", "verify_miri_genmc": "MM02-SC",
    "verify_genmc_c": "MM02-RC11", "verify_dartagnan": "MM91",
}
RUST_DIAGNOSTIC = (
    "litmus/rust/litmus.rs", "02a82fb13fffff965c2c3a4ebde3890cef4c74b6f5839a95ac5251c4a4b4f537",
)
C_DIAGNOSTIC = (
    "litmus/litmus.c", "cb9af14c5a2a6957adf5485f2ba2236e7a62ae864b38b43f7de6845a22cf10f9",
)
HOST_LIBRARY_DIR = Path("/usr/lib/x86_64-linux-gnu")
LLVM_RUNTIME_LIBS = (
    "libffi.so.8", "libedit.so.2", "libzstd.so.1", "libtinfo.so.6", "libxml2.so.2",
    "libbsd.so.0", "libicuuc.so.74", "liblzma.so.5", "libmd.so.0", "libicudata.so.74",
)
SUPERVISOR = """
printf '{}\\n' > /work/ready.tmp
mv /work/ready.tmp /work/ready.json
while test ! -f /work/start; do sleep 0.02; done
"$@" > /work/stdout 2>&1
printf '{"exit_code":%d}\\n' "$?" > /work/result.tmp
mv /work/result.tmp /work/result.json
while test ! -f /work/release; do sleep 0.02; done
"""
A3_PIPELINE = """
/usr/lib/llvm-18/bin/clang -std=c11 -O0 -g -S -emit-llvm -fno-discard-value-names \\
    -DCASE=91 /input/litmus/litmus.c -o /work/translated.ll || exit "$?"
for bound in 1 4; do
    printf 'requested_bound=%s\\n' "$bound"
    /tools/jdk/bin/java -Djava.io.tmpdir=/work -XX:-UsePerfData -Xmx512m \\
        -jar /tools/dartagnan.jar /tools/cat/rc11.cat --target=c11 --bound="$bound" \\
        --bound.save="/work/bound$bound.csv" --solver=z3 --method=eager \\
        --property=program_spec,cat_spec,termination /work/translated.ll
    code=$?
    if test "$bound" -eq 1 && test "$code" -eq 1; then continue; fi
    if test "$bound" -eq 4 && test "$code" -eq 0; then continue; fi
    exit 66
done
"""


def _clang_mounts(clang, compiler_headers):
    host_include = Path("/usr/include")
    glibc_headers = (
        "assert.h", "features.h", "features-time64.h", "pthread.h", "sched.h", "stdc-predef.h",
        "stdint.h", "time.h", "x86_64-linux-gnu/bits", "x86_64-linux-gnu/gnu", "x86_64-linux-gnu/sys",
    )
    return {
        str(clang): clang, str(compiler_headers): compiler_headers,
        **{str(host_include / name): host_include / name for name in glibc_headers},
        **{f"/tools/host-libs/{name}": HOST_LIBRARY_DIR / name for name in LLVM_RUNTIME_LIBS},
    }


def _recipe(operation, root):
    if operation == "verify_loom":
        binaries = (FIXED[0],)
        mounts = {"/tools/loom": root / FIXED[0]}
        environment = {"LOOM_CHECKPOINT_INTERVAL": "20000", "LOOM_MAX_BRANCHES": "1000"}
        command = ("/tools/loom", "3")
    elif operation == "verify_miri_genmc":
        binaries = (FIXED[1],)
        mounts = {
            "/tools/miri": root / FIXED[1],
            "/tools/rustlib": root / "miri-toolchain/lib",
            "/tools/miri-sysroot": root / "miri-sysroot",
        }
        environment = {
            "P0_MM_CASE": "2", "TMPDIR": "/work",
            "LD_LIBRARY_PATH": "/tools/rustlib:/tools/rustlib/rustlib/x86_64-unknown-linux-gnu/lib",
        }
        command = (
            "/tools/miri", "--sysroot", "/tools/miri-sysroot", "--edition=2021", "--cfg", "p0_miri",
            "-Zmiri-disable-stacked-borrows", "-Zmiri-genmc", "-Zmiri-genmc-verbose",
            "-Zmiri-genmc-print-genmc-output", "-Zmiri-disable-weak-memory-emulation", "/input/litmus/rust/litmus.rs",
        )
    elif operation == "verify_genmc_c":
        binaries = (FIXED[2],)
        clang = root / "apt-root/usr/lib/llvm-19"
        llvm_shared = root / "apt-root/usr/lib/x86_64-linux-gnu"
        runtime_headers = root / "genmc/lli/runtime-include/c"
        mounts = _clang_mounts(clang / "bin/clang", clang / "lib/clang/19/include") | {
            "/tools/genmc": root / FIXED[2],
            "/tools/host-libs/libLLVM.so.19.1": llvm_shared / "libLLVM.so.19.1",
            "/tools/host-libs/libclang-cpp.so.19.1": llvm_shared / "libclang-cpp.so.19.1",
            str(P0_BINARY_PATH / "genmc/lli/runtime-include/c"): runtime_headers,
        }
        environment = {"LD_LIBRARY_PATH": "/tools/host-libs", "TMPDIR": "/work"}
        command = (
            "/tools/genmc", "--rc11", "--disable-mm-detector", "--disable-spin-assume",
            "--output-llvm-after=/work/translated.ll", "--", "-std=c11", "-DCASE=2", "/input/litmus/litmus.c",
        )
    elif operation == "verify_dartagnan":
        binaries = FIXED[3:]
        clang = Path("/usr/lib/llvm-18")
        mounts = _clang_mounts(clang / "bin/clang", clang / "lib/clang/18/include") | {
            "/tools/host-libs/libLLVM.so.18.1": HOST_LIBRARY_DIR / "libLLVM.so.18.1",
            "/tools/host-libs/libclang-cpp.so.18.1": HOST_LIBRARY_DIR / "libclang-cpp.so.18.1",
            "/tools/jdk": root / "jdk", "/tools/dartagnan.jar": root / FIXED[3],
            "/tools/cat/rc11.cat": root / FIXED[4],
            "/tools/cat/stdlib.cat": root / "dat3m/cat/stdlib.cat",
            "/tools/compilation.yml": root / "dat3m/compilation.yml",
            "/tools/libs": root / "dat3m/dartagnan/target/libs",
        }
        environment = {"LD_LIBRARY_PATH": "/tools/host-libs:/tools/libs", "TMPDIR": "/work",
                       "DAT3M_HOME": "/tools", "DAT3M_OUTPUT": "/work", "logLevel": "INFO"}
        command = ("/bin/sh", "-c", A3_PIPELINE)
    else:
        raise Denied("verifier_not_available_for_method")
    pinned = {}
    versions = VERSIONS.read_text(encoding="utf-8").splitlines()
    for relative in binaries:
        expected = next(line.split()[0] for line in versions if line.endswith(f"  {P0_BINARY_PATH / relative}"))
        if digest(root / relative) != expected:
            raise RuntimeError(f"fixed verification file changed: {relative}")
        pinned[relative] = expected
    return mounts, environment, command, pinned


def _verified_recipe(method, tool_root, input_root, operation):
    allowed = OPERATIONS.get(method, ())
    if not allowed or (operation is not None and operation not in allowed):
        raise Denied("verifier_not_available_for_method")
    operation = operation or allowed[0]
    mounts, environment, command, pinned = _recipe(operation, tool_root)
    relative, expected_source = RUST_DIAGNOSTIC if method == "A1" or operation == "verify_miri_genmc" else C_DIAGNOSTIC
    source = input_root / relative
    if source.resolve(strict=True) != source or not source.is_file() or digest(source) != expected_source:
        raise ValueError("the staged public diagnostic source did not match the P0 input")
    if method != "A1":
        mounts[f"/input/{relative}"] = source
    return operation, mounts, environment, command, pinned, relative, expected_source


def verify_public(method, tool_root, input_root, *, memory_bytes, wall_seconds, cpu_seconds, operation=None,
                  trial=None, cancelled=lambda: False, report_cpu=lambda _: None):
    """Run only the predefined public diagnostic for the selected method."""
    operation, mounts, environment, command, pinned, relative, expected_source = _verified_recipe(
        method, tool_root, input_root, operation,
    )
    uid, gid = os.geteuid(), os.getegid()
    if uid == 0 or gid == 0 or min(memory_bytes, wall_seconds, cpu_seconds) <= 0:
        raise ValueError("verification requires a nonroot operator and positive resource limits")
    created = datetime.now(UTC).isoformat()
    flags = []
    for target, source in mounts.items():
        flags.extend(("--mount", f"type=bind,src={source},dst={target},readonly"))
    for key, value in environment.items():
        flags.extend(("--env", f"{key}={value}"))
    if trial is not None:
        flags.extend(("--cgroup-parent", trial.docker_parent))
        if memory_bytes > trial.before["effective_memory_limit_bytes"]:
            raise ValueError("The verification memory limit exceeds the trial limit")
    if cancelled():
        raise Denied("trial_stopping")
    with TemporaryDirectory(prefix="p2-isolation-verifier.", dir="/tmp") as scratch:
        root = Path(scratch)
        client = root / "docker-client"
        client.mkdir(mode=0o700)
        work = root / "work"
        work.mkdir()
        docker = partial(docker_command, client)
        container = docker(
            "create", "--pull", "never", "--network", "none", "--read-only",
            "--security-opt", "no-new-privileges", "--cap-drop", "ALL", "--cgroupns", "private",
            "--pids-limit", "64", "--cpus", "1", "--memory", str(memory_bytes),
            "--memory-swap", str(memory_bytes), "--user", f"{uid}:{gid}", "--workdir", "/work",
            "--mount", f"type=bind,src={work},dst=/work", *flags, "--entrypoint", "/bin/sh",
            IMAGE, "-c", SUPERVISOR, "p2-public-verification", *command,
        )
        try:
            if cancelled():
                raise Denied("trial_stopping")
            docker("start", container)
            wait_json(docker, work, "ready.json", container)
            mounts_observed = {
                item["Destination"]: item["RW"] for item in inspect(docker, container, ".Mounts")
            }
            if mounts_observed != ({name: False for name in mounts} | {"/work": True}):
                raise RuntimeError("unexpected verification mounts")
            if inspect(docker, container, ".HostConfig.NetworkMode") != "none":
                raise RuntimeError("verification network must have no external connection")
            pid = inspect(docker, container, ".State.Pid")
            membership = Path(f"/proc/{pid}/cgroup").read_text().strip()
            cgroup = (CGROUP_ROOT / membership.removeprefix("0::/")).resolve()
            if (not membership.startswith("0::/") or not cgroup.is_relative_to(CGROUP_ROOT)
                    or cgroup == CGROUP_ROOT or membership == Path("/proc/self/cgroup").read_text().strip()):
                raise RuntimeError("verification process did not enter an isolated cgroup v2")
            if trial is not None:
                trial.check_verifier(cgroup)
            before = memory_snapshot(cgroup)
            if before["memory.max"] != memory_bytes or before["memory.swap.max"] != 0:
                raise RuntimeError("unexpected verification memory cap")
            started = time.monotonic()
            result_path = work / "result.json"
            triggered = "cancelled" if cancelled() else None
            if triggered is None:
                (work / "start").touch()
            while triggered is None and not result_path.is_file():
                observed = memory_snapshot(cgroup)
                elapsed_cpu = observed["cpu.stat"]["usage_usec"] - before["cpu.stat"]["usage_usec"]
                cpu_used = elapsed_cpu / 1_000_000
                report_cpu(cpu_used)
                if cancelled():
                    triggered = "cancelled"
                    break
                if time.monotonic() - started >= wall_seconds:
                    triggered = "wall_time"
                    break
                if cpu_used >= cpu_seconds:
                    triggered = "tool_cpu"
                    break
                time.sleep(0.02)
            after = memory_snapshot(cgroup)
            result = (json.loads(result_path.read_text()) if triggered is None else {"exit_code": None})
            elapsed = time.monotonic() - started
            if triggered is not None:
                docker("kill", "--signal", "KILL", container)
            else:
                (work / "release").touch()
            container_exit = int(docker("wait", container))
            stdout_path = work / "stdout"
            log = ""
            if stdout_path.is_file():
                with stdout_path.open("rb") as stream:
                    output = stream.read(65537)
                log = output[:65536].decode("utf-8", errors="replace")
                if len(output) > 65536:
                    log += "\n[output truncated at 65536 bytes]\n"
            artifacts = {}
            for name in ("translated.ll", "bound1.csv", "bound4.csv"):
                artifact = work / name
                if artifact.is_file():
                    artifacts[name] = {"sha256": digest(artifact)}
                    if artifact.suffix == ".csv":
                        artifacts[name]["text"] = artifact.read_text(encoding="utf-8")
            cpu_used = (after["cpu.stat"]["usage_usec"] - before["cpu.stat"]["usage_usec"]) / 1_000_000
            return result | {
                "study_stage": "P2", "run_id": f"p2-verifier-{uuid4().hex[:12]}",
                "parent_run_id": trial.run_id if trial is not None else None,
                "created_at": created, "method": method, "operation": operation,
                "diagnostic_case": DIAGNOSTICS[operation], "log": log, "artifacts": artifacts,
                "image_id": IMAGE, "pinned_tool_sha256": pinned, "command": command,
                "input_sha256": {relative: expected_source},
                "tool_cpu_seconds": None if triggered else cpu_used,
                "last_observed_tool_cpu_seconds": cpu_used, "elapsed_seconds_at_last_sample": elapsed,
                "usage_sample_before_forced_stop": bool(triggered), "budget_trigger": triggered,
                "container_exit_code": container_exit, "docker_network_mode": "none",
                "mount_writable": mounts_observed, "host_cgroup": membership,
                "trial_cgroup_parent": trial.docker_parent if trial is not None else None,
                "effective_memory_limit_bytes": memory_bytes if trial is not None else None,
                "effective_swap_limit_bytes": 0,
                "cgroup_before": before, "cgroup_last_sample": after,
            }
        finally:
            docker("rm", "--force", container)


class VerificationBroker:
    """Extend an input broker with the method's fixed diagnostics."""

    def __init__(self, input_broker, method, tool_root, input_root, *, limits, trial=None):
        self.input_broker = input_broker
        self.method = method
        self.tool_root = tool_root
        self.input_root = input_root
        self.limits = limits
        self.trial = trial
        self.verify_operations = OPERATIONS.get(method, ())
        self._cancelled = Event()
        self._active_cpu = 0.0

    @property
    def operations(self):
        return (*self.input_broker.operations, *self.verify_operations)

    def preflight(self):
        if not self.verify_operations:
            raise ValueError("A fixed P2 verification method is required")
        for operation in self.verify_operations:
            _, mounts, *_ = _verified_recipe(self.method, self.tool_root, self.input_root, operation)
            if any(not path.exists() for path in mounts.values()):
                raise RuntimeError("A fixed P2 verification recipe mount is unavailable")
        if self.trial is not None:
            with TemporaryDirectory(prefix="p2-docker-client.") as client:
                docker = partial(docker_command, Path(client))
                if docker("info", "--format", "{{.CgroupDriver}} {{.CgroupVersion}}") != "systemd 2":
                    raise RuntimeError("The shared P2 trial slice requires Docker systemd cgroup v2")
                if docker("image", "inspect", "--format", "{{.Id}}", IMAGE) != IMAGE:
                    raise RuntimeError("The fixed P2 Docker image is unavailable")

    def cancel(self):
        self._cancelled.set()

    def active_cpu_seconds(self):
        return self._active_cpu

    def _report_cpu(self, cpu_seconds):
        self._active_cpu = cpu_seconds

    def invoke(self, operation, arguments):
        if operation not in self.verify_operations:
            return self.input_broker.invoke(operation, arguments)
        if arguments:
            raise Denied("fixed_diagnostic_takes_no_arguments")
        try:
            return verify_public(
                self.method, self.tool_root, self.input_root, operation=operation, trial=self.trial,
                cancelled=self._cancelled.is_set, report_cpu=self._report_cpu, **self.limits,
            )
        finally:
            self._active_cpu = 0.0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=OPERATIONS)
    parser.add_argument("input_root", type=Path)
    parser.add_argument("tool_root", type=Path)
    parser.add_argument("--operation", choices=DIAGNOSTICS)
    args = parser.parse_args()
    print(json.dumps(verify_public(args.method, args.tool_root.resolve(strict=True),
                                   args.input_root.resolve(strict=True), memory_bytes=1024**3,
                                   wall_seconds=10, cpu_seconds=5, operation=args.operation), indent=2, sort_keys=True))
