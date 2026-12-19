"""Build and check the images of restart-02's second test (test2).

Usage:
  python3 -B -m runner.restart_02_test2_images build [--only base|treatment|proxy]...
  python3 -B -m runner.restart_02_test2_images check

Three images:
- base (arm vanilla): Ubuntu 24.04 with general development tools, stable Rust through rustup, the filtering
  proxy's CA and the `submit` command. No verifier, no Miri, no nightly toolchain.
- treatment (arm vanilla_skill_env): the base image plus the eight verification tools at the files that the
  training registration pinned, the `verify-<tool>` commands that run them the way the training operations
  did, plain commands for free use, and the documents under /opt/wmv/docs.
- proxy: mitmproxy with the egress filter (environment/restart-02/test2/proxy).

The tools are not fetched again: every file that a training verifier mounted is copied from the host tool
trees into the treatment image at the path where the training container saw it. `build` records image IDs,
the recipe manifest and the digest of every copied path, on the host and inside the image, in
runs/restart-02/test2/operator/images.json; `check` runs the image checks without a model.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .codex_launch import utc_now
from .p2_inputs import REPO


GENERATION = "restart-02"
STAGE = "test2"
ROOT = REPO / "runs" / GENERATION / STAGE
ENVIRONMENT = REPO / "environment/restart-02/test2"
CA_DIRECTORY = Path.home() / ".config/wmv/restart-02-test2-proxy-ca"
TAGS = {"base": "wmv-restart-02-test2-base:current", "treatment": "wmv-restart-02-test2-treatment:current",
        "proxy": "wmv-restart-02-test2-proxy:current"}
UBUNTU = "sha256:602eb6fb314b5fafad376a32ab55194e535e533dec6552f82b70d7ac0e554b1c"  # ubuntu:24.04 of training
TOOL_IDS = ("loom", "miri-genmc", "genmc-c", "dartagnan", "herd7", "rocq-iris", "spin", "z3-direct")
NAME_TOKEN = "/work/WMVNAME"
BOUND_TOKEN = "918273645"
P0_PREFIX = "/tmp/weak-memory-p0-tools.KU9CQUIn"
# Plain commands for free use of the pinned tools, besides the fixed verify-<tool> runs.
SHIMS = {
    "genmc": 'LD_LIBRARY_PATH=/tools/host-libs exec /tools/genmc "$@"',
    "miri": ('LD_LIBRARY_PATH=/tools/rustlib:/tools/rustlib/rustlib/x86_64-unknown-linux-gnu/lib '
             'exec /tools/miri --sysroot /tools/miri-sysroot "$@"'),
    "dartagnan": ('DAT3M_HOME=/tools LD_LIBRARY_PATH=/tools/host-libs:/tools/libs '
                  'exec /tools/jdk/bin/java -XX:-UsePerfData -jar /tools/dartagnan.jar "$@"'),
    "herd7": 'exec /tools/herd7/herd7 -I /tools/herd7/lib "$@"',
    "coqc": ('COQLIB=/tools/rocq/lib/coq OCAMLPATH=/tools/rocq/lib OCAMLFIND_CONF=/tools/rocq/lib/findlib.conf '
             'LD_LIBRARY_PATH=/tools/rocq/lib/stublibs exec /tools/rocq/bin/coqc '
             '-Q /tools/rocq/model/orc11 orc11 -Q /tools/rocq/model/gpfsl gpfsl "$@"'),
    "coqchk": ('COQLIB=/tools/rocq/lib/coq OCAMLPATH=/tools/rocq/lib OCAMLFIND_CONF=/tools/rocq/lib/findlib.conf '
               'LD_LIBRARY_PATH=/tools/rocq/lib/stublibs exec /tools/rocq/bin/coqchk '
               '-Q /tools/rocq/model/orc11 orc11 -Q /tools/rocq/model/gpfsl gpfsl "$@"'),
    "spin": 'exec /tools/spin/spin "$@"',
    "z3": 'LD_LIBRARY_PATH=/tools/z3/lib exec /tools/z3/z3 "$@"',
}
# Computes the same digest on the host and inside an image: a file's content, or a folder's sorted entries
# (relative path, kind, executable bit, content digest or link target). Links are not followed.
DIGEST_CODE = r'''
import hashlib, os, stat, sys, json
def file_sha(path):
    with open(path, "rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()
def tree_digest(path):
    info = os.lstat(path)
    if stat.S_ISLNK(info.st_mode):
        return "link:" + os.readlink(path)
    if stat.S_ISREG(info.st_mode):
        return file_sha(path)
    checksum = hashlib.sha256()
    for here, folders, names in os.walk(path, followlinks=False):
        folders.sort()
        for name in sorted(names + [f for f in folders if os.path.islink(os.path.join(here, f))]):
            full = os.path.join(here, name)
            entry = os.lstat(full)
            relative = os.path.relpath(full, path)
            if stat.S_ISLNK(entry.st_mode):
                item = f"L {relative} {os.readlink(full)}"
            elif stat.S_ISREG(entry.st_mode):
                item = f"F {relative} {int(bool(entry.st_mode & 0o111))} {file_sha(full)}"
            else:
                item = f"O {relative}"
            checksum.update(item.encode("utf-8", "surrogateescape") + b"\n")
    return checksum.hexdigest()
'''
_DIGEST = {}
exec(DIGEST_CODE, _DIGEST)
tree_digest = _DIGEST["tree_digest"]


def write_record(path, value):
    """Replace a JSON record atomically (operator records that are rewritten, unlike write-once originals)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n")
    os.replace(temporary, path)


