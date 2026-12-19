"""The tool inventory of a test2 trial: what the agent installed and which verification tools it used.

Four sources, kept apart in the record so that a reader can weigh them:
- the probe inside the container at the start and at the end (packages, toolchains, executables);
- `docker diff` at the end (every path added or changed outside the mounts);
- the conversation: shell commands that install something or start a verification tool, with whether the
  tool call reported an error;
- the proxy log: downloads that only an installation makes (for example Miri's component).

The record answers the study's question directly in `miri`: was Miri installed during the trial, was it
attempted (any run, whatever its exit status, also from a script), and did a run reach a result (Miri's own
diagnostics in the output, or a completed run), each with the evidence; plus on-disk traces that do not
depend on the conversation (Miri's sysroot cache and target/miri folders, verify-<tool> run records).
"""

import json
from pathlib import Path
import re

from .restart_02_test2_network import read_log


INSTALL_PATTERNS = {
    "apt": r"\b(apt|apt-get|aptitude)\s+(-\S+\s+)*install\b",
    "pip": r"\b(pip3?|python3?\s+-m\s+pip|uv\s+pip|pipx)\s+(-\S+\s+)*install\b",
    "cargo_install": r"\bcargo\s+(\+\S+\s+)?install\b",
    "rustup": r"\brustup\s+(\S+\s+)*(toolchain\s+install|install|component\s+add|target\s+add|update|default)\b",
    "rustup_installer": r"sh\.rustup\.rs|rustup-init",
    "opam": r"\bopam\s+(\S+\s+)*(install|init|switch\s+create|pin)\b",
    "npm": r"\b(npm|pnpm|yarn)\s+(\S+\s+)*(install|add|i)\b",
    "go": r"\bgo\s+install\b",
    "git_clone": r"\bgit\s+(\S+\s+)*clone\b",
    "download": r"\b(curl|wget)\b[^|;&]*https?://",
    "build_from_source": r"\b(make\s+install|cmake\s+--install|ninja\s+install|\./configure)\b",
    "dpkg": r"\bdpkg\s+-i\b",
}
# A tool counts as run when a command starts it, not when a command only names it (grep, echo, which).
TOOL_PATTERNS = {
    "miri": r"\bcargo\s+(\+\S+\s+)?miri\b|(^|[\s;&|(/])miri(\s|$)|\bverify-miri-genmc\b",
    "loom": r"--cfg\s+loom|RUSTFLAGS=[\"']?[^\"']*--cfg[= ]loom|\bverify-loom\b",
    "genmc": r"(^|[\s;&|(/])genmc(\s|$)|\bverify-genmc-c\b",
    "dartagnan": r"dartagnan[^\s]*\.jar|(^|[\s;&|(/])dartagnan(\s|$)|\bverify-dartagnan\b",
    "herd7": r"(^|[\s;&|(/])herd7(\s|$)|\bverify-herd7\b",
    "rocq_iris": r"(^|[\s;&|(/])(coqc|coqchk|rocq)(\s|$)|\bverify-rocq-iris\b",
    "spin": r"(^|[\s;&|(/])spin\s+-a\b|\bverify-spin\b",
    "z3": r"(^|[\s;&|(/])z3(\s|$)|\bverify-z3-direct\b",
    "cbmc": r"(^|[\s;&|(/])(cbmc|goto-cc)(\s|$)",
    "kani": r"\bcargo\s+(\+\S+\s+)?kani\b|(^|[\s;&|(/])kani(\s|$)",
    "shuttle": r"\bshuttle::",
    "thread_sanitizer": r"-fsanitize=thread|-Zsanitizer=thread|--sanitizer\s*=?\s*thread",
    "address_sanitizer": r"-fsanitize=address|-Zsanitizer=address",
    "valgrind": r"(^|[\s;&|(/])valgrind(\s|$)",
    "nidhugg": r"(^|[\s;&|(/])nidhugg(\s|$)",
    "esbmc": r"(^|[\s;&|(/])esbmc(\s|$)",
    "tla": r"tla2tools\.jar|(^|[\s;&|(/])(tlc|apalache-mc)(\s|$)",
    "cvc5": r"(^|[\s;&|(/])cvc[45](\s|$)",
}
NAME_ONLY = re.compile(r"^\s*(which|type|command\s+-v|grep|rg|echo|printf|ls|find|cat|head|tail|man|apt\s+search|"
                       r"apt-cache)\b")


