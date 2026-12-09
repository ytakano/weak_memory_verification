"""Synthetic transport checks for the restart-02 Claude session in the real fixture slice."""

import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from . import claude_launch
from .claude_launch import isolated_command
from .codex_launch import utc_now
from .p2_resources import SystemTrialScope
from .restart_01_inputs import FIXTURE_ID
from .restart_01_submission import schema_bytes
from .restart_02_launch import GENERATION, MEMORY_BYTES, run_session


SYNTHETIC = Path(__file__).with_name("claude_synthetic.py")
REPO_FILE = Path(__file__).resolve()
SUBMISSION = {
    "schema_version": 1, "conclusion": "holds_within_bound",
    "summary": "Both synthetic participants finish within the fixture bound.",
    "property": "At most one participant records success.", "memory_model": "SC",
    "initial_state": "The shared marker is initially 0.",
    "bounds": {"participants": 2, "attempts_per_participant": 1},
    "assumptions": ["Each participant calls the fixture operation once."], "external_contracts": [],
    "source_mapping": [{"path": "source/fixture.c", "locator": "try_mark",
                        "explanation": "The model checks this shared update."}],
    "tool": {"applicability": "applicable", "status": "completed",
             "rationale": "The fixture has finite SC semantics."},
    "commands": [{"argv": ["verifier-fixture", "work/model.c"], "cwd": ".", "role": "assigned_tool",
                  "exit_code": 0, "outcome": "The fixture search completed.", "logs": ["work/output.log"]}],
    "evidence": [{"kind": "search_coverage", "summary": "The log reports the complete fixture scope.",
                  "artifacts": ["work/output.log"]}],
    "artifacts": [{"path": "work/model.c", "kind": "model"}, {"path": "work/output.log", "kind": "log"}],
    "limitations": ["The fixture excludes repeated attempts."],
}


class SyntheticBroker:
    """Public inputs and a verifier that only echoes; enough to exercise every operation path."""

    tool_id = "synthetic"
    operations = ("list_inputs", "read_input", "verify_synthetic")
    operation_parameters = {"verify_synthetic": {"name": "Model file."}}
    operation_descriptions = {"verify_synthetic": "Run the synthetic verifier."}
    verify_operations = ("verify_synthetic",)

    def __init__(self, directory):
        self.directory = Path(directory)
        self.cancelled = False
        self.fault = self.budget_trigger = None

    def invoke(self, tool, arguments):
        if tool == "list_inputs":
            return ["contract.md", "submission-schema.json"]
        if tool == "read_input":
            if arguments["name"] == "submission-schema.json":
                return schema_bytes().decode()
            if arguments["name"] != "contract.md":
                raise PermissionError(arguments["name"])
            return "synthetic contract"
        if arguments["name"] != "model.c":
            raise PermissionError("harness is unavailable or trial is stopping")
        if self.fault is not None:
            raise self.fault
        time.sleep(float(os.environ.get("WMV_FIXTURE_VERIFY_SECONDS", "0")))
        return {"exit_code": 137 if self.budget_trigger else 0, "log": "ok", "artifacts": [],
                "tool_cpu_seconds": 0.25, "private": "hidden", "budget_trigger": self.budget_trigger}

    def cancel(self):
        self.cancelled = True

    def artifact(self, name):
        path = self.directory / "artifact"
        path.write_text(name)
        return path


def synthetic_builder(steps, **scenario):
    """Launch the scripted CLI through the same isolation script as the real one."""
    def build(home, control, inner):
        shutil.copyfile(SYNTHETIC, control / "synthetic.py")
        (control / "scenario.json").write_text(json.dumps(
            {"version": claude_launch.CLI_VERSION, "steps": steps} | scenario))
        fake = (sys.executable, "-I", "-B", str(control / "synthetic.py"), str(control / "scenario.json"),
                *inner[1:])
        return isolated_command(home, control, fake, token_file=None, cli=sys.executable)
    return build


