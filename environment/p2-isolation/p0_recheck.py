#!/usr/bin/env python3
"""Cross-check fixed A1–A3 routes on the P0 public diagnostics for P2."""

import argparse
import csv
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4


REPO = Path(__file__).resolve().parents[2]
PUBLIC = REPO / "benchmark/public/memory-model"
VERSIONS = REPO / "environment/p0-tools/versions.txt"
P0_BINARY_PATH = Path("/tmp/weak-memory-p0-tools.KU9CQUIn")
FIXED = (
    "loom-target/debug/litmus", "miri-target/debug/miri", "genmc-build/bin/genmc",
    "dat3m/dartagnan/target/dartagnan.jar", "dat3m/cat/rc11.cat", "jdk/bin/java",
    "dat3m/dartagnan/target/libs/libz3.so", "dat3m/dartagnan/target/libs/libz3java.so",
)


def digest(path):
    with path.open("rb") as source:
        checksum = sha256()
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(chunk)
        return checksum.hexdigest()


def fixed_hashes(tools):
    recorded = {}
    for line in VERSIONS.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if match:
            path = Path(match[2])
            if path.is_relative_to(P0_BINARY_PATH):
                recorded[path.relative_to(P0_BINARY_PATH).as_posix()] = match[1]
    actual = {name: digest(tools / name) for name in FIXED}
    if any(value != recorded[name] for name, value in actual.items()):
        raise RuntimeError("the P0 executable, model or solver hash has changed")
    return actual


def recheck(tools, work):
    tool_hashes = fixed_hashes(tools)
    run_prefix = f"p2-p0-route-{uuid4().hex[:12]}"
    inputs = work / "inputs"
    inputs.mkdir()
    files = {"litmus.c": PUBLIC / "litmus.c", "litmus.rs": PUBLIC / "rust/litmus.rs"}
    for name, source in files.items():
        shutil.copyfile(source, inputs / name)
        (inputs / name).chmod(0o444)
    base = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "TMPDIR": str(work)}
    rows = []

    def run(name, method, args, env, exit_code, required=(), absent=()):
        started = datetime.now(UTC).isoformat()
        process = subprocess.run(
            ["/usr/bin/time", "-f", "wall_sec=%e user_cpu_sec=%U system_cpu_sec=%S max_rss_kib=%M",
             "/usr/bin/timeout", "--kill-after=1s", "45s", *map(str, args)],
            env=base | env, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=50,
        )
        log = process.stdout
        if (process.returncode != exit_code or any(item not in log for item in required)
                or any(item in log for item in absent)):
            raise RuntimeError(f"{name} exit {process.returncode}: {log[-1500:]}")
        rows.append({
            "study_stage": "P2", "run_id": f"{run_prefix}-{name}", "method": method,
            "started_at": started, "command": list(map(str, args)), "environment_overrides": env,
            "exit_code": process.returncode, "stdout_stderr": log,
        })

    loom = tools / FIXED[0]
    run("loom-base", "A1", (loom, "3"), {"LOOM_MAX_BRANCHES": "1000", "LOOM_CHECKPOINT_INTERVAL": "20000"},
        0, ("max_threads: 5", "max_branches: 1000", "checkpoint_interval: 20000", "Completed in 99 iterations"))
    run("loom-cap", "A1", (loom, "3"), {"LOOM_MAX_BRANCHES": "1000", "LOOM_CHECKPOINT_INTERVAL": "1",
                                            "LOOM_MAX_PERMUTATIONS": "2"},
        0, ("max_permutations: Some(2)", "checkpoint_interval: 1", "Iteration 2"), ("Completed in",))
    miri_lib = tools / "miri-toolchain/lib"
    miri_flags = (tools / FIXED[1], "--sysroot", tools / "miri-sysroot", "--edition=2021", "--cfg", "p0_miri",
                  "-Zmiri-disable-stacked-borrows", "-Zmiri-genmc", "-Zmiri-genmc-verbose", "-Zmiri-genmc-print-genmc-output")
    miri_env = {"LD_LIBRARY_PATH": f"{miri_lib}:{miri_lib}/rustlib/x86_64-unknown-linux-gnu/lib", "P0_MM_CASE": "2"}
    run("miri-mm02-sc", "A2", (*miri_flags, "-Zmiri-disable-weak-memory-emulation", inputs / "litmus.rs"),
        miri_env, 0, ("Running GenMC Verification", "Verification complete with 3 executions. No errors found."))
    genmc_lib = tools / "apt-root/usr/lib"
    run("genmc-c-mm02", "A2", (tools / FIXED[2], "--rc11", "--disable-mm-detector", "--disable-spin-assume",
                              f"--output-llvm-after={work / 'genmc.ll'}", "--", "-std=c11", "-DCASE=2", inputs / "litmus.c"),
        {"LD_LIBRARY_PATH": f"{genmc_lib}/x86_64-linux-gnu:{genmc_lib}/llvm-19/lib"},
        42, ("Compilation complete", "Transformation complete", "Safety violation"))
    ir = work / "dartagnan.ll"
    run("a3-clang", "A3", ("/usr/bin/clang-18", "-std=c11", "-O0", "-g", "-S", "-emit-llvm",
                           "-fno-discard-value-names", "-DCASE=91", inputs / "litmus.c", "-o", ir), {}, 0)
    for requested, effective, status, code in ((1, "2", "UNKNOWN", 1), (4, "4", "PASS", 0)):
        bounds = work / f"bound{requested}.csv"
        run(f"a3-bound{requested}", "A3", (tools / FIXED[5], "-jar", tools / FIXED[3], tools / FIXED[4],
                                          "--target=c11", f"--bound={requested}", f"--bound.save={bounds}",
                                          "--solver=z3", "--method=eager", "--property=program_spec,cat_spec,termination", ir),
            {"DAT3M_OUTPUT": str(work / f"a3-output{requested}"), "DAT3M_HOME": str(tools / "dat3m"),
             "LD_LIBRARY_PATH": str(tools / "dat3m/dartagnan/target/libs"), "logLevel": "INFO"},
            code, ("Program compiled to C11", status))
        bounds_text = bounds.read_text(encoding="utf-8")
        if [row[1] for row in csv.reader(bounds_text.splitlines())] != [effective]:
            raise RuntimeError(f"A3 bound fixture mismatch: {bounds_text}")
        rows[-1]["requested_bound"] = requested
        rows[-1]["effective_bound_csv"] = bounds_text
    return {
        "study_stage": "P2", "record_type": "trusted_local_tool_diagnostics",
        "execution_environment": "host process, fixed public inputs and trusted commands only",
        "tool_memory_scope": "GNU time ru_maxrss of the invocation, Linux KiB",
        "p0_versions_sha256": digest(VERSIONS), "pinned_tool_sha256": tool_hashes,
        "input_sha256": {name: digest(inputs / name) for name in files},
        "compiler": subprocess.check_output(["/usr/bin/clang-18", "--version"], text=True).splitlines()[0],
        "translated_ir_sha256": {"genmc-c": digest(work / "genmc.ll"), "dartagnan": digest(ir)},
        "runs": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    tools = args.tool_root.resolve(strict=True)
    with TemporaryDirectory(prefix="p2-isolation-p0.", dir="/tmp") as scratch:
        result = recheck(tools, Path(scratch))
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
