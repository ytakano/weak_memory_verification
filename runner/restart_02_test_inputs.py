"""Inputs, operations and prompts of a restart-02 test trial, where the agent chooses among the routes.

Two arms (user decision, 2026-12-14). The skill arm receives the case files, every route's documentation,
the common environment notes and skill/SKILL.md (read with read_skill). The other arm receives only the case
files and the submission schema: no skill and no documents. Both arms have the same verification, work and
submission operations. The training modules stay unchanged because the training registration pins their bytes.
"""

import copy
import io
import json
from pathlib import Path, PurePosixPath
import shutil
from threading import Event

from .p2_inputs import REPO
from .p3_inputs import digest
from .restart_01_inputs import file_ref
from .restart_01_tools import line_range
from .restart_02_inputs import OPERATIONS, TOOL_LABELS, broker_for, documentation
from .restart_02_launch import GENERATION
from .restart_02_test_submission import schema_bytes


STAGE = "test"
ARMS = ("skill", "no_skill_no_docs")
DOCUMENTED_ARMS = ("skill",)
TOOL_IDS = tuple(TOOL_LABELS)
SKILL_PATH = "skill/SKILL.md"
SKILL_SOURCE = REPO / "skills/evaluated/restart-02/v1/weak-memory-method-selection/SKILL.md"
COMMON_DOCS = REPO / "environment/restart-02/test-docs"
# The delivered folder of each route's documentation, as training delivered it.
DOC_FOLDERS = {"loom": "loom", "miri-genmc": "miri", "genmc-c": "genmc", "dartagnan": "dartagnan",
               "herd7": "herd7", "rocq-iris": "rocq-iris", "spin": "spin", "z3-direct": "z3-direct"}
VERIFY_OPERATIONS = tuple(OPERATIONS[tool_id] for tool_id in TOOL_IDS)
WAIT_OPERATION = "wait_verification"
CANCEL_OPERATION = "cancel_verification"
STATUS_OPERATION = "verification_status"
# Verifications may run side by side and can be cancelled (user decision, 2026-12-14, after the first
# registered trial waited three hours on one run). The ceiling only protects the host, which has 15 cores.
MAX_CONCURRENT_VERIFICATIONS = 8
# No per-run stop in the test (D-06). The brokers need a number; one year is beyond any trial, since the trial
# clock (one week) stops during usage-limit pauses. A run that reaches it anyway is logged as a time limit.
VERIFIER_CEILING_SECONDS = 365 * 24 * 3600
SUBMIT_DESCRIPTION = (
    "Submit JSON matching submission-schema.json. A later valid submission replaces the current one. "
    "Correct any reported diagnostics and resubmit."
)
RETRACT_DESCRIPTION = "Withdraw the current submission. Afterwards the trial has no submission until you submit again."
SKILL_DESCRIPTION = "Read the study skill delivered with this trial."
WAIT_PARAMETERS = {
    "run": "The run identifier returned by a verification that is still running.",
    "note": "Any note on the run's progress; it is recorded with the trial. May be empty.",
}


CANCEL_PARAMETERS = {
    "run": "The run identifier returned by a verification that is still running.",
    "note": "Any note on why the run is stopped; it is recorded with the trial. May be empty.",
}
CANCEL_DESCRIPTION = ("Stop a running verification and return what it produced until then, with status cancelled. "
                      "A run that has already ended returns its result unchanged.")


STATUS_PARAMETERS = {"run": "The run identifier returned by a verification."}
STATUS_DESCRIPTION = ("Return the state of a verification at once, without waiting: status running with the "
                      "elapsed time, or the result if the run has ended.")


def wait_description(minutes):
    return (f"Wait up to {minutes} more minutes for a running verification and return its result, or its status "
            "if it is still running.")


def verify_suffix(minutes):
    return (f" Returns the result when the run ends within {minutes} minutes; otherwise returns status running "
            f"with a run identifier for wait_verification, verification_status and cancel_verification. Up to "
            f"{MAX_CONCURRENT_VERIFICATIONS} verifications can run at the same time.")


def common_documentation():
    """The environment notes and each route's usage notes, delivered to both arms."""
    references = []
    for path in sorted(COMMON_DOCS.rglob("*")):
        if path.is_file():
            relative = PurePosixPath(path.relative_to(COMMON_DOCS).as_posix())
            parts = relative.parts
            if len(parts) == 1:
                destination = f"docs/{relative}"
            elif parts[0] in DOC_FOLDERS and len(parts) == 2:
                destination = f"docs/{DOC_FOLDERS[parts[0]]}/{parts[1]}"
            else:
                raise ValueError(f"Unexpected common documentation file: {relative}")
            references.append(file_ref(path, REPO) | {"destination": destination})
    return references


