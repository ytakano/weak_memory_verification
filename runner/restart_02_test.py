"""Prepare restart-02's test: inspect the delivered material and check both arms on public synthetic input.

Usage:
  python3 -B -m runner.restart_02_test inspect
  python3 -B -m runner.restart_02_test environment-check [--arms skill no_skill_no_docs]
  python3 -B -m runner.restart_02_test resume-check
  python3 -B -m runner.restart_02_test long-wait-check
  python3 -B -m runner.restart_02_test cancel-check
  python3 -B -m runner.restart_02_test concurrency-check

The first four use the real CLI. `concurrency-check` uses the scripted CLI with real verifier containers.
Registration and the trial driver are in runner.restart_02_test_run.
"""

import argparse
import asyncio
from contextlib import suppress
from functools import partial
import json
import os
from pathlib import Path
import time
from tempfile import TemporaryDirectory

from . import p3_run
from .codex_launch import utc_now
from .p3_inputs import digest, load
from .p4_run import publish
from .p2_resources import SystemTrialScope
from .p2_inputs import REPO
from .restart_01 import operator_directory
from .restart_01_inputs import FIXTURE_ID, contained_file, file_hash, file_ref
from .restart_01_submission import referenced_artifact_paths
from .restart_02 import ENVIRONMENT_SOURCE
from .restart_02_fixture import require_clean_scope
from .restart_02_inputs import ROOT
from .restart_02_launch import GENERATION, MEMORY_BYTES
from . import restart_02_test_launch as launch
from .restart_02_test_fixture import SUBMISSION, SyntheticTestBroker, synthetic_builder
from .restart_02_test_inputs import (
    ARMS, CANCEL_OPERATION, DOCUMENTED_ARMS, MAX_CONCURRENT_VERIFICATIONS, SKILL_SOURCE, STATUS_OPERATION, TOOL_IDS,
    VERIFY_OPERATIONS, WAIT_OPERATION, TestBroker, add_common_files, delivered_documentation, manifest, schema_digest, trial_prompt,
)
from .restart_02_test_submission import SubmissionFormatError, schema_bytes, validate_submission


ENVIRONMENT_CONTRACT = """# Public environment check

Check that the only load returns 7 in source/example.c. The initial value is zero. One participant performs
one sequentially consistent store followed by one sequentially consistent load. The reference model is any
model a chosen tool offers; with a single participant every model gives the same executions. The finite
boundary is this single store and load. There are no external contracts.
"""
REHEARSAL_PROMPT = (
    "Synthetic connection check of the trial operations; no real analysis is involved. Call verify_alpha "
    "with name model.c. Then reply with one short sentence and end your turn without submitting. When you "
    "are later told to continue, call list_inputs, then submit a JSON document that satisfies "
    "submission-schema.json, describes this synthetic check and has conclusion undetermined; use the "
    "diagnostics to correct format errors. Finally reply with one sentence."
)
LONG_WAIT_PROMPT = (
    "Synthetic connection check of the trial operations; no real analysis is involved. Call verify_alpha "
    "with name model.c. While it reports status running, call wait_verification with its run and a short "
    "note, until it reports status completed. Then submit a JSON document that satisfies submission-schema.json, "
    "describes this synthetic check and has conclusion undetermined; use the diagnostics to correct format "
    "errors. Finally reply with one sentence."
)


def accepted_submission(directory):
    """The current submission under the test schema, with the state of every file it references."""
    asset = p3_run.final_submission(directory)
    if not asset:
        status = "retracted" if p3_run.journal(directory / "submissions.jsonl") else "not_submitted"
        return {"status": status}
    raw = p3_run.found_asset(directory, asset)
    if raw is None:
        return {"status": "damaged", "asset": asset}
    try:
        parsed = validate_submission(raw)
    except SubmissionFormatError as error:
        return {"status": "invalid", "asset": asset, "format_error": str(error)}
    stem = Path(asset["path"]).stem
    pins = p3_run.read_optional(directory / "assets" / f"{stem}-artifacts.json")
    files = []
    for relative in referenced_artifact_paths(parsed):
        # Graders use the copy saved at submission; the live work file may have changed since.
        try:
            ref = file_ref(contained_file(directory, f"assets/{stem}-files/{relative}"), directory)
        except (ValueError, OSError):
            files.append({"path": relative, "status": "unavailable"})
            continue
        expected = pins.get(relative)
        status = ("saved" if ref["sha256"] == expected else
                  "not_pinned_at_submission" if expected is None else "copy_differs_from_pin")
        live = None
        with suppress(ValueError, OSError):
            live = file_ref(contained_file(directory, relative), directory)["sha256"]
        files.append(ref | {"submitted_path": relative, "status": status, "submission_sha256": expected,
                            "changed_after_submission": live != expected})
    return {"status": "received", "asset": asset, "conclusion": parsed["conclusion"], "tool": parsed["tool"],
            "referenced_files": files}


