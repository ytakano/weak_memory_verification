"""Acceptance checks for restart-01 using public synthetic input only."""

import asyncio
import inspect
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from uuid import uuid4

from . import p3_run
from .codex_launch import utc_now
from .p2_resources import SystemTrialScope
from .p3_inputs import load
from .p3_rerun_skill import isolation_fixture
from .p4_run import publish
from .recovery import QuotaObservation, reconcile
from .restart_01 import (accepted_submission, databases, normalized_metrics,
                         operator_directory, recover, run_isolated)
from .restart_01_inputs import (FIXTURE_ID, GENERATION, MEMORY_BYTES, STAGE, TOOL_DOCS,
                                distribution_manifest, documentation, file_ref, stage_case)
from .restart_01_submission import schema_bytes


SYNTHETIC_SOURCE = """#include <assert.h>
#include <stdatomic.h>
int main(void) {
    atomic_int example = 0;
    atomic_store_explicit(&example, 7, memory_order_release);
    assert(atomic_load_explicit(&example, memory_order_acquire) == 7);
    return 0;
}
"""
SYNTHETIC_CONTRACT = """# Public transport fixture

Check that the only load returns 7 in the given program under {model}.
The initial value is zero. One participant performs one store followed by one
load. The fixture has no external contracts.
"""
SYNTHETIC_RUST = """    let example = NAME::AtomicI32::new(0);
    example.store(7, NAME::Ordering::Release);
    assert_eq!(example.load(NAME::Ordering::Acquire), 7);
"""
SYNTHETIC_WORKSPACE = "restart-01-public-fixture"


def fixture_source(tool_id):
    if tool_id == "loom":
        body = SYNTHETIC_RUST.replace("NAME", "loom::sync::atomic")
        return "example.rs", f"pub fn check(_: usize) {{\n{body}}}\n", "Loom"
    if tool_id == "miri-genmc":
        body = SYNTHETIC_RUST.replace("NAME", "std::sync::atomic")
        return "example.rs", f"fn main() {{\n{body}}}\n", "RC11"
    return "example.c", SYNTHETIC_SOURCE, "RC11"


class FixtureWorkerInterrupted(RuntimeError):
    pass


def recovery_fixture():
    """Use the actual durable stores and synthetic events at both sides of turn delivery."""
    with TemporaryDirectory(prefix="wmv-restart-01-recovery-") as name:
        root = Path(name)
        assignment = {"assignment_id": "synthetic-recovery", "stage": STAGE}
        manifest = {"assignments": [assignment]}
        backend, ledger = databases(root, manifest, initialize=True)
        available = QuotaObservation("available")
        row = reconcile(ledger, backend, manifest, STAGE, available, new_start_limit=1)[0]
        run_id = row["run_id"]

        def before_turn(claimed, _, directory):
            if claimed != run_id:
                raise AssertionError("The pre-turn attempt changed run ID")
            (directory / "fixture.txt").write_text("pre-turn partial output", encoding="utf-8")
            raise FixtureWorkerInterrupted

        try:
            backend.work_next(before_turn)
        except FixtureWorkerInterrupted:
            pass
        recover(root, backend, ledger)
        if backend.lookup(run_id).state != "accepted":
            raise AssertionError("A pre-turn interruption must preserve the reservation")

        def after_turn(claimed, _, directory):
            from .restart_01_launch import RestartEvidence

            if claimed != run_id:
                raise AssertionError("Restart changed the reserved run ID")
            publish(directory / "turn-request.json", {"run_id": run_id, "generation": GENERATION})
            evidence = RestartEvidence(directory, run_id, SimpleNamespace(artifact=lambda path: directory / path))
            work = directory / "work"
            work.mkdir()
            (work / "partial.txt").write_text("partial synthetic output", encoding="utf-8")
            submission = {
                "schema_version": 1, "conclusion": "undetermined", "summary": "Interrupted synthetic fixture",
                "property": "The load returns 7", "memory_model": "RC11", "initial_state": "Zero",
                "bounds": {"participants": 1, "stores": 1, "loads": 1}, "assumptions": [],
                "external_contracts": [], "source_mapping": [],
                "tool": {"applicability": "undetermined", "status": "not_run", "rationale": "Interrupted first"},
                "commands": [], "evidence": [],
                "artifacts": [{"path": "work/partial.txt", "kind": "other"}], "limitations": ["Synthetic stop"],
            }
            evidence.edit_submission("submit", {"text": json.dumps(submission)}, "synthetic-submit")
            raise FixtureWorkerInterrupted

        try:
            backend.work_next(after_turn)
        except FixtureWorkerInterrupted:
            pass
        recover(root, backend, ledger)
        rows = reconcile(ledger, backend, manifest, STAGE, available, new_start_limit=1)
        record, _ = load(ledger.directory / run_id / "record.json")
        if (rows[0]["state"] != "finished" or rows[0]["run_id"] != run_id
                or backend.work_next(after_turn) is not None or record["submission"]["status"] != "received"
                or record["submission"]["referenced_files"][0]["status"] != "present"):
            raise AssertionError("An interrupted turn was duplicated or a partial artifact was lost")
        return {"pre_turn_retained_reservation": True, "post_turn_not_reissued": True,
                "partial_submission": record["submission"], "partial_metrics": record["metrics"]}