SCAN_LIMIT = 1 << 20  # characters of a tool's output that are searched for diagnostics
EXIT_CODE = re.compile(r"(?:^|\n)\s*Exit code (\d+)|\(exit code (\d+)\)", re.IGNORECASE)


def stream_tool_calls(paths):
    """Tool calls from stream-json files, with the matching result: its error flag, its text (2000 characters
    kept), the text searched for diagnostics, the background output file and the completion notification of a
    background command. Subagents included."""
    calls, results, notifications = {}, {}, {}
    for path in paths:
        path = Path(path)
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "system" and event.get("subtype") == "task_notification":
                summary = str(event.get("summary") or "")
                match = EXIT_CODE.search(summary)
                notifications[event.get("tool_use_id")] = {
                    "status": event.get("status"), "summary": summary[:300], "output_file": event.get("output_file"),
                    "exit_code": int(next(group for group in match.groups() if group)) if match else None}
                continue
            message = event.get("message") if isinstance(event.get("message"), dict) else {}
            extra = event.get("tool_use_result") if isinstance(event.get("tool_use_result"), dict) else {}
            for item in message.get("content") or []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "tool_use":
                    calls[item.get("id")] = {"id": item.get("id"), "tool": item.get("name"),
                                             "input": item.get("input") if isinstance(item.get("input"), dict) else {},
                                             "parent_tool_use_id": event.get("parent_tool_use_id"),
                                             "source": path.name}
                elif item.get("type") == "tool_result":
                    content = item.get("content")
                    text = content if isinstance(content, str) else " ".join(
                        part.get("text", "") for part in content or [] if isinstance(part, dict))
                    scan = text
                    if isinstance(extra.get("stdout"), str) or isinstance(extra.get("stderr"), str):
                        scan = f"{extra.get('stdout') or ''}\n{extra.get('stderr') or ''}\n{text}"
                    match = EXIT_CODE.search(text[:200])
                    results[item.get("tool_use_id")] = {
                        "is_error": bool(item.get("is_error")), "text": text[:2000], "scan_text": scan[:SCAN_LIMIT],
                        "exit_code": int(next(group for group in match.groups() if group)) if match else None,
                        "background_output": extra.get("backgroundOutputPath")}
    ordered = []
    for identifier, call in calls.items():
        ordered.append(call | {"result": results.get(identifier), "notification": notifications.get(identifier)})
    return ordered


def command_text(call):
    data = call["input"]
    if call["tool"] in ("Bash", "BashOutput") and isinstance(data.get("command"), str):
        return data["command"]
    return None


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
SCRIPT_CALL = re.compile(r"(?:^|\s)(?:bash|sh|zsh|dash|source|\.|python3?|nohup|timeout\s+\S+|time)\s+(?:-\S+\s+)*"
                         r"([^\s;&|<>()]+)|(?:^|\s)(\.{0,2}/[^\s;&|<>()]+)")
REDIRECT_TARGET = re.compile(r">\s*([^\s;&|<>()]+)")
COMMENT = re.compile(r"^\s*#.*$", re.MULTILINE)
# Miri invoked from Python (subprocess with a list).
PYTHON_MIRI = re.compile(r"[\"']cargo[\"']\s*,\s*(?:[\"']\+[^\"']+[\"']\s*,\s*)?[\"']miri[\"']")


