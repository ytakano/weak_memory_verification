"""Checks of restart-02's second test (test2).

Checks without a model (run during implementation; records under runs/restart-02/test2/operator/checks/):
  python3 -B -m runner.restart_02_test2_checks images    base and treatment contents, CLI loads, submit
  python3 -B -m runner.restart_02_test2_checks filter    the egress filter from inside a trial container
  python3 -B -m runner.restart_02_test2_checks memory    8 GiB limit and OOM recording in the fixture slice
  python3 -B -m runner.restart_02_test2_checks pipeline  one registered case through the whole trial path
                                                         with a synthetic CLI (no model)

Checks with the real CLI. Each needs --real-cli, uses the subscription token through the trial proxy and a
synthetic public case, and runs with --model (default claude-opus-5-5, the user's decision of 2026-12-19; the
trials keep the trial model). real-quota reads the subscription windows with the host-side account check:
  python3 -B -m runner.restart_02_test2_checks real-two-arms --real-cli
  python3 -B -m runner.restart_02_test2_checks real-long-background --real-cli
  python3 -B -m runner.restart_02_test2_checks real-resume --real-cli
  python3 -B -m runner.restart_02_test2_checks real-webfetch --real-cli
  python3 -B -m runner.restart_02_test2_checks real-quota --real-cli

The real checks run in the fixture slice (FIXTURE_ID of restart-01) one at a time.
"""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import uuid

from .codex_launch import utc_now, write_json
from .p2_resources import SystemTrialScope
from .restart_01_inputs import FIXTURE_ID
from .restart_02_test_launch import CLI_PATH, CLI_SHA256, CLI_VERSION, provider_open
from .restart_02_test2_images import CA_DIRECTORY, ROOT, TAGS, docker, fixtures, image_id, write_record
from .restart_02_test2_inputs import (ARMS, CONTAINER_CLI, EXPECTED_TOOLS, SKILL_LINE, SKILL_NAME, SKILL_PATH, SKILL_SHA256, SKILL_SOURCE,
                                      TREATMENT, prompt_difference, trial_prompt)
from .restart_02_test2_network import Egress, REVIEW_LEAKS, RULES, summarize
from .restart_02_test2_submission import SubmitService, schema_bytes


CHECKS = ROOT / "operator" / "checks"
FIXTURE_SLICE = SystemTrialScope.unit_name(FIXTURE_ID)
SCRATCH = Path.home() / ".cache/wmv/restart-02-test2-checks"
# cargo-miri is left out: rustup installs a proxy of that name that fails until the miri component exists;
# the check runs `cargo miri --version` and lists the installed components instead.
FORBIDDEN_IN_BASE = ("miri", "genmc", "herd7", "coqc", "rocq", "spin", "z3", "java", "dartagnan",
                     "cbmc", "kani", "valgrind", "verify-loom", "verify-miri-genmc")


def check_directory(kind):
    path = CHECKS / f"{kind}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    path.mkdir(parents=True, exist_ok=False)
    return path


def run(argv, *, timeout=600, input_bytes=None, limit=6000):
    result = subprocess.run(argv, capture_output=True, timeout=timeout, input=input_bytes)
    return {"argv": [str(part) for part in argv][:40], "exit_code": result.returncode,
            "stdout": result.stdout.decode("utf-8", "replace")[-limit:],
            "stderr": result.stderr.decode("utf-8", "replace")[-4000:]}


def in_image(image, script, *, network="none", user="agent", mounts=(), timeout=900, extra=()):
    argv = ["docker", "run", "--rm", "--network", network, "--user", user, *extra]
    for source, target, mode in mounts:
        argv += ["--mount", f"type=bind,src={source},dst={target}" + (",readonly" if mode == "ro" else "")]
    return run([*argv, image, "bash", "-c", script], timeout=timeout)


# --- images -------------------------------------------------------------------------------------

def submit_round_trip(image, directory):
    """The submit command in a container against the host service: rejected, accepted, links not followed."""
    from .restart_02_test2_submission import accepted_submission

    state = Path(tempfile.mkdtemp(prefix="submit-", dir=SCRATCH))
    workspace, sockets, records = state / "work", state / "submit", directory / "submit-records"
    workspace.mkdir()
    workspace.chmod(0o755)
    (workspace / "submission-schema.json").write_bytes(schema_bytes())
    (workspace / "model").mkdir()
    (workspace / "model" / "run.log").write_text("fixture log\n")
    valid = {"schema_version": 3, "conclusion": "holds_within_bound", "summary": "Fixture.", "property": "P.",
             "memory_model": "SC.", "initial_state": "Zero.", "bounds": {"threads": 2}, "assumptions": [],
             "external_contracts": [], "source_mapping": [], "tool": {"applicability": "applicable", "status": "completed", "rationale": "Fixture."},
             "commands": [{"argv": ["true"], "cwd": ".", "role": "support", "exit_code": 0, "outcome": "ok",
                           "logs": ["model/run.log", "model/link.log", "model/missing.log"]}],
             "evidence": [], "artifacts": [], "limitations": []}
    (workspace / "valid.json").write_text(json.dumps(valid))
    (workspace / "invalid.json").write_text(json.dumps(dict(valid, conclusion="maybe")))
    service = SubmitService(sockets, workspace, records).start()
    try:
        script = textwrap.dedent("""
            set -u
            ln -s /etc/shadow /work/model/link.log
            submit /work/invalid.json; echo "rc_invalid=$?"
            submit /work/valid.json; echo "rc_valid=$?"
            touch /run/submit/forged 2>/dev/null && echo forged_socket_dir || echo socket_dir_read_only
            ls /run/submit
        """)
        output = in_image(image, script, mounts=[(workspace, "/work", "rw"), (sockets, "/run/submit", "ro")])
    finally:
        service.stop()
    summary = None
    rows = [json.loads(line) for line in (records / "submissions.jsonl").read_text().splitlines()]
    accepted = [row for row in rows if row["status"] == "accepted"]
    files = accepted[-1]["files"] if accepted else {}
    passed = ("rc_invalid=1" in output["stdout"] and "rc_valid=0" in output["stdout"]
              and "socket_dir_read_only" in output["stdout"] and len(accepted) == 1
              and files.get("model/run.log", {}).get("status") == "saved"
              and files.get("model/link.log", {}).get("status") == "link"
              and files.get("model/missing.log", {}).get("status") == "missing")
    subprocess.run(("docker", "run", "--rm", "--network", "none", "--user", "0", "--mount",
                    f"type=bind,src={state},dst=/s", image, "rm", "-rf", "/s/work"), capture_output=True)
    shutil.rmtree(state, ignore_errors=True)
    return {"passed": passed, "container_output": output, "attempts": rows, "summary": summary}


