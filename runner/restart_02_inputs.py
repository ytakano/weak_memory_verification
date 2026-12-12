"""Preregister restart-02 training: eight verification routes over the inherited fixed inputs."""

import hashlib
import json

from . import claude_launch
from . import restart_01_inputs as inherited
from .codex_launch import tool_specs
from .p2_inputs import REPO
from .p3_inputs import digest, load
from .p4_run import publish
from .restart_01_addition import TOOL_VERSIONS, route_docs
from .restart_01_addition_tools import AdditionBroker, OPERATIONS as ADDED_OPERATIONS, TOOL_NAMES
from .restart_01_inputs import (
    CASES, FIXTURE_ID, LIMITS, MEMORY_BYTES, checked_file, contained_file, file_hash, file_ref, stage_case,
)
from .restart_01_submission import schema_bytes
from .restart_01_tools import IMAGE, RestartVerificationBroker, TOOL_OPERATIONS
from .restart_02_launch import GENERATION, QUOTA_MAX_UTILIZATION, QUOTA_WINDOW_MAX_UTILIZATION
from .restart_02_tools import ADDED_TOOL_ROOT, FIRST_TOOL_ROOT


STAGE = "training"
ROOT = REPO / "runs" / GENERATION
INHERITANCE = ROOT / "inheritance.json"
RUBRIC = REPO / "adjudication/restart-01/training-rubric.md"
TOOL_LABELS = inherited.TOOL_LABELS | TOOL_NAMES
OPERATIONS = TOOL_OPERATIONS | ADDED_OPERATIONS
WORK_NAME = "Path relative to the trial work area, without a leading work/."
MAPPING = "How the authored file corresponds to the distributed source, property and finite scope."
# Each route states the values it actually accepts. Keys keep the registered argument order.
PARAMETERS = {
    "loom": ("Rust file (.rs) that defines pub fn check(bound: usize); the wrapper runs it under loom::model.",
             "Loom", "Positive integer passed to check and set as WMV_BOUND."),
    "miri-genmc": ("Rust program (.rs) with fn main.", "RC11, SC or RC11-weak-cas",
                   "Positive integer set as the WMV_BOUND environment variable and recorded with the run."),
    "genmc-c": ("C11 file (.c). Distributed headers are on the include path.", "RC11, SC or TSO",
                "Positive integer defined as the macro WMV_BOUND."),
    "dartagnan": ("C11 file (.c) for RC11 or SC; litmus file (.litmus) for TSO or LKMM.", "RC11, SC, TSO or LKMM",
                  "Positive integer used as the unrolling bound and, for C, defined as the macro WMV_BOUND."),
    "herd7": ("Litmus file (.litmus).", "TSO or LKMM", "Positive integer used as the branch-unroll bound."),
    "rocq-iris": ("Rocq file (.v).", "ORC11 or IRIS", "Positive integer recorded with the run; use 1."),
    "spin": ("Promela file (.pml).", "Promela", "Positive integer used as pan's maximum search depth."),
    "z3-direct": ("SMT-LIB 2 file (.smt2).", "SMT-LIB2",
                  "Positive integer recorded with the run; enforce the bound inside the SMT-LIB file."),
}
WORK_OPERATIONS = ("read_work", "write_work", "patch_work", "compile_c")
SCAFFOLD = (
    "claude_launch.py", "claude_isolation.py", "claude_mcp_relay.py", "restart_02.py", "restart_02_inputs.py",
    "restart_02_launch.py", "restart_02_tools.py", "restart_01_tools.py", "restart_01_addition_tools.py",
    "restart_01_addition_explicit.py", "restart_01_addition_herd.py", "restart_01_addition_rocq.py",
    "restart_01_submission.py", "restart_01_inputs.py", "codex_launch.py", "p2_resources.py",
)


def broker_for(tool_id, staged, inputs, *, trial, run_directory):
    """The registered broker of either origin, with route-specific argument descriptions."""
    if tool_id in TOOL_OPERATIONS:
        broker = RestartVerificationBroker(staged, inputs, tool_id, FIRST_TOOL_ROOT, trial=trial,
                                           run_directory=run_directory)
    else:
        broker = AdditionBroker(staged, inputs, tool_id, ADDED_TOOL_ROOT.resolve(strict=True), trial=trial,
                                run_directory=run_directory)
    name, model, bound = PARAMETERS[tool_id]
    parameters = dict(broker.operation_parameters)
    for operation in WORK_OPERATIONS:
        parameters[operation] = parameters[operation] | {"name": WORK_NAME}
    parameters[OPERATIONS[tool_id]] = {"name": f"{WORK_NAME} {name}", "bound": bound,
                                       "model": f"One of: {model}.", "mapping": MAPPING}
    broker.operation_parameters = parameters
    return broker