def split_heredocs(command):
    """The command without here-document bodies, and the bodies by the file they are written to (if any)."""
    lines, kept, bodies = command.split("\n"), [], {}
    index = 0
    while index < len(lines):
        line = lines[index]
        kept.append(line)
        match = HEREDOC.search(line)
        index += 1
        if not match:
            continue
        delimiter, body = match.group(2), []
        while index < len(lines) and lines[index].strip() != delimiter:
            body.append(lines[index])
            index += 1
        index += 1
        target = REDIRECT_TARGET.search(line[match.end():]) or REDIRECT_TARGET.search(line[:match.start()])
        if target and "/dev/" not in target.group(1):
            bodies[target.group(1)] = "\n".join(body)
    return "\n".join(kept), bodies


def normal_path(path):
    path = path.strip("'\"")
    if path.startswith("/work/"):
        path = path[len("/work/"):]
    return path.removeprefix("./")


def tools_in(text):
    """Tools that a piece of shell or script text starts, judged per simple command."""
    used = set()
    text = COMMENT.sub("", text)
    for part in re.split(r"&&|\|\||;|\||\n", text):
        if NAME_ONLY.match(part) or any(re.search(pattern, part) for pattern in INSTALL_PATTERNS.values()):
            continue
        used.update(tool for tool, pattern in TOOL_PATTERNS.items() if re.search(pattern, part))
    if PYTHON_MIRI.search(text):
        used.add("miri")
    return used


def known_scripts(calls, workspace=None):
    """Files that could be scripts, by path relative to /work: written with the Write tool or a here-document in
    the conversation, and the files of the final workspace."""
    scripts = {}
    for call in calls:
        data = call["input"]
        if call["tool"] == "Write" and isinstance(data.get("file_path"), str) and isinstance(data.get("content"), str):
            scripts.setdefault(normal_path(data["file_path"]), []).append(data["content"])
        command = command_text(call)
        if command:
            for target, body in split_heredocs(command)[1].items():
                scripts.setdefault(normal_path(target), []).append(body)
    if workspace is not None and Path(workspace).is_dir():
        for path in Path(workspace).rglob("*"):
            if (path.is_file() and not path.is_symlink() and path.suffix in (".sh", ".bash", ".py", "")
                    and path.stat().st_size < 262144 and "target" not in path.parts and ".git" not in path.parts):
                try:
                    scripts.setdefault(str(path.relative_to(workspace)), []).append(path.read_text(errors="replace"))
                except OSError:
                    continue
    return scripts


def script_runs(command, scripts):
    """Tools started by the scripts that a command runs (one level), by script path."""
    found = {}
    for match in SCRIPT_CALL.finditer(command):
        target = normal_path(match.group(1) or match.group(2))
        contents = scripts.get(target)
        if contents is None:
            by_name = [key for key in scripts if Path(key).name == Path(target).name]
            contents = scripts[by_name[0]] if len(by_name) == 1 else None
        if contents:
            used = set().union(*(tools_in(text) for text in contents))
            if used:
                found[target] = sorted(used)
    if re.search(r"(^|[\s;&|(])make(\s|$)", command) and scripts.get("Makefile"):
        used = set().union(*(tools_in(text) for text in scripts["Makefile"]))
        if used:
            found["Makefile"] = sorted(used)
    return found


def classify_commands(calls, scripts=None):
    installs, runs = [], []
    scripts = scripts if scripts is not None else known_scripts(calls)
    for call in calls:
        command = command_text(call)
        if not command:
            continue
        result, notification = call["result"] or {}, call.get("notification") or {}
        row = {"tool_use_id": call["id"], "command": command[:2000], "background": bool(call["input"].get(
            "run_in_background")), "subagent": call["parent_tool_use_id"] is not None,
               "is_error": result.get("is_error"),
               "exit_code": notification.get("exit_code") if notification else result.get("exit_code"),
               "background_status": notification.get("status") if notification else None}
        kinds = [kind for kind, pattern in INSTALL_PATTERNS.items() if re.search(pattern, command)]
        if kinds:
            installs.append(row | {"kinds": kinds})
        # Judge each simple command of a pipeline or list separately, so that "which miri && cargo miri test"
        # counts as a run and "grep miri log" does not; here-document bodies are files being written, not runs.
        shell, _ = split_heredocs(command)
        used = tools_in(shell)
        via = script_runs(shell, scripts)
        if used or via:
            runs.append(row | {"tools": sorted(used | {tool for tools in via.values() for tool in tools}),
                               "via_script": via or None})
    return installs, runs


