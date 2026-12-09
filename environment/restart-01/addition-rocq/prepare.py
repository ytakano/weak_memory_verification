"""Prepare the fixed Rocq runtime without mounting the artifact in trials."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile


ARTIFACT = "sha256:dd335eaed04a987b6d55786c8bc83e108aeaa24edf59027d06bcb99cdad406c4"
BASE = "sha256:602eb6fb314b5fafad376a32ab55194e535e533dec6552f82b70d7ac0e554b1c"
SOURCE_COMMIT = "809a443f74ace866e9f3ffba10a9d53cffdd8c66"
VERSION = {
    "coq": "8.18.0",
    "coq-iris": "dev.2024-07-19.0.426f2d2e",
    "coq-stdpp": "dev.2024-06-17.2.2bcaf3c5",
    "ocaml": "4.13.1",
}
OPAM_PATHS = (
    "bin/coqc", "bin/coqchk", "bin/coqdep", "lib/coq/theories", "lib/coq/user-contrib/Ltac2",
    "lib/coq/user-contrib/iris", "lib/coq/user-contrib/stdpp", "lib/coq-core",
    "lib/coq-stdlib", "lib/stublibs", "lib/zarith", "lib/findlib.conf", "lib/findlib",
    "lib/str", "lib/threads", "lib/unix", "lib/dynlink", "lib/stdlib", "lib/compiler-libs",
)
DOCKER = (
    "docker", "run", "--rm", "--pull", "never", "--network", "none", "--cap-drop", "ALL", "--read-only",
    "--security-opt", "no-new-privileges", "--entrypoint",
)


def sha256_path(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def extract_regular(archive, destination, permitted):
    """Reject indirect entries and limit extraction to named runtime or source paths."""
    for entry in archive:
        path = PurePosixPath(entry.name)
        if not path.parts or path.is_absolute() or ".." in path.parts or not permitted(path):
            raise ValueError(f"Unexpected archive member: {entry.name}")
        output = destination.joinpath(*path.parts)
        if entry.isdir():
            output.mkdir(parents=True, exist_ok=True)
            continue
        if not entry.isreg():
            raise ValueError(f"Non-regular archive member: {entry.name}")
        output.parent.mkdir(parents=True, exist_ok=True)
        with archive.extractfile(entry) as source, output.open("xb") as target:
            shutil.copyfileobj(source, target)
        output.chmod(0o755 if entry.mode & 0o111 else 0o644)


def extract_runtime(destination):
    listed = subprocess.check_output(
        (*DOCKER, "/bin/cat", ARTIFACT, "/artifact/_opam/.opam-switch/switch-state"), text=True,
    )
    for name, version in VERSION.items():
        if f'"{name}.{version}"' not in listed:
            raise ValueError(f"Artifact dependency differs: {name}.{version}")
    roots = tuple(PurePosixPath(path) for path in OPAM_PATHS)
    command = (*DOCKER, "/bin/tar", ARTIFACT, "-c", "-C", "/artifact/_opam", *OPAM_PATHS)
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        try:
            with tarfile.open(fileobj=process.stdout, mode="r|*") as archive:
                extract_regular(archive, destination, lambda path: any(path.is_relative_to(root) for root in roots))
            # Consume Docker's EOF so a normal tar terminator cannot cause SIGPIPE.
            while process.stdout.read(1024 * 1024):
                pass
        finally:
            process.stdout.close()
        if process.wait() != 0:
            raise subprocess.CalledProcessError(process.returncode, command)
    config = destination / "lib" / "findlib.conf"
    original = config.read_text(encoding="utf8")
    if 'path="/artifact/_opam/lib"' not in original:
        raise ValueError("Unknown findlib runtime configuration")
    config.write_text(original.replace("/artifact/_opam/lib", "/tools/rocq/lib"), encoding="utf8")


def compile_libraries(checkout, staging, destination, logfile):
    paths = subprocess.check_output(("git", "-C", str(checkout), "ls-tree", "-rz", "--name-only",
                                     SOURCE_COMMIT, "orc11", "gpfsl"), text=True).split("\0")
    sources = [path for path in paths if path.endswith(".v")]
    if not sources or {path.split("/")[0] for path in sources} != {"orc11", "gpfsl"}:
        raise ValueError("Missing fixed generic Rocq library sources")
    packed = subprocess.check_output(("git", "-C", str(checkout), "archive", SOURCE_COMMIT, *sources))
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        extract_regular(archive, staging, lambda path: str(path) in sources or (
            len(path.parts) > 0 and path.parts[0] in {"orc11", "gpfsl"} and path.suffix == ""
        ))
    compile_script = """set -eu
cd /output
set -- -coqlib /tools/rocq/lib/coq -Q orc11 orc11 -Q gpfsl gpfsl
sources=$(/tools/rocq/bin/coqdep "$@" -sort orc11 gpfsl)
for source in $sources; do
    printf 'Compiling %s\n' "$source"
    /tools/rocq/bin/coqc -q "$@" -w -notation-overridden,-redundant-canonical-projection "$source"
done
"""
    command = (
        *DOCKER[:-1], "--user", f"{os.getuid()}:{os.getgid()}", "--memory", "8g", "--memory-swap", "8g",
        "--env", "COQLIB=/tools/rocq/lib/coq", "--env", "OCAMLPATH=/tools/rocq/lib",
        "--env", "OCAMLFIND_CONF=/tools/rocq/lib/findlib.conf", "--env",
        "LD_LIBRARY_PATH=/tools/rocq/lib/stublibs", "--env", "HOME=/output",
        "--mount", f"type=bind,source={destination},target=/tools/rocq,readonly",
        "--mount", f"type=bind,source={staging},target=/output",
        "--entrypoint", "/bin/sh", BASE, "-c", compile_script,
    )
    with logfile.open("x", encoding="utf8") as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
    module_pins = {}
    for path in sources:
        source = staging / path
        compiled = source.with_suffix(".vo")
        if not compiled.is_file() or not compiled.stat().st_size:
            raise ValueError(f"Missing compiled dependency: {compiled.name}")
        target = destination / "model" / Path(path).with_suffix(".vo")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(compiled, target)
        module_pins[path] = sha256_path(source)
    return module_pins, command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--tool-root", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    checkout = args.checkout.resolve(strict=True)
    tool_root = args.tool_root.resolve()
    tool_root.mkdir(parents=True, exist_ok=True)
    logfile = args.log.resolve()
    if logfile.exists():
        raise FileExistsError(logfile)
    bundle = tool_root / "rocq-iris"
    if bundle.exists():
        raise FileExistsError(bundle)
    with tempfile.TemporaryDirectory(dir=tool_root, prefix="rocq-stage-") as stage:
        destination = Path(stage) / "rocq-iris"
        destination.mkdir()
        work = Path(stage) / "source"
        work.mkdir()
        extract_runtime(destination)
        sources, command = compile_libraries(checkout, work, destination, logfile)
        members = {path.relative_to(destination).as_posix(): sha256_path(path)
                   for path in sorted(destination.rglob("*")) if path.is_file()}
        receipt = {"artifact_image": ARTIFACT, "runtime_image": BASE, "versions": VERSION,
                   "public_source_commit": SOURCE_COMMIT, "source_sha256": sources, "files": members,
                   "build_argv": list(command), "build_log_sha256": sha256_path(logfile)}
        (destination / "manifest.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        destination.rename(bundle)
        print(json.dumps({"bundle": str(bundle), "manifest_sha256": sha256_path(bundle / "manifest.json"),
                          "generic_modules": len(sources), "files": len(members)}))


if __name__ == "__main__":
    main()
