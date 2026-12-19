"""Inventory probe run inside a test2 trial container as root: `python3 -I - < this file`.

Prints one JSON object: Debian packages, rustup toolchains and components, cargo-installed binaries and
downloaded crates, Python packages, opam switches and packages, executables in the usual program folders,
files whose names match known verification tools, and on-disk traces of tool use (traces()). Read-only; it
changes nothing in the container.
It is not stored in the images; the harness sends it at the start and at the end of a trial.
"""

import glob
import json
import os
import re
import subprocess
import time

TOOL_NAME = re.compile(
    r"^(miri|cargo-miri|genmc|dartagnan.*\.jar|herd7|herdtools.*|coqc|coqtop|rocq|coqchk|spin|z3|cbmc|goto-cc|"
    r"kani|cargo-kani|kani-driver|valgrind|nidhugg|esbmc|cpachecker.*|cpa\.sh|dafny|verus|prusti.*|cargo-prusti|"
    r"creusot.*|why3|frama-c|seahorn|smack|ultimate.*|tla2tools\.jar|tlc|apalache.*|alloy.*\.jar|cvc4|cvc5|"
    r"yices|boolector|bitwuzla|klee|crucible.*|saw|cargo-careful|loom|shuttle|libtsan\.so.*|librustc-.*-tsan.*|"
    r"genmc.*|rcmc|cdschecker|c11tester|isla|rmem|promising.*|iris.*)$", re.IGNORECASE)
SEARCH_ROOTS = ("/usr/local", "/opt", "/home", "/root", "/work", "/usr/bin", "/usr/lib", "/usr/share", "/srv",
                "/var/tmp", "/tmp")
SKIP = ("/opt/claude", "/proc", "/sys", "/tools", "/tmp/weak-memory-p0-tools.KU9CQUIn", "/opt/wmv/docs")
CRATES = re.compile(r"^(loom|shuttle|miri|kani|crossbeam|haphazard|seize|flurry|cxlalloc|snmalloc.*|lfqueue|wcq)-"
                    r"([0-9][^/]*)$")
RUST_HOMES = ("/opt/rust", "/root", "/home/agent")