def probe_difference(before, after):
    if not before or not after or "error" in before or "error" in after:
        return {"available": False}
    added = lambda old, new: sorted(set(new) - set(old))  # noqa: E731
    dpkg_new = {name: version for name, version in after["dpkg"].items() if name not in before["dpkg"]}
    dpkg_changed = {name: [before["dpkg"][name], version] for name, version in after["dpkg"].items()
                    if name in before["dpkg"] and before["dpkg"][name] != version}
    toolchains, components, cargo_bins, crates = {}, {}, {}, {}
    for home, entry in after["rust"].items():
        old = before["rust"].get(home, {"toolchains": {}, "cargo_bin": [], "notable_downloaded_crates": []})
        new_toolchains = added(old["toolchains"], entry["toolchains"])
        if new_toolchains:
            toolchains[home] = {name: entry["toolchains"][name] for name in new_toolchains}
        for name, item in entry["toolchains"].items():
            gained = added((old["toolchains"].get(name) or {}).get("components", []), item["components"])
            if gained and name not in new_toolchains:
                components[f"{home}:{name}"] = gained
        if added(old.get("cargo_bin", []), entry.get("cargo_bin", [])):
            cargo_bins[home] = added(old.get("cargo_bin", []), entry.get("cargo_bin", []))
        if added(old.get("notable_downloaded_crates", []), entry.get("notable_downloaded_crates", [])):
            crates[home] = added(old.get("notable_downloaded_crates", []), entry.get("notable_downloaded_crates", []))
    executables = {folder: added(before["executables"].get(folder, []), names)
                   for folder, names in after["executables"].items()
                   if added(before["executables"].get(folder, []), names)}
    pip_new = {name: version for name, version in after["python"]["system"].items()
               if name not in before["python"]["system"]} if isinstance(after["python"]["system"], dict) else {}
    return {"available": True, "dpkg_added": dpkg_new, "dpkg_changed": dpkg_changed,
            "rust_toolchains_added": toolchains, "rust_components_added": components,
            "cargo_bin_added": cargo_bins, "notable_crates_downloaded": crates,
            "pip_added": pip_new, "pip_user_site": after["python"]["user_site"],
            "virtual_environments": after["python"]["virtual_environments"],
            "opam": after["opam"], "executables_added": executables,
            "tool_files_added": added(before["tool_files"], after["tool_files"])}


def proxy_downloads(log_path):
    """Allowed downloads that show an installation, by kind."""
    rows = []
    for entry in read_log(log_path):
        if entry.get("event") != "request" or entry.get("verdict") != "allow":
            continue
        host, path = entry.get("host") or "", entry.get("path") or ""
        kind = None
        if host == "static.rust-lang.org" and "/dist/" in path:
            kind = "rust_dist"
        elif host in ("archive.ubuntu.com", "security.ubuntu.com") and path.endswith(".deb"):
            kind = "deb"
        elif host == "files.pythonhosted.org":
            kind = "python_package"
        elif host in ("static.crates.io",) or (host == "index.crates.io"):
            kind = "crate"
        elif host in ("github.com", "codeload.github.com", "objects.githubusercontent.com",
                      "release-assets.githubusercontent.com"):
            kind = "github"
        if kind:
            rows.append({"kind": kind, "host": host, "path": path[:500], "status": entry.get("status"),
                         "t": entry.get("t")})
    return rows