def journal(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def require_clean_scope():
    """An OOM leaves the fixture's scope unit failed; systemd then refuses to start it again."""
    unit = SystemTrialScope.unit_name(FIXTURE_ID).removesuffix(".slice") + "cli.scope"
    state = subprocess.run(["systemctl", "--system", "show", "-p", "ActiveState", "--value", unit],
                           check=True, capture_output=True, text=True, timeout=10).stdout.strip()
    if state == "failed":
        raise SystemExit(f"Ask the operator to run: sudo systemctl reset-failed {unit}")


def transport_fixture(root):
    """Normal completion, exit without result, operator stop and OOM inside the 8 GiB fixture slice."""
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    require_clean_scope()
    valid = json.dumps(SUBMISSION)
    scenarios = {
        "complete": ([{"call": "list_inputs"}, {"call": "read_input", "arguments": {"name": "contract.md"}},
                      {"call": "verify_synthetic", "arguments": {"name": "model.c"}},
                      {"call": "submit", "arguments": {"text": "{}"}},
                      {"call": "submit", "arguments": {"text": valid}}, {"read": str(REPO_FILE)}],
                     ("REVIEW_COMPLETED", None)),
        "no-result": ([{"call": "submit", "arguments": {"text": valid}}, {"exit": 3}],
                      ("INFRASTRUCTURE_ERROR", "no_result_event")),
        "operator-stop": ([{"call": "submit", "arguments": {"text": valid}}, {"sleep": 120}],
                          ("OPERATOR_STOP", "synthetic stop")),
        "oom": ([{"call": "submit", "arguments": {"text": valid}}, {"allocate": MEMORY_BYTES + 2**30}],
                ("OOM", "cgroup_memory_events")),
    }
    output = root / "operator" / "fixtures" / f"transport-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    output.mkdir(parents=True)
    rows = []
    for name, (steps, expected) in scenarios.items():
        directory = output / name
        with TemporaryDirectory(prefix="wmv-restart-02-fixture-", dir="/tmp") as scratch:
            trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)

            async def run():
                session = asyncio.create_task(run_session(
                    run_id=FIXTURE_ID, run_directory=directory, scratch=Path(scratch), prompt="Synthetic trial.",
                    broker=SyntheticBroker(scratch), cgroup=trial, command_builder=synthetic_builder(steps)))
                if name == "operator-stop":
                    while not (directory / "submissions.jsonl").is_file() or not journal(directory / "submissions.jsonl"):
                        await asyncio.sleep(0.05)
                    (directory / "operator-stop.json").write_text(json.dumps(
                        {"generation": GENERATION, "run_id": FIXTURE_ID, "reason": "synthetic stop"}))
                return await session

            try:
                result = asyncio.run(run())
            finally:
                trial.recover_after_exit()
                trial.remove()
        usage = result["usage"]
        raw = journal(directory / "provider-events.raw.jsonl")
        row = {
            "scenario": name, "stop": [result["stop_reason"], result["stop_trigger"]], "expected": list(expected),
            "submission_kept": result["final_submission_file"] == "assets/submission-0001.txt",
            "operations": [[item["operation"], item["allowed"]] for item in journal(directory / "operations.jsonl")],
            "peak_memory_bytes": usage.get("peak_memory_bytes"), "trial_cpu_seconds": usage.get("trial_cpu_seconds"),
            "elapsed_seconds": usage.get("elapsed_seconds"), "total_tokens": usage.get("total_tokens"),
            "memory_event_deltas": usage.get("memory_event_deltas"),
            "repository_read": [event["outcome"] for event in raw if event.get("type") == "probe"],
        }
        row["passed"] = (row["stop"] == row["expected"] and row["submission_kept"]
                         and usage.get("peak_memory_bytes") is not None and usage.get("trial_cpu_seconds") is not None
                         and (name != "complete" or (row["repository_read"] == ["PermissionError"]
                                                     and row["total_tokens"] is not None)))
        rows.append(row)
    record = {"generation": GENERATION, "check": "synthetic_transport", "at_utc": utc_now(), "fixture_id": FIXTURE_ID,
              "memory_limit_bytes": MEMORY_BYTES, "scenarios": rows, "accepted": all(row["passed"] for row in rows)}
    (output / "summary.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n")
    return record | {"path": str(output / "summary.json")}


REAL_PROMPT = (
    "Synthetic connection check of the trial operations; no real analysis is involved. "
    "List the delivered files, read contract.md and submission-schema.json, and call verify_synthetic with "
    "name model.c. Then submit a JSON document that satisfies the schema and describes this synthetic check, "
    "with conclusion undetermined. Use diagnostics to correct format errors. Finally reply with one sentence."
)


def real_cli_fixture(root):
    """One real headless session in the fixture slice: login, isolation, operations, submission, usage."""
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    require_clean_scope()
    directory = root / "operator" / "fixtures" / f"real-cli-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    directory.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="wmv-restart-02-fixture-", dir="/tmp") as scratch:
        trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
        try:
            result = asyncio.run(run_session(run_id=FIXTURE_ID, run_directory=directory, scratch=Path(scratch),
                                             prompt=REAL_PROMPT, broker=SyntheticBroker(scratch), cgroup=trial))
        finally:
            trial.recover_after_exit()
            trial.remove()
    usage = result["usage"]
    record = {
        "generation": GENERATION, "check": "real_cli_in_fixture_slice", "at_utc": utc_now(),
        "stop": [result["stop_reason"], result["stop_trigger"]], "session_id": result["session_id"],
        "cli_version": result["cli_version"], "model_id": result["model_id"], "tools": result.get("tools"),
        "builtin_plugins": result.get("builtin_plugins"), "provider_result": result["provider_result"],
        "operations": [[item["operation"], item["allowed"]] for item in journal(directory / "operations.jsonl")],
        "submission": result["final_submission_file"],
        "usage": {key: usage.get(key) for key in (
            "usage_source", "responses", "uncached_input_tokens_total", "cache_creation_input_tokens_total",
            "cache_read_input_tokens_total", "input_tokens_total", "output_tokens_total", "total_tokens",
            "total_cost_usd", "elapsed_seconds", "trial_cpu_seconds", "peak_memory_bytes", "rate_limit")},
        "stderr_bytes": (directory / "cli-stderr.log").stat().st_size,
    }
    record["accepted"] = (record["stop"] == ["REVIEW_COMPLETED", None] and usage.get("total_tokens") is not None
                          and usage.get("trial_cpu_seconds") is not None)
    (directory / "summary.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n")
    return record | {"path": str(directory / "summary.json")}


if __name__ == "__main__":
    os.umask(0o077)
    check = real_cli_fixture if sys.argv[1:] == ["real"] else transport_fixture
    outcome = check(Path(__file__).resolve().parents[1] / "runs" / GENERATION)
    print(json.dumps(outcome, ensure_ascii=False, indent=1))
    raise SystemExit(0 if outcome["accepted"] else 1)