def delivered_documentation(tool_ids=TOOL_IDS):
    references = [reference for tool_id in tool_ids for reference in documentation(tool_id)]
    references += common_documentation()
    destinations = [reference["destination"] for reference in references]
    if len(set(destinations)) != len(destinations):
        raise ValueError("Two documentation files would share a delivered path")
    return references


def add_common_files(destination, arm, *, skill_source=SKILL_SOURCE):
    """Copy what a test trial receives besides its case: the schema and, for the skill arm, documents and skill."""
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    for reference in (delivered_documentation() if arm in DOCUMENTED_ARMS else ()):
        target = destination / reference["destination"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / reference["path"], target)
        if digest(target.read_bytes()) != reference["sha256"]:
            raise ValueError(f"Documentation changed while staging: {reference['path']}")
        target.chmod(0o400)
    schema = destination / "submission-schema.json"
    schema.write_bytes(schema_bytes())
    schema.chmod(0o400)
    if arm == "skill":
        target = destination / SKILL_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(skill_source, target)
        target.chmod(0o400)


def manifest(destination):
    files = [file_ref(path, destination) for path in sorted(destination.rglob("*")) if path.is_file()]
    return {"files": files, "file_manifest_sha256": digest(json.dumps(files, sort_keys=True).encode())}


class TestBroker:
    """Every route's verifier over one shared work area, with the shared inputs and file operations.

    Each route keeps its own registered broker; a separate support broker serves inputs, work files and
    the shared Clang. The route brokers never see the skill, so their training check stays in force.
    """

    tool_id = "agent_choice"

    def __init__(self, input_root, distribution, *, trial, run_directory, wait_minutes, tool_ids=TOOL_IDS,
                 build=broker_for):
        from .p3_run import broker_class

        self.input_root = Path(input_root)
        self.full_inputs = broker_class("trial", "InputBroker")(self.input_root, distribution)
        without = dict(distribution, files=[entry for entry in distribution["files"]
                                            if entry["path"] != SKILL_PATH])
        self.support = build("genmc-c", self.input_root, without, trial=trial, run_directory=run_directory)
        self.support.time_limit_seconds = VERIFIER_CEILING_SECONDS
        self.verifiers = {}
        for tool_id in tool_ids:
            broker = build(tool_id, self.input_root, without, trial=trial, run_directory=run_directory)
            broker.time_limit_seconds = VERIFIER_CEILING_SECONDS
            self.verifiers[OPERATIONS[tool_id]] = broker
        self.tool_ids = tuple(tool_ids)
        self.verifier_operations = tuple(self.verifiers)
        # compile_c stays a synchronous support call; route verifiers are handled as long runs.
        self.verify_operations = ("compile_c",)
        support_operations = [operation for operation in self.support.operations
                              if operation not in self.support.inputs.operations
                              and operation != OPERATIONS["genmc-c"]]
        self.input_operations = tuple(self.full_inputs.operations)
        self.run_operations = (WAIT_OPERATION, STATUS_OPERATION, CANCEL_OPERATION)
        self.operations = (*self.input_operations, *support_operations, *self.verifier_operations,
                           *self.run_operations)
        self.views = []
        self.operation_parameters = {operation: self.support.operation_parameters[operation]
                                     for operation in support_operations}
        self.operation_descriptions = {operation: self.support.operation_descriptions[operation]
                                       for operation in support_operations
                                       if operation in self.support.operation_descriptions}
        for operation, broker in self.verifiers.items():
            self.operation_parameters[operation] = broker.operation_parameters[operation]
            label = TOOL_LABELS[next(tool for tool in self.tool_ids if OPERATIONS[tool] == operation)]
            description = broker.operation_descriptions[operation]
            description = description.replace(f"Run the assigned {broker.tool_id} verifier.", f"Run {label}.")
            self.operation_descriptions[operation] = description + verify_suffix(wait_minutes)
        self.operation_parameters[WAIT_OPERATION] = WAIT_PARAMETERS
        self.operation_descriptions[WAIT_OPERATION] = wait_description(wait_minutes)
        self.operation_parameters[STATUS_OPERATION] = STATUS_PARAMETERS
        self.operation_descriptions[STATUS_OPERATION] = STATUS_DESCRIPTION
        self.operation_parameters[CANCEL_OPERATION] = CANCEL_PARAMETERS
        self.operation_descriptions[CANCEL_OPERATION] = CANCEL_DESCRIPTION

    def preflight(self):
        return {broker.tool_id: broker.preflight() for broker in self.verifiers.values()} | {
            "support": self.support.preflight()}

    def verifier_view(self, operation):
        """A route's broker for one run: its own cancellation and CPU reading, everything else shared.

        The route brokers keep these two per broker, which is enough for one run at a time. A copy per run lets
        runs of the same route go side by side and lets one run be cancelled without the others."""
        broker = self.verifiers[operation]
        view = copy.copy(broker)
        view.cancelled, view.active_cpu = Event(), 0.0
        if broker.cancelled.is_set():  # The trial is stopping.
            view.cancelled.set()
        self.views.append(view)
        return view

    def invoke(self, operation, arguments, view=None):
        if operation not in self.operations or operation in self.run_operations:
            raise PermissionError("operation not distributed")
        if operation in ("list_inputs", "read_skill"):
            return self.full_inputs.invoke(operation, arguments)
        if operation in self.verifiers:
            return (view or self.verifiers[operation]).invoke(operation, arguments)
        if operation == "read_evidence" and PurePosixPath(str(arguments.get("name"))).name == "record.json":
            return self.read_run_record(arguments)
        return self.support.invoke(operation, arguments)

    def read_run_record(self, arguments):
        """A verifier run record without its time ceiling, which would hint at the undisclosed trial limit."""
        if set(arguments) != {"name", "start", "end"}:
            raise PermissionError("invalid arguments")
        path = self.support.artifact(arguments["name"])
        try:
            record = json.loads(path.read_bytes())
        except ValueError:
            record = None
        if not isinstance(record, dict):
            return self.support.invoke("read_evidence", arguments)
        record.pop("time_limit_seconds", None)
        return line_range(io.StringIO(json.dumps(record, ensure_ascii=False, indent=2) + "\n"),
                          arguments["start"], arguments["end"])

    def artifact(self, name):
        return self.support.artifact(name)

    def cancel(self):
        for broker in (self.support, *self.verifiers.values(), *self.views):
            broker.cancel()

    def active_cpu_seconds(self):
        return sum(broker.active_cpu_seconds() for broker in (self.support, *self.verifiers.values(), *self.views))


