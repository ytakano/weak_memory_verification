"""Run the assigned verifier with isolated inputs and run-local evidence."""

from functools import partial
from hashlib import sha256
from itertools import islice
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import stat
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import time
from uuid import uuid4

from .codex_launch import utc_now, write_json
from .p2_resources import SystemTrialScope, effective_limit
from .p3_run import broker_class


GENERATION = "restart-01"
MEMORY_BYTES = 8 * 2**30
TOOL_OPERATIONS = {
    "loom": "verify_loom", "miri-genmc": "verify_miri_genmc",
    "genmc-c": "verify_genmc_c", "dartagnan": "verify_dartagnan",
}
TOOL_IDS = tuple(TOOL_OPERATIONS)
MODELS = {"loom": ("Loom",), "miri-genmc": ("RC11", "SC", "RC11-weak-cas"),
          "genmc-c": ("RC11", "SC", "TSO"), "dartagnan": ("RC11", "SC", "TSO", "LKMM")}
DARTAGNAN_MODELS = {
    "RC11": ("c11", "rc11.cat", ()),
    "SC": ("c11", "sc.cat", ()),
    "TSO": ("tso", "tso.cat", ("x86fences.cat",)),
    "LKMM": ("lkmm", "linux-kernel.cat", ("lock.cat", "linux-kernel.bell", "linux-kernel.def")),
}
IMAGE = "sha256:602eb6fb314b5fafad376a32ab55194e535e533dec6552f82b70d7ac0e554b1c"
CLANG = "/usr/lib/llvm-18/bin/clang"
DISPLAY_BYTES = 48 * 1024
# One verifier run may take this long. The run is then killed and the trial ends with TIME_LIMIT.
VERIFIER_TIME_LIMIT_SECONDS = 3600
VERIFY_PARAMETERS = {
    "name": "Harness path under work/. Rust uses .rs, C11 uses .c, and native Dartagnan TSO/LKMM uses .litmus.",
    "bound": "Positive finite bound.",
    "model": "Memory model supported by the assigned verifier.",
    "mapping": "How the harness corresponds to the distributed source, property and finite scope.",
}
OPERATION_PARAMETERS = {
    "read_input_lines": {"name": "Input path.", "start": "First line, 1-based.", "end": "Last line, inclusive."},
    "list_work": {},
    "read_work": {"name": "Path under work/."},
    "read_evidence": {"name": "Returned run-relative path.", "start": "First line, 1-based.",
                      "end": "Last line, inclusive."},
    "write_work": {"name": "Path under work/.", "text": "Complete UTF-8 file contents."},
    "patch_work": {"name": "Path under work/.", "old": "Exact excerpt occurring once.", "new": "Replacement text."},
    "compile_c": {"name": "C source path under work/.", "language": "c"},
}
OPERATION_DESCRIPTIONS = {
    "read_input_lines": "Read a line range from a distributed file.",
    "list_work": "List harnesses and support files in this trial.",
    "read_work": "Read a trial harness or support file.",
    "read_evidence": "Read a line range from a trial harness, log or artifact.",
    "write_work": "Write a complete UTF-8 file in this trial's work area.",
    "patch_work": "Replace a unique exact excerpt in a trial work file.",
    "compile_c": "Compile the named C file to LLVM IR with the fixed shared Clang.",
}


