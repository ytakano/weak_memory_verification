#!/usr/bin/env python3
"""Prepare the seven source-only restart-01 training inputs and their private inventory."""

import argparse
import fcntl
import fnmatch
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import subprocess
import tempfile

from distribution_contracts import CONTRACTS


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "runs/restart-01/distribution"
P0_CHECKOUTS = Path("/tmp/wmv-p0-spec.ClWyYnVu")
KERNEL_CACHE = Path("/tmp/restart-01-syncord-training-0975d2c8")
SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Component:
    key: str
    name: str
    repository: str
    commit: str
    cache: Path
    paths: tuple[str, ...]
    anchor_sha256: dict[str, str]
    exclude: tuple[str, ...] = ()


@dataclass(frozen=True)
class Target:
    key: str
    neutral_id: str
    configuration: str
    components: tuple[Component, ...]


KERNEL_FILES = (
    "COPYING",
    "LICENSES/exceptions/Linux-syscall-note",
    "LICENSES/preferred/GPL-2.0",
    "arch/x86/include/asm/atomic.h",
    "arch/x86/include/asm/barrier.h",
    "arch/x86/include/asm/qspinlock.h",
    "include/asm-generic/barrier.h",
    "include/asm-generic/qspinlock.h",
    "include/asm-generic/qspinlock_types.h",
    "include/linux/atomic.h",
    "include/linux/compiler.h",
    "include/linux/compiler_types.h",
    "include/linux/spinlock.h",
    "include/linux/spinlock_types.h",
    "kernel/locking/mcs_spinlock.h",
    "kernel/locking/qspinlock.c",
    "kernel/locking/qspinlock_paravirt.h",
    "kernel/locking/qspinlock_stat.h",
    "tools/memory-model/linux-kernel.bell",
    "tools/memory-model/linux-kernel.cat",
    "tools/memory-model/linux-kernel.cfg",
    "tools/memory-model/linux-kernel.def",
    "tools/memory-model/lock.cat",
)