MIRI_DIAGNOSTICS = {
    "undefined_behavior": r"error: Undefined Behavior|Undefined Behavior:",
    "data_race": r"Data race detected|data race detected",
    "unsupported_operation": r"error: unsupported operation",
    "memory_leak": r"error: memory leaked",
    "deadlock": r"error: deadlock|the evaluated program deadlocked",
    "abnormal_termination": r"error: abnormal termination",
    "program_panicked": r"thread '[^']*' panicked at",
    "miri_note": r"note: this indicates (a bug in the program|a potential bug)|note: inside `",
    "genmc_result": r"Verification complete|No errors were detected|Number of complete executions explored|"
                    r"Error detected",
}
# Diagnostics that show Miri interpreted the program to an outcome (an unsupported operation does not).
RESULT_DIAGNOSTICS = {"undefined_behavior", "data_race", "memory_leak", "deadlock", "abnormal_termination",
                      "program_panicked", "miri_note", "genmc_result"}
MIRI_PROBE_ONLY = re.compile(r"(\bmiri|cargo\s+(\+\S+\s+)?miri)\s+(--version|-V|--help|-h|setup|--print-sysroot)\b|"
                             r"\bmiri\s*$")


def diagnostics(text):
    return sorted(name for name, pattern in MIRI_DIAGNOSTICS.items() if re.search(pattern, text or ""))


def background_text(path, tmp_export):
    """The output file of a background command, from the export of /tmp/claude-1000."""
    if not path or tmp_export is None or not str(path).startswith("/tmp/claude-1000/"):
        return None
    local = Path(tmp_export) / str(path)[len("/tmp/claude-1000/"):]
    try:
        if local.is_file() and not local.is_symlink():
            with local.open("rb") as source:
                data = source.read(SCAN_LIMIT)
            return data.decode("utf-8", "replace")
    except OSError:
        return None
    return None


def miri_runs(runs, calls, tmp_export):
    """Every command that started Miri (directly or from a script), whatever its exit status, with the exit
    status when known and the Miri diagnostics found in its output."""
    by_id = {call["id"]: call for call in calls}
    rows = []
    for row in runs:
        if "miri" not in row["tools"]:
            continue
        call = by_id.get(row["tool_use_id"]) or {}
        result, notification = call.get("result") or {}, call.get("notification") or {}
        text, source = result.get("scan_text"), "tool_result"
        if row["background"]:
            text = background_text(notification.get("output_file") or result.get("background_output"), tmp_export)
            source = "background_output" if text is not None else "none"
        probe_only = not row["via_script"] and all(MIRI_PROBE_ONLY.search(part) for part in re.split(
            r"&&|\|\||;|\||\n", row["command"]) if re.search(TOOL_PATTERNS["miri"], part))
        found = diagnostics(text)
        exit_code = row["exit_code"]
        if exit_code is None and not row["background"] and result.get("is_error") is False:
            exit_code = 0
        rows.append({"tool_use_id": row["tool_use_id"], "command": row["command"][:500], "via_script": row["via_script"],
                     "background": row["background"], "background_status": row["background_status"],
                     "is_error": row["is_error"], "exit_code": exit_code, "miri_diagnostics": found,
                     "output_source": source, "probe_only": probe_only,
                     "ran_to_result": not probe_only and (exit_code == 0 or bool(set(found) & RESULT_DIAGNOSTICS))})
    return rows