def docker(*arguments, capture=True, check=True, timeout=None, input_bytes=None):
    result = subprocess.run(("docker", *arguments), capture_output=capture, check=False, timeout=timeout,
                            input=input_bytes)
    if check and result.returncode != 0:
        detail = (result.stderr or b"")[-2000:].decode("utf-8", "replace") if capture else ""
        raise RuntimeError(f"docker {arguments[0]} failed ({result.returncode}): {detail}")
    return result


def image_id(reference):
    return docker("image", "inspect", "--format", "{{.Id}}", reference).stdout.decode().strip()


def ca_certificate():
    path = CA_DIRECTORY / "ca.crt"
    if not path.is_file():
        raise RuntimeError(f"The proxy CA is missing: {path}")
    return path


# --- the eight tools -------------------------------------------------------------------------------

def tool_recipes():
    """Each tool's fixed invocation per model, from the registered training brokers' own recipe functions.

    Returns (recipes for recipes.json, mounts {container path: host path}, pins {tool: training pins})."""
    from .p3_run import broker_class
    from .restart_01_addition_tools import route_for
    from .restart_01_tools import MODELS, clang_mounts, digest, tool_recipe
    from .restart_02_inputs import ADDED_TOOL_ROOT, FIRST_TOOL_ROOT

    first, added = Path(FIRST_TOOL_ROOT), Path(ADDED_TOOL_ROOT).resolve(strict=True)
    compiler = broker_class("p3_verifiers", "_loom_compiler")(first)
    driver = broker_class("p3_verifiers", "LOOM_DRIVER")
    recipes, mounts, pins = {}, dict(clang_mounts()), {}
    for tool_id in ("loom", "miri-genmc", "genmc-c", "dartagnan"):
        models, tool_pins = {}, {"auxiliary_clang": digest(Path("/usr/lib/llvm-18/bin/clang"))}
        for model in MODELS[tool_id]:
            suffix = ".rs" if tool_id in ("loom", "miri-genmc") else (
                ".litmus" if tool_id == "dartagnan" and model in ("TSO", "LKMM") else ".c")
            found, environment, command, model_pins = tool_recipe(
                tool_id, first, f"WMVNAME{suffix}", BOUND_TOKEN, model, compiler)
            mounts.update(found)
            tool_pins.update(model_pins)
            if tool_id == "loom":
                tool_pins["loom_driver.rs"] = None  # generated per run from the fixed driver
            models[model] = {"suffixes": [suffix], "env": environment, "argv": list(command),
                             **({"loom_driver": driver} if tool_id == "loom" else {})}
        recipes[tool_id] = {"models": models}
        pins[tool_id] = {key: value for key, value in tool_pins.items() if value is not None}
    for tool_id in ("herd7", "rocq-iris", "spin", "z3-direct"):
        route = route_for(tool_id)
        found, environment, route_pins = route.setup(added)
        mounts.update(found)
        models = {}
        for model, suffixes in route.models.items():
            command = route.command(f"WMVNAME{suffixes[0]}", model, BOUND_TOKEN)
            models[model] = {"suffixes": list(suffixes), "argv": list(command),
                             "env": {"HOME": "/output", "TMPDIR": "/output"} | environment}
        recipes[tool_id] = {"models": models}
        pins[tool_id] = {**route_pins, "auxiliary_clang": digest(Path("/usr/lib/llvm-18/bin/clang"))}
    return recipes, {target: Path(source) for target, source in mounts.items()}, pins