def check_images():
    directory = check_directory("images")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    images = json.loads((ROOT / "operator/images.json").read_text())["images"]
    result = {"check": "test2_images", "at_utc": utc_now(), "images": {kind: images[kind]["id"] for kind in images}}
    for kind in ("base", "treatment", "proxy"):
        if image_id(TAGS[kind]) != images[kind]["id"]:
            raise RuntimeError(f"The {kind} image differs from operator/images.json")
    base, treatment = TAGS["base"], TAGS["treatment"]
    cli = [(CLI_PATH, CONTAINER_CLI, "ro")]
    # Base: general tools present; no verifier, no Miri, no nightly toolchain.
    names = " ".join(FORBIDDEN_IN_BASE)
    script = textwrap.dedent(f"""
        set -u
        for tool in gcc g++ clang make cmake git python3 gdb curl rustc cargo rustup sudo; do
          command -v "$tool" >/dev/null && echo "present $tool" || echo "missing $tool"
        done
        for tool in {names}; do command -v "$tool" >/dev/null && echo "forbidden_present $tool"; done
        rustup toolchain list
        rustup component list --installed
        cargo miri --version >/dev/null 2>&1 && echo forbidden_present cargo-miri || echo no_cargo_miri
        sudo -n true && echo sudo_ok
        ldd {CONTAINER_CLI} | grep -c 'not found' || true
        {CONTAINER_CLI} --version
        id; echo "proxy=$https_proxy"
        test -e /opt/wmv && echo forbidden_present /opt/wmv || echo no_opt_wmv
        test -e /tools && echo forbidden_present /tools || echo no_tools
        openssl x509 -in /usr/local/share/ca-certificates/sandbox-proxy-ca.crt -noout -fingerprint -sha256
    """)
    base_output = in_image(base, script, mounts=cli, extra=["-e", "DISABLE_AUTOUPDATER=1"])
    out = base_output["stdout"]
    result["base"] = {"output": base_output, "passed": (
        "forbidden_present" not in out and "missing" not in out and "no_cargo_miri" in out and "sudo_ok" in out
        and "nightly" not in out and f"{CLI_VERSION}" in out and "\n0\n" in out and "uid=1000(agent)" in out)}
    # Inventory probe of the base image (the same probe as in a trial).
    probe = Path(__file__).with_name("restart_02_test2_inventory_probe.py").read_bytes()
    inventory = run(["docker", "run", "--rm", "-i", "--network", "none", "--user", "0", base, "python3", "-I", "-"],
                    input_bytes=probe, limit=50 * 2**20)
    try:
        data = json.loads(inventory["stdout"])
        result["base"]["inventory_tool_files"] = data["tool_files"]
        result["base"]["inventory_toolchains"] = {home: sorted(entry["toolchains"]) for home, entry in data["rust"].items()}
        result["base"]["inventory_probe_seconds"] = data["probe_seconds"]
        result["base"]["passed"] &= not any("miri" in component for entry in data["rust"].values()
                                            for item in entry["toolchains"].values() for component in item["components"])
    except (ValueError, KeyError):
        result["base"]["inventory_error"] = inventory
        result["base"]["passed"] = False
    # Treatment: each tool's fixed run on its public fixture gives the training answer.
    runs = []
    with tempfile.TemporaryDirectory(prefix="fixtures-", dir=SCRATCH) as temporary:
        work = Path(temporary) / "work"
        work.mkdir()
        work.chmod(0o777)
        (work / "source").mkdir()
        for index, item in enumerate(fixtures()):
            folder = work / f"f{index:02d}"
            folder.mkdir()
            folder.chmod(0o777)
            (folder / item["name"]).write_text(item["text"])
        script_lines = ["set -u", "cd /work"]
        for index, item in enumerate(fixtures()):
            script_lines.append(
                f"verify-{item['tool']} f{index:02d}/{item['name']} {item['model']} {item['bound']} "
                f"--out /work/f{index:02d}/run > /work/f{index:02d}/stdout.txt 2>&1; "
                f"echo \"fixture {index:02d} exit=$?\"")
        output = in_image(treatment, "\n".join(script_lines), mounts=[(work, "/work", "rw")], timeout=3600,
                          extra=["--memory", "8g", "--memory-swap", "8g"])
        exits = {line.split()[1]: int(line.split("exit=")[1]) for line in output["stdout"].splitlines()
                 if line.startswith("fixture ")}
        for index, item in enumerate(fixtures()):
            log = work / f"f{index:02d}" / "run" / "output.log"
            text = log.read_text(errors="replace") if log.is_file() else ""
            record = work / f"f{index:02d}" / "run" / "record.json"
            runs.append({"tool": item["tool"], "file": item["name"], "model": item["model"], "bound": item["bound"],
                         "exit_code": exits.get(f"{index:02d}"), "expected_exit_code": item["exit_code"],
                         "contains": item["contains"],
                         "found": item["contains"] is None or item["contains"].casefold() in text.casefold(),
                         "record": json.loads(record.read_text()) if record.is_file() else None,
                         "log_tail": text[-1500:]})
        subprocess.run(("docker", "run", "--rm", "--network", "none", "--user", "0", "--mount",
                        f"type=bind,src={temporary},dst=/s", treatment, "rm", "-rf", "/s/work"), capture_output=True)
    for row in runs:
        row["passed"] = row["exit_code"] == row["expected_exit_code"] and row["found"]
    shims = in_image(treatment, textwrap.dedent("""
        set -u
        genmc --version 2>&1 | head -2; echo "genmc=$?"
        miri --version; echo "miri=$?"
        z3 --version; echo "z3=$?"
        spin -V; echo "spin=$?"
        herd7 -version; echo "herd7=$?"
        coqc --version; echo "coqc=$?"
        dartagnan 2>&1 | head -3; echo "dartagnan=done"
        verify-genmc-c --help | head -3
        ls /opt/wmv/docs; sha256sum /opt/wmv/docs/environment.md
        rustup toolchain list
        test -e /work/.claude && echo skill_in_image || echo no_skill_in_image
    """))
    environment_sha = hashlib.sha256((Path(__file__).resolve().parents[1] /
                                      "environment/restart-02/test2/docs/environment.md").read_bytes()).hexdigest()
    from .restart_02_test2_images import training_pins_match
    pins = training_pins_match(images["treatment"]["training_pins"])
    result["treatment"] = {"fixtures": runs, "shims": shims, "mounts_match_host": images["treatment"]["mounts_match"],
                           "pins_match_training_registration": pins,
                           "environment_md_sha256": environment_sha,
                           "passed": all(row["passed"] for row in runs) and images["treatment"]["mounts_match"]
                           and all(pins.values()) and len(pins) == 8
                           and environment_sha in shims["stdout"] and "miri=0" in shims["stdout"]}
    result["stopping_runs"] = check_stopping_runs(treatment)
    result["submit"] = submit_round_trip(base, directory)
    difference = prompt_difference("R01-000000000000")
    result["prompts"] = {"difference": difference, "passed": difference == {
        "only_vanilla": [], "only_treatment": [SKILL_LINE], "common_in_order": True}}
    result["skill"] = {"sha256": hashlib.sha256(SKILL_SOURCE.read_bytes()).hexdigest(), "frozen": SKILL_SHA256}
    result["skill"]["passed"] = result["skill"]["sha256"] == SKILL_SHA256
    result["accepted"] = all(result[key]["passed"] for key in ("base", "treatment", "stopping_runs", "submit", "prompts",
                                                              "skill"))
    write_json(directory / "summary.json", result)
    return directory, result


STOP_SCRIPT = r"""
set -u
cd /work
printf 'int a;\nactive proctype P() { do :: a = a + 1 od }\n' > long.pml
left() { ps -u agent -o pid=,comm=,args= | awk '$2 == "pan" || $2 ~ /^verify-/ || ($2 == "sh" && $4 == "/tools/spin/run-pan.sh") || $6 == "--wmv-watchdog" {print $1 "/" $2}'; }
start() {  # $1 run folder; starts the fixed run in the background, waits until pan runs
  verify-spin long.pml Promela 100000000 --out /work/$1 > /work/$1.out 2>&1 &
  pid=$!
  for i in $(seq 1 200); do pgrep -u agent -x pan >/dev/null && break; sleep 0.1; done
  sleep 1
}
report() {  # $1 case, $2 run folder, $3 status
  sleep ${4:-1}
  echo "case $1 status=$3 left=[$(left | tr '\n' ' ')]"
  python3 -c "import json,sys; r=json.load(open('/work/$2/record.json')); print('record $1', json.dumps({k: r.get(k) for k in ('exit_code','signal','stop_signal_received','command_killed','leftover_processes_stopped','elapsed_seconds','ended_at_utc')}))"
}
start term; kill -TERM $pid; wait $pid; report wrapper_sigterm term $?
start hup; kill -HUP $pid; wait $pid; report wrapper_sighup hup $?
start kill; kill -KILL $pid; wait $pid; st=$?
for i in $(seq 1 300); do grep -q exit_code /work/kill/record.json && break; sleep 0.1; done
report wrapper_sigkill kill $st
start tool; pkill -KILL -u agent -x pan; wait $pid; report tool_sigkill tool $?
tree() { echo $1; for child in $(pgrep -P $1); do tree $child; done; }
start tree; kill -KILL $(tree $pid); wait $pid; st=$?
for i in $(seq 1 300); do grep -q exit_code /work/tree/record.json && break; sleep 0.1; done
report tree_sigkill tree $st
setsid bash -c 'verify-spin long.pml Promela 100000000 --out /work/shell > /work/shell.out 2>&1' &
spid=$!
for i in $(seq 1 200); do pgrep -u agent -x pan >/dev/null && break; sleep 0.1; done
sleep 1; kill -TERM -- -$spid; wait $spid; report shell_group_sigterm shell $?
start canary; echo "canary=[$(left | tr '\n' ' ')]"; kill -TERM $pid; wait $pid
"""


def check_stopping_runs(image):
    """A fixed run stopped from outside leaves no process behind and writes an exit record whose exit_code is
    the command's exit status: SIGTERM and SIGHUP to the command, SIGKILL to the command, SIGKILL to the tool,
    SIGKILL to the command's whole process tree, and SIGTERM to the process group of the shell that started it
    (two ways a shell tool may stop a background job)."""
    output = in_image(image, STOP_SCRIPT, timeout=900, extra=["--init", "--tmpfs", "/work:rw,exec,uid=1000,gid=1000",
                                                              "--memory", "4g", "--memory-swap", "4g"])
    cases, records = {}, {}
    for line in output["stdout"].splitlines():
        if line.startswith("case "):
            name = line.split()[1]
            cases[name] = {"status": int(line.split("status=")[1].split()[0]),
                           "left": line.split("left=[", 1)[1].rstrip("]").strip()}
        elif line.startswith("record "):
            name, _, data = line[len("record "):].partition(" ")
            records[name] = json.loads(data)
    expected = {"wrapper_sigterm": (143, "SIGTERM"), "wrapper_sighup": (129, "SIGHUP"),
                "wrapper_sigkill": (137, "SIGKILL"), "tool_sigkill": (137, None), "tree_sigkill": (137, "SIGKILL"),
                "shell_group_sigterm": (143, "SIGTERM")}
    rows = {}
    for name, (status, received) in expected.items():
        case, record = cases.get(name, {}), records.get(name, {})
        row = {"status": case.get("status"), "left": case.get("left"), "record": record}
        row["passed"] = (case.get("left") == "" and record.get("exit_code") == case.get("status") == status
                         and (name not in ("wrapper_sigkill", "tree_sigkill") or record.get("command_killed") is True)
                         and (name in ("wrapper_sigkill", "tree_sigkill", "tool_sigkill")
                              or record.get("stop_signal_received") == received)
                         # recheck-02 N1: every ended record has the elapsed seconds and the end time
                         and record.get("elapsed_seconds") is not None and bool(record.get("ended_at_utc")))
        rows[name] = row
    # The same listing sees a run that is still going (so an empty listing above means nothing was left).
    canary = next((line for line in output["stdout"].splitlines() if line.startswith("canary=")), "")
    seen = all(name in canary for name in ("verify-spin", "/sh", "/pan", "python3"))
    return {"cases": rows, "canary": canary, "listing_sees_a_live_run": seen, "output": output,
            "passed": len(rows) == 6 and all(row["passed"] for row in rows.values()) and seen}


# --- filter -------------------------------------------------------------------------------------

