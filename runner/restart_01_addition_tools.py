"""Isolated tool operations for the additional restart-01 training routes."""

from dataclasses import dataclass
from functools import partial
from importlib import import_module
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from typing import Callable
from uuid import uuid4

from .codex_launch import utc_now, write_json
from .restart_01_tools import (
    CLANG, DISPLAY_BYTES, IMAGE, MEMORY_BYTES, VERIFY_PARAMETERS, RestartVerificationBroker,
    broker_class, clang_mounts, digest, regular, work_path,
)


TOOL_NAMES = {"herd7": "herd7", "rocq-iris": "Rocq + Iris", "spin": "SPIN", "z3-direct": "Direct SMT (Z3)"}
OPERATIONS = {tool: "verify_" + tool.replace("-", "_") for tool in TOOL_NAMES}
MODULES = {"herd7": "herd", "rocq-iris": "rocq", "spin": "explicit", "z3-direct": "explicit"}


@dataclass(frozen=True)
class Route:
    models: dict
    fixtures: tuple
    documentation: tuple
    setup: Callable
    command: Callable


def route_for(tool_id):
    suffix = MODULES[tool_id]
    module = import_module(f".restart_01_addition_{suffix}", __package__)
    if suffix == "explicit":
        return Route(module.MODELS[tool_id], module.FIXTURES[tool_id], module.DOCUMENTATION[tool_id],
                     partial(module.tool_setup, tool_id), partial(module.command, tool_id))
    return Route(module.MODELS, module.FIXTURES, module.DOCUMENTATION, module.tool_setup, module.command)


class AdditionBroker(RestartVerificationBroker):
    """Retain the registered sandbox and shared support operations for the additional tools."""

    def __init__(self, input_root, distribution, tool_id, tool_root, *, trial, run_directory):
        # The base constructor installs shared file and compiler operations.
        super().__init__(input_root, distribution, "genmc-c", tool_root, trial=trial, run_directory=run_directory)
        self.tool_id = tool_id
        self.route = route_for(tool_id)
        self.operation = OPERATIONS[tool_id]
        self.verify_operations = (self.operation, "compile_c")
        del self.operation_parameters["verify_genmc_c"]
        del self.operation_descriptions["verify_genmc_c"]
        self.operation_parameters[self.operation] = VERIFY_PARAMETERS
        modes = "; ".join(f"{model} ({', '.join(suffixes)})" for model, suffixes in self.route.models.items())
        self.operation_descriptions[self.operation] = f"Run {TOOL_NAMES[tool_id]} with an authored input. Modes: {modes}."
        self.tool_setup = None

    def preflight(self):
        if min(os.getuid(), os.getgid()) <= 0:
            raise RuntimeError("The verifier requires a non-root operator")
        if (self.trial.before["effective_memory_limit_bytes"] != MEMORY_BYTES
                or self.trial.before["effective_swap_limit_bytes"] != 0):
            raise RuntimeError("Unsuitable trial memory or swap limit")
        mounts, environment, pins = self.route.setup(self.tool_root)
        for target, path in mounts.items():
            destination = Path(target)
            system_file = (target.startswith(("/usr/include/", "/usr/lib/"))
                           and destination.resolve() == path.resolve())
            if not (target.startswith("/tools/") or system_file) or not path.exists():
                raise RuntimeError(f"Unavailable or invalid fixed mount: {target}")
        if not pins or any(not re.fullmatch(r"[a-f0-9]{64}", sha) for sha in pins.values()):
            raise RuntimeError("Tool setup must attest the fixed runtime assets")
        if not all(path.exists() for path in clang_mounts().values()):
            raise RuntimeError("Shared Clang dependency unavailable")
        with TemporaryDirectory(prefix="wmv-restart-addition-docker-") as config:
            docker = partial(broker_class("smoke", "docker_command"), Path(config))
            if docker("info", "--format", "{{.CgroupDriver}} {{.CgroupVersion}}") != "systemd 2":
                raise RuntimeError("Docker must use systemd cgroup v2")
            if docker("image", "inspect", "--format", "{{.Id}}", IMAGE) != IMAGE:
                raise RuntimeError("The fixed verifier image is unavailable")
        pins = {**pins, "auxiliary_clang": digest(Path(CLANG))}
        self.tool_setup = mounts, environment, pins
        return pins

    def run(self, operation, arguments):
        if operation == "compile_c":
            return super().run(operation, arguments)
        if operation != self.operation or self.tool_setup is None:
            raise ValueError("Unavailable verifier operation")
        name, model, bound, mapping = (arguments[key] for key in ("name", "model", "bound", "mapping"))
        source = work_path(self.work, name)
        if not regular(source) or self.cancelled.is_set():
            raise PermissionError("Harness is unavailable or the trial is stopping")
        if (source.suffix not in self.route.models.get(model, ()) or not mapping.strip()
                or not re.fullmatch(r"[1-9][0-9]{0,8}", bound)):
            raise ValueError("Invalid harness type, memory model, bound, or mapping")

        fixed_mounts, environment, pins = self.tool_setup
        mounts = dict(fixed_mounts)
        env = {"HOME": "/output", "TMPDIR": "/output"} | environment
        command = self.route.command(name, model, bound)
        invocation = self.run_directory / "tools" / str(uuid4())
        output, model_assets = invocation / "output", invocation / "model"
        output.mkdir(parents=True, mode=0o700)
        model_assets.mkdir(mode=0o700)
        for original in self.iter_files(self.work):
            snapshot = model_assets / original.relative_to(self.work)
            snapshot.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            shutil.copyfile(original, snapshot)

        relative = lambda path: path.relative_to(self.run_directory).as_posix()
        source_sha = digest(model_assets / name)
        request = {"tool_id": self.tool_id, "operation": operation, "role": "assigned_tool",
                   "source": relative(model_assets / name), "work_source": f"work/{name}",
                   "source_sha256": source_sha, "mapping": mapping, "model": model, "requested_bound": int(bound),
                   "model_asset_id": invocation.name, "image_id": IMAGE, "pinned_tool_sha256": pins,
                   "argv": list(command), "command": list(command), "cwd": ".", "container_cwd": "/output",
                   "started_at_utc": utc_now()}
        try:
            with TemporaryDirectory(prefix="wmv-restart-addition-verifier-") as temporary:
                private = Path(temporary)
                self.stage_invocation(private, mounts, None, pins)
                mounts["/work"] = model_assets
                write_json(invocation / "request.json", request)
                result = self.run_container(private, mounts, env, command, output, invocation)
        finally:
            self.active_cpu = 0.0

        log, record_path = invocation / "output.log", invocation / "record.json"
        files = [log, *self.iter_files(model_assets), *self.iter_files(output)]
        record = request | result | {
            "ended_at_utc": utc_now(), "log_path": relative(log),
            "artifacts": [relative(path) for path in (record_path, *files)],
            "artifact_sha256": {relative(path): digest(path) for path in files},
        }
        write_json(record_path, record)
        with log.open("rb") as raw:
            raw.seek(max(0, log.stat().st_size - DISPLAY_BYTES))
            return record | {"log": raw.read().decode("utf-8", errors="replace")}
