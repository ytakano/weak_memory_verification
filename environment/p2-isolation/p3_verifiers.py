"""Run public P3 finite models using the fixed P0 verification toolchain."""

import errno
import json
import os
from functools import partial
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import time
from uuid import uuid4

from smoke import CGROUP_ROOT, DOCKER, docker_command, inspect, memory_snapshot
from trial import Denied
from verifiers import HOST_LIBRARY_DIR, IMAGE, OPERATIONS, _clang_mounts, _recipe, digest


SOURCE_NAMES = {
    "verify_loom": "model.rs",
    "verify_miri_genmc": "model.rs",
    "verify_genmc_c": "model.c",
    "verify_dartagnan": "model.c",
}
PARAMETERS = {
    "source": "Finite harness source in Rust or C, as specified by the operation.",
    "mapping": "Correspondence to the assigned snapshot, contract, property, and exploration boundary.",
    "bound": "Positive decimal program bound, transmitted as WMV_BOUND.",
}
LOOM_DRIVER = """mod model;
fn main() {
    let bound: usize = std::env::var("WMV_BOUND").unwrap().parse().unwrap();
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 5;
    builder.max_branches = 1000;
    builder.checkpoint_interval = 20000;
    builder.check(move || model::check(bound));
    eprintln!("WMV_LOOM_DRIVER_RETURNED");
}
"""
LOOM_BUILD = """/tools/rust/bin/rustc --edition=2021 /model/driver.rs -L dependency=/tools/loom-deps \
    --extern "loom=$1" -C linker=/usr/lib/llvm-18/bin/clang \
    -C link-arg=--ld-path=/tools/rust/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/ld.lld \
    -o /work/model && exec /work/model
"""
DARTAGNAN = """/usr/lib/llvm-18/bin/clang -std=c11 -O0 -g -S -emit-llvm -fno-discard-value-names \
    "-DWMV_BOUND=$1" /model/model.c -o /work/translated.ll || exit "$?"
sha256sum /work/translated.ll
/tools/jdk/bin/java -Djava.io.tmpdir=/work -XX:-UsePerfData -Xmx512m \
    -jar /tools/dartagnan.jar /tools/cat/rc11.cat --target=c11 --bound="$1" \
    --bound.save=/work/bound.csv --solver=z3 --method=eager \
    --property=program_spec,cat_spec,termination /work/translated.ll
status=$?
if test -f /work/bound.csv; then cat /work/bound.csv; fi
exit "$status"
"""
START_GATE = """while test ! -f /control/start; do sleep 0.02; done
exec "$@"
"""


def _parse(arguments):
    if set(arguments) != set(PARAMETERS) or any(not isinstance(v, str) for v in arguments.values()):
        raise Denied("finite_model_source_mapping_and_bound_required")
    source, mapping, bound = (arguments[name] for name in PARAMETERS)
    if any(not text.strip() or "\0" in text or len(text.encode("utf-8")) > 65536
           for text in (source, mapping)):
        raise Denied("finite_model_source_or_mapping_outside_size_limit")
    if not re.fullmatch(r"[1-9][0-9]{0,8}", bound):
        raise Denied("invalid_finite_model_bound")
    return source, mapping, bound


def _loom_compiler(tool_root):
    env = {key: os.environ[key] for key in ("PATH", "HOME", "RUSTUP_HOME") if key in os.environ}
    command = ("rustup", "which", "--toolchain", "stable", "rustc")
    rustc = Path(subprocess.check_output(command, env=env, text=True, timeout=10).strip()).resolve(strict=True)
    version = subprocess.check_output((str(rustc), "--version"), env=env, text=True, timeout=10).strip()
    if not version.startswith("rustc 1.99.1 "):
        raise RuntimeError("Loom requires the P0 stable Rust 1.99.1 toolchain")
    dependencies = tool_root / "loom-target/debug/deps"
    libraries = list(dependencies.glob("libloom-*.rlib"))
    if len(libraries) != 1:
        raise RuntimeError("expected one offline P0 Loom library")
    return rustc, dependencies, libraries[0]


def _case_recipe(operation, tool_root, bound, compiler):
    mounts, environment, command, pinned = _recipe(operation, tool_root)
    environment["WMV_BOUND"] = bound
    if operation == "verify_loom":
        rustc, dependencies, loom = compiler
        clang = Path("/usr/lib/llvm-18")
        gcc = Path("/usr/lib/gcc/x86_64-linux-gnu/13")
        libraries = tuple(HOST_LIBRARY_DIR / name for name in (
            "Scrt1.o", "crt1.o", "crti.o", "crtn.o", "libc.so", "libm.so", "libc_nonshared.a",
            "libutil.a", "librt.a", "libpthread.a", "libdl.a",
        ))
        mounts = _clang_mounts(clang / "bin/clang", clang / "lib/clang/18/include") | {
            "/tools/rust": rustc.parent.parent, "/tools/loom-deps": dependencies,
            "/tools/host-libs/libLLVM.so.18.1": HOST_LIBRARY_DIR / "libLLVM.so.18.1",
            "/tools/host-libs/libclang-cpp.so.18.1": HOST_LIBRARY_DIR / "libclang-cpp.so.18.1",
            str(gcc): gcc,
            **{str(path): path for path in libraries},
        }
        environment["LD_LIBRARY_PATH"] = "/tools/host-libs"
        pinned.update({"rustc": digest(rustc), loom.name: digest(loom),
                       "clang-link-driver": digest(clang / "bin/clang")})
        command = ("/bin/sh", "-c", LOOM_BUILD, "loom-build", f"/tools/loom-deps/{loom.name}")
    elif operation == "verify_miri_genmc":
        environment.pop("P0_MM_CASE")
        command = (*command[:-1], "/model/model.rs")
    elif operation == "verify_genmc_c":
        command = (*command[:-2], f"-DWMV_BOUND={bound}", "/model/model.c")
    else:
        command = ("/bin/sh", "-c", DARTAGNAN, "dartagnan-translate", bound)
    return mounts, environment, command, pinned