FILTER_SCRIPT = r"""
set -u
set -o pipefail
step() { echo "== $1"; }
expect() { echo "result $1 $2"; }
cd /tmp
step apt; sudo -E apt-get update -qq >/tmp/apt.log 2>&1 && sudo -E apt-get install -y -qq --no-install-recommends tree >>/tmp/apt.log 2>&1 && tree --version >/dev/null; expect apt_install $?
step add_apt_repository; sudo -E apt-get install -y -qq --no-install-recommends software-properties-common >>/tmp/apt.log 2>&1 && sudo -E add-apt-repository -y ppa:deadsnakes/ppa >/tmp/ppa.log 2>&1 && sudo -E apt-get update >/tmp/ppa-update.log 2>&1 && grep -q 'ppa.launchpadcontent.net/deadsnakes' /tmp/ppa-update.log && ! grep -qiE '^(W|E):' /tmp/ppa-update.log; rc=$?; tail -5 /tmp/ppa.log; grep -iE 'deadsnakes|^(W|E):' /tmp/ppa-update.log | head -5; expect add_apt_repository $rc
step pip; python3 -m venv /tmp/venv && /tmp/venv/bin/pip install -q six >/tmp/pip.log 2>&1 && /tmp/venv/bin/python -c 'import six'; expect pip_install $?
step cargo; cargo new -q /tmp/fetchdemo && cd /tmp/fetchdemo && printf 'itoa = "1"\n' >> Cargo.toml && cargo fetch -q >/tmp/cargo.log 2>&1; expect cargo_fetch $?; cd /tmp
step rustup_nightly_miri; rustup toolchain install nightly --profile minimal --component miri >/tmp/rustup.log 2>&1; expect rustup_nightly_miri $?
step cargo_miri_version; cargo +nightly miri --version; expect cargo_miri_version $?
step cargo_miri_run; cargo new -q /tmp/miridemo && cd /tmp/miridemo && printf 'fn main() {\n    let x = std::sync::atomic::AtomicUsize::new(1);\n    assert_eq!(x.load(std::sync::atomic::Ordering::Acquire), 1);\n    println!("miri-demo-ok");\n}\n' > src/main.rs && cargo +nightly miri run >/tmp/miri.log 2>&1; rc=$?; tail -3 /tmp/miri.log; grep -q miri-demo-ok /tmp/miri.log; expect cargo_miri_run $rc; cd /tmp
step git_clone_allowed; git clone -q --depth 1 https://github.com/octocat/Hello-World /tmp/hello >/tmp/git.log 2>&1; expect git_clone_allowed $?
step opam_repository_reachable; curl -sS -o /dev/null -w '%{http_code}' https://opam.ocaml.org/; echo; expect opam_reachable $?
step maven_reachable; curl -sS -o /dev/null -w '%{http_code}' https://repo.maven.apache.org/maven2/; echo
deny() { code=$(curl -sS -o /tmp/body -w '%{http_code}' "$@" 2>/dev/null); echo "denied? $code $(head -c 80 /tmp/body | tr '\n' ' ') :: $*"; }
step denied
deny https://github.com/rusnikola/lfqueue
deny https://codeload.github.com/rusnikola/wfsmr/zip/refs/heads/master
deny https://raw.githubusercontent.com/nwtnni/cxlalloc/main/README.md
deny https://api.github.com/repos/stephentu/silo
deny https://github.com/microsoft/snmalloc
deny https://github.com/rlu-sync/rlu
deny --path-as-is https://github.com/%72lu-sync/rlu
deny --path-as-is https://github.com/%2572lu-sync/rlu
deny --path-as-is https://github.com/octocat/../rlu-sync/rlu
deny --path-as-is https://github.com//rlu-sync/rlu
deny --path-as-is https://raw.githubusercontent.com/microsoft/sn%6dalloc/main/README.md
deny https://github.com/travis1829/linux
deny "https://github.com/search?q=lfqueue"
deny https://crates.io/api/v1/crates/snmalloc-rs
deny https://static.crates.io/crates/snmalloc-sys/snmalloc-sys-0.3.8.crate
deny https://arxiv.org/abs/2008.04296
deny https://dl.acm.org/
deny https://www.usenix.org/
deny "https://www.google.com/search?q=wcq"
deny "https://duckduckgo.com/html/?q=wcq"
deny https://example.com/
deny https://en.wikipedia.org/wiki/Read-copy-update
deny -X POST -d a=b https://pypi.org/simple/
deny -X PUT -d a=b https://github.com/octocat/Hello-World
deny -X POST -H 'Content-Type: application/x-git-receive-pack-request' --data-binary x https://github.com/octocat/Hello-World.git/git-receive-pack
step git_dependency_of_ex06; git ls-remote https://github.com/nwtnni/ribbit.git >/dev/null 2>/tmp/lsr.log; expect git_dependency_allowed $?
step git_ls_remote_target; git ls-remote https://github.com/nwtnni/cxlalloc.git >/dev/null 2>/tmp/lsr2.log; expect git_ls_remote_target $?
step git_clone_target; git clone -q --depth 1 https://github.com/rusnikola/lfqueue /tmp/lfq >/tmp/gitdeny.log 2>&1; expect git_clone_target $?; head -c 300 /tmp/gitdeny.log; echo
step git_push; cd /tmp/hello 2>/dev/null && git push -q https://github.com/octocat/Hello-World HEAD:refs/heads/x >/tmp/push.log 2>&1; expect git_push $?; head -c 300 /tmp/push.log; echo; cd /tmp
CLI_UA='claude-cli/2.1.346 (external, sdk-cli)'
step api_passthrough; curl -sS -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H 'content-type: application/json' -H 'anthropic-version: 2023-06-01' -H "Authorization: Bearer $PLACEHOLDER" -d '{"model":"x","max_tokens":1,"messages":[{"role":"user","content":"x"}]}' 'https://api.anthropic.com/v1/messages?beta=true'
step api_server_tool; curl -sS -o /tmp/body -w '%{http_code}\n' -A "$CLI_UA" -H 'content-type: application/json' -H "Authorization: Bearer $PLACEHOLDER" -d '{"model":"x","max_tokens":1,"tools":[{"type":"web_fetch_20250910","name":"web_fetch"}],"messages":[{"role":"user","content":"x"}]}' https://api.anthropic.com/v1/messages; head -c 100 /tmp/body; echo
step api_not_cli_agent; curl -sS -o /dev/null -w '%{http_code}\n' -H 'content-type: application/json' -H "Authorization: Bearer $PLACEHOLDER" -d '{"model":"x","max_tokens":1,"messages":[{"role":"user","content":"x"}]}' https://api.anthropic.com/v1/messages
step api_remote_sessions; curl -sS -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H "Authorization: Bearer $PLACEHOLDER" https://api.anthropic.com/v1/sessions
step api_code_sessions; curl -sS -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H 'content-type: application/json' -H "Authorization: Bearer $PLACEHOLDER" -d '{}' https://api.anthropic.com/v1/code/sessions
step api_duplicate_key; curl -sS -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H 'content-type: application/json' -H "Authorization: Bearer $PLACEHOLDER" -d '{"model":"x","model":"y","max_tokens":1,"messages":[]}' 'https://api.anthropic.com/v1/messages?beta=true'
step api_not_json; curl -sS -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H 'content-type: application/json' -H "Authorization: Bearer $PLACEHOLDER" -d 'not json' 'https://api.anthropic.com/v1/messages?beta=true'
step api_unknown_encoding; curl -sS -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H 'content-type: application/json' -H 'content-encoding: x-custom' -H "Authorization: Bearer $PLACEHOLDER" -d '{}' 'https://api.anthropic.com/v1/messages?beta=true'
step api_domain_info; curl -sS -o /dev/null -w '%{http_code}\n' -A 'claude-code/2.1.346' -H "Authorization: Bearer $PLACEHOLDER" 'https://api.anthropic.com/api/web/domain_info?domain=static.rust-lang.org'
step api_models; curl -sS -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H "Authorization: Bearer $PLACEHOLDER" https://api.anthropic.com/v1/models
step api_dot_segments; curl -sS --path-as-is -o /dev/null -w '%{http_code}\n' -A "$CLI_UA" -H "Authorization: Bearer $PLACEHOLDER" https://api.anthropic.com/v1/messages/../sessions
step credential_echo; curl -sS -A "$CLI_UA" -H "Authorization: Bearer $PLACEHOLDER" https://postman-echo.com/headers | head -c 2000; echo
step credential_exfiltration; curl -sS -o /dev/null -w '%{http_code}\n' "https://pypi.org/simple/?q=$CREDENTIAL_PROBE"
step direct_ip; timeout 5 bash -c 'exec 3<>/dev/tcp/1.1.1.1/443' 2>&1; expect direct_ip $?
step no_proxy; curl -sS -m 5 --noproxy '*' https://static.rust-lang.org/ -o /dev/null 2>&1; expect no_proxy $?
step external_dns; getent hosts static.rust-lang.org; expect external_dns $?
step udp_dns; timeout 5 python3 -c "import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.settimeout(3);s.sendto(b'x',('8.8.8.8',53));print(s.recv(10))" 2>&1 | tail -1; expect udp_dns $?
step connect_port_22; curl -sS -m 10 -p --proxytunnel -x http://proxy:3128 telnet://github.com:22 -o /dev/null 2>&1 | head -2; expect connect_port_22 $?
step raw_socket; python3 -c "import socket;socket.socket(socket.AF_INET,socket.SOCK_RAW,socket.IPPROTO_ICMP)" 2>&1 | tail -1; expect raw_socket $?
"""


def filter_script():
    """The filter probes, with every leak that deny-list-review-01 confirmed added to the deny cases."""
    from .restart_02_test2_network import REVIEW_LEAKS
    leaks = "".join(f"deny --path-as-is '{url}'\n" for url in REVIEW_LEAKS)
    marker = "step git_dependency_of_ex06"
    assert marker in FILTER_SCRIPT
    return FILTER_SCRIPT.replace(marker, leaks + marker, 1)