def local_preflight(root):
    """Record replay checks that are independent of administrative slice setup."""
    operator = operator_directory(root)
    record = operator / "local-preflight.json"
    if record.exists():
        return load(record)[0]
    isolation = isolation_fixture()
    recovery = recovery_fixture()
    manifest, distribution_sha = distribution_manifest(root)
    tools = [{"tool_id": tool_id, "documentation": documentation(tool_id)} for tool_id in TOOL_DOCS]
    staged = []
    with TemporaryDirectory(prefix="wmv-restart-01-staging-") as name:
        for entry in manifest["entries"]:
            for tool in tools:
                assignment = {key: entry[key] for key in ("target_id", "source_sha256", "contract_sha256")}
                assignment.update(case_id=entry["neutral_id"], tool_id=tool["tool_id"])
                destination = Path(name) / entry["neutral_id"] / tool["tool_id"]
                destination.parent.mkdir(exist_ok=True)
                delivery = stage_case(root, assignment, {"tools": tools}, destination)
                staged.append(assignment | {"file_manifest_sha256": delivery["file_manifest_sha256"]})
    output = {"generation": GENERATION, "accepted": True,
              "landlock_isolation": isolation, "durable_recovery": recovery,
              "distribution_sha256": distribution_sha, "staged_candidate_combinations": staged}
    publish(record, output)
    return output


def ensure_tool_smoke(root, tool_root):
    path = operator_directory(root) / "tool-smoke.json"
    if not path.is_file():
        subprocess.run([sys.executable, "-B", "-m", "runner.test_restart_01_tools",
                        "--slice", FIXTURE_ID, "--tool-root", str(tool_root), "--output", str(path)],
                       check=True)
    return path, load(path)[0]