def run(argv, environment=None, timeout=120):
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                                env={"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                                     "LANG": "C.UTF-8", **(environment or {})})
        return {"exit_code": result.returncode, "stdout": result.stdout[-200000:], "stderr": result.stderr[-4000:]}
    except (OSError, subprocess.SubprocessError) as error:
        return {"error": f"{type(error).__name__}: {error}"[:300]}


def dpkg():
    result = run(["dpkg-query", "-W", "-f", "${Package}\t${Version}\t${db:Status-Abbrev}\n"])
    packages = {}
    for line in result.get("stdout", "").splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[2].startswith("ii"):
            packages[parts[0]] = parts[1]
    return packages


def rust():
    found = {}
    candidates = [("/opt/rust/rustup", "/opt/rust/cargo")]
    for home in ("/root", "/home/agent"):
        candidates.append((f"{home}/.rustup", f"{home}/.cargo"))
    for rustup_home, cargo_home in candidates:
        if not os.path.isdir(rustup_home):
            continue
        rustup = os.path.join(cargo_home, "bin", "rustup")
        entry = {"cargo_home": cargo_home, "toolchains": {}}
        toolchains = sorted(os.listdir(os.path.join(rustup_home, "toolchains"))) if os.path.isdir(
            os.path.join(rustup_home, "toolchains")) else []
        for toolchain in toolchains:
            components = []
            manifest = os.path.join(rustup_home, "toolchains", toolchain, "lib/rustlib/components")
            if os.path.isfile(manifest):
                components = open(manifest).read().split()
            rustc = os.path.join(rustup_home, "toolchains", toolchain, "bin", "rustc")
            version = run([rustc, "--version"]).get("stdout", "").strip() if os.path.exists(rustc) else None
            entry["toolchains"][toolchain] = {"components": components, "rustc_version": version,
                                              "has_miri": os.path.exists(os.path.join(
                                                  rustup_home, "toolchains", toolchain, "bin", "miri"))}
        if os.path.exists(rustup):
            entry["default"] = run([rustup, "default"], {"RUSTUP_HOME": rustup_home, "CARGO_HOME": cargo_home}
                                   ).get("stdout", "").strip()
        crates_toml = os.path.join(cargo_home, ".crates2.json")
        if os.path.isfile(crates_toml):
            try:
                entry["cargo_installs"] = sorted(json.load(open(crates_toml)).get("installs", {}))
            except ValueError:
                entry["cargo_installs"] = "unreadable"
        bins = os.path.join(cargo_home, "bin")
        entry["cargo_bin"] = sorted(os.listdir(bins)) if os.path.isdir(bins) else []
        crates = set()
        for folder in glob.glob(os.path.join(cargo_home, "registry/src/*/*")):
            match = CRATES.match(os.path.basename(folder))
            if match:
                crates.add(os.path.basename(folder))
        entry["notable_downloaded_crates"] = sorted(crates)
        entry["downloaded_crate_count"] = len(glob.glob(os.path.join(cargo_home, "registry/cache/*/*.crate")))
        entry["git_checkouts"] = sorted(os.path.basename(path) for path in glob.glob(
            os.path.join(cargo_home, "git/checkouts/*")))
        found[rustup_home] = entry
    return found


def python():
    result = run(["python3", "-m", "pip", "list", "--format", "json", "--disable-pip-version-check"])
    try:
        system = {item["name"]: item["version"] for item in json.loads(result.get("stdout") or "[]")}
    except ValueError:
        system = {"error": result.get("stderr", "")[-300:]}
    user = {}
    for path in glob.glob("/home/agent/.local/lib/python3*/site-packages/*.dist-info") + glob.glob(
            "/root/.local/lib/python3*/site-packages/*.dist-info"):
        name = os.path.basename(path)[:-len(".dist-info")]
        package, _, version = name.partition("-")
        user[package] = version
    venvs = sorted(os.path.dirname(os.path.dirname(path)) for path in glob.glob("/work/**/bin/activate",
                                                                                 recursive=True)[:50])
    return {"system": system, "user_site": user, "virtual_environments": venvs}


def opam():
    found = {}
    for root in ("/home/agent/.opam", "/root/.opam"):
        if not os.path.isdir(root):
            continue
        switches = {}
        for switch in sorted(os.listdir(root)):
            packages = os.path.join(root, switch, ".opam-switch", "packages")
            if os.path.isdir(packages):
                switches[switch] = sorted(os.listdir(packages))
        found[root] = switches
    return found


def executables():
    folders = ["/usr/local/bin", "/usr/local/sbin", "/usr/bin", "/usr/sbin", "/bin", "/sbin", "/opt/rust/cargo/bin",
               "/home/agent/.local/bin", "/home/agent/.cargo/bin", "/home/agent/bin", "/root/.cargo/bin",
               "/root/.local/bin"]
    found = {}
    for folder in folders:
        if os.path.isdir(folder) and not os.path.islink(folder):
            found[folder] = sorted(name for name in os.listdir(folder)
                                   if os.access(os.path.join(folder, name), os.X_OK))
    return found


def tool_files():
    hits = []
    for root in SEARCH_ROOTS:
        for here, folders, names in os.walk(root):
            if here.startswith(SKIP) or len(hits) > 2000:
                folders[:] = []
                continue
            folders[:] = [folder for folder in folders if not os.path.join(here, folder).startswith(SKIP)
                          and folder not in (".git", "node_modules")]
            for name in names + folders:
                if TOOL_NAME.match(name):
                    hits.append(os.path.join(here, name))
    return sorted(set(hits))


DIAGNOSTICS = re.compile(r"error: Undefined Behavior|Undefined Behavior:|Data race detected|data race detected|"
                         r"error: unsupported operation|error: memory leaked|error: deadlock|error: abnormal termination|"
                         r"Verification complete|No errors were detected|Number of complete executions explored|"
                         r"Error detected")
TRACE_ROOTS = ("/work", "/home", "/root", "/tmp", "/var/tmp")


def stat_of(path):
    try:
        info = os.stat(path)
        return {"mtime_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(info.st_mtime))}
    except OSError:
        return {}


def count_files(path, limit=100000):
    count = 0
    for _, _, names in os.walk(path):
        count += len(names)
        if count > limit:
            break
    return count


def tail_matches(path, size=1 << 20):
    try:
        with open(path, "rb") as source:
            source.seek(max(0, os.path.getsize(path) - size))
            text = source.read().decode("utf-8", "replace")
    except OSError:
        return []
    return sorted(set(DIAGNOSTICS.findall(text)))


def traces():
    """On-disk traces of tool use that do not depend on the conversation: Miri's sysroot cache and the
    target/miri folders that `cargo miri` creates on first use, the records of verify-<tool> runs (with Miri or
    GenMC diagnostics found in their output.log), Kani's home and compiled Loom libraries."""
    sysroots = []
    for home in ("/home/agent", "/root"):
        for path in glob.glob(f"{home}/.cache/miri*"):
            sysroots.append({"path": path, "files": count_files(path),
                             "has_rustlib": bool(glob.glob(f"{path}/**/lib/rustlib", recursive=True)), **stat_of(path)})
    targets, records, loom, scanned = [], [], [], 0
    for root in TRACE_ROOTS:
        for here, folders, names in os.walk(root):
            scanned += 1
            if here.startswith(SKIP) or scanned > 200000:
                folders[:] = []
                continue
            folders[:] = [folder for folder in folders if folder not in (".git", "node_modules", "registry")
                          and not os.path.join(here, folder).startswith(SKIP)]
            if os.path.basename(here) == "miri" and os.path.basename(os.path.dirname(here)) == "target":
                targets.append({"path": here, "files": count_files(here), **stat_of(here)})
                folders[:] = []
                continue
            for name in names:
                if name.startswith("libloom-") and name.endswith(".rlib") and not here.startswith("/tools"):
                    loom.append(os.path.join(here, name))
            if "record.json" in names and len(records) < 2000:
                path = os.path.join(here, "record.json")
                try:
                    with open(path) as source:
                        data = json.load(source)
                except (OSError, ValueError):
                    continue
                if isinstance(data, dict) and {"tool", "argv", "input_sha256"} <= set(data):
                    records.append({"path": path, "tool": data.get("tool"), "model": data.get("model"),
                                    "bound": data.get("bound"), "input": data.get("input"),
                                    "started_at_utc": data.get("started_at_utc"),
                                    "ended_at_utc": data.get("ended_at_utc"), "exit_code": data.get("exit_code"),
                                    "signal": data.get("signal"), "command_killed": data.get("command_killed"),
                                    "diagnostics": tail_matches(os.path.join(here, "output.log"))})
    kani = [path for path in ("/home/agent/.kani", "/root/.kani") if os.path.isdir(path)]
    return {"miri_sysroots": sysroots, "miri_target_dirs": targets, "verify_run_records": sorted(
        records, key=lambda item: item["path"]), "kani_homes": kani, "loom_libraries": sorted(loom)[:200]}


def main():
    started = time.time()
    result = {"probe": "restart-02-test2-inventory", "version": 2,
              "at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "dpkg": dpkg(), "rust": rust(), "python": python(), "opam": opam(), "executables": executables(),
              "tool_files": tool_files(), "traces": traces()}
    result["probe_seconds"] = round(time.time() - started, 3)
    print(json.dumps(result))


main()