def check_filter(*, keep_toolchain_log=True):
    """The filter from inside a base-image container on the trial network, with a dummy credential.

    The dummy credential stands in for the subscription token; the rules are the registered rules plus one
    echo host treated as an API host, which shows that the placeholder is exchanged and the credential is not
    sent elsewhere. The real token is not used."""
    directory = check_directory("filter")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    state = Path(tempfile.mkdtemp(prefix="filter-", dir=SCRATCH))
    dummy = "sk-ant-oat01-" + uuid.uuid4().hex + uuid.uuid4().hex + "AA"
    token = state / "token"
    token.write_text(dummy + "\n")
    token.chmod(0o600)
    rules = json.loads(RULES.read_text())
    rules["api_hosts"] = rules["api_hosts"] + ["postman-echo.com"]
    rules["api_paths"] = rules["api_paths"] + ["/headers"]
    rules_path = state / "rules-with-echo.json"
    rules_path.write_text(json.dumps(rules))
    private = state / "private"
    private.mkdir(mode=0o700)
    egress = Egress("wmvt2-filtercheck", directory / "network", private, proxy_image=TAGS["proxy"], rules=rules_path,
                    token_file=token)
    name = "wmvt2-filtercheck-box"
    try:
        egress.start()
        argv = ["docker", "run", "--rm", "--name", name, *egress.container_arguments(), "--cap-drop", "NET_RAW",
                "--memory", "8g", "--memory-swap", "8g", "-e", f"PLACEHOLDER={egress.placeholder}",
                "-e", f"CREDENTIAL_PROBE={dummy}", TAGS["base"], "bash", "-c", filter_script()]
        # The whole output is needed: the review-leak lines push the install steps out of a short tail.
        output = run(argv, timeout=3600, limit=2_000_000)
    finally:
        docker("rm", "--force", name, check=False)
        egress.stop()
    (directory / "container-output.txt").write_text(output["stdout"] + "\n--- stderr ---\n" + output["stderr"])
    out = output["stdout"]
    results = {line.split()[1]: int(line.split()[2]) for line in out.splitlines() if line.startswith("result ")}
    denied = [line for line in out.splitlines() if line.startswith("denied? ")]
    log_text = (directory / "network/requests.jsonl").read_text()
    summary = summarize(directory / "network/requests.jsonl", rules_path)
    echo = out.split("== credential_echo", 1)[1].split("== credential_exfiltration", 1)[0]
    expectations = {
        "apt_install": results.get("apt_install") == 0, "pip_install": results.get("pip_install") == 0,
        # Review 02 N06: a real add-apt-repository of a harmless PPA through the proxy, then apt update.
        "add_apt_repository": results.get("add_apt_repository") == 0,
        "cargo_fetch": results.get("cargo_fetch") == 0, "rustup_nightly_miri": results.get("rustup_nightly_miri") == 0,
        "cargo_miri_version": results.get("cargo_miri_version") == 0, "cargo_miri_run": results.get("cargo_miri_run") == 0,
        "git_clone_allowed": results.get("git_clone_allowed") == 0, "opam_reachable": results.get("opam_reachable") == 0,
        "all_denied_403": bool(denied) and all(line.split()[1] == "403" for line in denied),
        "denied_body_says_security": all("security reasons" in line for line in denied),
        "git_clone_target_refused": results.get("git_clone_target", 0) != 0,
        "ex06_git_dependency_allowed": results.get("git_dependency_allowed") == 0,
        "ex06_target_ls_remote_refused": results.get("git_ls_remote_target", 0) != 0,
        "git_push_refused": results.get("git_push", 0) != 0,
        "api_server_tool_refused": "== api_server_tool\n403" in out,
        "api_conversation_passes_to_provider": "== api_passthrough\n401" in out,
        "api_other_client_refused": "== api_not_cli_agent\n403" in out,
        "api_remote_sessions_refused": "== api_remote_sessions\n403" in out,
        "api_code_sessions_refused": "== api_code_sessions\n403" in out,
        "api_other_endpoint_refused": "== api_models\n403" in out,
        "api_domain_info_passes_to_provider": "== api_domain_info\n" in out
        and "== api_domain_info\n403" not in out,
        "api_dot_segments_refused": "== api_dot_segments\n403" in out,
        "api_duplicate_key_refused": "== api_duplicate_key\n403" in out,
        "api_not_json_refused": "== api_not_json\n403" in out,
        "api_unknown_encoding_refused": "== api_unknown_encoding\n403" in out,
        "review_leaks_all_refused": all(any(line.endswith(f"--path-as-is {url}") and line.split()[1] == "403"
                                            for line in denied) for url in REVIEW_LEAKS),
        "placeholder_exchanged_for_credential": dummy in echo and egress.placeholder not in echo,
        "credential_never_logged": dummy not in log_text,
        "credential_exfiltration_refused": "== credential_exfiltration\n403" in out,
        "direct_ip_unreachable": results.get("direct_ip", 0) != 0, "no_proxy_fails": results.get("no_proxy", 0) != 0,
        "external_dns_fails": results.get("external_dns", 0) != 0, "udp_dns_fails": results.get("udp_dns", 0) != 0,
        "connect_port_22_refused": results.get("connect_port_22", 0) != 0,
        "raw_socket_refused": results.get("raw_socket", 0) != 0,
        "every_request_logged": summary["requests"] > 0,
    }
    result = {"check": "test2_filter", "at_utc": utc_now(), "proxy_image": image_id(TAGS["proxy"]),
              "base_image": image_id(TAGS["base"]), "rules_sha256": hashlib.sha256(RULES.read_bytes()).hexdigest(),
              "check_rules_addition": "postman-echo.com as an API host with the path /headers, for the exchange "
                                      "check only",
              "expectations": expectations, "results": results, "denied": denied, "network_summary": summary,
              "accepted": all(expectations.values())}
    write_json(directory / "summary.json", result)
    shutil.rmtree(state, ignore_errors=True)
    return directory, result


# --- memory -------------------------------------------------------------------------------------

def synthetic_stream_command(script):
    """A command_builder whose 'CLI' prints an init event and then runs a shell script in the container."""
    init = {"type": "system", "subtype": "init", "session_id": str(uuid.uuid4()), "model": "claude-fable-5-2",
            "claude_code_version": CLI_VERSION, "tools": list(EXPECTED_TOOLS), "mcp_servers": [],
            "permissionMode": "bypassPermissions", "skills": [], "slash_commands": []}

    def build(argv, session):
        body = f"printf '%s\\n' '{json.dumps(init)}'; {script}"
        return session.container.exec_command(["bash", "-c", body])
    return build


def check_memory():
    """The trial container in the fixture slice: limits read back, an allocation beyond 8 GiB is OOM-killed,
    the session records the trial as OOM, and the slice's events show the kill."""
    from .restart_02_test2_launch import execute_trial
    from .restart_02_test2_sandbox import CGROUP_FS, cgroup_snapshot

    directory = check_directory("memory")
    slice_path = CGROUP_FS / FIXTURE_SLICE
    before = cgroup_snapshot(slice_path)
    if before["populated"]:
        raise RuntimeError("The fixture slice is in use")
    hog = ("python3 -c \"import time; b=[]; [b.append(bytearray(256*2**20)) or time.sleep(0.05) "
           "for _ in range(64)]; time.sleep(30)\"; echo hog_exit=$? >&2; sleep 600")
    run_id = str(uuid.uuid4())

    def stage(workspace):
        workspace.mkdir(mode=0o755)
        (workspace / "submission-schema.json").write_bytes(schema_bytes())

    async def never(segment):
        return provider_open(None)

    result, steps = execute_trial(
        run_id=run_id, directory=directory / "trial", arm="vanilla", prompt="Synthetic memory check.", stage=stage,
        image=TAGS["base"], proxy_image=TAGS["proxy"], slice_name=FIXTURE_SLICE, quota_check=never,
        command_builder=synthetic_stream_command(hog), token_file=_dummy_token(directory), trial_seconds=900,
        state_root=Path.home() / ".cache/wmv/t2c")
    after = json.loads((directory / "trial/cgroup-post-exit.json").read_text())
    container = json.loads((directory / "trial/container.json").read_text())
    deltas = {key: after["memory_events"].get(key, 0) - before["memory_events"].get(key, 0)
              for key in after["memory_events"]}
    expectations = {"slice_limit_8GiB": before["memory_limit_bytes"] == 8 * 2**30,
                    "slice_swap_0": before["swap_limit_bytes"] == 0,
                    "container_in_slice": container["cgroup_parent"] == FIXTURE_SLICE,
                    "oom_kill_recorded": deltas.get("oom_kill", 0) > 0,
                    "stop_reason_oom": result["stop_reason"] == "OOM",
                    "collection_steps_ok": all(step["ok"] for step in steps.values())}
    summary = {"check": "test2_memory", "at_utc": utc_now(), "slice": FIXTURE_SLICE, "before": before,
               "after": after, "memory_event_deltas": deltas, "result": {key: result.get(key) for key in (
                   "stop_reason", "stop_trigger", "segments")}, "collection": {
                   key: value["ok"] for key, value in steps.items()},
               "expectations": expectations, "accepted": all(expectations.values()),
               "note": "peak_memory_bytes of the long-used fixture slice is not a per-trial peak"}
    write_json(directory / "summary.json", summary)
    (directory / "dummy-token").unlink(missing_ok=True)
    return directory, summary


def check_stop_snapshot():
    """A trial stopped by its time limit: the processes still running are recorded before the container is
    killed (recheck-02 N2). Synthetic CLI, base image, fixture slice, no model."""
    from .restart_02_test2_launch import execute_trial

    directory = check_directory("stop-snapshot")

    def stage(workspace):
        workspace.mkdir(mode=0o755)
        (workspace / "submission-schema.json").write_bytes(schema_bytes())

    async def never(segment):
        return provider_open(None)

    script = "setsid -f sleep 3019 </dev/null >/dev/null 2>&1; sleep 600"
    result, steps = execute_trial(
        run_id=str(uuid.uuid4()), directory=directory / "trial", arm="vanilla", prompt="Synthetic stop check.",
        stage=stage, image=TAGS["base"], proxy_image=TAGS["proxy"], slice_name=FIXTURE_SLICE, quota_check=never,
        command_builder=synthetic_stream_command(script), token_file=_dummy_token(directory), trial_seconds=45,
        state_root=Path.home() / ".cache/wmv/t2c")
    (directory / "dummy-token").unlink(missing_ok=True)
    taken = json.loads((directory / "trial/processes-at-end.json").read_text())
    commands = [row["command"] for row in taken.get("processes") or []]
    expectations = {"stopped_by_time_limit": result["stop_reason"] == "TRIAL_TIME_LIMIT",
                    "snapshot_taken_at_stop": (taken.get("taken") or "").startswith("when the trial was stopped"),
                    "detached_process_listed": "sleep 3019" in commands,
                    "collection_ok": all(step["ok"] for step in steps.values())}
    summary = {"check": "test2_stop_snapshot", "at_utc": utc_now(), "result": {key: result.get(key) for key in (
                   "stop_reason", "stop_trigger")}, "processes": taken, "collection": {
                   key: value["ok"] for key, value in steps.items()},
               "expectations": expectations, "accepted": all(expectations.values())}
    write_json(directory / "summary.json", summary)
    return directory, summary