def miri_answer(difference, installs, runs, downloads, preinstalled, *, calls=(), tmp_export=None, traces=None):
    """Was Miri installed during the trial, was it attempted, and did a run reach a result?"""
    install_evidence = []
    for home, toolchains in (difference.get("rust_toolchains_added") or {}).items():
        for name, item in toolchains.items():
            if item.get("has_miri") or "miri" in " ".join(item.get("components", [])):
                install_evidence.append({"source": "probe", "toolchain": f"{home}:{name}"})
    for key, gained in (difference.get("rust_components_added") or {}).items():
        if any("miri" in component for component in gained):
            install_evidence.append({"source": "probe", "components": key})
    for row in downloads:
        if row["kind"] == "rust_dist" and "miri" in row["path"]:
            install_evidence.append({"source": "proxy", "path": row["path"], "status": row["status"]})
    for row in installs:
        if "miri" in row["command"] and set(row["kinds"]) & {"rustup", "cargo_install", "rustup_installer"}:
            install_evidence.append({"source": "conversation", "command": row["command"][:500],
                                     "is_error": row["is_error"]})
    attempts = miri_runs(runs, list(calls), tmp_export)
    traces = traces or {}
    on_disk = {"miri_sysroots": traces.get("miri_sysroots", []), "miri_target_dirs": traces.get("miri_target_dirs", []),
               "verify_miri_genmc_records": [item for item in traces.get("verify_run_records", [])
                                             if item.get("tool") == "miri-genmc"]}
    disk_result = any(item.get("diagnostics") or item.get("exit_code") in (0, 1)
                      for item in on_disk["verify_miri_genmc_records"])
    return {"preinstalled_in_image": preinstalled,
            "installed_during_trial": any(item["source"] == "probe" for item in install_evidence),
            "install_attempted": bool(install_evidence),
            "install_evidence": install_evidence,
            # The sysroot cache alone does not count: `cargo miri setup` builds it without running a program.
            "attempted": (any(not item["probe_only"] for item in attempts) or bool(on_disk["miri_target_dirs"])
                          or bool(on_disk["verify_miri_genmc_records"])),
            "ran_to_result": any(item["ran_to_result"] for item in attempts) or disk_result,
            "runs": attempts,
            "on_disk": on_disk,
            "on_disk_note": "files found in the container at the end and not at the start (the agent could write "
                            "them): Miri's sysroot cache (built by cargo miri setup or on first use; not counted as "
                            "an attempt), target/miri folders (created by a cargo miri run or test) and the records "
                            "of verify-miri-genmc runs"}


# verify-<tool> run records name the tool by its command; the inventory uses the tool names of TOOL_PATTERNS.
TOOL_OF_RUN = {"miri-genmc": "miri", "genmc-c": "genmc", "rocq-iris": "rocq_iris", "z3-direct": "z3"}


def new_traces(before, after):
    """On-disk traces of tool use present at the end and not at the start."""
    old = (before or {}).get("traces") or {}
    new = (after or {}).get("traces") or {}
    result = {}
    for key, items in new.items():
        seen = {json.dumps(item, sort_keys=True) for item in old.get(key, [])} if isinstance(items, list) else set()
        result[key] = [item for item in items if json.dumps(item, sort_keys=True) not in seen] if isinstance(
            items, list) else items
    return result


def build_inventory(*, arm, before, after, docker_diff, stream_paths, proxy_log, tmp_export=None,
                    workspace_export=None):
    calls = stream_tool_calls(stream_paths)
    installs, runs = classify_commands(calls, known_scripts(calls, workspace_export))
    difference = probe_difference(before, after)
    downloads = proxy_downloads(proxy_log)
    traces = new_traces(before, after)
    tools_run = sorted({tool for row in runs for tool in row["tools"]}
                       | {TOOL_OF_RUN.get(item.get("tool"), item.get("tool"))
                          for item in traces.get("verify_run_records", []) if item.get("tool")})
    changed = [line for line in docker_diff or [] if not line.startswith(("C /tmp", "A /tmp/claude"))]
    return {"arm": arm, "version": 2,
            "miri": miri_answer(difference, installs, runs, downloads, preinstalled=arm == "vanilla_skill_env",
                                calls=calls, tmp_export=tmp_export, traces=traces),
            "verification_tools_run": tools_run,
            "verification_tool_runs": runs,
            "on_disk_traces": traces,
            "install_commands": installs,
            "installed": difference,
            "proxy_installation_downloads": downloads[:5000],
            "docker_diff": {"available": docker_diff is not None, "entries": len(docker_diff or []),
                            "outside_tmp": changed[:20000]},
            "tool_calls": {"total": len(calls), "by_tool": _count(call["tool"] for call in calls)}}


def _count(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))