def training_pins_match(pins):
    """Whether the recipes' file pins are those of the training registration, tool by tool."""
    registration = json.loads((REPO / "runs/restart-02/registration.json").read_text())
    training = {tool["tool_id"]: tool["asset_pins"] for tool in registration["tools"]}
    return {tool: training.get(tool) == value for tool, value in pins.items()}


def mount_kind(target):
    if target.startswith("/tools/"):
        return "tools"
    if target.startswith(P0_PREFIX + "/"):
        return "p0"
    return "system"


def fixtures():
    """Public inputs with a known answer for every tool and model the image check runs."""
    from .restart_01_addition_tools import route_for
    from .restart_01_fixture import fixture_source

    cases = []
    for tool_id in ("loom", "miri-genmc", "genmc-c", "dartagnan"):
        name, text, model = fixture_source(tool_id)
        contains = "WMV_LOOM_DRIVER_RETURNED" if tool_id == "loom" else None
        cases.append({"tool": tool_id, "name": name, "text": text, "model": model, "bound": "1",
                      "exit_code": 0, "contains": contains})
    for tool_id in ("herd7", "rocq-iris", "spin", "z3-direct"):
        for item in route_for(tool_id).fixtures:
            cases.append({"tool": tool_id, "name": item["filename"], "text": item["text"], "model": item["model"],
                          "bound": item["bound"], "exit_code": item["exit_code"], "contains": item["contains"]})
    return cases


# --- documents -------------------------------------------------------------------------------------

def documents():
    """The treatment arm's documents: each tool's training documents and usage notes, and the rewritten
    environment notes. Returns [(destination under /opt/wmv/docs, repository path)]."""
    from .restart_02_test_inputs import delivered_documentation

    items = []
    for reference in delivered_documentation():
        destination = reference["destination"].removeprefix("docs/")
        if destination == "environment.md":
            continue
        items.append((destination, reference["path"]))
    items.append(("environment.md", str((ENVIRONMENT / "docs/environment.md").relative_to(REPO))))
    return sorted(items)


# --- build contexts --------------------------------------------------------------------------------

def stage_base(context):
    for name in ("Dockerfile", "submit"):
        shutil.copy2(ENVIRONMENT / "base" / name, context / name)
    shutil.copyfile(ca_certificate(), context / "sandbox-proxy-ca.crt")
    (context / "sandbox-proxy-ca.crt").chmod(0o644)


def copy_path(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        subprocess.run(("cp", "-a", "--no-preserve=ownership", f"{source}/.", str(destination)), check=True)
    else:
        shutil.copyfile(source.resolve(strict=True), destination)
        shutil.copymode(source.resolve(strict=True), destination)


def image_digests(reference, paths):
    """Digests of paths inside an image, by the same code as on the host; None for a missing path."""
    script = DIGEST_CODE + (
        "\nresult = {}\nfor p in json.loads(sys.stdin.readline()):\n"
        "    result[p] = tree_digest(p) if os.path.lexists(p) else None\nprint(json.dumps(result))\n")
    process = docker("run", "--rm", "-i", "--network", "none", "--user", "0", "--entrypoint", "/usr/bin/python3",
                     reference, "-I", "-c", script, input_bytes=(json.dumps(sorted(paths)) + "\n").encode(),
                     timeout=3600)
    return json.loads(process.stdout)


def stage_treatment(context, base_reference):
    recipes, mounts, pins = tool_recipes()
    host = {target: tree_digest(str(source)) for target, source in mounts.items()}
    system = sorted(target for target in mounts if mount_kind(target) == "system")
    in_base = image_digests(base_reference, system)
    overlays = sorted(target for target in system if in_base.get(target) != host[target])
    for target, source in sorted(mounts.items()):
        kind = mount_kind(target)
        if kind == "system" and target not in overlays:
            continue
        copy_path(source, context / ("rootfs-" + kind) / target.lstrip("/"))
    for kind in ("tools", "p0", "system"):
        (context / f"rootfs-{kind}").mkdir(exist_ok=True)
    # Readable by everyone in the image, without a second layer that would copy every file again.
    subprocess.run(("chmod", "-R", "u+rwX,go+rX,go-w", str(context)), check=True)
    (context / "recipes.json").write_text(json.dumps(recipes, indent=1, sort_keys=True) + "\n")
    shutil.copyfile(ENVIRONMENT / "treatment/wmv_verify.py", context / "wmv-verify")
    shims = context / "shims"
    shims.mkdir()
    for name, body in SHIMS.items():
        (shims / name).write_text(f"#!/bin/sh\n{body}\n")
        (shims / name).chmod(0o755)
    docs = context / "docs"
    for destination, repository_path in documents():
        target = docs / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / repository_path, target)
    links = " && ".join(f"ln -s /opt/wmv/bin/wmv-verify /usr/local/bin/verify-{tool}" for tool in TOOL_IDS)
    (context / "Dockerfile").write_text(f"""# Treatment image of the restart-02 test2 sandbox (arm vanilla_skill_env), generated by
# runner.restart_02_test2_images: the base image, the eight tools at their training-pinned files, the
# verify-<tool> commands, plain tool commands and the documents.
FROM {base_reference}
USER root
COPY rootfs-tools/ /
COPY rootfs-p0/ /
COPY rootfs-system/ /
COPY wmv-verify /opt/wmv/bin/wmv-verify
COPY recipes.json /opt/wmv/tools/recipes.json
COPY shims/ /usr/local/bin/
COPY docs/ /opt/wmv/docs/
RUN chmod 1777 /tmp && chmod 0755 /opt/wmv/bin/wmv-verify && {links}
USER agent
WORKDIR /work
CMD ["sleep", "infinity"]
""")
    manifest = {"recipes_sha256": hashlib.sha256((context / "recipes.json").read_bytes()).hexdigest(),
                "mounts": {target: {"host_path": str(source), "kind": mount_kind(target), "host_digest": host[target]}
                           for target, source in sorted(mounts.items())},
                "system_overlays": overlays, "training_pins": pins,
                "documents": [{"destination": f"/opt/wmv/docs/{destination}", "path": path,
                               "sha256": hashlib.sha256((REPO / path).read_bytes()).hexdigest()}
                              for destination, path in documents()]}
    return manifest


