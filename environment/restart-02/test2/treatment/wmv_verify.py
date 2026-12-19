#!/usr/bin/python3 -I
"""Run one verification tool the way the study's fixed invocation runs it.

Usage: verify-<tool> <file> <model> <bound> [--out DIR]

<tool> is loom, miri-genmc, genmc-c, dartagnan, herd7, rocq-iris, spin or z3-direct. The file is the
model, harness, proof or constraints; <model> is one of the tool's modes; <bound> is a positive integer.
The run's outputs go to DIR (default: ./runs/<tool>-<UTC time>-<pid>): output.log (everything the tool
printed), record.json (command, exit status, time, peak memory) and the tool's own output files. The output
is also printed here.

Exit status: the tool's exit status; 128+N if the tool ended by signal N. record.json's exit_code is always
the same number, and its signal field names the signal, if any. Stopping this command (SIGTERM, SIGHUP or
SIGINT) stops the tool and everything it started, and the record is still written; so it is if this command
is killed outright (SIGKILL), within a few seconds.
"""

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time

RECIPES = Path("/opt/wmv/tools/recipes.json")
NAME_TOKEN = "/work/WMVNAME"
BOUND_TOKEN = "918273645"
SAFE_PATH = re.compile(r"[A-Za-z0-9_./+-]+")
STOP_SIGNALS = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)
GRACE_SECONDS = 10


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def write_record(run, record):
    temporary = run / ".record.json.tmp"
    temporary.write_text(json.dumps(record, indent=1) + "\n")
    os.replace(temporary, run / "record.json")


def group_alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def stop_group(group, first=signal.SIGTERM, grace=GRACE_SECONDS):
    """Send first to the tool's process group, then SIGKILL whatever is left after the grace period."""
    try:
        os.killpg(group, first)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline and group_alive(group):
        time.sleep(0.1)
    try:
        os.killpg(group, signal.SIGKILL)
    except ProcessLookupError:
        pass


def status_of(returncode):
    """(exit status, signal name): a tool ended by signal N exits 128+N, as a shell reports it."""
    if returncode < 0:
        return 128 - returncode, signal.Signals(-returncode).name
    return returncode, None


def process_alive(pid):
    try:
        with open(f"/proc/{pid}/stat") as source:
            return source.read().rsplit(")", 1)[1].split()[0] not in ("Z", "X")
    except (FileNotFoundError, IndexError):
        return False


def watchdog(wrapper, group, run):
    """A separate process (own session) that outlives a killed command: it stops the tool's process group and
    completes the record if the command dies before it has written its exit status."""
    for number in STOP_SIGNALS:
        signal.signal(number, signal.SIG_IGN)
    # Detach from the command (double fork), so that a kill of the command's whole process tree spares it.
    if os.fork():
        os._exit(0)
    run = Path(run)
    while process_alive(wrapper):
        time.sleep(0.5)
    record = json.loads((run / "record.json").read_text())
    if "exit_code" in record:
        return
    left = group_alive(group)
    stop_group(group)
    ended = utc()
    try:
        elapsed = (datetime.strptime(ended, "%Y-%m-%dT%H:%M:%SZ")
                   - datetime.strptime(record["started_at_utc"], "%Y-%m-%dT%H:%M:%SZ")).total_seconds()
    except (KeyError, ValueError):
        elapsed = None
    output = run / "output"
    # The command's own measurements died with it: elapsed seconds come from the start and end times (whole
    # seconds); peak memory and CPU seconds of the tool cannot be read by this process and are null.
    record.update(ended_at_utc=ended, exit_code=128 + signal.SIGKILL, signal="SIGKILL", stop_signal_received=None,
                  command_killed=True, leftover_processes_stopped=left, elapsed_seconds=elapsed,
                  peak_rss_bytes=None, cpu_seconds=None,
                  outputs=sorted(str(path.relative_to(run)) for path in output.rglob("*") if path.is_file())
                  if output.is_dir() else [],
                  stopped="the command was killed; the watchdog stopped the tool's processes" if left
                  else "the command was killed; the tool had already ended")
    write_record(run, record)


def fail(message, code=2):
    print(f"{Path(sys.argv[0]).name}: {message}", file=sys.stderr)
    sys.exit(code)