def operation_schema(session_tools):
    return {name: dict(spec) for name, spec in session_tools.items()}


def schema_digest(session_tools):
    return digest(json.dumps(operation_schema(session_tools), ensure_ascii=False, sort_keys=True).encode())


def trial_prompt(case_id, arm):
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    first = ("Start by reading the study skill with read_skill and apply it throughout the trial.\n"
             if arm == "skill" else "")
    reading = ("Read contract.md, the fixed source under source/, docs/environment.md, and submission-schema.json, "
               "and read the tool documentation under docs/ as you need it." if arm in DOCUMENTED_ARMS else
               "Read contract.md, the fixed source under source/, and submission-schema.json.")
    return (
        f"Verification trial {case_id}.\n{first}"
        f"List the delivered files. {reading} Check the property "
        "for the exact contractual initial state, operations, reference model and finite boundary. Choose how to "
        "analyze it: you may use any of the verification operations, more than one of them, or none. Create the "
        "model, harness, proof or constraints in the trial work area. Trace shared operations, assumptions and "
        "transformations back to the delivered source. Record the source correspondence, modeled semantics, "
        "actual tool invocations, logs, generated evidence, exclusions, and any difference between a tool's scope "
        "and the contract. A static argument is permitted when it supports the conclusion. Report tool "
        "non-applicability, incomplete exploration or an unresolved proof accurately. Submit the conclusion and "
        "evidence through the submit operation and use its diagnostics to correct format errors."
    )


__all__ = [
    "ARMS", "DOCUMENTED_ARMS", "DOC_FOLDERS", "GENERATION", "SKILL_PATH", "SKILL_SOURCE", "STAGE", "TOOL_IDS", "TestBroker",
    "VERIFY_OPERATIONS", "WAIT_OPERATION", "add_common_files", "common_documentation", "delivered_documentation",
    "manifest", "operation_schema", "schema_digest", "trial_prompt",
]