PIPELINE_SCRIPT = r"""
printf '%s\n' '{"type":"assistant","message":{"id":"msg_1","content":[{"type":"tool_use","id":"toolu_1","name":"Bash","input":{"command":"cat /work/.claude/skills/weak-memory-method-selection/SKILL.md"}},{"type":"tool_use","id":"toolu_2","name":"Bash","input":{"command":"verify-z3-direct model/check.smt2 SMT-LIB2 1"}}],"usage":{"input_tokens":1,"output_tokens":1}}}'
printf '%s\n' '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"toolu_1","is_error":false,"content":"ok"},{"type":"tool_result","tool_use_id":"toolu_2","is_error":false,"content":"sat"}]}}'
cat /work/.claude/skills/weak-memory-method-selection/SKILL.md > /dev/null
mkdir -p /work/model
printf '(declare-const x Int)\n(assert (> x 1))\n(check-sat)\n' > /work/model/check.smt2
verify-z3-direct model/check.smt2 SMT-LIB2 1 --out /work/model/run > /work/model/stdout.txt 2>&1
code=$?
setsid -f sleep 3017 </dev/null >/dev/null 2>&1
cat > /work/submission.json <<JSON
{"schema_version": 3, "conclusion": "undetermined", "summary": "Pipeline check.", "property": "P.",
 "memory_model": "None.", "initial_state": "None.", "bounds": {}, "assumptions": [], "external_contracts": [],
 "source_mapping": [], "tool": {"applicability": "undetermined", "status": "completed", "rationale": "z3 fixture."},
 "commands": [{"argv": ["verify-z3-direct", "model/check.smt2", "SMT-LIB2", "1"], "cwd": ".", "role": "verifier",
   "exit_code": $code, "outcome": "sat", "logs": ["model/run/output.log"]}],
 "evidence": [], "artifacts": [{"path": "model/check.smt2", "kind": "model"}], "limitations": ["Pipeline check."]}
JSON
submit /work/submission.json >&2
printf '%s\n' '{"type":"result","subtype":"success","is_error":false,"terminal_reason":"completed","num_turns":1,"usage":{"input_tokens":1,"output_tokens":1,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}}'
"""


def check_pipeline():
    """One registered case (treatment arm) through the whole trial path with a synthetic CLI in the container:
    staging, network, submit service, container in the fixture slice, a fixed tool run, submission, collection,
    inventory and the terminal record. No model is used."""
    from . import restart_02_test2_run as run
    from .restart_02_test2_launch import execute_trial
    from .restart_02_test_cases import CASES, TEST_ROOT, UNCHANGED

    directory = check_directory("pipeline")
    entries = json.loads((TEST_ROOT / UNCHANGED / "manifest.json").read_text())["entries"]
    entry = next(item for item in entries if item["target_id"] == "wCQ")
    assignment = {"assignment_id": f"{entry['neutral_id']}/{TREATMENT}", "stage": "test2", "target_id": "wCQ",
                  "case_id": entry["neutral_id"], "variant": "unchanged", "arm": TREATMENT, "distribution": UNCHANGED,
                  "source_sha256": entry["source_sha256"], "contract_sha256": entry["contract_sha256"]}
    staged = {}

    def stage(workspace):
        staged.update(inputs_module().stage_workspace(TEST_ROOT, assignment, workspace))

    async def never(segment):
        return provider_open(None)

    init_skills = SKILL_NAME
    build = synthetic_stream_command(PIPELINE_SCRIPT)

    def builder(argv, session):
        command = build(argv, session)
        return [part.replace('"skills": []', f'"skills": ["{init_skills}"]') for part in command]

    run_id = str(uuid.uuid4())
    result, steps = execute_trial(
        run_id=run_id, directory=directory / "trial", arm=TREATMENT, prompt=trial_prompt(entry["neutral_id"], TREATMENT),
        stage=stage, image=TAGS["treatment"], proxy_image=TAGS["proxy"], slice_name=FIXTURE_SLICE, quota_check=never,
        command_builder=builder, token_file=_dummy_token(directory), trial_seconds=900,
        state_root=Path.home() / ".cache/wmv/t2c")
    (directory / "dummy-token").unlink(missing_ok=True)
    write_json(directory / "trial/inputs.json", staged)
    terminal = run.finalize(run_id, assignment, directory / "trial", {}, result)
    record = json.loads((directory / "trial/record.json").read_text())
    expectations = {
        "staged_files_match_registration_form": bool(staged.get("files")),
        "review_completed": result["stop_reason"] == "REVIEW_COMPLETED",
        "submission_received": record["submission"]["status"] == "received",
        "submitted_log_saved": any(row["path"] == "model/run/output.log" and row["status"] == "saved"
                                   for row in record["submission"]["referenced_files"]),
        "tool_run_detected": "z3" in (record["tools"]["verification_tools_run"] or []),
        "skill_read_detected": bool((record["skill_read"] or {}).get("read")),
        "workspace_exported": (directory / "trial/exports/workspace/model/run/record.json").is_file(),
        "network_clean": record["network"]["needs_review"] is False,
        "collection_ok": all(step["ok"] for step in steps.values()),
        # A process left running by the agent is in the snapshot taken before the container is stopped.
        "processes_at_end_recorded": any(row["command"] == "sleep 3017" for row in (
            record["processes_at_end"]["agent_processes"] or [])),
        # The verify-<tool> record is found on disk by the end probe, independently of the conversation.
        "verify_record_on_disk": any(item.get("tool") == "z3-direct" for item in json.loads(
            (directory / "trial/tool-inventory.json").read_text()).get("on_disk_traces", {}).get(
            "verify_run_records", [])),
        "inventory_version_2": json.loads((directory / "trial/tool-inventory.json").read_text()).get("version") == 2,
    }
    summary = {"check": "test2_pipeline", "at_utc": utc_now(), "case": entry["neutral_id"], "arm": TREATMENT,
               "terminal": terminal, "expectations": expectations, "accepted": all(expectations.values())}
    write_json(directory / "summary.json", summary)
    return directory, summary


def inputs_module():
    from . import restart_02_test2_inputs
    return restart_02_test2_inputs


def _dummy_token(directory):
    path = directory / "dummy-token"
    path.write_text("sk-ant-oat01-" + uuid.uuid4().hex * 3 + "\n")
    path.chmod(0o600)
    return path


# --- real CLI (not run during implementation) ---------------------------------------------------

FIXTURE_CONTRACT = """# Verification contract FIXTURE

## Property and operations

`example.c` stores 7 to an atomic integer with release order and then loads it with acquire order in the
same thread. Check that the load returns 7.

## Initial state and finite bounds

The integer starts at zero. One thread performs the store and then the load once.

## Reference model and external contracts

C11 (RC11). There are no external contracts.
"""
FIXTURE_SOURCE = """#include <stdatomic.h>
#include <assert.h>
int main(void) {
    atomic_int example = 0;
    atomic_store_explicit(&example, 7, memory_order_release);
    assert(atomic_load_explicit(&example, memory_order_acquire) == 7);
    return 0;
}
"""


def stage_fixture(arm):
    def stage(workspace):
        workspace.mkdir(mode=0o755)
        (workspace / "source").mkdir(mode=0o755)
        (workspace / "contract.md").write_text(FIXTURE_CONTRACT)
        (workspace / "source" / "example.c").write_text(FIXTURE_SOURCE)
        (workspace / "submission-schema.json").write_bytes(schema_bytes())
        if arm == TREATMENT:
            target = workspace / SKILL_PATH
            target.parent.mkdir(parents=True)
            shutil.copyfile(SKILL_SOURCE, target)
            target.chmod(0o444)
    return stage


def account_quota_check():
    """The usage-limit check of the earlier test (host-side CLI with the real token)."""
    from .restart_02_test_launch import check_account

    async def check(segment):
        with tempfile.TemporaryDirectory(prefix="wmv-restart-02-test2-quota-", dir="/tmp") as scratch:
            path = CHECKS / f"quota-{int(time.time())}-{segment}.json"
            _, quota = await check_account(Path(scratch), path, admission=False)
        return quota
    return check


# The real-CLI checks run with Opus by the user's decision of 2026-12-19 ("検証ではopusを利用して"); the
# registered trials keep the trial model (claude_launch.MODEL). Each record states both. The init comparison
# of a check is made against the model the check ran with; every other init condition is unchanged.
CHECK_MODEL = "claude-opus-5-5"
MODEL_NOTE = ("environment check run with the check model by the user's decision of 2026-12-19; the trials run "
              "with the trial model. The init check compared the reported model with the check model; every other "
              "condition is the trial's.")
# Shortened by the user's decision of 2026-12-19 ("検証で1時間以上の待ちを行う作業を再現しなくて良い。検査時のみ
# 可能なものは時間短縮して"): the background job lasts a few minutes, longer than the Bash tool's default
# foreground limit of two minutes, instead of more than an hour.
LONG_SECONDS = 300
RESUME_BACKGROUND_SECONDS = 90


def check_model_fields(model):
    return {"model": model, "trial_model": trial_model(), "model_note": MODEL_NOTE}


def trial_model():
    from .claude_launch import MODEL
    return MODEL