def digest(path):
    with open(path, "rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def substitute(value, replacements):
    """Replace the recipe's fixed paths in two passes, so that an inserted path is never rewritten again."""
    for index, (old, _) in enumerate(replacements):
        value = value.replace(old, f"\0{index}\0")
    for index, (_, new) in enumerate(replacements):
        value = value.replace(f"\0{index}\0", new)
    return value


def main():
    if sys.argv[1:2] == ["--wmv-watchdog"]:
        watchdog(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
        return
    tool = Path(sys.argv[0]).name.removeprefix("verify-")
    recipes = json.loads(RECIPES.read_text())
    if tool not in recipes:
        fail(f"unknown tool {tool!r}; use one of {', '.join(sorted(recipes))}")
    arguments = sys.argv[1:]
    out = None
    if "--out" in arguments:
        index = arguments.index("--out")
        if index + 1 >= len(arguments):
            fail("--out needs a directory")
        out = arguments[index + 1]
        del arguments[index:index + 2]
    if len(arguments) != 3 or arguments[0] in ("-h", "--help"):
        print(__doc__.strip().replace("<tool>", tool, 1))
        modes = recipes[tool]["models"]
        print(f"\nModes of {tool}: " + "; ".join(f"{model} ({', '.join(spec['suffixes'])})"
                                                for model, spec in modes.items()))
        sys.exit(0 if arguments[:1] in (["-h"], ["--help"]) else 2)
    name, model, bound = arguments
    modes = recipes[tool]["models"]
    if model not in modes:
        fail(f"model must be one of {', '.join(modes)}")
    spec = modes[model]
    if not re.fullmatch(r"[1-9][0-9]{0,8}", bound):
        fail("bound must be a positive integer of at most nine digits")
    source = Path(name).resolve()
    if not source.is_file():
        fail(f"{name} is not a file")
    if source.suffix not in spec["suffixes"]:
        fail(f"{model} takes a {' or '.join(spec['suffixes'])} file")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    run = Path(out).resolve() if out else Path.cwd() / "runs" / f"{tool}-{stamp}-{os.getpid()}"
    if not SAFE_PATH.fullmatch(str(run)) or not SAFE_PATH.fullmatch(str(source)):
        fail("the input path and the output folder may contain only letters, digits and _ . / + -")
    run.mkdir(parents=True, exist_ok=False)
    output = run / "output"
    output.mkdir()
    copy = run / "input" / source.name
    copy.parent.mkdir()
    shutil.copyfile(source, copy)
    replacements = [(NAME_TOKEN + source.suffix, str(source)), (BOUND_TOKEN, bound),
                    ("/input/source", "/work/source"), ("/model/driver.rs", str(run / "driver.rs")),
                    ("/output", str(output))]
    if any(f"\0{index}\0" in str(source) for index in range(len(replacements))):
        fail("the input path contains a NUL character")
    if spec.get("loom_driver"):
        driver = spec["loom_driver"].replace("mod model;", f'#[path = "{source}"]\nmod model;')
        (run / "driver.rs").write_text(driver)
    argv = [substitute(part, replacements) for part in spec["argv"]]
    environment = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8"}
    environment.update({key: substitute(value, replacements) for key, value in spec["env"].items()})
    record = {"tool": tool, "model": model, "bound": int(bound), "input": str(source),
              "input_sha256": digest(source), "argv": argv, "environment": environment, "cwd": str(output),
              "started_at_utc": utc()}
    write_record(run, record)
    print(f"{Path(sys.argv[0]).name}: run folder {run}", flush=True)
    started = time.monotonic()
    received = []

    with open(run / "output.log", "wb") as log:
        # The tool gets its own process group, so that it and everything it starts can be stopped together.
        process = subprocess.Popen(argv, cwd=output, env=environment, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, process_group=0)
        group = process.pid
        guard = subprocess.Popen([sys.executable, "-I", str(Path(__file__).resolve()), "--wmv-watchdog",
                                  str(os.getpid()), str(group), str(run)], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        guard.wait()  # the first process of the watchdog exits at once; the detached one keeps watching

        def on_signal(number, frame):
            if not received:
                received.append(signal.Signals(number).name)
                threading.Thread(target=stop_group, args=(group, number), daemon=True).start()
        for number in STOP_SIGNALS:
            signal.signal(number, on_signal)
        echo = True
        for chunk in iter(lambda: process.stdout.read1(65536), b""):
            log.write(chunk)
            log.flush()
            if echo:
                try:
                    sys.stdout.buffer.write(chunk)
                    sys.stdout.buffer.flush()
                except OSError:  # the reader went away (a closed pipe); the log still gets everything
                    echo = False
        returncode = process.wait()
    # Nothing that the tool started may outlive the run (it would keep using the shared memory).
    left = group_alive(group)
    if left:
        stop_group(group, signal.SIGKILL, grace=2)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    code, ended_by = status_of(returncode)
    record.update(ended_at_utc=utc(), exit_code=code, signal=ended_by, stop_signal_received=received[0] if received
                  else None, leftover_processes_stopped=left,
                  elapsed_seconds=round(time.monotonic() - started, 3), peak_rss_bytes=usage.ru_maxrss * 1024,
                  cpu_seconds=round(usage.ru_utime + usage.ru_stime, 3),
                  outputs=sorted(str(path.relative_to(run)) for path in output.rglob("*") if path.is_file()))
    write_record(run, record)  # the watchdog sees the exit status and ends by itself
    try:
        print(f"{Path(sys.argv[0]).name}: exit status {code}{f' ({ended_by})' if ended_by else ''}; "
              f"log {run / 'output.log'}; record {run / 'record.json'}", flush=True)
    except OSError:
        pass
    sys.exit(code)


if __name__ == "__main__":
    main()