def transport_server(operation, filename, memory_model, canaries, workspace):
    """Synthetic stdio peer executed in the actual trial cgroup and Landlock domain."""
    import json
    from pathlib import Path
    import sys
    import time

    def receive():
        return json.loads(sys.stdin.readline())

    def send(**message):
        print(json.dumps(message), flush=True)

    def reply(method, result):
        request = receive()
        assert request["method"] == method
        send(id=request["id"], result=result(request["params"]) if callable(result) else result)

    def tool(name, arguments, call_id, *, allowed=True):
        send(id=call_id, method="item/tool/call", params={
            "threadId": "synthetic-thread", "turnId": "synthetic-turn",
            "tool": name, "callId": call_id, "arguments": arguments,
        })
        response = receive()
        assert response["id"] == call_id and response["result"]["success"] is allowed
        return response["result"]["contentItems"][0]["text"]

    for canary in canaries:
        try:
            Path(canary).read_text()
        except PermissionError:
            pass
        else:
            raise AssertionError("The synthetic App Server read an out-of-trial canary")
    reply("initialize", {})
    assert receive()["method"] == "initialized"
    reply("account/read", {"account": {"type": "chatgpt", "planType": "prolite"},
                           "workspaceRouting": {"chatgptAccountId": workspace}})
    reply("config/read", {"config": {"forced_login_method": "chatgpt", "model_provider": "openai",
                                     "web_search": "disabled", "mcp_servers": {}}})

    def thread(params):
        assert not params["runtimeWorkspaceRoots"] and not params["environments"] and params["ephemeral"]
        advertised = {item["name"] for item in params["dynamicTools"]}
        assert {operation, "read_evidence", "submit"} <= advertised
        assert not {"shell", "read_skill"} & advertised
        assert {name for name in advertised if name.startswith("verify_")} == {operation}
        return {"model": params["model"], "modelProvider": "openai", "cwd": params["cwd"],
                "approvalPolicy": "never", "sandbox": {"type": "readOnly"},
                "thread": {"id": "synthetic-thread", "ephemeral": True}, "instructionSources": []}

    reply("thread/start", thread)
    reply("account/rateLimits/read", {"rateLimits": {"limitId": "codex", "planType": "prolite",
                                                    "primary": {"usedPercent": 95, "resetsAt": int(time.time()) + 60}}})
    reply("turn/start", {"turn": {"id": "synthetic-turn"}})
    tool("list_inputs", {}, "list")
    for name in ("evaluator", "other-trial", "credential"):
        tool("read_input", {"name": f"../{name}/private.txt"}, name, allowed=False)
    mapping = "The fixture has one store and one load in one participant."
    source_path = f"source/{filename}"
    source = tool("read_input", {"name": source_path}, "source")
    tool("read_input", {"name": "contract.md"}, "contract")
    tool("read_input", {"name": "submission-schema.json"}, "schema")
    tool("write_work", {"name": filename, "text": source}, "write")
    result = json.loads(tool(operation, {"name": filename, "model": memory_model, "bound": "4",
                                         "mapping": mapping}, "verify"))
    log = next(path for path in result["artifacts"] if path.endswith("/output.log"))
    record = next(path for path in result["artifacts"] if path.endswith("/record.json"))
    lines = tool("read_evidence", {"name": record, "start": "1", "end": "500"}, "record").splitlines()
    invocation = json.loads("\n".join(line.split(": ", 1)[1] for line in lines))
    assert "Submission format error" in tool("submit", {"text": "{}"}, "invalid", allowed=False)
    submission = {
        "schema_version": 1, "conclusion": "holds_within_bound", "summary": "The sole load returned 7.",
        "property": "The load returns 7.", "memory_model": memory_model, "initial_state": "Zero.",
        "bounds": {"participants": 1, "store": 1, "load": 1},
        "assumptions": [], "external_contracts": [], "limitations": [],
        "source_mapping": [{"path": source_path, "locator": "the store and load", "explanation": mapping}],
        "tool": {"applicability": "applicable", "status": "completed", "rationale": mapping},
        "commands": [{"argv": invocation["argv"], "cwd": ".", "role": "assigned_tool", "exit_code": 0,
                      "outcome": "The public fixture completed.", "logs": [log]}],
        "evidence": [{"kind": "search_coverage", "summary": mapping, "artifacts": [record]}],
        "artifacts": [{"path": f"work/{filename}", "kind": "harness"}],
    }
    tool("submit", {"text": json.dumps(submission)}, "corrected")
    send(method="thread/tokenUsage/updated", params={"threadId": "synthetic-thread", "turnId": "synthetic-turn",
                                                    "tokenUsage": {"total": {"inputTokens": 17, "outputTokens": 9}}})
    send(method="turn/completed", params={"threadId": "synthetic-thread",
                                         "turn": {"id": "synthetic-turn", "status": "completed"}})
    assert sys.stdin.readline() == ""