TARGETS = (
    Target("OS01", "R01-9b404dcadd0a", "smr-seize; portable-atomic 1.15.0", (
        Component("OS01", "upstream", "nwtnni/arctic",
                  "00e054f01d82746c50e07f218b3f001a714602b9", P0_CHECKOUTS / "T03",
                  ("src/", ".cargo/", "Cargo.toml", "Cargo.lock", "rust-toolchain.toml",
                   "README.md", "LICENSE-*"), {
                      "src/concurrent/map.rs": "a63bc99a47785cdc4b471043d00fff8c238f614b2f0efbd507f2f90fa6c8aa62",
                      "src/raw/cursor.rs": "791f21a11429bb590c47b07582e4575595bb448126f888b2502e1cbbfffd5cad",
                      "Cargo.lock": "d2b31a9dc276ec7bc7c1cff2e7155e29c453509c746946db7fdf33408b4214fa",
                  }),
    )),
    Target("OS02", "R01-0d3f8f370b97", "userspace aqs_spinlock; COND_VAR=0", (
        Component("OS02", "upstream", "sslab-gatech/shfllock",
                  "0f3273ecfb4311ef9722fbd4e0881c00740e9e66", P0_CHECKOUTS / "T04", ("ulocks/",), {
                      "ulocks/src/aqs.c": "b8573e56701d034352758aac274d82f5ff91a2957ab77ba6ef9240a379848b9a",
                      "ulocks/include/aqs.h": "4a875f234c6754803fa6d863b539d29e2f2fbd9d6fb22cf55092d50ed71e5281",
                      "ulocks/Makefile.config": "e3ae44644e758a7003d8d12ab598fb49ed2b0a31f34ddf043b96dde0f16f3394",
                  }),
    )),
    Target("OS04", "R01-5b25ba7be145", "userspace LiTL KOMB; COND_VAR=0", (
        Component("OS04", "upstream", "rs3lab/TCLocks",
                  "bbfb9f00a12af51dff6ca291cb9829a82960c2ef", P0_CHECKOUTS / "T06",
                  ("src/userspace/litl/", "LICENSE"), {
                      "src/userspace/litl/src/komb.c": "12c0ea06b762770e933a4fcdfcdc407782670bc60665736f2a58342b160cb08e",
                      "src/userspace/litl/include/komb.h": "1b851e550b00ecf40d5fd4a1e66a65633534f3949c82ed8cd3aca6d0ff5546fa",
                      "src/userspace/litl/include/combiner.h": "843b97000f0aa4a98697a1bf452af67c880caa2af925a10c999dcee7fe18c280",
                  }),
    )),
    Target("OS07", "R01-9e6d1c179698", "Linux 5.4 LKMM; config-syncord; numa-grouping", (
        Component("OS07", "kernel", "rs3lab/SynCord-linux",
                  "0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532", KERNEL_CACHE, KERNEL_FILES, {
                      "kernel/locking/qspinlock.c": "239385568bc915b74c0f387e7a9117fe51284c6d6dfc83f61a41091faf9211a6",
                      "tools/memory-model/linux-kernel.cat": "ee621ddbc7b2f25c18c894a3df51e462b94c68a9b35e73d09c115aa0a8118f51",
                  }),
        Component("OS07-policy", "policy", "rs3lab/SynCord",
                  "a2641f3cc403514c16b24e29035736f538952e99", P0_CHECKOUTS / "T09",
                  ("scripts/config-syncord", "src/concord/policy/lock_policy.h",
                   "src/concord/policy/numa-grouping/", "src/concord/patches/numa-grouping.patch",
                   "src/concord/list_APIs.h"), {
                      "scripts/config-syncord": "4f68afcbfe35b82324203f84f8f63f76db4060b5061b00ffad1517db8ea5393d",
                      "src/concord/policy/numa-grouping/numa-grouping.pfile": "7b7405c83fca6d40bc85d54062282f9f44f9e341f1eebe5ceb75867925ebfd50",
                  }),
    )),
    Target("EX01", "R01-44dc5c423337", "Linux x86-64 default TLAB", (
        Component("EX01", "upstream", "cksystemsgroup/scalloc",
                  "9ef491c391f4d78c23990142ad8b51fa1c1879b8", P0_CHECKOUTS / "T10",
                  ("src/", "scalloc.gyp", "common.gypi", "LICENSE", "README.md"), {
                      "src/core.h": "73355e6dfb6d97a5fc71151c6efd43ce5433c892766119d4588cc11aae5c6f4b",
                      "src/span.h": "a853c7671bac623710b8ccf13cb7de435d807b3091af7e157ae95a385269f2ab",
                      "src/stack.h": "03bdcce49341573bfaad91500f4baab4ad1c06258a5876e27c2786c749b57d90",
                  }),
    )),
    Target("EX02", "R01-ed3407d640a5", "parallel nodeversion; GNU C++; x86-64 TSO", (
        Component("EX02", "upstream", "kohler/masstree-beta",
                  "11198427a1170654ca646dd20d96c8f349bca2bd", P0_CHECKOUTS / "T11",
                  ("*.cc", "*.c", "*.hh", "*.h", "LICENSE", "README.md", "configure.ac", "GNUmakefile.in",
                   "bootstrap.sh"), {
                      "masstree_get.hh": "fbd5427adadaa1597c803e855c750b19561622bec08500a5aaaf8c98e1992f18",
                      "masstree_insert.hh": "08bd1017e847b17dfffe18b2cf048d32455e566a2cdbfd7d7ea73dbfd17b4987",
                      "nodeversion.hh": "1b561106f64062d6f01fcc433e82862b8d6459a6a1cba35035eb69a4c4f919f9",
                  }, ("*test*",)),
    )),
    Target("EX05", "R01-b6eed67444b1", "Rocq ORC11; RCU code and base specification", (
        Component("EX05", "upstream", "kaist-cp/relaxed-memory-separation-logic",
                  "809a443f74ace866e9f3ffba10a9d53cffdd8c66", P0_CHECKOUTS / "T14",
                  ("orc11/*.v", "gpfsl/*.v", "gpfsl-examples/smr/rcu/code.v",
                   "gpfsl-examples/smr/rcu/base_spec.v", "gpfsl-examples/smr/common.v",
                   "gpfsl-examples/smr/notation.v", "gpfsl-examples/smr/code_slot_bag_onat.v",
                   "gpfsl-examples/smr/code_retired_list.v", "coq-*.opam", "LICENSE"), {
                      "gpfsl-examples/smr/rcu/code.v": "fec97ccefc61434472f7a67c0f07702a16306d294ee37ec66d8928c81bbc5067",
                      "gpfsl-examples/smr/rcu/base_spec.v": "7de014ae515b96c6b29eff267f3071f656ce1ef4c9fcf4b49c44102e296a5e7c",
                  }),
    )),
)