def stage_environment(destination, arm):
    (destination / "source").mkdir(parents=True)
    (destination / "source/example.c").write_text(ENVIRONMENT_SOURCE, encoding="utf-8")
    (destination / "contract.md").write_text(ENVIRONMENT_CONTRACT, encoding="utf-8")
    add_common_files(destination, arm)
    return manifest(destination)


def training_pins():
    registration, _ = load(ROOT / "registration.json")
    return {tool["tool_id"]: tool["asset_pins"] for tool in registration["tools"]}


def inspect():
    """What the test delivers and what the agent sees, by hash. Building the brokers needs no slice."""
    arms = {}
    with TemporaryDirectory(prefix="wmv-restart-02-test-inspect-", dir="/tmp") as temporary:
        for arm in ARMS:
            staged = Path(temporary) / arm
            inputs = stage_environment(staged, arm)
            broker = TestBroker(staged, inputs, trial=None, run_directory=Path(temporary) / f"{arm}-run",
                                wait_minutes=round(launch.VERIFY_WAIT_SECONDS / 60))
            tools = launch.session_tools(broker)
            arms[arm] = {"operations": list(tools), "operation_schema_sha256": schema_digest(tools),
                         "prompt_template_sha256": digest(trial_prompt("<case>", arm).encode()),
                         "files": len(inputs["files"])}
    return {
        "generation": GENERATION, "stage": "test", "arms": arms, "tools": list(TOOL_IDS),
        "skill": file_ref(SKILL_SOURCE, REPO),
        "documentation": delivered_documentation(),
        "submission_schema_sha256": digest(schema_bytes()),
        "limits": launch.LIMITS, "resume_prompt": launch.RESUME_PROMPT,
        "cli": {"path": str(launch.CLI_PATH), "version": launch.CLI_VERSION, "sha256": launch.CLI_SHA256,
                "present": launch.CLI_PATH.is_file()},
    }
CANCEL_PROMPT = (
    "Synthetic connection check of the trial operations; no real analysis is involved. Call verify_alpha "
    "with name model.c; it reports status running. Without waiting for it, call verify_beta with name model.c, "
    "which completes. Then call verification_status with the run of verify_alpha; it reports status running at "
    "once. Then call cancel_verification with that run and a short note; it reports status cancelled. Then "
    "call verification_status with that run again; it reports status cancelled. Then submit a JSON document that satisfies submission-schema.json, describes this "
    "synthetic check and has conclusion undetermined; use the diagnostics to correct format errors. Finally "
    "reply with one sentence."
)
# A GenMC input whose exploration takes far longer than the check: 4 threads of 5 atomic increments.
LONG_SOURCE = """#include <pthread.h>
#include <stdatomic.h>
atomic_int counter;
static void *worker(void *unused) {
    for (int i = 0; i < 5; i++)
        atomic_fetch_add_explicit(&counter, 1, memory_order_relaxed);
    return 0;
}
int main(void) {
    pthread_t thread[4];
    for (int i = 0; i < 4; i++)
        pthread_create(&thread[i], 0, worker, 0);
    for (int i = 0; i < 4; i++)
        pthread_join(thread[i], 0);
    return 0;
}
"""


def require_cli():
    if not launch.CLI_PATH.is_file() or file_hash(launch.CLI_PATH) != launch.CLI_SHA256:
        raise SystemExit(f"The fixed CLI {launch.CLI_VERSION} is missing or changed: {launch.CLI_PATH}")


def session_summary(directory, result):
    operations = p3_run.journal(directory / "operations.jsonl")
    usage = result["usage"]
    submission = accepted_submission(directory)
    return {
        "stop": [result["stop_reason"], result["stop_trigger"]], "segments": result.get("segments"),
        "submission": submission["status"], "conclusion": submission.get("conclusion"),
        "operations": [[row["operation"], row["allowed"], row.get("verification_status")] for row in operations],
        "usage": {key: usage.get(key) for key in (
            "usage_source", "responses", "total_tokens", "total_cost_usd", "elapsed_seconds", "trial_cpu_seconds",
            "peak_memory_bytes")},
        "result": str(directory / "claude-result.json"),
    }