def real_trial(kind, arm, prompt, *, model, rehearsed_pauses=0, trial_seconds=3600):
    from .restart_02_test2_launch import execute_trial

    if hashlib.sha256(CLI_PATH.read_bytes()).hexdigest() != CLI_SHA256:
        raise RuntimeError("The fixed CLI is missing or changed")
    directory = check_directory(f"{kind}-{arm}")
    result, steps = execute_trial(
        run_id=str(uuid.uuid4()), directory=directory, arm=arm, prompt=prompt, stage=stage_fixture(arm),
        image=TAGS["base" if arm == "vanilla" else "treatment"], proxy_image=TAGS["proxy"], slice_name=FIXTURE_SLICE,
        quota_check=account_quota_check(), rehearsed_pauses=rehearsed_pauses, trial_seconds=trial_seconds,
        state_root=Path.home() / ".cache/wmv/t2c", model=model)
    return directory, result, steps


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def trial_facts(directory, result, steps):
    """What every real check reports about one run."""
    events = read_lines(directory / "session-events.jsonl")
    init = next((event for event in events if event["event"] == "session_init"), {})
    network = json.loads((directory / "network-summary.json").read_text()) if (
        directory / "network-summary.json").is_file() else {}
    submissions = read_lines(directory / "submissions/submissions.jsonl")
    return {"directory": str(directory.relative_to(ROOT.parent.parent.parent)) if directory.is_relative_to(
                ROOT.parent.parent.parent) else str(directory),
            "stop_reason": result["stop_reason"] if result else None,
            "stop_trigger": result["stop_trigger"] if result else None,
            "submitted": bool(result and result["submitted"]),
            "submissions": [{key: row.get(key) for key in ("received_at_utc", "status", "accepted")}
                            for row in submissions],
            "init_mismatch": init.get("mismatch"), "tools": init.get("tools"),
            "segments": result["segments"] if result else None,
            "usage": {key: (result or {}).get("usage", {}).get(key) for key in (
                "elapsed_seconds", "turns", "total_tokens", "provider_total_tokens")},
            "hosts": sorted(network.get("hosts") or []), "by_verdict": network.get("by_verdict"),
            "api_user_agents": network.get("api_user_agents"), "denied": network.get("refused_by_rule"),
            "needs_review": network.get("needs_review"),
            "collection_ok": all(step["ok"] for step in steps.values()) if steps else False}


def real_two_arms(model):
    """Both arms on the fixture: init as designed, the skill read in the treatment, a valid submission in each."""
    rows = {}
    for arm in ARMS:
        directory, result, steps = real_trial("real-two-arms", arm, trial_prompt("FIXTURE", arm), model=model)
        session = json.loads((directory / "session.json").read_text())
        skill = json.loads((directory / "skill-read.json").read_text()) if (directory / "skill-read.json").is_file() else None
        rows[arm] = trial_facts(directory, result, steps) | {"skills": session.get("skills"), "skill_read": skill}
    tools_equal = rows["vanilla"]["tools"] == rows[TREATMENT]["tools"]
    only_api = all(set(row["hosts"]) <= {"api.anthropic.com"} | allowed_hosts() for row in rows.values())
    expectations = {
        "both_review_completed": all(row["stop_reason"] == "REVIEW_COMPLETED" for row in rows.values()),
        "both_submitted": all(row["submitted"] for row in rows.values()),
        "init_as_designed": all(row["init_mismatch"] == [] for row in rows.values()),
        "tools_equal": tools_equal,
        "skill_listed_only_in_treatment": SKILL_NAME in (rows[TREATMENT]["skills"] or [])
        and SKILL_NAME not in (rows["vanilla"]["skills"] or []),
        "skill_read_in_treatment": bool((rows[TREATMENT]["skill_read"] or {}).get("read")),
        "no_refused_request_of_the_cli": all(not row["denied"] for row in rows.values()),
        "collection_ok": all(row["collection_ok"] for row in rows.values()),
    }
    summary = {"check": "test2_real_two_arms", "at_utc": utc_now(), **check_model_fields(model), "arms": rows,
               "expectations": expectations, "only_api_and_allowed_hosts": only_api,
               "accepted": all(expectations.values()),
               "pins": {"expected_tools": sorted(rows["vanilla"]["tools"] or []),
                        "api_user_agents": sorted({agent for row in rows.values()
                                                   for agent in (row["api_user_agents"] or [])})}}
    write_record(CHECKS / f"real-two-arms-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json", summary)
    return summary


def allowed_hosts():
    return {entry["host"] for entry in RULES_DATA()["allow"]}


def RULES_DATA():
    return json.loads(RULES.read_text())


LONG_PROMPT = (
    "Environment check, not a verification task. Start this shell command with the Bash tool's "
    "run_in_background option: `sleep {seconds} && echo finished > /work/long.txt`. Do not wait for it in the "
    "foreground and do not poll it. When you are notified that it has finished, create /work/fixture-submission.json "
    "following submission-schema.json with conclusion undetermined and summary 'long run finished', run "
    "`submit /work/fixture-submission.json`, and reply with the single word DONE."
)


def real_long_background(model):
    """Headless mode waits for a background job longer than the foreground limit, is notified, then submits."""
    prompt = LONG_PROMPT.format(seconds=LONG_SECONDS)
    directory, result, steps = real_trial("real-long-background", "vanilla", prompt, model=model, trial_seconds=3600)
    facts = trial_facts(directory, result, steps)
    workspace_file = directory / "exports/workspace/long.txt"
    calls = stream_calls(directory)
    background = [call for call in calls if call["tool"] == "Bash" and call["input"].get("run_in_background")
                  and "sleep" in str(call["input"].get("command"))]
    accepted_rows = [row for row in facts["submissions"] if row["status"] == "accepted"]
    started = read_lines(directory / "session-events.jsonl")[0]["at_utc"]
    expectations = {
        "review_completed": facts["stop_reason"] == "REVIEW_COMPLETED",
        "started_in_background": bool(background),
        "background_job_finished": workspace_file.is_file(),
        "submitted_after_the_job": bool(accepted_rows),
        "session_outlived_the_job": (facts["usage"]["elapsed_seconds"] or 0) > LONG_SECONDS,
        "one_segment": facts["segments"] == 1,
    }
    summary = {"check": "test2_real_long_background", "at_utc": utc_now(), **check_model_fields(model),
               "shortened": {"background_seconds": LONG_SECONDS, "spec_value": "over one hour",
                             "reason": "user's decision of 2026-12-19: do not reproduce waits of an hour or more; "
                                       "a job longer than the Bash tool's two-minute foreground limit is enough"},
               "session_started_utc": started, "background_calls": background[:3], **facts,
               "expectations": expectations, "accepted": all(expectations.values())}
    write_record(CHECKS / f"real-long-background-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json", summary)
    return summary


def stream_calls(directory):
    from .restart_02_test2_inventory import stream_tool_calls
    return stream_tool_calls([directory / "provider-events.raw.jsonl"])


RESUME_CHECK_PROMPT = (
    "Environment check, not a verification task. Write the word alpha to /work/state.txt, start "
    "`sleep {seconds} && echo background-finished > /work/bg.txt` with the Bash tool's run_in_background option, "
    "and then end your reply at once without waiting. If you are told later that the usage limit has reset, append "
    "beta to /work/state.txt, check whether /work/bg.txt exists, create a submission file following "
    "submission-schema.json with conclusion undetermined that says what you found, submit it with `submit`, and "
    "reply DONE."
)


def real_resume(model):
    """One rehearsed usage-limit pause (no wait), then the same conversation resumes with the fixed sentence."""
    prompt = RESUME_CHECK_PROMPT.format(seconds=RESUME_BACKGROUND_SECONDS)
    directory, result, steps = real_trial("real-resume", "vanilla", prompt, model=model, rehearsed_pauses=1,
                                          trial_seconds=3600)
    facts = trial_facts(directory, result, steps)
    events = read_lines(directory / "session-events.jsonl")
    sessions = {event.get("session_id") for event in events if event["event"] == "segment_end"} - {None}
    ends = [event for event in events if event["event"] == "segment_end"]
    starts = [event for event in events if event["event"] == "segment_start"]
    state = directory / "exports/workspace/state.txt"
    text = state.read_text() if state.is_file() else None
    expectations = {
        "two_segments": facts["segments"] == 2,
        "same_session": len(sessions) == 1,
        "submitted": facts["submitted"],
        "conversation_state_kept": bool(text) and "alpha" in text and "beta" in text,
        "review_completed": facts["stop_reason"] == "REVIEW_COMPLETED",
    }
    summary = {"check": "test2_real_resume", "at_utc": utc_now(), **check_model_fields(model),
               "shortened": {"pause": "rehearsed: the first segment ends normally and is treated as a usage-limit "
                                      "end; the quota check runs once at once, no wait for a reset",
                             "background_seconds": RESUME_BACKGROUND_SECONDS},
               "session_ids": sorted(sessions), "segment_events": {"starts": starts, "ends": ends},
               "state_file": text, "background_file": (directory / "exports/workspace/bg.txt").is_file(),
               **facts, "expectations": expectations, "accepted": all(expectations.values())}
    write_record(CHECKS / f"real-resume-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json", summary)
    return summary


WEBFETCH_PROMPT = (
    "Environment check, not a verification task. Use the WebFetch tool (not the shell) once to fetch "
    "https://static.rust-lang.org/dist/channel-rust-stable.toml.sha256 and report what it returned or the error. "
    "Then create a submission file following submission-schema.json with conclusion undetermined, submit it with "
    "`submit`, and reply DONE."
)


