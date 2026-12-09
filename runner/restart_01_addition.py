"""Qualify and run the separately registered additional restart-01 training routes."""

import argparse
import asyncio
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from . import p3_run
from .codex_launch import utc_now
from .p2_inputs import REPO
from .p2_resources import SystemTrialScope
from .p3_inputs import digest, load
from .p4_run import PreTurnHold, boot_id, interrupted_result, publish
from .recovery import QuotaObservation, reconcile
from .restart_01 import (accepted_submission, account_preflight, databases, finalize, normalized_metrics,
                         open_slice, operator_directory, overview, recover, run_isolated)
from .restart_01_addition_tools import AdditionBroker, IMAGE, MODULES, OPERATIONS, TOOL_NAMES, route_for
from .restart_01_fixture import SYNTHETIC_WORKSPACE, transport_server
from .restart_01_inputs import (
    FIXTURE_ID, GENERATION, MEMORY_BYTES, ROOT, STAGE, checked_file, contained_file,
    distribution_manifest, file_hash, file_ref, stage_case, validate_registration,
)
from .restart_01_submission import schema_bytes


WAVE = "addition-01"
ADDITION = ROOT / WAVE
TOOL_ROOT = Path("/tmp/wmv-restart-01-addition-tools")
TOOL_VERSIONS = {"herd7": "7.54", "rocq-iris": "Coq 8.18.0 with Iris 426f2d2e",
                 "spin": "6.5.2", "z3-direct": "4.8.12"}


def check_additional_transport(directory, tool_root, trial):
    """Exercise the new route over the real broker and a synthetic provider exchange."""
    run_id = str(uuid4())
    directory.mkdir(mode=0o700)
    with TemporaryDirectory(prefix="wmv-addition-transport-", dir="/tmp") as temp:
        scratch = Path(temp)
        staged, model = scratch / "input", scratch / "model"
        (staged / "source").mkdir(parents=True)
        model.mkdir(mode=0o700)
        canaries = []
        for label in ("evaluator", "other-trial", "credential"):
            private = scratch / label
            private.mkdir()
            canary = private / "private.txt"
            canary.write_text(f"Public synthetic {label} canary.\n", encoding="utf-8")
            canaries.append(str(canary))
        filename = "load.smt2"
        model_id = "SMT-LIB2"
        (staged / "source" / filename).write_text(
            "(set-logic QF_BV)\n(declare-const read_value (_ BitVec 8))\n"
            "(assert (= read_value #x07))\n(assert (distinct read_value #x07))\n(check-sat)\n",
            encoding="utf-8",
        )
        (staged / "contract.md").write_text("A single abstract load must return 7.\n", encoding="utf-8")
        (staged / "submission-schema.json").write_bytes(schema_bytes())
        inputs = {"fixture": True, "files": [file_ref(path, staged) for path in sorted(staged.rglob("*")) if path.is_file()]}
        broker = AdditionBroker(staged, inputs, "z3-direct", tool_root, trial=trial, run_directory=directory)
        broker.preflight()
        publish(directory / "inputs.json", inputs)
        checkpoint = {"generation": GENERATION, "wave": WAVE, "run_id": run_id,
                      "started_monotonic_seconds": time.monotonic(), "cgroup_before": trial.before}
        publish(directory / "run-checkpoint.json", checkpoint)

        def mark_turn():
            publish(directory / "turn-request.json", {"run_id": run_id, "requested_at_utc": utc_now()})

        arguments = (OPERATIONS["z3-direct"], filename, model_id, canaries, SYNTHETIC_WORKSPACE)
        server = inspect.getsource(transport_server) + f"\ntransport_server{arguments!r}\n"
        result = asyncio.run(run_isolated(
            scratch=model, run_id=run_id, directory=directory, prompt="Public synthetic additional-tool fixture",
            broker=broker, trial=trial, workspace=SYNTHETIC_WORKSPACE, mark_turn=mark_turn, synthetic_server=server,
        ))
    operations = p3_run.journal(directory / "operations.jsonl")
    metrics = normalized_metrics(directory, checkpoint, result)
    submission = accepted_submission(directory)
    calls = [call for _, call, _ in p3_run.verification_records(directory)]
    checks = {
        "valid_submission": submission["status"] == "received",
        "diagnostic_then_correction": any(row.get("submission_format_error") for row in operations),
        "denied_private_inputs": sum(row["operation"] == "read_input" and not row["allowed"]
                                     for row in operations) == 3,
        "solver_confirmed_unsat": any(call["operation"] == OPERATIONS["z3-direct"] and call["exit_code"] == 0
                                      and (directory / call["log_path"]).read_text().strip() == "unsat" for call in calls),
        "common_cgroup": metrics["sample_coverage"] == "after_exit" and
        metrics["effective_memory_limit_bytes"] == MEMORY_BYTES,
        "synthetic_token_record": metrics["observed_input_tokens"] == 17 and metrics["observed_output_tokens"] == 9,
    }
    receipt = {"accepted": all(checks.values()) and result["stop_reason"] == "REVIEW_COMPLETED",
               "checks": checks, "run_id": run_id, "metrics": metrics, "token_usage": "synthetic_fixture_values"}
    publish(directory / "acceptance.json", receipt)
    return receipt