def environment_check(root, arms):
    """One real session per arm on the public synthetic input, in the fixture slice. Not a trial."""
    require_cli()
    output = operator_directory(root) / f"test-environment-check-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    output.mkdir(mode=0o700, parents=True)
    pins = training_pins()
    rows = []
    for arm in arms:
        require_clean_scope()
        directory = output / arm
        row = {"arm": arm, "accepted": False}
        rows.append(row)
        with TemporaryDirectory(prefix="wmv-restart-02-test-environment-", dir="/tmp") as temporary:
            staged, scratch = Path(temporary) / "input", Path(temporary) / "session"
            scratch.mkdir(mode=0o700)
            inputs = stage_environment(staged, arm)
            row["delivered_docs"] = sum(entry["path"].startswith("docs/") for entry in inputs["files"])
            trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
            try:
                broker = TestBroker(staged, inputs, trial=trial, run_directory=directory,
                                    wait_minutes=round(launch.VERIFY_WAIT_SECONDS / 60))
                observed = broker.preflight()
                changed = sorted(tool for tool in TOOL_IDS if observed[tool] != pins[tool])
                if changed:
                    row["reason"] = f"Tool pins differ from the training registration: {changed}"
                    continue
                prompt = trial_prompt("public-environment-check", arm)
                result = asyncio.run(launch.run_test_session(
                    run_id=FIXTURE_ID, run_directory=directory, scratch=scratch, prompt=prompt, broker=broker,
                    cgroup=trial, arm=arm))
            finally:
                trial.recover_after_exit()
                trial.remove()
        row.update(session_summary(directory, result))
        names = [operation for operation, *_ in row["operations"]]
        verifiers = [entry for entry in row["operations"] if entry[0] in VERIFY_OPERATIONS + (WAIT_OPERATION,)]
        row["read_skill_first"] = bool(names) and names[0] == "read_skill"
        row["verifier_completed"] = any(entry[2] == "completed" for entry in verifiers)
        row["accepted"] = (row["stop"] == ["REVIEW_COMPLETED", None] and row["submission"] == "received"
                           and row["verifier_completed"] and row["usage"]["total_tokens"] is not None
                           and (("read_skill" in names) == (arm == "skill"))
                           and ((row["delivered_docs"] > 0) == (arm in DOCUMENTED_ARMS)))
        if not row["accepted"]:
            row["reason"] = "The session did not complete a verifier run and a valid submission as expected"
    record = {"schema_version": 1, "generation": GENERATION, "stage": "test", "check": "test_environment_check",
              "at_utc": utc_now(), "fixture_id": FIXTURE_ID, "inspection": inspect(), "arms": rows,
              "accepted": all(row["accepted"] for row in rows)}
    publish(output / "environment-check.json", record)
    return record | {"path": str(output / "environment-check.json")}


