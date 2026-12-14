"""Synthetic pieces for checking the restart-02 test session without a model or a real verifier."""

import json
from pathlib import Path
import shutil
import sys
from threading import Event
import time

from .claude_launch import isolated_command
from .restart_02_test_launch import CLI_VERSION
from .restart_02_test_inputs import (
    CANCEL_DESCRIPTION, CANCEL_OPERATION, CANCEL_PARAMETERS, STATUS_DESCRIPTION, STATUS_OPERATION,
    STATUS_PARAMETERS, WAIT_OPERATION, WAIT_PARAMETERS, wait_description,
)
from .restart_02_test_submission import schema_bytes


SYNTHETIC = Path(__file__).with_name("claude_synthetic_test.py")
SUBMISSION = {
    "schema_version": 2, "conclusion": "contract_dependent",
    "summary": "The synthetic result differs between the two readings of the fixture contract.",
    "property": "At most one participant records success.", "memory_model": "SC",
    "initial_state": "The shared marker is initially 0.",
    "bounds": {"participants": 2, "attempts_per_participant": 1},
    "assumptions": ["Reading A: one attempt per participant. Reading B: retries are in scope."],
    "external_contracts": [],
    "source_mapping": [{"path": "source/fixture.c", "locator": "try_mark",
                        "explanation": "The model checks this shared update."}],
    "tool": {"applicability": "applicable", "status": "completed",
             "rationale": "The fixture has finite SC semantics."},
    "commands": [{"argv": ["verifier-fixture", "work/model.c"], "cwd": ".", "role": "verifier",
                  "exit_code": 0, "outcome": "The fixture search completed.", "logs": ["work/output.log"]}],
    "evidence": [{"kind": "search_coverage", "summary": "Reading A holds; reading B has a violation.",
                  "artifacts": ["work/output.log"]}],
    "artifacts": [{"path": "work/model.c", "kind": "model"}, {"path": "work/output.log", "kind": "log"}],
    "limitations": ["The contract does not say whether retries are in scope."],
}


class SyntheticRun:
    """What the test broker gives each run: its own cancellation."""

    def __init__(self, stopping):
        self.cancelled = Event()
        if stopping:
            self.cancelled.set()

    def cancel(self):
        self.cancelled.set()

    def stage_invocation(self):
        """The step the route brokers take right after copying the work files."""


class SyntheticTestBroker:
    """Two synthetic verifiers with set durations; a stop request ends a running one at once."""

    tool_id = "agent_choice"
    tool_ids = ("alpha", "beta")
    verifier_operations = ("verify_alpha", "verify_beta")
    verify_operations = ()
    input_operations = ("list_inputs", "read_input")

    def __init__(self, directory, *, durations=None, wait_minutes=60, copy_seconds=0.0, fail_when_stopped=False):
        self.directory = Path(directory)
        # copy_seconds stands for the copy of the work files at the start of a run; fail_when_stopped for a
        # container stop that fails because the run ended by itself at that moment.
        self.copy_seconds, self.fail_when_stopped, self.timeline = copy_seconds, fail_when_stopped, []
        self.durations = {"verify_alpha": 0.0, "verify_beta": 0.0} | (durations or {})
        self.cancelled = Event()
        self.started = []
        self.views = []
        self.operations = (*self.input_operations, "write_work", *self.verifier_operations, WAIT_OPERATION,
                           STATUS_OPERATION, CANCEL_OPERATION)
        self.operation_parameters = {
            "write_work": {"name": "Path under work/.", "text": "Complete UTF-8 file contents."},
            "verify_alpha": {"name": "Model file."}, "verify_beta": {"name": "Model file."},
            WAIT_OPERATION: WAIT_PARAMETERS, STATUS_OPERATION: STATUS_PARAMETERS,
            CANCEL_OPERATION: CANCEL_PARAMETERS,
        }
        self.operation_descriptions = {"write_work": "Write a work file.",
                                       "verify_alpha": "Run alpha.", "verify_beta": "Run beta.",
                                       WAIT_OPERATION: wait_description(wait_minutes),
                                       STATUS_OPERATION: STATUS_DESCRIPTION,
                                       CANCEL_OPERATION: CANCEL_DESCRIPTION}

    def verifier_view(self, tool):
        view = SyntheticRun(self.cancelled.is_set())
        self.views.append(view)
        return view

    def invoke(self, tool, arguments, view=None):
        if tool == "list_inputs":
            return ["contract.md", "submission-schema.json"]
        if tool == "read_input":
            if arguments["name"] == "submission-schema.json":
                return schema_bytes().decode()
            if arguments["name"] != "contract.md":
                raise PermissionError(arguments["name"])
            return "synthetic contract"
        if tool == "write_work":
            self.timeline.append(("write", arguments["name"]))
            return {"path": f"work/{arguments['name']}"}
        if arguments["name"] != "model.c":
            raise PermissionError("harness is unavailable or trial is stopping")
        self.started.append(tool)
        stop = (view or self).cancelled
        self.timeline.append(("copy_start", tool))
        time.sleep(self.copy_seconds)
        self.timeline.append(("copy_end", tool))
        if view is not None:
            view.stage_invocation()
        started = time.monotonic()
        while time.monotonic() - started < self.durations[tool] and not stop.is_set():
            time.sleep(0.02)
        if stop.is_set() and self.fail_when_stopped:
            raise RuntimeError("synthetic: the container had already exited")
        return {"exit_code": 137 if stop.is_set() else 0, "log": f"{tool} ok", "artifacts": [],
                "elapsed_seconds": time.monotonic() - started, "peak_memory_bytes": 1,
                "tool_cpu_seconds": 0.25, "private": "hidden",
                "budget_trigger": "cancelled" if stop.is_set() else None}

    def cancel(self):
        self.cancelled.set()
        for view in self.views:
            view.cancel()

    def artifact(self, name):
        path = self.directory / "artifact"
        path.write_text(name)
        return path


def synthetic_builder(scenario, launches=None):
    """Launch the scripted CLI through the same isolation script as the real one."""
    def build(home, control, inner):
        if launches is not None:
            launches.append(list(inner))
        script = control / "synthetic_test.py"
        if not script.exists():
            shutil.copyfile(SYNTHETIC, script)
        (control / "scenario.json").write_text(json.dumps({"version": CLI_VERSION} | scenario))
        fake = (sys.executable, "-I", "-B", str(script), str(control / "scenario.json"), *inner[1:])
        return isolated_command(home, control, fake, token_file=None, cli=sys.executable)
    return build