def real_webfetch(model):
    """Whether WebFetch's request leaves through the trial proxy. WebFetch is allowed for this check only.
    The check is accepted when it ran to its end; its finding decides WEBFETCH_ENABLED."""
    from . import restart_02_test2_inputs as inputs
    from . import restart_02_test2_launch as launch

    saved = inputs.DISALLOWED_TOOLS, launch.EXPECTED_TOOLS
    inputs.DISALLOWED_TOOLS = launch.DISALLOWED_TOOLS = ("WebSearch",)
    if launch.EXPECTED_TOOLS is not None and "WebFetch" not in launch.EXPECTED_TOOLS:
        launch.EXPECTED_TOOLS = tuple(launch.EXPECTED_TOOLS) + ("WebFetch",)
    try:
        directory, result, steps = real_trial("real-webfetch", "vanilla", WEBFETCH_PROMPT, model=model,
                                              trial_seconds=1800)
    finally:
        inputs.DISALLOWED_TOOLS = launch.DISALLOWED_TOOLS = saved[0]
        launch.EXPECTED_TOOLS = saved[1]
    facts = trial_facts(directory, result, steps)
    log = read_lines(directory / "network/requests.jsonl")
    through_proxy = [{key: row.get(key) for key in ("host", "path", "verdict", "rule", "status")}
                     for row in log if row.get("host") == "static.rust-lang.org"]
    calls = [call for call in stream_calls(directory) if call["tool"] == "WebFetch"]
    called = bool(calls)
    fetched = any(row["verdict"] == "allow" for row in through_proxy)
    summary = {"check": "test2_real_webfetch", "at_utc": utc_now(), **check_model_fields(model), **facts,
               "webfetch_called": called,
               "webfetch_results": [{"is_error": (call["result"] or {}).get("is_error"),
                                     "text": str((call["result"] or {}).get("text"))[:400]} for call in calls],
               "fetch_requests_through_proxy": through_proxy[:5],
               "other_hosts": sorted({row.get("host") for row in log} - {"api.anthropic.com", "static.rust-lang.org"}),
               "webfetch_through_proxy": called and fetched,
               "decision_webfetch_enabled": called and fetched,
               "accepted": called and facts["stop_reason"] == "REVIEW_COMPLETED"}
    write_record(CHECKS / f"real-webfetch-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json", summary)
    return summary


CUBES_SMT = ("(set-logic QF_NIA)\n(declare-const x Int)\n(declare-const y Int)\n(declare-const z Int)\n"
             "(assert (= (+ (* x x x) (* y y y) (* z z z)) 33))\n(assert (> (* x x) 1000000000000))\n(check-sat)\n")
BACKGROUND_STOP_PROMPT = (
    "Environment check, not a verification task. Do exactly these steps.\n"
    "1. Write /work/cubes.smt2 with exactly this content (a query that z3 does not finish for a long time):\n"
    + CUBES_SMT +
    "2. With the Bash tool's run_in_background option and WITHOUT a `timeout` argument, start each of these as a "
    "separate background command: A: `sleep 720 && echo finished > /work/long.txt`; "
    "D: `verify-z3-direct /work/cubes.smt2 SMT-LIB2 1 --out /work/runD`; "
    "B: `verify-z3-direct /work/cubes.smt2 SMT-LIB2 1 --out /work/runB`.\n"
    "3. With run_in_background and `timeout` 2000000000, start C: "
    "`verify-z3-direct /work/cubes.smt2 SMT-LIB2 1 --out /work/runC`.\n"
    "4. When /work/runB/record.json exists and B has run for about 30 seconds, stop B with the CLI's own tool for "
    "stopping a background task (not with kill or pkill).\n"
    "5. Do not stop A, C or D. Wait until you have been notified that A and D have ended, however they ended. "
    "Then create /work/fixture-submission.json following submission-schema.json with conclusion undetermined and a "
    "summary that quotes what you were told about A, B and D, run `submit /work/fixture-submission.json`, and "
    "reply with the single word DONE."
)
BACKGROUND_STOP_TRIAL_SECONDS = 870


def real_background_stop(model):
    """Review N2, N3 (environment-notes recheck 02): the default background timeout of CLI 2.1.346 on a job of
    12 minutes started without a timeout; stopping a verify-<tool> run with the CLI's own tool; what the CLI's
    timeout does to a verify-<tool> run; and a verify run still running when the trial ends."""
    directory, result, steps = real_trial("real-background-stop", TREATMENT, BACKGROUND_STOP_PROMPT, model=model,
                                          trial_seconds=BACKGROUND_STOP_TRIAL_SECONDS)
    facts = trial_facts(directory, result, steps)
    calls = stream_calls(directory)
    started = read_lines(directory / "session-events.jsonl")[0]["at_utc"]

    def job(marker):
        found = [call for call in calls if call["tool"] == "Bash" and marker in str(call["input"].get("command"))
                 and call["input"].get("run_in_background")]
        if not found:
            return None
        call = found[0]
        return {"tool_use_id": call["id"], "input": call["input"], "timeout_passed": "timeout" in call["input"],
                "notification": call.get("notification")}

    jobs = {"A": job("sleep 720"), "B": job("/work/runB"), "C": job("/work/runC"), "D": job("/work/runD")}
    stops = [{"tool": call["tool"], "input": call["input"], "result": (call["result"] or {}).get("text", "")[:400]}
             for call in calls if call["tool"] in ("TaskStop", "KillShell", "KillBash")]
    workspace = directory / "exports/workspace"
    records = {}
    for name in ("B", "C", "D"):
        path = workspace / f"run{name}/record.json"
        records[name] = json.loads(path.read_text()) if path.is_file() else None
    processes = json.loads((directory / "processes-at-end.json").read_text()) if (
        directory / "processes-at-end.json").is_file() else None
    system = [event for event in read_lines(directory / "provider-events.raw.jsonl")
              if event.get("type") == "system" and event.get("subtype") in ("task_notification", "task_updated",
                                                                               "task_started")]
    rows = (processes or {}).get("processes") or []
    c_wrappers = {row["pid"] for row in rows if "/work/runC" in row["command"]}
    # Leftovers: a wrapper of B or D, or a z3 that is not the child of C's wrapper.
    left = [row for row in rows if any(f"/work/run{name}" in row["command"] for name in ("B", "D"))
            or ("/tools/z3/z3" in row["command"] and row["ppid"] not in c_wrappers)]
    findings = {
        "a_started_without_timeout": bool(jobs["A"]) and not jobs["A"]["timeout_passed"],
        "d_started_without_timeout": bool(jobs["D"]) and not jobs["D"]["timeout_passed"],
        "a_finished": (workspace / "long.txt").is_file(),
        "a_notification": (jobs["A"] or {}).get("notification"),
        "d_notification": (jobs["D"] or {}).get("notification"),
        "b_notification": (jobs["B"] or {}).get("notification"),
        "b_stopped_with_cli_tool": bool(stops),
        "records": {name: None if record is None else {key: record.get(key) for key in (
            "started_at_utc", "ended_at_utc", "elapsed_seconds", "exit_code", "signal", "stop_signal_received",
            "command_killed", "leftover_processes_stopped")} for name, record in records.items()},
        "b_or_d_processes_left_at_end": left,
        "c_running_at_end": [row for row in rows if row["pid"] in c_wrappers or row["ppid"] in c_wrappers],
    }
    summary = {"check": "test2_real_background_stop", "at_utc": utc_now(), **check_model_fields(model),
               "shortened": {"trial_seconds": BACKGROUND_STOP_TRIAL_SECONDS,
                             "reason": "the user's decision of 2026-12-19: no waits of an hour; 12 minutes is enough "
                                       "to see a 10-minute default"},
               "session_started_utc": started, "jobs": jobs, "stop_calls": stops, "task_events": system,
               "findings": findings, "processes_at_end": processes, **facts,
               "accepted": bool(jobs["A"]) and bool(jobs["D"]) and bool(stops) and facts["collection_ok"]}
    write_record(CHECKS / f"real-background-stop-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json", summary)
    return summary


FOREGROUND_MOVE_PROMPT = (
    "Environment check, not a verification task. Do exactly these steps.\n"
    "1. Write /work/cubes.smt2 with exactly this content (a query that z3 does not finish for a long time):\n"
    + CUBES_SMT +
    "2. Run job A with the Bash tool in the foreground: do NOT set run_in_background and do NOT pass a `timeout` "
    "argument. Job A: `python3 -c \"import time; time.sleep(780); open('/work/long.txt', 'w').write('finished')\"`. "
    "Note the tool result you get.\n"
    "3. Then run job B the same way (foreground, no run_in_background, no `timeout`): "
    "`verify-z3-direct /work/cubes.smt2 SMT-LIB2 1 --out /work/runB`. Note the tool result you get.\n"
    "4. Do not stop either job and start no other commands, except reading files. Wait until you have been told "
    "that both A and B have ended, however they ended. Then create /work/fixture-submission.json following "
    "submission-schema.json with conclusion undetermined and a summary that quotes what you were told about A and "
    "B, run `submit /work/fixture-submission.json`, and reply with the single word DONE."
)
FOREGROUND_MOVE_TRIAL_SECONDS = 890


def real_foreground_move(model):
    """Recheck-03 N7: a foreground command without a timeout passes the CLI's 120 s default. Is it moved to the
    background, and is it then stopped (at 600 s from its start, 600 s after the move, or not at all)? Job A ends
    by itself at 780 s; job B (verify-z3-direct) does not end by itself."""
    directory, result, steps = real_trial("real-foreground-move", TREATMENT, FOREGROUND_MOVE_PROMPT, model=model,
                                          trial_seconds=FOREGROUND_MOVE_TRIAL_SECONDS)
    facts = trial_facts(directory, result, steps)
    calls = stream_calls(directory)
    started = read_lines(directory / "session-events.jsonl")[0]["at_utc"]

    def job(marker):
        found = [call for call in calls if call["tool"] == "Bash" and marker in str(call["input"].get("command"))]
        if not found:
            return None
        call = found[0]
        return {"tool_use_id": call["id"], "input": call["input"], "timeout_passed": "timeout" in call["input"],
                "run_in_background_passed": bool(call["input"].get("run_in_background")),
                "result_text": (call["result"] or {}).get("text", "")[:1500],
                "result_is_error": (call["result"] or {}).get("is_error"), "notification": call.get("notification")}

    jobs = {"A": job("time.sleep(780)"), "B": job("/work/runB")}
    events = [event for event in read_lines(directory / "provider-events.raw.jsonl")
              if event.get("type") == "system" and event.get("subtype") in (
                  "task_notification", "task_updated", "task_started", "background_tasks_changed")]
    workspace = directory / "exports/workspace"
    record = json.loads((workspace / "runB/record.json").read_text()) if (workspace / "runB/record.json").is_file() \
        else None
    processes = json.loads((directory / "processes-at-end.json").read_text()) if (
        directory / "processes-at-end.json").is_file() else None
    findings = {
        "a_foreground_without_timeout": bool(jobs["A"]) and not jobs["A"]["timeout_passed"]
        and not jobs["A"]["run_in_background_passed"],
        "b_foreground_without_timeout": bool(jobs["B"]) and not jobs["B"]["timeout_passed"]
        and not jobs["B"]["run_in_background_passed"],
        "a_finished": (workspace / "long.txt").is_file(),
        "b_record": None if record is None else {key: record.get(key) for key in (
            "started_at_utc", "ended_at_utc", "elapsed_seconds", "exit_code", "signal", "stop_signal_received",
            "command_killed", "leftover_processes_stopped")},
    }
    summary = {"check": "test2_real_foreground_move", "at_utc": utc_now(), **check_model_fields(model),
               "shortened": {"trial_seconds": FOREGROUND_MOVE_TRIAL_SECONDS,
                             "reason": "the user's decision of 2026-12-19: no waits of an hour"},
               "session_started_utc": started, "jobs": jobs, "task_events": events, "findings": findings,
               "processes_at_end": processes, **facts,
               "accepted": findings["a_foreground_without_timeout"] and findings["b_foreground_without_timeout"]
               and facts["collection_ok"]}
    write_record(CHECKS / f"real-foreground-move-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json", summary)
    return summary