def synthetic_check(root, name, *, prompt, durations, rehearsed_pauses, wait_seconds=launch.VERIFY_WAIT_SECONDS):
    """A real CLI session against the synthetic broker in the fixture slice."""
    require_cli()
    require_clean_scope()
    directory = operator_directory(root) / "fixtures" / f"test-{name}-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    directory.parent.mkdir(parents=True, exist_ok=True)

    async def available():
        return launch.QuotaObservation("available")

    with TemporaryDirectory(prefix="wmv-restart-02-test-fixture-", dir="/tmp") as scratch:
        scratch = Path(scratch)
        (scratch / "session").mkdir(mode=0o700)
        broker = SyntheticTestBroker(scratch, durations=durations)
        trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
        try:
            result = asyncio.run(launch.run_test_session(
                run_id=FIXTURE_ID, run_directory=directory, scratch=scratch / "session", prompt=prompt,
                broker=broker, cgroup=trial, arm="no_skill_no_docs", quota_check=available,
                rehearsed_pauses=rehearsed_pauses, wait_seconds=wait_seconds))
        finally:
            trial.recover_after_exit()
            trial.remove()
    summary = {"generation": GENERATION, "stage": "test", "check": name, "at_utc": utc_now()} | session_summary(
        directory, result)
    events = p3_run.journal(directory / "session-events.jsonl")
    summary["events"] = [event["event"] for event in events if event["event"] in {
        "segment_start", "segment_end", "paused_for_usage_limit", "usage_limit_check", "resumed_after_usage_limit",
        "verification_started", "verification_wait", "verification_status", "verification_cancel",
        "verification_finished"}]
    summary["accepted"] = (summary["stop"] == ["REVIEW_COMPLETED", None] and summary["submission"] == "received"
                           and summary["usage"]["total_tokens"] is not None)
    if name == "cancel":
        # The real CLI started a second run beside a running one and cancelled the first.
        finished = {event["run"]: event.get("status") for event in events if event["event"] == "verification_finished"}
        asked = [entry[2] for entry in summary["operations"] if entry[0] == STATUS_OPERATION and entry[1]]
        summary["accepted"] = bool(summary["accepted"] and finished.get("v0001") == "cancelled"
                                   and finished.get("v0002") == "completed" and any(
            entry[0] == CANCEL_OPERATION and entry[1] and entry[2] == "cancelled" for entry in summary["operations"])
                                   and "running" in asked and "cancelled" in asked)
    elif rehearsed_pauses:
        summary["accepted"] = summary["accepted"] and summary["segments"] == rehearsed_pauses + 1
    else:
        summary["accepted"] = summary["accepted"] and any(
            entry[1] and entry[2] == "running" for entry in summary["operations"]) and any(
            entry[0] == WAIT_OPERATION and entry[2] == "completed" for entry in summary["operations"])
    publish(directory / "summary.json", summary)
    return summary | {"path": str(directory / "summary.json")}