def _sample(docker, container, trial, expected_memory):
    state = inspect(docker, container, ".State")
    if not state["Running"]:
        raise RuntimeError("verification container exited before entering its cgroup")
    membership = Path(f"/proc/{state['Pid']}/cgroup").read_text().strip()
    if not membership.startswith("0::/"):
        raise RuntimeError("verification requires cgroup v2")
    cgroup = (CGROUP_ROOT / membership.removeprefix("0::/")).resolve()
    trial.check_verifier(cgroup)
    before = memory_snapshot(cgroup)
    if before["memory.max"] != expected_memory or before["memory.swap.max"] != 0:
        raise RuntimeError("unexpected verifier memory or swap cap")
    return cgroup, before, membership


class P3VerificationBroker:
    """Expose a typed finite-model operation without arbitrary host commands."""

    def __init__(self, input_broker, method, tool_root, *, trial, limits, assignment, input_root, run_directory):
        self.input_broker = input_broker
        self.tool_root = Path(tool_root).resolve()
        self.trial = trial
        self.limits = limits
        self.assignment = assignment
        self.run_directory = Path(run_directory)
        self.verify_operations = OPERATIONS.get(method, ())
        self.operation_parameters = {name: PARAMETERS for name in self.verify_operations}
        self._cancelled = Event()
        self._active_cpu = 0.0
        self._compiler = None

    @property
    def operations(self):
        return (*self.input_broker.operations, *self.verify_operations)

    def preflight(self):
        if "verify_loom" in self.verify_operations:
            self._compiler = _loom_compiler(self.tool_root)
        for operation in self.verify_operations:
            mounts, *_ = _case_recipe(operation, self.tool_root, "1", self._compiler)
            if not all(path.exists() for path in mounts.values()):
                raise RuntimeError("a fixed verifier mount is unavailable")
        with TemporaryDirectory(prefix="wmv-p3-docker-") as config:
            docker = partial(docker_command, Path(config))
            if docker("info", "--format", "{{.CgroupDriver}} {{.CgroupVersion}}") != "systemd 2":
                raise RuntimeError("P3 requires Docker systemd cgroup v2")
            if docker("image", "inspect", "--format", "{{.Id}}", IMAGE) != IMAGE:
                raise RuntimeError("the pinned P0 Docker image is unavailable")

    def cancel(self):
        self._cancelled.set()

    def active_cpu_seconds(self):
        return self._active_cpu

    def invoke(self, operation, arguments):
        if operation not in self.verify_operations:
            return self.input_broker.invoke(operation, arguments)
        source, mapping, bound = _parse(arguments)
        if self.trial is None or min(os.geteuid(), os.getegid()) <= 0:
            raise RuntimeError("the verifier requires a dedicated trial scope and non-root UID/GID")
        if self._cancelled.is_set():
            raise Denied("trial_stopping")
        archive = self.run_directory / "verification-inputs" / str(uuid4())
        archive.mkdir(parents=True, mode=0o700)
        name = SOURCE_NAMES[operation]
        source_path = archive / name
        source_path.write_text(source, encoding="utf-8")
        (archive / "mapping.txt").write_text(mapping, encoding="utf-8")
        model = {
            "model_asset_id": archive.name,
            "source_name": name,
            "source_sha256": digest(source_path),
            "mapping_sha256": digest(archive / "mapping.txt"),
            "operation": operation,
            "requested_bound": int(bound),
        }
        (archive / "input.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
        model["model_asset_files"] = {name: digest(archive / name)
                                      for name in (name, "mapping.txt", "input.json")}
        try:
            with TemporaryDirectory(prefix="wmv-p3-verifier-") as scratch:
                return model | self._run(operation, bound, source_path, archive, Path(scratch))
        finally:
            self._active_cpu = 0.0

    def _run(self, operation, bound, source, archive, scratch):
        mounts, env, command, pinned = _case_recipe(operation, self.tool_root, bound, self._compiler)
        control, config = (scratch / name for name in ("control", "docker"))
        for path in (control, config):
            path.mkdir()
        mounts[f"/model/{source.name}"] = source
        if operation == "verify_loom":
            driver = archive / "driver.rs"
            driver.write_text(LOOM_DRIVER, encoding="utf-8")
            mounts["/model/driver.rs"] = driver
            pinned["loom_driver.rs"] = digest(driver)
        mounts["/control"] = control
        flags = []
        for target, path in mounts.items():
            flags.extend(("--mount", f"type=bind,src={path},dst={target},readonly"))
        for key, value in env.items():
            flags.extend(("--env", f"{key}={value}"))
        memory = self.limits["memory_bytes"]
        if memory > self.trial.before["effective_memory_limit_bytes"]:
            raise RuntimeError("verifier memory cap exceeds the trial's effective cap")
        docker = partial(docker_command, config)
        uid, gid = os.geteuid(), os.getegid()
        work_mount = f"rw,nosuid,nodev,exec,size=256m,mode=0700,uid={uid},gid={gid}"
        container = docker(
            "create", "--pull", "never", "--network", "none", "--read-only",
            "--security-opt", "no-new-privileges", "--cap-drop", "ALL",
            "--cgroupns", "private", "--cgroup-parent", self.trial.docker_parent,
            "--pids-limit", "64", "--cpus", "1", "--memory", str(memory), "--memory-swap", str(memory),
            "--log-driver", "local", "--log-opt", "max-size=128k", "--log-opt", "max-file=1",
            "--log-opt", "compress=false",
            "--label", f"wmv.p3.run_id={self.trial.run_id}",
            "--user", f"{uid}:{gid}", "--workdir", "/work", "--tmpfs", f"/work:{work_mount}",
            *flags, "--entrypoint", "/bin/sh",
            IMAGE, "-c", START_GATE, "wmv-p3-finite-model", *command,
        )
        try:
            (archive / "container-id.txt").write_text(container + "\n", encoding="utf-8")
            docker("start", container)
            writable = {item["Destination"]: item["RW"] for item in inspect(docker, container, ".Mounts")
                        if item["Type"] != "tmpfs"}
            if writable != {target: False for target in mounts}:
                raise RuntimeError("unexpected P3 verifier mounts")
            if inspect(docker, container, ".HostConfig.Tmpfs") != {"/work": work_mount}:
                raise RuntimeError("unexpected P3 verifier scratch mount")
            if inspect(docker, container, ".HostConfig.NetworkMode") != "none":
                raise RuntimeError("P3 verifier network must be isolated")
            cgroup, before, membership = _sample(docker, container, self.trial, memory)
            result = self._monitor(docker, container, control, cgroup, before)
            log_bytes = subprocess.run(
                [*DOCKER, "--config", str(config), "logs", container],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True, timeout=25,
            ).stdout
            (archive / "output.txt").write_bytes(log_bytes)
            return result | {
                "study_stage": self.assignment["stage"],
                "parent_run_id": self.trial.run_id,
                "log": log_bytes[-65536:].decode("utf-8", errors="replace"),
                "output_sha256": digest(archive / "output.txt"),
                "log_retention": "local Docker log, one 128 KiB file",
                "image_id": IMAGE, "pinned_tool_sha256": pinned,
                "command": command, "host_cgroup": membership, "docker_network_mode": "none",
                "cgroup_before": before, "mount_writable": writable, "scratch_tmpfs": work_mount,
            }
        finally:
            docker("rm", "--force", container)

    def _monitor(self, docker, container, control, cgroup, before):
        started = time.monotonic()
        state = None
        sample = before
        sampled_after_start = False
        wall_limit = self.limits["wall_seconds"]
        cpu_limit = self.limits["cpu_seconds"]
        trigger = None
        if not self._cancelled.is_set():
            (control / "start").touch()
        while True:
            try:
                sample = memory_snapshot(cgroup)
                sampled_after_start = True
            except OSError as error:
                if error.errno not in (errno.ENOENT, errno.ENODEV):
                    raise
                # A stopped container's cgroup may disappear during the read.
            self._active_cpu = (sample["cpu.stat"]["usage_usec"] - before["cpu.stat"]["usage_usec"]) / 1e6
            if self._cancelled.is_set():
                trigger = "cancelled"
            elif wall_limit is not None and time.monotonic() - started >= wall_limit:
                trigger = "wall_time"
            elif cpu_limit is not None and self._active_cpu >= cpu_limit:
                trigger = "tool_cpu"
            state = inspect(docker, container, ".State")
            if not state["Running"]:
                break
            if trigger is not None:
                docker("kill", "--signal", "KILL", container)
                state = inspect(docker, container, ".State")
                break
            time.sleep(0.05)
        return {
            "exit_code": state["ExitCode"], "oom_killed": state["OOMKilled"],
            "budget_trigger": trigger,
            "elapsed_seconds_at_last_sample": time.monotonic() - started,
            "tool_cpu_seconds": None,
            "last_observed_tool_cpu_seconds": self._active_cpu,
            "last_observed_peak_memory_bytes": sample["memory.peak"] if sampled_after_start else None,
            "cgroup_last_sample": sample,
        }