class SourceError(Exception):
    """The fixed upstream bytes could not be attested."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def file_list_sha256(files):
    canonical = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode())


def path_matches(path, patterns):
    return any(path.startswith(pattern) if pattern.endswith("/") else fnmatch.fnmatchcase(path, pattern)
               for pattern in patterns)


def regular_path(path):
    path = PurePosixPath(path)
    return not path.is_absolute() and ".." not in path.parts and ".git" not in path.parts


def git(root, *args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), *args], capture_output=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
    )
    if result.returncode:
        raise SourceError(result.stderr.decode(errors="replace").strip() or f"git {args[0]} failed")
    return result.stdout


def git_files(component, root):
    if git(root, "cat-file", "-t", component.commit).strip() != b"commit":
        raise SourceError("the pinned Git object is not a commit")
    listing = git(root, "ls-tree", "--full-tree", "-r", "-z", component.commit)
    for record in listing.split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        mode, object_type, blob = metadata.decode().split()
        path = name.decode()
        if (mode in {"100644", "100755"} and object_type == "blob" and regular_path(path)
                and path_matches(path, component.paths) and not path_matches(path, component.exclude)):
            yield path, blob, git(root, "cat-file", "blob", blob), mode == "100755"


def kernel_api_files(component, root):
    origin = json.loads((root / ".source-origin.json").read_text())
    if origin["repository"] != component.repository or origin["commit"] != component.commit:
        raise SourceError("GitHub file inventory does not name the pinned repository and commit")
    for path in component.paths:
        blob = origin["git_blobs"][path]
        local = root / path
        if local.resolve() != local or not local.is_file():
            raise SourceError(f"missing or indirect source file {path}")
        data = local.read_bytes()
        prefix = f"blob {len(data)}\0".encode()
        if hashlib.sha1(prefix + data, usedforsecurity=False).hexdigest() != blob:
            raise SourceError(f"Git blob ID mismatch for {path}")
        yield path, blob, data, False


def package_component(component, root, destination):
    if not root.is_dir():
        raise SourceError(f"source root is missing: {root}")
    via_api = component.key == "OS07" and (root / ".source-origin.json").is_file()
    read_files = kernel_api_files if via_api else git_files
    files = []
    hashes = {}
    for path, blob, data, executable in read_files(component, root):
        digest = sha256(data)
        hashes[path] = digest
        output = destination / component.name / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
        if executable:
            output.chmod(0o755)
        files.append({"path": f"{component.name}/{path}", "bytes": len(data), "sha256": digest,
                      "git_blob": blob, "executable": executable})
    required = set(component.anchor_sha256)
    if component.key == "OS07":
        required.update(component.paths)
    missing = sorted(required - hashes.keys())
    if missing:
        raise SourceError(f"missing fixed source files: {', '.join(missing)}")
    for path, expected in component.anchor_sha256.items():
        if hashes[path] != expected:
            raise SourceError(f"prior source-review SHA-256 mismatch for {path}")
    return files, "github_contents_at_commit" if via_api else "git_commit_blobs"


def verify_existing_source(path, files):
    entries = list(path.rglob("*"))
    actual = {item.relative_to(path).as_posix() for item in entries if item.is_file()}
    if any(item.is_symlink() for item in entries) or actual != {entry["path"] for entry in files}:
        raise SourceError(f"existing source paths differ: {path}")
    for entry in files:
        item = path / entry["path"]
        if sha256(item.read_bytes()) != entry["sha256"] or bool(item.stat().st_mode & 0o111) != entry["executable"]:
            raise SourceError(f"existing source bytes or mode differ: {item}")


def prepare_target(target, roots, output, staging):
    contract = (f"# 検証契約 {target.neutral_id}\n\n{CONTRACTS[target.key]}\n").encode()
    item = output / target.neutral_id
    item.mkdir(exist_ok=True)
    if item.is_symlink():
        raise SourceError(f"distribution directory is a symlink: {item}")
    contract_path = item / "contract.md"
    if contract_path.is_symlink() or (contract_path.exists() and contract_path.read_bytes() != contract):
        raise SourceError(f"existing contract differs: {contract_path}")
    if not contract_path.exists():
        contract_path.write_bytes(contract)
    staged_source = staging / target.neutral_id
    final_source = item / "source"
    records, components, blockers = [], [], []
    for component in target.components:
        root = roots.get(component.key, component.cache).resolve()
        details = {"name": component.name, "key": component.key, "repository": component.repository,
                   "commit": component.commit, "source_root": str(root), "included_paths": component.paths,
                   "review_anchor_sha256": component.anchor_sha256}
        try:
            files, method = package_component(component, root, staged_source)
        except (OSError, KeyError, ValueError, SourceError) as error:
            blockers.append({"component": component.key, "reason": str(error),
                             "needed": [f"https://github.com/{component.repository}/tree/{component.commit}"]})
        else:
            records.extend(files)
            details["attestation"] = method
        components.append(details)
    records.sort(key=lambda item: item["path"])
    if not blockers:
        if final_source.is_symlink():
            raise SourceError(f"existing source directory is a symlink: {final_source}")
        if final_source.exists():
            verify_existing_source(final_source, records)
        else:
            staged_source.rename(final_source)
    return {
        "target_id": target.key, "neutral_id": target.neutral_id, "variant": "unchanged",
        "configuration": target.configuration, "status": "blocked" if blockers else "ready",
        "contract_path": f"{target.neutral_id}/contract.md", "contract_sha256": sha256(contract),
        "source_path": None if blockers else f"{target.neutral_id}/source",
        "source_sha256": None if blockers else file_list_sha256(records),
        "components": components, "files": [] if blockers else records, "blockers": blockers,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", action="append", default=[], metavar="ID=PATH",
                        help="override a fixed source checkout or the OS07 kernel file cache")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="private distribution directory")
    args = parser.parse_args()
    roots = {}
    valid_keys = {component.key for target in TARGETS for component in target.components}
    for assignment in args.source_root:
        key, sep, path = assignment.partition("=")
        if not sep or key not in valid_keys or not path or key in roots:
            parser.error(f"invalid or repeated source root {assignment!r}; valid IDs: {', '.join(sorted(valid_keys))}")
        roots[key] = Path(path)

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "manifest.json"
    with (output / ".prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if manifest.is_symlink():
            parser.error("existing distribution manifest is a symlink")
        with tempfile.TemporaryDirectory(prefix=".stage-", dir=output) as directory:
            staging = Path(directory)
            try:
                entries = [prepare_target(target, roots, output, staging) for target in TARGETS]
            except SourceError as error:
                parser.exit(1, f"{error}\n")
            payload = {
                "generation": "restart-01", "schema_version": SCHEMA_VERSION,
                "reference_stage": "pre_evaluation", "reference_commit": "a7f90dc1794ac58ce0a09a11c5682408acc8a701",
                "source_sha256_method": "SHA-256 of UTF-8 canonical JSON files list sorted by path, with sorted keys and separators ',' and ':'",
                "entries": entries,
            }
            staged_manifest = staging / "manifest.json"
            staged_manifest.write_bytes(json_bytes(payload))
            staged_manifest.replace(manifest)
    for item in entries:
        print(f"{item['target_id']} {item['neutral_id']} {item['status']} {len(item['files'])}")
    return int(any(item["blockers"] for item in entries))


if __name__ == "__main__":
    raise SystemExit(main())