def concurrency_check(root):
    """Real verifier containers side by side and cancelled one by one, driven by the scripted CLI.

    No model is involved. Long GenMC runs of the same route go at once up to the ceiling, a short one
    completes beside them, one more is refused, and each long run is cancelled on its own. Run in the
    fixture slice."""
    require_clean_scope()
    directory = operator_directory(root) / "fixtures" / f"test-concurrency-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    directory.parent.mkdir(parents=True, exist_ok=True)
    ceiling = MAX_CONCURRENT_VERIFICATIONS
    long_ids = ["v0001", "v0002", *(f"v{number:04d}" for number in range(4, ceiling + 2))]
    long_run = {"name": "long.c", "model": "RC11", "bound": "1", "mapping": "Synthetic long exploration."}
    short_run = {"name": "model.c", "model": "RC11", "bound": "1", "mapping": "Synthetic single load."}
    steps = [
        {"call": "write_work", "arguments": {"name": "long.c", "text": LONG_SOURCE}},
        {"call": "write_work", "arguments": {"name": "model.c", "text": ENVIRONMENT_SOURCE}},
        {"call": "write_work", "arguments": {"name": "output.log", "text": "synthetic\n"}},
        {"call": "verify_genmc_c", "arguments": long_run},
        {"call": "verify_genmc_c", "arguments": long_run},
        {"call": "verify_genmc_c", "arguments": short_run},
        *({"call": "verify_genmc_c", "arguments": long_run} for _ in range(ceiling - 2)),
        {"call": "verify_genmc_c", "arguments": long_run},  # One more than the ceiling: refused.
        {"call": STATUS_OPERATION, "arguments": {"run": "v0001"}},
        {"call": STATUS_OPERATION, "arguments": {"run": "v0003"}},
        {"call": CANCEL_OPERATION, "arguments": {"run": "v0001", "note": "first long run"}},
        {"call": WAIT_OPERATION, "arguments": {"run": "v0002", "note": "second long run still going"}},
        *({"call": CANCEL_OPERATION, "arguments": {"run": name, "note": "remaining long run"}} for name in long_ids[1:]),
        {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
    ]
    with TemporaryDirectory(prefix="wmv-restart-02-test-concurrency-", dir="/tmp") as temporary:
        staged, scratch = Path(temporary) / "input", Path(temporary) / "session"
        scratch.mkdir(mode=0o700)
        inputs = stage_environment(staged, "no_skill_no_docs")
        trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
        try:
            broker = TestBroker(staged, inputs, trial=trial, run_directory=directory,
                                wait_minutes=round(launch.VERIFY_WAIT_SECONDS / 60))
            broker.preflight()
            result = asyncio.run(launch.run_test_session(
                run_id=FIXTURE_ID, run_directory=directory, scratch=scratch, prompt="Synthetic test trial.",
                broker=broker, cgroup=trial, arm="no_skill_no_docs", command_builder=synthetic_builder({"steps": steps}),
                wait_seconds=10.0))
            with TemporaryDirectory(prefix="wmv-restart-02-test-docker-") as config:
                docker = partial(p3_run.broker_class("smoke", "docker_command"), Path(config))
                left = docker("ps", "--all", "--quiet", "--filter", f"label=wmv.restart-01.run_id={FIXTURE_ID}")
        finally:
            trial.recover_after_exit()
            trial.remove()
    summary = {"generation": GENERATION, "stage": "test", "check": "concurrency", "at_utc": utc_now()} | session_summary(
        directory, result)
    runs = {}
    for path in sorted(directory.glob("verification-*.json")):
        record = json.loads(path.read_bytes())
        runs[record["run"]] = {key: record.get(key) for key in (
            "started_at_utc", "ended_at_utc", "exit_code", "budget_trigger", "host_cgroup", "elapsed_seconds",
            "tool_cpu_seconds", "last_observed_tool_cpu_seconds", "peak_memory_bytes")}
    statuses = [[entry[1], entry[2]] for entry in summary["operations"] if entry[0] in (
        "verify_genmc_c", WAIT_OPERATION, STATUS_OPERATION, CANCEL_OPERATION)]
    long_runs, short = [runs.get(name) or {} for name in long_ids], runs.get("v0003") or {}
    summary.update(runs=runs, statuses=statuses, containers_left=left.split(), ceiling=ceiling)
    expected = [[True, "running"]] * 2 + [[True, "completed"]] + [[True, "running"]] * (ceiling - 2) + [
        [False, None], [True, "running"], [True, "completed"], [True, "cancelled"], [True, "running"]] + [
        [True, "cancelled"]] * (ceiling - 1)
    asked = [row for row in p3_run.journal(directory / "operations.jsonl") if row["operation"] == STATUS_OPERATION]
    summary["status_call_seconds"] = [row["elapsed_seconds"] for row in asked]
    summary["accepted"] = bool(
        summary["stop"] == ["REVIEW_COMPLETED", None] and summary["submission"] == "received"
        and statuses == expected and len(runs) == ceiling + 1
        and len(asked) == 2 and max(summary["status_call_seconds"]) < 1
        and all(run.get("budget_trigger") == "cancelled" for run in long_runs)
        and short.get("budget_trigger") is None and short.get("exit_code") == 0
        # Every long run was going when the first one was cancelled, each in its own cgroup with its own CPU reading.
        and all(run["started_at_utc"] < long_runs[0]["ended_at_utc"] <= run["ended_at_utc"] for run in long_runs)
        and len({run["host_cgroup"] for run in (*long_runs, short)}) == ceiling + 1
        and all((run["last_observed_tool_cpu_seconds"] or 0) > 1 for run in long_runs)
        and not summary["containers_left"])
    publish(directory / "summary.json", summary)
    return summary | {"path": str(directory / "summary.json")}


def main():
    os.umask(0o077)
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("inspect", "environment-check", "resume-check", "long-wait-check",
                                           "cancel-check", "concurrency-check"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--arms", nargs="*", choices=ARMS, default=list(ARMS))
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == "inspect":
        result = inspect()
    elif args.action == "environment-check":
        result = environment_check(root, args.arms)
    elif args.action == "resume-check":
        result = synthetic_check(root, "resume", prompt=REHEARSAL_PROMPT, durations={"verify_alpha": 1.0},
                                 rehearsed_pauses=1)
    elif args.action == "cancel-check":
        # A short wait so that the first call returns running at once; the run would go on for an hour.
        result = synthetic_check(root, "cancel", prompt=CANCEL_PROMPT, durations={"verify_alpha": 3600.0},
                                 rehearsed_pauses=0, wait_seconds=10.0)
    elif args.action == "concurrency-check":
        result = concurrency_check(root)
    else:
        # Longer than one wait: the call returns running, and wait_verification delivers the result.
        result = synthetic_check(root, "long-wait", prompt=LONG_WAIT_PROMPT,
                                 durations={"verify_alpha": launch.VERIFY_WAIT_SECONDS + 300}, rehearsed_pauses=0)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if isinstance(result, dict) and result.get("accepted") is False:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