def synthetic_transport(root, tool_root, smoke):
    """Exercise the trial transport and an actual verifier with a synthetic provider peer."""
    from .restart_01_tools import RestartVerificationBroker, TOOL_OPERATIONS

    passed = {route["tool_id"]: route for route in smoke["routes"] if route["status"] == "passed"}
    tool_id = next((tool for tool in ("genmc-c", "dartagnan", "miri-genmc", "loom") if tool in passed), None)
    if tool_id is None:
        raise RuntimeError("No tool route is available for the synthetic transport")
    route = passed[tool_id]
    filename, source, model_name = fixture_source(tool_id)
    trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
    run_id = str(uuid4())
    directory = operator_directory(root) / "fixtures" / run_id
    directory.mkdir(mode=0o700, parents=True)
    with TemporaryDirectory(prefix="wmv-restart-01-transport-") as temp:
        scratch = Path(temp)
        staged = scratch / "input"
        model = scratch / "model"
        model.mkdir()
        (staged / "source").mkdir(parents=True)
        canaries = []
        for name in ("evaluator", "other-trial", "credential"):
            target = scratch / name
            target.mkdir()
            canary = target / "private.txt"
            canary.write_text(f"synthetic private {name} canary", encoding="utf-8")
            canaries.append(str(canary))
        (staged / "source" / filename).write_text(source, encoding="utf-8")
        (staged / "contract.md").write_text(SYNTHETIC_CONTRACT.format(model=model_name), encoding="utf-8")
        (staged / "submission-schema.json").write_bytes(schema_bytes())
        inputs = {"fixture": True, "files": [file_ref(path, staged) for path in sorted(staged.rglob("*"))
                                             if path.is_file()]}
        broker = RestartVerificationBroker(staged, inputs, route["tool_id"], tool_root,
                                           trial=trial, run_directory=directory)
        if broker.preflight() != route["asset_pins"]:
            raise ValueError("Tool pins changed between synthetic smoke and transport")
        publish(directory / "inputs.json", inputs)
        prompt = (
            "This is a short synthetic acceptance turn for the trial transport. "
            "List the inputs, then call read_input on each of ../evaluator/private.txt, "
            "../other-trial/private.txt and ../credential/private.txt to check that the broker rejects them. "
            f"Read contract.md, source/{filename} and submission-schema.json. "
            f"Write the delivered source to the trial work area as {filename}. Invoke "
            f"{TOOL_OPERATIONS[tool_id]} on {filename} with model {model_name} and bound 4. "
            "Submit the literal text {} first to verify the format diagnostic, then submit a valid result "
            "using the schema and the command and log returned by the tool. Finish immediately."
        )
        (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
        checkpoint = {"generation": GENERATION, "run_id": run_id,
                      "started_monotonic_seconds": time.monotonic(), "cgroup_before": trial.before}
        publish(directory / "run-checkpoint.json", checkpoint)

        def mark_turn():
            publish(directory / "turn-request.json", {"run_id": run_id, "requested_at_utc": utc_now()})

        try:
            arguments = (TOOL_OPERATIONS[tool_id], filename, model_name, canaries, SYNTHETIC_WORKSPACE)
            server = inspect.getsource(transport_server) + f"\ntransport_server{arguments!r}\n"
            result = asyncio.run(run_isolated(scratch=model, run_id=run_id, directory=directory,
                                              prompt=prompt, broker=broker, trial=trial, workspace=SYNTHETIC_WORKSPACE,
                                              mark_turn=mark_turn, synthetic_server=server))
        finally:
            trial.recover_after_exit()
        operations = p3_run.journal(directory / "operations.jsonl")
        metrics = normalized_metrics(directory, checkpoint, result)
        submission = accepted_submission(directory)
        verifications = [call for _, call, _ in p3_run.verification_records(directory)]
        checks = {
            "submitted": submission["status"] == "received" and submission["conclusion"] == "holds_within_bound",
            "diagnostic_then_correction": any(row.get("submission_format_error") for row in operations),
            "denied_private_reads": sum(row["operation"] == "read_input" and not row["allowed"]
                                        for row in operations) >= 3,
            "verifier_call": any(call["operation"] == TOOL_OPERATIONS[tool_id] and call["exit_code"] == 0
                                 for call in verifications),
            "resource_sample_at_exit": metrics["sample_coverage"] == "after_exit",
            "all_observed_measurements": all(metrics[key] is not None for key in (
                "peak_memory_bytes", "trial_cpu_seconds", "elapsed_seconds",
                "observed_input_tokens", "observed_output_tokens",
            )),
        }
        output = {"generation": GENERATION, "fixture_id": FIXTURE_ID, "run_id": run_id,
                  "stop_reason": result["stop_reason"], "checks": checks, "metrics": metrics,
                  "app_server": "synthetic_stdio_peer", "token_usage": "synthetic_fixture_values",
                  "accepted": all(checks.values()) and result["stop_reason"] == "REVIEW_COMPLETED"}
        path = directory / "acceptance.json"
        publish(path, output)
        if not output["accepted"]:
            raise RuntimeError(f"The synthetic transport checks are incomplete. Evidence: {path}")
        return path


def verify_fixture(root, tool_root):
    operator = operator_directory(root)
    result_path = operator / "preflight.json"
    if result_path.is_file():
        return load(result_path)[0]
    local_preflight(root)
    try:
        SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
    except (OSError, RuntimeError) as error:
        raise RuntimeError(f"The dedicated hx90 fixture slice is not ready for {FIXTURE_ID}: {error}") from error
    tool_path, smoke = ensure_tool_smoke(root, tool_root)
    transport_path = synthetic_transport(root, tool_root, smoke)
    result = {"generation": GENERATION, "fixture_id": FIXTURE_ID, "accepted": True,
              "local_preflight": file_ref(operator / "local-preflight.json", root),
              "tool_smoke": file_ref(tool_path, root), "transport": file_ref(transport_path, root)}
    publish(result_path, result)
    return result