def operation_schema(broker):
    """What the agent sees for every operation, including the session's description overrides."""
    tools = tool_specs(broker)
    tools["submit"]["description"] = (
        "Submit JSON matching submission-schema.json. Correct any reported diagnostics and resubmit."
    )
    for operation, description in broker.operation_descriptions.items():
        tools[operation]["description"] = description
    return tools


def schema_digest(broker):
    return digest(json.dumps(operation_schema(broker), ensure_ascii=False, sort_keys=True).encode())


def inheritance():
    """R0 and R1 must still hold for the bytes this registration binds."""
    record, sha = load(INHERITANCE)
    baseline = inherited.baseline_receipt()
    if (record["generation"] != GENERATION or record["snapshot_commit"] != baseline["snapshot_commit"]
            or record["split"]["training"] != list(CASES)):
        raise ValueError("The inherited baseline differs from the restart-02 inheritance record")
    for reference in record["evaluator_files"]:
        checked_file(REPO, reference)
    return {"record": file_ref(INHERITANCE, REPO), "record_sha256": sha} | baseline


def distribution_manifest(root):
    folder = root / "distribution"
    manifest, sha = load(folder / "manifest.json")
    entries = manifest["entries"]
    if (manifest["generation"] != GENERATION
            or {entry["target_id"]: entry["neutral_id"] for entry in entries} != CASES):
        raise ValueError("Distribution does not contain the seven fixed training cases")
    old, old_sha = load(inherited.ROOT / "distribution/manifest.json")
    if manifest["inherited_manifest"]["sha256"] != old_sha or entries != old["entries"]:
        raise ValueError("Distribution entries differ from the inherited restart-01 manifest")
    for entry in entries:
        if entry["variant"] != "unchanged" or entry["status"] != "ready":
            raise ValueError(f"Distribution is not ready for {entry['target_id']}")
        inherited.check_case(folder, entry)
    return manifest, sha


def documentation(tool_id):
    return inherited.documentation(tool_id) if tool_id in TOOL_OPERATIONS else route_docs(tool_id)


def agent_conditions():
    if file_hash(claude_launch.CLI_PATH) != claude_launch.CLI_SHA256:
        raise ValueError("The fixed Claude Code CLI binary changed")
    return {
        "agent": "claude-code-headless", "cli_version": claude_launch.CLI_VERSION,
        "cli_path": str(claude_launch.CLI_PATH), "cli_sha256": claude_launch.CLI_SHA256,
        "model": claude_launch.MODEL, "effort": claude_launch.EFFORT,
        "system_prompt_sha256": hashlib.sha256(claude_launch.SYSTEM_PROMPT.encode()).hexdigest(),
        "environment": claude_launch.ENVIRONMENT, "builtin_tools": [],
        "authentication": "subscription_long_lived_token_file",
        "quota_max_utilization": QUOTA_MAX_UTILIZATION,
        "quota_window_max_utilization": QUOTA_WINDOW_MAX_UTILIZATION,
    }