def work_path(root, name):
    path = PurePosixPath(name)
    if (path.is_absolute() or not path.parts or str(path) != name
            or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", part) or part == ".." for part in path.parts)):
        raise PermissionError("invalid relative filename")
    local = root.joinpath(*path.parts)
    if local.resolve() != local:
        raise PermissionError("path traverses a link")
    return local


def regular(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def digest(path):
    with path.open("rb") as data:
        checksum = sha256()
        while block := data.read(1024 * 1024):
            checksum.update(block)
    return checksum.hexdigest()


def line_range(content, start, end):
    first, last = int(start), int(end)
    if not 1 <= first <= last:
        raise ValueError("invalid line range")
    output, remaining = [], DISPLAY_BYTES
    for number, line in enumerate(islice(content, first - 1, last), first):
        entry = f"{number}: {line.rstrip()}"[:remaining]
        output.append(entry)
        remaining -= len(entry) + 1
        if remaining <= 0:
            break
    return "\n".join(output)


def clang_mounts():
    mounts = broker_class("verifiers", "_clang_mounts")(Path(CLANG), Path("/usr/lib/llvm-18/lib/clang/18/include"))
    return mounts | {f"/tools/host-libs/{name}": Path("/usr/lib/x86_64-linux-gnu") / name
                     for name in ("libLLVM.so.18.1", "libclang-cpp.so.18.1")}


def clang_argv(source, bound):
    return (CLANG, "-std=c11", "-O0", "-g", "-S", "-emit-llvm", "-fno-discard-value-names",
            "-I/input/source", f"-DWMV_BOUND={bound}", source, "-o", "/output/translated.ll")


def tool_recipe(tool_id, root, name, bound, model, compiler=None):
    recipe = broker_class("p3_verifiers", "_case_recipe")
    mounts, environment, old, pins = recipe(TOOL_OPERATIONS[tool_id], root, bound, compiler)
    source = f"/work/{name}"
    if tool_id == "loom":
        environment.pop("LOOM_MAX_BRANCHES", None)
        command = (*old[:2], old[2].replace("/work/model", "/output/model"), *old[3:])
    elif tool_id == "miri-genmc":
        options = tuple(flag for flag in old[:-1] if flag != "-Zmiri-disable-weak-memory-emulation")
        if model == "SC":
            options += ("-Zmiri-disable-weak-memory-emulation",)
        if model == "RC11-weak-cas":
            options += ("-Zmiri-genmc-weak-cas-spurious-failures",)
        command = (*options, "-Zmiri-genmc-print-exec-graphs=all", source)
    elif tool_id == "genmc-c":
        flag = f"--{model.lower()}"
        command = ("/tools/genmc", flag, "--disable-mm-detector", "--disable-spin-assume",
                   "--dump-error-graph=/output/error.dot", "--output-llvm-after=/output/translated.ll",
                   "--", "-std=c11", "-I/input/source", f"-DWMV_BOUND={bound}", source)
    else:
        target, cat, includes = DARTAGNAN_MODELS[model]
        for cat_file in (cat, *includes):
            model_path = root / "dat3m" / "cat" / cat_file
            mounts[f"/tools/cat/{cat_file}"] = model_path
            pins[cat_file] = digest(model_path)
        compiled = target == "c11"
        verify = ("/tools/jdk/bin/java", "-Djava.io.tmpdir=/output", "-XX:-UsePerfData", "-jar", "/tools/dartagnan.jar",
                  f"/tools/cat/{cat}", f"--target={target}", f"--bound={bound}", "--bound.save=/output/bound.csv",
                  "--solver=z3", "--method=eager", "--property=program_spec,cat_spec,termination", "--witness=dot",
                  "/output/translated.ll" if compiled else source)
        command = (("/bin/sh", "-c", f"{shlex.join(clang_argv(source, bound))} && exec {shlex.join(verify)}")
                   if compiled else verify)
        environment["DAT3M_OUTPUT"] = "/output"
    return mounts, environment | {"TMPDIR": "/output", "HOME": "/output"}, command, pins


def capture_docker_log(config, container, path):
    command = broker_class("smoke", "DOCKER")
    temporary = path.with_name(f".docker-log-{uuid4().hex}")
    try:
        with temporary.open("xb") as log:
            subprocess.run((*command, "--config", str(config), "logs", container),
                           stdout=log, stderr=subprocess.STDOUT, check=True)
            log.flush()
            os.fsync(log.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def recover_tool_invocations(directory, run_id):
    """Recover labeled verifier containers after the controller verified worker death."""
    parent = SystemTrialScope.unit_name(run_id)
    tools = Path(directory).resolve(strict=True) / "tools"
    if not tools.is_dir() or tools.is_symlink():
        return []
    recovered = []
    label = f"wmv.restart-01.run_id={run_id}"
    with TemporaryDirectory(prefix="wmv-restart-recovery-docker-") as temporary:
        config = Path(temporary)
        docker = partial(broker_class("smoke", "docker_command"), config)
        inspect = broker_class("smoke", "inspect")
        for container in docker("ps", "--all", "--quiet", "--no-trunc", "--filter", f"label={label}").splitlines():
            if not re.fullmatch(r"[0-9a-f]{64}", container):
                raise RuntimeError("unexpected Docker container identifier")
            container_name = inspect(docker, container, ".Name")
            match = re.fullmatch(r"/wmv-restart-([0-9a-f-]{36})", container_name)
            if (match is None or inspect(docker, container, ".HostConfig.CgroupParent") != parent
                    or (inspect(docker, container, ".Config.Labels") or {}).get("wmv.restart-01.run_id") != run_id):
                raise RuntimeError("a labeled verifier container does not match the trial isolation")
            invocation = work_path(tools, match[1])
            request = invocation / "request.json"
            if not regular(request):
                raise RuntimeError("labeled verifier has no original request journal")
            container_receipt = invocation / "container.json"
            if container_receipt.exists() and (
                not regular(container_receipt) or json.loads(container_receipt.read_bytes())["container_id"] != container
            ):
                raise RuntimeError("labeled verifier does not match the original container receipt")
            state = inspect(docker, container, ".State")
            if state["Running"]:
                membership_file = Path(f"/proc/{state['Pid']}/cgroup")
                try:
                    membership = membership_file.read_text().strip()
                except FileNotFoundError:
                    if inspect(docker, container, ".State.Running"):
                        raise
                else:
                    if membership != f"0::/{parent}/docker-{container}.scope":
                        raise RuntimeError("live verifier is outside the assigned trial cgroup")
                    try:
                        docker("kill", "--signal", "KILL", container)
                    except RuntimeError:
                        if inspect(docker, container, ".State.Running"):
                            raise
            capture_docker_log(config, container, invocation / "output.log")
            state = inspect(docker, container, ".State")
            recovery = {"container_id": container, "container_name": container_name, "cgroup_parent": parent,
                        "exit_code": state["ExitCode"], "oom_killed": state["OOMKilled"],
                        "log_sha256": digest(invocation / "output.log"), "recovered_at_utc": utc_now()}
            write_json(invocation / "recovered.json", recovery)
            docker("rm", container)
            recovered.append(recovery)
    return recovered


class RestartVerificationBroker:
    time_limit_seconds = VERIFIER_TIME_LIMIT_SECONDS
    """Expose one assigned verifier and typed run-local operations."""

    def __init__(self, input_root, distribution, tool_id, tool_root, *, trial, run_directory):
        self.input_root = Path(input_root).resolve(strict=True)
        self.inputs = broker_class("trial", "InputBroker")(self.input_root, distribution)
        if "read_skill" in self.inputs.operations:
            raise ValueError("the trial input contains a study skill")
        self.distribution = distribution
        self.tool_id = tool_id
        self.tool_root = Path(tool_root).resolve(strict=True)
        self.trial = trial
        self.run_directory = Path(run_directory).resolve()
        self.work = self.run_directory / "work"
        verifier = TOOL_OPERATIONS[tool_id]
        self.verify_operations = (verifier, "compile_c")
        self.operation_parameters = OPERATION_PARAMETERS | {verifier: VERIFY_PARAMETERS}
        self.operation_descriptions = OPERATION_DESCRIPTIONS | {
            verifier: f"Run the assigned {tool_id} verifier. Models: {', '.join(MODELS[tool_id])}.",
        }
        self.cancelled = Event()
        self.compiler = None
        self.active_cpu = 0.0

    @property
    def operations(self):
        return (*self.inputs.operations, *self.operation_parameters)

    def preflight(self):
        if min(os.getuid(), os.getgid()) <= 0:
            raise RuntimeError("the verifier requires a non-root operator")
        if (self.trial.before["effective_memory_limit_bytes"] != MEMORY_BYTES
                or self.trial.before["effective_swap_limit_bytes"] != 0):
            raise RuntimeError("unsuitable trial memory or swap limit")
        if self.tool_id == "loom":
            self.compiler = broker_class("p3_verifiers", "_loom_compiler")(self.tool_root)
        pins = {"auxiliary_clang": digest(Path(CLANG))}
        for model in MODELS[self.tool_id]:
            mounts, _, _, model_pins = tool_recipe(self.tool_id, self.tool_root, "fixture.c", "1", model, self.compiler)
            if not all(path.exists() for path in (clang_mounts() | mounts).values()):
                raise RuntimeError("fixed verifier or auxiliary dependency unavailable")
            pins.update(model_pins)
        with TemporaryDirectory(prefix="wmv-restart-docker-") as config:
            docker = partial(broker_class("smoke", "docker_command"), Path(config))
            if docker("info", "--format", "{{.CgroupDriver}} {{.CgroupVersion}}") != "systemd 2":
                raise RuntimeError("Docker must use systemd cgroup v2")
            if docker("image", "inspect", "--format", "{{.Id}}", IMAGE) != IMAGE:
                raise RuntimeError("fixed verifier image unavailable")
        return pins

    def cancel(self):
        self.cancelled.set()

    def active_cpu_seconds(self):
        return self.active_cpu

    def artifact(self, name):
        path = work_path(self.run_directory, name)
        parts = path.relative_to(self.run_directory).parts
        allowed = parts[0] == "work" or (
            parts[0] == "tools" and len(parts) >= 3
            and parts[2] in ("output", "model", "output.log", "record.json", "request.json")
        )
        if not allowed or not regular(path):
            raise PermissionError("artifact is unavailable")
        return path

    @staticmethod
    def iter_files(root):
        for here, directories, names in os.walk(root, followlinks=False):
            directories.sort()
            for name in sorted(names):
                path = Path(here) / name
                if regular(path):
                    yield path

    def invoke(self, operation, arguments):
        if operation not in self.operations:
            raise PermissionError("operation not distributed")
        if operation == "read_input_lines":
            return line_range(self.inputs.read_input(arguments["name"]).splitlines(),
                              arguments["start"], arguments["end"])
        if operation in self.inputs.operations:
            answer = self.inputs.invoke(operation, arguments)
            if operation == "read_input" and len(answer.encode()) > DISPLAY_BYTES:
                return "Use read_input_lines for this file."
            return answer
        if operation == "list_work":
            return [str(path.relative_to(self.work)) for path in self.iter_files(self.work)]
        if operation == "read_evidence":
            with self.artifact(arguments["name"]).open(encoding="utf-8", errors="replace") as content:
                return line_range(content, arguments["start"], arguments["end"])
        if operation in self.verify_operations:
            return self.run(operation, arguments)
        path = work_path(self.work, arguments["name"])
        if operation == "read_work":
            if not regular(path):
                raise PermissionError("work file is unavailable")
            with path.open(encoding="utf-8") as model:
                return model.read(DISPLAY_BYTES)
        if operation == "patch_work":
            if not regular(path):
                raise PermissionError("work file is unavailable")
            previous, old = path.read_text(encoding="utf-8"), arguments["old"]
            if not old or previous.count(old) != 1:
                raise ValueError("the excerpt must match exactly once")
            text = previous.replace(old, arguments["new"], 1)
        else:
            text = arguments["text"]
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        temporary = path.with_name(f".restart-write-{uuid4().hex}")
        data = text.encode()
        with temporary.open("xb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
        return {"path": str(path.relative_to(self.run_directory)), "sha256": sha256(data).hexdigest(), "bytes": len(data)}

    def run(self, operation, arguments):
        name = arguments["name"]
        source = work_path(self.work, name)
        if not regular(source) or self.cancelled.is_set():
            raise PermissionError("harness is unavailable or trial is stopping")
        assigned = operation != "compile_c"
        if assigned:
            model, bound, mapping = (arguments[key] for key in ("model", "bound", "mapping"))
            suffix = ".rs" if self.tool_id in {"loom", "miri-genmc"} else ".c"
            if self.tool_id == "dartagnan" and model in {"TSO", "LKMM"}:
                suffix = ".litmus"
            if (source.suffix != suffix or model not in MODELS[self.tool_id]
                    or not mapping.strip() or not re.fullmatch(r"[1-9][0-9]{0,8}", bound)):
                raise ValueError("invalid harness language, mapping, memory model or bound")
            mounts, env, command, pins = tool_recipe(self.tool_id, self.tool_root, name, bound, model, self.compiler)
        else:
            if arguments["language"] != "c" or source.suffix != ".c":
                raise ValueError("the shared Clang operation accepts C source")
            model = bound = mapping = None
            mounts, pins = clang_mounts(), {"clang": digest(Path(CLANG))}
            env = {"LD_LIBRARY_PATH": "/tools/host-libs", "TMPDIR": "/output", "HOME": "/output"}
            command = clang_argv(f"/work/{name}", "1")
        invocation = self.run_directory / "tools" / str(uuid4())
        output = invocation / "output"
        output.mkdir(parents=True, mode=0o700)
        model_assets = invocation / "model"
        model_assets.mkdir(mode=0o700)
        for original in self.iter_files(self.work):
            snapshot = model_assets / original.relative_to(self.work)
            snapshot.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            shutil.copyfile(original, snapshot)
        request = {
            "tool_id": self.tool_id, "operation": operation, "role": "assigned_tool" if assigned else "build",
            "source": str((model_assets / name).relative_to(self.run_directory)),
            "work_source": f"work/{name}", "source_sha256": digest(model_assets / name), "mapping": mapping, "model": model,
            "requested_bound": int(bound) if bound else None, "model_asset_id": invocation.name,
            "image_id": IMAGE, "pinned_tool_sha256": pins, "argv": list(command), "command": list(command),
            "cwd": ".", "container_cwd": "/output", "started_at_utc": utc_now(),
        }
        try:
            with TemporaryDirectory(prefix="wmv-restart-verifier-") as temporary:
                base = Path(temporary)
                self.stage_invocation(base, mounts, name if assigned and self.tool_id == "loom" else None, pins)
                mounts["/work"] = model_assets
                write_json(invocation / "request.json", request)
                result = self.run_container(base, mounts, env, command, output, invocation)
        finally:
            self.active_cpu = 0.0
        log_path, record_path = invocation / "output.log", invocation / "record.json"
        files = [log_path, *self.iter_files(model_assets), *self.iter_files(output)]
        record = request | result | {
            "ended_at_utc": utc_now(), "log_path": str(log_path.relative_to(self.run_directory)),
            "artifacts": [str(path.relative_to(self.run_directory)) for path in (record_path, *files)],
            "artifact_sha256": {str(path.relative_to(self.run_directory)): digest(path) for path in files},
        }
        write_json(record_path, record)
        with log_path.open("rb") as log:
            log.seek(max(0, log_path.stat().st_size - DISPLAY_BYTES))
            return record | {"log": log.read().decode("utf-8", errors="replace")}

    def stage_invocation(self, base, mounts, loom_model, pins):
        control, input_copy = base / "control", base / "input"
        control.mkdir(mode=0o700)
        input_copy.mkdir(mode=0o700)
        for entry in self.distribution["files"]:
            original = self.input_root / entry["path"]
            if original.resolve() != original or not regular(original):
                raise RuntimeError("immutable distribution file no longer available")
            target = input_copy / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, target)
            if target.stat().st_size != entry["bytes"] or digest(target) != entry["sha256"]:
                raise RuntimeError("immutable distribution changed")
        mounts.update({"/input": input_copy, "/control": control})
        if loom_model is not None:
            driver = base / "driver.rs"
            default_driver = broker_class("p3_verifiers", "LOOM_DRIVER")
            generated = default_driver.replace("mod model;", f'#[path = "/work/{loom_model}"]\nmod model;')
            driver.write_text(generated, encoding="utf-8")
            mounts["/model/driver.rs"] = driver
            pins["loom_driver.rs"] = digest(driver)

    def run_container(self, base, mounts, env, command, output, invocation):
        """Arguments were accepted before this point, so any failure here is the runner's, not the agent's."""
        try:
            return self.start_and_monitor(base, mounts, env, command, output, invocation)
        except (ValueError, LookupError, PermissionError, subprocess.SubprocessError) as error:
            raise RuntimeError(f"verifier run failed internally: {type(error).__name__}: {error}") from error

    def start_and_monitor(self, base, mounts, env, command, output, invocation):
        config = base / "config"
        config.mkdir(mode=0o700)
        docker = partial(broker_class("smoke", "docker_command"), config)
        inspect = broker_class("smoke", "inspect")
        flags = []
        for target, source in mounts.items():
            flags.extend(("--mount", f"type=bind,src={source},dst={target},readonly"))
        for key, value in env.items():
            flags.extend(("--env", f"{key}={value}"))
        start_gate = broker_class("p3_verifiers", "START_GATE")
        name = f"wmv-restart-{invocation.name}"
        container = docker(
            "create", "--name", name, "--pull", "never", "--network", "none", "--read-only",
            "--security-opt", "no-new-privileges", "--cap-drop", "ALL", "--cgroupns", "private",
            "--cgroup-parent", self.trial.docker_parent, "--pids-limit", "-1", "--memory", str(MEMORY_BYTES),
            "--memory-swap", str(MEMORY_BYTES), "--log-driver", "json-file",
            "--label", f"wmv.restart-01.run_id={self.trial.run_id}", "--user", f"{os.getuid()}:{os.getgid()}",
            "--workdir", "/output", "--mount", f"type=bind,src={output},dst=/output",
            *flags, "--entrypoint", "/bin/sh", IMAGE, "-c", start_gate, name, *command,
        )
        write_json(invocation / "container.json", {"container_id": container, "name": name})
        try:
            docker("start", container)
            writable = {entry["Destination"]: entry["RW"] for entry in inspect(docker, container, ".Mounts")}
            network = inspect(docker, container, ".HostConfig.NetworkMode")
            log_config = inspect(docker, container, ".HostConfig.LogConfig")
            if writable != ({target: False for target in mounts} | {"/output": True}) or network != "none":
                raise RuntimeError("unexpected verifier mounts or network")
            if log_config["Type"] != "json-file" or (log_config.get("Config") or {}).get("max-size", "-1") != "-1":
                raise RuntimeError("verifier logs require the unrotated json-file driver")
            state = inspect(docker, container, ".State")
            membership = Path(f"/proc/{state['Pid']}/cgroup").read_text().strip()
            if not membership.startswith("0::/"):
                raise RuntimeError("verifier did not enter cgroup v2")
            cgroup = Path("/sys/fs/cgroup") / membership.removeprefix("0::/")
            self.trial.check_verifier(cgroup)
            cpu_max = (cgroup / "cpu.max").read_text().strip()
            pids_max = (cgroup / "pids.max").read_text().strip()
            pids_limit = inspect(docker, container, ".HostConfig.PidsLimit")
            if cpu_max.split()[0] != "max" or pids_limit not in (None, 0, -1):
                raise RuntimeError("unexpected verifier CPU or experiment task quota")
            if effective_limit(cgroup, "memory.max") != MEMORY_BYTES or effective_limit(cgroup, "memory.swap.max") != 0:
                raise RuntimeError("effective verifier memory or swap cap did not match")
            conditions = {"docker_network_mode": network, "mount_writable": writable, "host_cgroup": membership,
                          "cpu.max": cpu_max, "pids.max": pids_max, "docker_pids_limit": pids_limit}
            return self.monitor(docker, inspect, container, base / "control", cgroup, invocation) | conditions
        finally:
            if inspect(docker, container, ".State.Running"):
                docker("kill", "--signal", "KILL", container)
            try:
                capture_docker_log(config, container, invocation / "output.log")
            finally:
                docker("rm", "--force", container)

    def monitor(self, docker, inspect, container, control, cgroup, invocation):
        reading = broker_class("p4_verifiers", "reading")
        snapshot = broker_class("smoke", "memory_snapshot")
        before = snapshot(cgroup)
        started = time.monotonic()
        last, next_sample, sample_errors, timed_out = before, started, 0, False
        if not self.cancelled.is_set():
            (control / "start").touch()
        while (state := inspect(docker, container, ".State"))["Running"]:
            if not timed_out and time.monotonic() - started >= self.time_limit_seconds:
                timed_out = True
            if self.cancelled.is_set() or timed_out:
                docker("kill", "--signal", "KILL", container)
                continue
            try:
                sample = reading(cgroup)
            except (ValueError, LookupError):
                # A cgroup file can be unreadable as a number for a moment, e.g. during a systemd reload.
                sample, sample_errors = None, sample_errors + 1
            if sample is not None:
                last = sample
                self.active_cpu = (sample["cpu.stat"]["usage_usec"] - before["cpu.stat"]["usage_usec"]) / 1e6
                sampled_at = time.monotonic()
                if sampled_at >= next_sample:
                    write_json(invocation / "resource-last.json",
                               {"sample": sample, "sample_seconds": sampled_at - started})
                    next_sample = sampled_at + 1
            time.sleep(0.05)
        try:
            final = reading(cgroup)
        except (ValueError, LookupError):
            final, sample_errors = None, sample_errors + 1
        observed = final or last
        cpu = (observed["cpu.stat"]["usage_usec"] - before["cpu.stat"]["usage_usec"]) / 1e6
        return {
            "exit_code": state["ExitCode"], "oom_killed": state["OOMKilled"],
            "budget_trigger": "time_limit" if timed_out else "cancelled" if self.cancelled.is_set() else None,
            "time_limit_seconds": self.time_limit_seconds,
            "elapsed_seconds": time.monotonic() - started, "memory_peak_coverage": "complete" if final else "last_sample",
            "peak_memory_bytes": final["memory.peak"] if final else None,
            "last_observed_peak_memory_bytes": observed["memory.peak"],
            "tool_cpu_seconds": cpu if final else None, "last_observed_tool_cpu_seconds": cpu,
            "cgroup_before": before, "cgroup_post_exit": final, "cgroup_last_sample": last,
            "sample_read_errors": sample_errors,
        }