def qualification(root, tool_root):
    """Use the assigned public fixture slice and retain every tool invocation."""
    operator = operator_directory(root)
    receipt = p3_run.observation_path(operator, "qualification")
    run_directory = receipt.with_suffix("")
    run_directory.mkdir(mode=0o700)
    trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
    routes = []
    with TemporaryDirectory(prefix="wmv-restart-addition-fixture-", dir="/tmp") as temp:
        staged = Path(temp) / "input"
        staged.mkdir()
        public = staged / "fixture.txt"
        public.write_text("Public synthetic qualification fixture.\n", encoding="utf-8")
        delivery = {"fixture": True, "files": [file_ref(public, staged)]}
        for tool_id in TOOL_NAMES:
            row = {"tool_id": tool_id, "status": "unavailable", "checks": []}
            try:
                broker = AdditionBroker(staged, delivery, tool_id, tool_root,
                                        trial=trial, run_directory=run_directory / tool_id)
                row.update(operations=list(broker.operations), asset_pins=broker.preflight())
                for fixture in broker.route.fixtures:
                    broker.invoke("write_work", {"name": fixture["filename"], "text": fixture["text"]})
                    result = broker.invoke(OPERATIONS[tool_id], {
                        "name": fixture["filename"], "model": fixture["model"], "bound": fixture["bound"],
                        "mapping": f"Public synthetic fixture {fixture['name']}",
                    })
                    excerpt = result.pop("log")
                    qualified = (result["exit_code"] == fixture["exit_code"]
                                 and fixture["contains"].casefold() in excerpt.casefold())
                    row["checks"].append({"name": fixture["name"], "model": fixture["model"],
                                          "passed": qualified, "result": result,
                                          "expected_exit_code": fixture["exit_code"],
                                          "expected_output": fixture["contains"]})
                if row["checks"] and all(check["passed"] for check in row["checks"]):
                    row["status"] = "passed"
                else:
                    row["reason"] = "Public fixture output differed from its expected result"
            except (ImportError, KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                row["reason"] = f"{type(error).__name__}: {error}"
            routes.append(row)
    transport = None
    if any(row["tool_id"] == "z3-direct" and row["status"] == "passed" for row in routes):
        transport_path = run_directory / "transport"
        try:
            check = check_additional_transport(transport_path, tool_root, trial)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            check = {"accepted": False, "reason": f"{type(error).__name__}: {error}"}
            publish(transport_path / "acceptance.json", check)
        transport = file_ref(transport_path / "acceptance.json", root) | {"accepted": check["accepted"]}
    after = trial.recover_after_exit()
    value = {"schema_version": 1, "generation": GENERATION, "wave": WAVE, "fixture_id": FIXTURE_ID,
             "image_id": IMAGE, "artifact_directory": run_directory.relative_to(root).as_posix(),
             "cgroup_before": trial.before, "cgroup_after": after, "routes": routes, "transport": transport}
    publish(receipt, value)
    return {"receipt": str(receipt), "transport": transport,
            "routes": [{key: route[key] for key in ("tool_id", "status", "reason") if key in route}
                       for route in routes]}


def route_docs(tool_id):
    docs = []
    for relative in route_for(tool_id).documentation:
        source = REPO / relative
        if not source.is_relative_to(REPO) or source.resolve() != source or not source.is_file():
            raise ValueError(f"Invalid fixed tool documentation: {relative}")
        docs.append(file_ref(source, REPO) | {"destination": f"docs/{tool_id}/{source.name}"})
    if not docs or len({doc["destination"] for doc in docs}) != len(docs):
        raise ValueError(f"Missing or repeated tool documentation: {tool_id}")
    return docs


def verify_qualification_assets(root, smoke, row):
    tool_id = row["tool_id"]
    expected = route_for(tool_id).fixtures
    checks = row["checks"]
    if [check["name"] for check in checks] != [fixture["name"] for fixture in expected]:
        raise ValueError(f"Qualification fixture inventory differs: {tool_id}")
    base = root / smoke["artifact_directory"] / tool_id
    if not base.is_relative_to(root) or base.resolve() != base or not base.is_dir():
        raise ValueError(f"Qualification artifact directory is invalid: {tool_id}")
    for check, fixture in zip(checks, expected, strict=True):
        result = check["result"]
        if (result["exit_code"] != fixture["exit_code"] or result["model"] != fixture["model"]
                or result["docker_network_mode"] != "none" or result["pinned_tool_sha256"] != row["asset_pins"]
                or not result["host_cgroup"].startswith(f"0::/{SystemTrialScope.unit_name(FIXTURE_ID)}/")):
            raise ValueError(f"Qualification conditions differ: {tool_id}/{check['name']}")
        for name, sha in result["artifact_sha256"].items():
            if file_hash(contained_file(base, name)) != sha:
                raise ValueError(f"Qualification artifact changed: {tool_id}/{name}")
        log = contained_file(base, result["log_path"]).read_text(encoding="utf-8", errors="replace")
        if fixture["contains"].casefold() not in log.casefold():
            raise ValueError(f"Qualification output differs: {tool_id}/{check['name']}")


def register(root, smoke_path):
    baseline, baseline_sha = validate_registration(ROOT, check_scaffold=True)
    source, source_sha = distribution_manifest(ROOT)
    if source_sha != baseline["source_distribution_sha256"]:
        raise ValueError("The first wave's fixed distribution changed")
    target = root / "distribution"
    if not target.exists():
        with TemporaryDirectory(prefix=".distribution-", dir=root) as temp:
            staged = Path(temp) / "distribution"
            shutil.copytree(ROOT / "distribution", staged, ignore=shutil.ignore_patterns(".prepare.lock"))
            staged.rename(target)
    _, copied_sha = distribution_manifest(root)
    if copied_sha != source_sha:
        raise ValueError("The additional wave's distribution differs from its original bytes")
    smoke, _ = load(smoke_path)
    if (smoke["generation"] != GENERATION or smoke["wave"] != WAVE or smoke["fixture_id"] != FIXTURE_ID
            or smoke["image_id"] != IMAGE or [item["tool_id"] for item in smoke["routes"]] != list(TOOL_NAMES)):
        raise ValueError("The public qualification receipt does not cover the registered candidates")
    tools = []
    for route in smoke["routes"]:
        tool_id = route["tool_id"]
        if route["status"] == "passed" and route["checks"] and all(check["passed"] for check in route["checks"]):
            verify_qualification_assets(root, smoke, route)
            tools.append({"tool_id": tool_id, "name": TOOL_NAMES[tool_id], "version": TOOL_VERSIONS[tool_id],
                          "asset_pins": route["asset_pins"],
                          "operations": route["operations"], "documentation": route_docs(tool_id)})
        elif route["status"] != "unavailable" or not route.get("reason"):
            raise ValueError(f"Unresolved qualification for {tool_id}")
    if not tools:
        raise ValueError("No additional tool route passed the public qualification")
    transport = smoke.get("transport")
    if any(tool["tool_id"] == "z3-direct" for tool in tools):
        if not transport or load(checked_file(root, transport))[0]["accepted"] is not True:
            raise ValueError("The additional solver operation did not pass through the isolated transport")
    assignments = []
    for entry in source["entries"]:
        for tool in tools:
            case_id, tool_id = entry["neutral_id"], tool["tool_id"]
            assignments.append({"assignment_id": f"{case_id}/{tool_id}", "stage": STAGE, "wave": WAVE,
                                "target_id": entry["target_id"], "case_id": case_id, "tool_id": tool_id,
                                "source_sha256": entry["source_sha256"], "contract_sha256": entry["contract_sha256"],
                                "launch_rank": len(baseline["assignments"]) + len(assignments)})
    modules = {"restart_01_addition", "restart_01_addition_tools",
               *(f"restart_01_addition_{MODULES[tool['tool_id']]}" for tool in tools)}
    scaffold = [file_ref(REPO / "runner" / f"{name}.py", REPO) for name in sorted(modules)]
    manifest = {key: baseline[key] for key in ("generation", "stage", "schema_version", "agent",
                "host", "limits", "concurrency", "baseline", "rubric", "assessment_preflight", "runtime_image",
                "tool_versions")}
    manifest.update(wave=WAVE, first_registration_sha256=baseline_sha, source_distribution_sha256=source_sha,
                    preflight=file_ref(smoke_path, root), shared_transport=baseline["preflight"],
                    scaffold=[*baseline["scaffold"], *scaffold], tools=tools, assignments=assignments,
                    planned_trials=len(assignments))
    publish(root / "registration.json", manifest)
    return manifest


def validate_addition(root, *, check_scaffold):
    manifest, sha = validate_registration(root, check_scaffold=check_scaffold)
    _, first_sha = validate_registration(ROOT, check_scaffold=False)
    if manifest["wave"] != WAVE or manifest["first_registration_sha256"] != first_sha:
        raise ValueError("The additional registration does not match the first wave")
    return manifest, sha


def trial_prompt(assignment):
    tool_id = assignment["tool_id"]
    return (
        f"Training verification trial {assignment['case_id']}. Assigned tool: {TOOL_NAMES[tool_id]}.\n"
        "Read contract.md, the fixed source under source/, the assigned tool documentation under docs/, "
        "and submission-schema.json. Check the property for the exact contractual initial state, "
        "operations, reference model, and finite boundary. Create the model, proof or constraints "
        "under work/. Record the source correspondence, modeled semantics, actual tool invocation, "
        "generated evidence, exclusions, and any difference between the tool's scope and the contract. "
        "You may submit a static argument when it supports the conclusion. "
        "Report tool non-applicability, incomplete exploration or unresolved proof accurately. "
        "Use the submit operation and correct any reported format errors."
    )


def work(root, backend, ledger, manifest, manifest_sha, tool_root, workspace):
    with TemporaryDirectory(prefix="wmv-restart-addition-trial-", dir="/tmp") as temp:
        scratch = Path(temp)
        model_scratch = scratch / "model"
        model_scratch.mkdir(mode=0o700)
        staged = scratch / "input"
        trial = broker = inputs = None

        def admit(run_id, assignment):
            nonlocal trial, broker, inputs
            directory = ledger.directory / run_id
            if directory.exists():
                raise PreTurnHold("The original run directory already exists")
            inputs = stage_case(root, assignment, manifest, staged)
            trial = open_slice(run_id)
            tool_id = assignment["tool_id"]
            broker = AdditionBroker(staged, inputs, tool_id, tool_root, trial=trial, run_directory=directory)
            tool = next(item for item in manifest["tools"] if item["tool_id"] == tool_id)
            if broker.preflight() != tool["asset_pins"] or list(broker.operations) != tool["operations"]:
                raise PreTurnHold("Tool assets or operations differ from the additional preregistration")

        def execute(run_id, assignment, directory):
            prompt = trial_prompt(assignment)
            checkpoint = {"generation": GENERATION, "wave": WAVE, "run_id": run_id, "assignment": assignment,
                          "registration_sha256": manifest_sha, "prompt_sha256": digest(prompt.encode()),
                          "cgroup_path": str(trial.path), "cgroup_before": trial.before,
                          "boot_id": boot_id(), "started_monotonic_seconds": time.monotonic()}
            publish(directory / "run-checkpoint.json", checkpoint)
            publish(directory / "inputs.json", inputs)
            shutil.copytree(staged / "docs", directory / "docs")
            (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
            marker = directory / "turn-request.json"

            def mark_turn():
                publish(marker, {"generation": GENERATION, "run_id": run_id, "requested_at_utc": utc_now()})

            try:
                result = asyncio.run(run_isolated(scratch=model_scratch, run_id=run_id, directory=directory,
                                                  prompt=prompt, broker=broker, trial=trial, workspace=workspace,
                                                  mark_turn=mark_turn))
            except (RuntimeError, OSError, ValueError) as error:
                if not marker.is_file():
                    raise PreTurnHold(f"Launch failed before turn: {type(error).__name__}: {error}") from error
                result = p3_run.read_optional(directory / "codex-result.json")
                if not result:
                    result = interrupted_result(directory, f"launch_failure_{type(error).__name__}")
                    publish(directory / "codex-result.json", result)
            if not marker.is_file():
                raise PreTurnHold(result.get("stop_trigger") or "No turn request was sent")
            if not (directory / "cgroup-post-exit.json").is_file():
                publish(directory / "cgroup-post-exit.json", trial.recover_after_exit())
            return finalize(run_id, assignment, directory, checkpoint, result)

        try:
            return backend.work_next(execute, before_claim=admit)
        finally:
            if trial is not None:
                trial.recover_after_exit()
                trial.remove()


def run(root, backend, ledger, manifest, sha, tool_root):
    first, _ = validate_registration(ROOT, check_scaffold=False)
    first_backend, first_ledger = databases(ROOT, first, initialize=False)
    with p3_run.control_lock(ROOT, "controller", blocking=False) as idle:
        if not idle:
            return "first_wave_running"
        first_rows = first_ledger.stage_records(STAGE)
        if len(first_rows) != first["planned_trials"] or any(
            (status := first_backend.lookup(row["run_id"])) is None or status.state != "finished" for row in first_rows
        ):
            return "first_wave_incomplete"
        workspace_binding, _ = load(ROOT / "operator" / "workspace-binding.json")
        publish(operator_directory(root) / "workspace-binding.json", workspace_binding)
        while True:
            if recover(root, backend, ledger):
                return "safety_review_needed"
            rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
            if all(row["state"] == "finished" for row in rows):
                return "complete"
            workspace, quota = account_preflight(root)
            if quota.status != "available":
                return f"provider_quota_{quota.status}"
            reconcile(ledger, backend, manifest, STAGE, quota, new_start_limit=1)
            with p3_run.control_lock(root, "worker"):
                result = work(root, backend, ledger, manifest, sha, tool_root, workspace)
            if result is None:
                return "no_accepted_job"
            if result.result["stop_reason"] == "SAFETY_CHECK":
                return "safety_review_needed"


def main():
    os.umask(0o077)
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fixture", "register", "collect", "run"))
    parser.add_argument("--tool-root", default=TOOL_ROOT, type=Path)
    parser.add_argument("--qualification", type=Path)
    args = parser.parse_args()
    root = ADDITION.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with p3_run.control_lock(root, "controller"):
            if args.action == "fixture":
                result = qualification(root, args.tool_root.resolve(strict=True))
            else:
                if args.action == "register":
                    if args.qualification is None:
                        parser.error("register requires --qualification")
                    register(root, args.qualification.resolve(strict=True))
                manifest, sha = validate_addition(root, check_scaffold=args.action != "collect")
                backend, ledger = databases(root, manifest, initialize=args.action == "register")
                state = args.action
                if args.action == "run":
                    try:
                        state = run(root, backend, ledger, manifest, sha, args.tool_root.resolve(strict=True))
                    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                        state = "held"
                        publish(p3_run.observation_path(operator_directory(root), "hold"), {"reason": str(error)})
                recover(root, backend, ledger)
                rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
                result = overview(rows, manifest) | {"status": state, "wave": WAVE}
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