def registration(root, qualification_path, environment_check_path):
    """Freeze the Cartesian product after the tool and environment gates passed."""
    fixed = inheritance()
    distribution, distribution_sha = distribution_manifest(root)
    qualification, _ = load(qualification_path)
    environment, _ = load(environment_check_path)
    if (qualification["generation"] != GENERATION or qualification["fixture_id"] != FIXTURE_ID
            or qualification["image_id"] != IMAGE
            or [route["tool_id"] for route in qualification["routes"]] != list(TOOL_LABELS)):
        raise ValueError("The tool qualification does not cover the eight candidate routes")
    checked = {row["tool_id"]: row for row in environment["routes"]}
    if environment["generation"] != GENERATION or set(checked) != set(TOOL_LABELS):
        raise ValueError("The environment check does not cover the eight candidate routes")
    tools = []
    for route in qualification["routes"]:
        tool_id = route["tool_id"]
        if route["status"] == "passed" and checked[tool_id]["accepted"] is True:
            tools.append({"tool_id": tool_id, "name": TOOL_LABELS[tool_id],
                          "version": TOOL_VERSIONS.get(tool_id), "asset_pins": route["asset_pins"],
                          "operations": route["operations"],
                          "operation_schema_sha256": checked[tool_id]["operation_schema_sha256"],
                          "documentation": documentation(tool_id)})
        elif not (route.get("reason") or checked[tool_id].get("reason")):
            raise ValueError(f"Unresolved qualification for {tool_id}")
    if not tools:
        raise ValueError("No verification route passed")
    entries = {entry["target_id"]: entry for entry in distribution["entries"]}
    assignments = []
    for target, neutral in CASES.items():
        for tool in tools:
            assignments.append({"assignment_id": f"{neutral}/{tool['tool_id']}", "stage": STAGE,
                                "target_id": target, "case_id": neutral, "tool_id": tool["tool_id"],
                                "source_sha256": entries[target]["source_sha256"],
                                "contract_sha256": entries[target]["contract_sha256"],
                                "launch_rank": len(assignments)})
    value = {
        "generation": GENERATION, "stage": STAGE, "schema_version": 1, "inherited_from": "restart-01",
        "source_distribution_sha256": distribution_sha, "baseline": fixed, "agent": agent_conditions(),
        "host": "hx90", "limits": LIMITS, "concurrency": 1, "tools": tools,
        "excluded_routes": [{"tool_id": tool_id, "reason": checked[tool_id].get("reason")
                             or next(r for r in qualification["routes"] if r["tool_id"] == tool_id).get("reason")}
                            for tool_id in TOOL_LABELS if tool_id not in {tool["tool_id"] for tool in tools}],
        "runtime_image": IMAGE, "tool_roots": qualification["tool_roots"],
        "tool_versions": file_ref(REPO / "environment/p0-tools/versions.txt", REPO),
        "qualification": file_ref(qualification_path, root),
        "environment_check": file_ref(environment_check_path, root),
        "scaffold": [file_ref(REPO / "runner" / name, REPO) for name in SCAFFOLD],
        "rubric": file_ref(RUBRIC, REPO), "submission_schema_sha256": digest(schema_bytes()),
        "prompt_template_sha256": digest(trial_prompt({"case_id": "{case}", "tool_id": "spin"}).encode()),
        "assignments": assignments, "planned_trials": len(assignments),
    }
    publish(root / "registration.json", value)
    return value


def validate_registration(root, *, check_scaffold):
    manifest, sha = load(root / "registration.json")
    if manifest["generation"] != GENERATION or manifest["limits"] != LIMITS:
        raise ValueError("Registration scope or limits changed")
    if check_scaffold:
        for reference in (*manifest["scaffold"], manifest["rubric"], manifest["tool_versions"]):
            checked_file(REPO, reference)
        for key in ("qualification", "environment_check"):
            checked_file(root, manifest[key])
        if file_hash(root / "distribution/manifest.json") != manifest["source_distribution_sha256"]:
            raise ValueError("Distribution manifest changed after preregistration")
        for added in manifest.get("added_distributions", []):
            if "superseded_by_amendment" not in added and file_hash(root / added["path"]) != added["sha256"]:
                raise ValueError("An added distribution manifest changed after its registration")
        if manifest["agent"] != agent_conditions():
            raise ValueError("The agent conditions differ from the preregistration")
    return manifest, sha


def trial_prompt(assignment):
    tool_id = assignment["tool_id"]
    return (
        f"Training verification trial {assignment['case_id']}. Assigned tool: {TOOL_LABELS[tool_id]} "
        f"(operation {OPERATIONS[tool_id]}).\n"
        "List the delivered files. Read contract.md, the fixed source under source/, the assigned tool "
        "documentation under docs/, and submission-schema.json. Check the property for the exact contractual "
        "initial state, operations, reference model and finite boundary. Create the model, harness, proof or "
        "constraints in the trial work area and apply the assigned tool when it is applicable. Trace shared "
        "operations, assumptions and transformations back to the delivered source. Record the source "
        "correspondence, modeled semantics, actual tool invocations, logs, generated evidence, exclusions, and "
        "any difference between the tool's scope and the contract. A static argument is permitted when it "
        "supports the conclusion. Report tool non-applicability, incomplete exploration or an unresolved proof "
        "accurately. Submit the conclusion and evidence through the submit operation and use its diagnostics "
        "to correct format errors."
    )


__all__ = [
    "CASES", "FIXTURE_ID", "GENERATION", "LIMITS", "MEMORY_BYTES", "OPERATIONS", "ROOT", "STAGE", "TOOL_LABELS",
    "broker_for", "contained_file", "distribution_manifest", "file_hash", "file_ref", "inheritance",
    "operation_schema", "registration", "schema_digest", "stage_case", "trial_prompt", "validate_registration",
]