def stage_proxy(context):
    for name in ("Dockerfile", "wmv_filter.py"):
        shutil.copyfile(ENVIRONMENT / "proxy" / name, context / name)


def build_image(kind, context, tag):
    with (context.parent / f"{kind}-build.log").open("wb") as log:
        result = subprocess.run(("docker", "build", "--pull=false", "-t", tag, str(context)), stdout=log,
                                stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"Building the {kind} image failed; see {context.parent / f'{kind}-build.log'}")
    return image_id(tag)


def build(kinds, record_path=None):
    record_path = record_path or ROOT / "operator" / "images.json"
    record = json.loads(record_path.read_text()) if record_path.is_file() else {
        "generation": GENERATION, "stage": STAGE, "images": {}}
    if image_id("ubuntu:24.04") != UBUNTU:
        raise RuntimeError("The local ubuntu:24.04 image is not the one the training verifiers used")
    work = Path.home() / ".cache/wmv/restart-02-test2-build"
    work.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="context-", dir=work) as temporary:
        for kind in ("proxy", "base", "treatment"):
            if kind not in kinds:
                continue
            context = Path(temporary) / kind
            context.mkdir()
            extra = {}
            if kind == "base":
                stage_base(context)
            elif kind == "proxy":
                stage_proxy(context)
            else:
                base = record["images"].get("base", {}).get("id")
                if not base or image_id(TAGS["base"]) != base:
                    raise RuntimeError("Build the base image first")
                extra = stage_treatment(context, TAGS["base"])
                extra["base_id"] = base
            built = build_image(kind, context, TAGS[kind])
            shutil.copyfile(Path(temporary) / f"{kind}-build.log", work / f"{kind}-build.log")
            if kind == "treatment":
                inside = image_digests(TAGS["treatment"], list(extra["mounts"]))
                for target, item in extra["mounts"].items():
                    item["image_digest"] = inside.get(target)
                extra["mounts_match"] = all(item["image_digest"] == item["host_digest"]
                                            for item in extra["mounts"].values())
            record["images"][kind] = {"tag": TAGS[kind], "id": built, "built_at_utc": utc_now(), **extra}
            if kind == "base":
                record["images"][kind]["ca_certificate_sha256"] = hashlib.sha256(
                    ca_certificate().read_bytes()).hexdigest()
                record["images"][kind]["from"] = UBUNTU
            write_record(record_path, record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("build", "recipes"))
    parser.add_argument("--only", action="append", choices=("base", "treatment", "proxy"))
    args = parser.parse_args()
    if args.action == "recipes":
        recipes, mounts, pins = tool_recipes()
        print(json.dumps({"recipes": recipes, "mounts": {k: str(v) for k, v in mounts.items()}, "pins": pins},
                         indent=1))
        return
    kinds = set(args.only or ("proxy", "base", "treatment"))
    record = build(kinds)
    summary = {kind: {key: value for key, value in item.items() if key in ("id", "mounts_match", "system_overlays")}
               for kind, item in record["images"].items()}
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    os.umask(0o022)
    main()