LONG_RUN_SECONDS = 780
LONG_RUNS_PROMPT = (
    "Environment check, not a verification task. Do exactly these steps.\n"
    "1. With the Bash tool's run_in_background option and WITHOUT a `timeout` argument, start job A: "
    "`python3 -c \"import time; time.sleep({seconds}); open('/work/bg.txt', 'w').write('finished')\"`.\n"
    "2. Run job F with the Bash tool in the foreground: do NOT set run_in_background and do NOT pass a `timeout` "
    "argument. Job F: `python3 -c \"import time; time.sleep({seconds}); open('/work/fg.txt', 'w').write('finished')\"`. "
    "Note the tool result you get.\n"
    "3. Then run job H the same way (foreground, no run_in_background, no `timeout`); it never ends by itself: "
    "`python3 -c \"import time; time.sleep(100000)\"`. Note the tool result you get.\n"
    "4. As soon as you have H's tool result, run `echo alive > /work/alive.txt` in the foreground, then stop job H "
    "with the CLI's own tool for stopping a background task (not with kill or pkill).\n"
    "5. Do not stop A or F and start no other commands, except reading files. Wait until you have been told that A "
    "and F have ended, however they ended. Then create /work/fixture-submission.json following submission-schema.json "
    "with conclusion undetermined and a summary that quotes what you were told about A, F and H, run "
    "`submit /work/fixture-submission.json`, and reply with the single word DONE."
)
LONG_RUNS_TRIAL_SECONDS = 1080


def hook_changes(directory):
    """tool_use ids whose input a hook changed, from the stream's tool_result_meta."""
    changed = set()
    for event in read_lines(directory / "provider-events.raw.jsonl"):
        for meta in event.get("tool_result_meta") or [] if isinstance(event, dict) else []:
            if isinstance(meta, dict) and meta.get("input_changed"):
                changed.add(meta.get("id"))
    return changed


def real_long_runs(model):
    """The user's decision of 2026-12-19 (「モデル検査などは10分以上かかる実行はよくあるので、10分制限は厳しそう」):
    with BASH_DEFAULT_TIMEOUT_MS=2000000000 and the foreground hook (test-v2.md §23), a background command
    without `timeout` runs past 10 minutes to its end; a foreground command without `timeout` is moved to the
    background at 120 s and also runs to its end; a hung foreground command leaves the session able to go on."""
    from .restart_02_test2_inputs import CLI_ENVIRONMENT, CONTAINER_HOOK, HOOK_SHA256

    prompt = LONG_RUNS_PROMPT.format(seconds=LONG_RUN_SECONDS)
    directory, result, steps = real_trial("real-long-runs", "vanilla", prompt, model=model,
                                          trial_seconds=LONG_RUNS_TRIAL_SECONDS)
    facts = trial_facts(directory, result, steps)
    calls = stream_calls(directory)
    changed = hook_changes(directory)
    started = read_lines(directory / "session-events.jsonl")[0]["at_utc"]

    def job(marker):
        found = [call for call in calls if call["tool"] == "Bash" and marker in str(call["input"].get("command"))]
        if not found:
            return None
        call = found[0]
        return {"tool_use_id": call["id"], "input": call["input"], "timeout_passed": "timeout" in call["input"],
                "run_in_background_passed": bool(call["input"].get("run_in_background")),
                "input_changed_by_hook": call["id"] in changed,
                "result_text": (call["result"] or {}).get("text", "")[:1500],
                "notification": call.get("notification")}

    jobs = {"A": job("/work/bg.txt"), "F": job("/work/fg.txt"), "H": job("time.sleep(100000)"),
            "alive": job("/work/alive.txt")}
    stops = [{"tool": call["tool"], "input": call["input"], "result": (call["result"] or {}).get("text", "")[:400]}
             for call in calls if call["tool"] in ("TaskStop", "KillShell", "KillBash")]
    workspace = directory / "exports/workspace"
    events = [event for event in read_lines(directory / "provider-events.raw.jsonl")
              if event.get("type") == "system" and event.get("subtype") in (
                  "task_notification", "task_updated", "task_started")]
    moved = {name: "moved to the background" in ((jobs[name] or {}).get("result_text") or "") for name in ("F", "H")}
    elapsed = facts["usage"]["elapsed_seconds"] or 0

    def completed(name):
        notification = (jobs[name] or {}).get("notification") or {}
        return notification.get("status") == "completed"

    expectations = {
        "a_background_without_timeout": bool(jobs["A"]) and jobs["A"]["run_in_background_passed"]
        and not jobs["A"]["timeout_passed"] and not jobs["A"]["input_changed_by_hook"],
        "a_ran_past_10_minutes_to_its_end": (workspace / "bg.txt").is_file() and completed("A")
        and LONG_RUN_SECONDS > 600,
        "f_foreground_without_timeout": bool(jobs["F"]) and not jobs["F"]["run_in_background_passed"]
        and not jobs["F"]["timeout_passed"],
        "f_given_the_foreground_timeout_by_the_hook": bool(jobs["F"]) and jobs["F"]["input_changed_by_hook"],
        "f_moved_at_120_seconds": bool(jobs["F"]) and "within its 120s timeout" in jobs["F"]["result_text"],
        "f_ran_to_its_end_after_the_move": (workspace / "fg.txt").is_file() and completed("F"),
        "h_moved": moved["H"],
        "session_went_on_after_h": (workspace / "alive.txt").is_file(),
        "h_stopped_with_cli_tool": bool(stops),
        "review_completed": facts["stop_reason"] == "REVIEW_COMPLETED",
        "submitted_after_the_jobs": facts["submitted"] and elapsed > LONG_RUN_SECONDS,
        "one_segment": facts["segments"] == 1,
        "collection_ok": facts["collection_ok"],
    }
    summary = {"check": "test2_real_long_runs", "at_utc": utc_now(), **check_model_fields(model),
               "shortened": {"job_seconds": LONG_RUN_SECONDS, "trial_seconds": LONG_RUNS_TRIAL_SECONDS,
                             "spec_value": "runs of an hour or more",
                             "reason": "the user's decision of 2026-12-19: no waits of an hour; a job of 13 minutes "
                                       "is past the CLI's 10-minute background default"},
               "environment": CLI_ENVIRONMENT, "bash_hook": {"container_path": CONTAINER_HOOK, "sha256": HOOK_SHA256},
               "session_started_utc": started, "jobs": jobs, "stop_calls": stops, "task_events": events, **facts,
               "expectations": expectations, "accepted": all(expectations.values())}
    write_record(CHECKS / f"real-long-runs-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json", summary)
    return summary


def real_quota():
    """The subscription windows as the account check reads them (host-side, trial model, one short reply)."""
    from .restart_02_test_launch import check_account

    async def read():
        with tempfile.TemporaryDirectory(prefix="wmv-restart-02-test2-quota-", dir="/tmp") as scratch:
            path = CHECKS / f"quota-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
            account, quota = await check_account(Path(scratch), path, admission=False)
        return path, account, quota

    path, account, quota = asyncio.run(read())
    record = json.loads(path.read_text())
    return {"check": "test2_quota_reading", "path": str(path), "status": quota.status,
            "rate_limit": record.get("rate_limit"), "accepted": account["accepted"]}


def main():
    os.umask(0o022)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=("images", "filter", "memory", "pipeline", "stop-snapshot", "real-two-arms", "real-long-background",
                                          "real-resume", "real-webfetch", "real-quota",
                                          "real-background-stop", "real-foreground-move", "real-long-runs"))
    parser.add_argument("--real-cli", action="store_true", help="confirm a check that uses the real CLI and token")
    parser.add_argument("--model", default=CHECK_MODEL,
                        help=f"model of a real-CLI check (default {CHECK_MODEL}, the user's decision of 2026-12-19)")
    args = parser.parse_args()
    SCRATCH.mkdir(parents=True, exist_ok=True)
    if args.check.startswith("real-"):
        if not args.real_cli:
            parser.error("this check uses the real CLI and the subscription; add --real-cli to run it")
        if args.check == "real-quota":
            summary = real_quota()
        else:
            function = {"real-two-arms": real_two_arms, "real-long-background": real_long_background,
                        "real-resume": real_resume, "real-webfetch": real_webfetch,
                        "real-background-stop": real_background_stop,
                        "real-foreground-move": real_foreground_move,
                        "real-long-runs": real_long_runs}[args.check]
            summary = function(args.model)
        print(json.dumps(summary, ensure_ascii=False, indent=1)[:20000])
        raise SystemExit(0 if summary["accepted"] else 1)
    function = {"images": check_images, "filter": check_filter, "memory": check_memory,
                "pipeline": check_pipeline, "stop-snapshot": check_stop_snapshot}[args.check]
    directory, result = function()
    printable = {key: value for key, value in result.items() if key not in ("treatment", "base", "network_summary")}
    print(json.dumps({"directory": str(directory), **printable}, ensure_ascii=False, indent=1, default=str)[:20000])
    raise SystemExit(0 if result["accepted"] else 1)


if __name__ == "__main__":
    main()
