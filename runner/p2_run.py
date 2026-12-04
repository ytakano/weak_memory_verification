"""Reconcile and work the fixed P2 App Server assignments, one at a time."""

import argparse
import asyncio
from contextlib import contextmanager
from datetime import UTC, datetime
import fcntl
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

from .codex_launch import CLI_VERSION, codex_command, codex_environment, observe_quota, run_session, write_json
from .durable_backend import DurableBackend
from .p2_inputs import CASE_ID, DIAGNOSTIC_TOOLS, MANIFEST, REPO, build_prompt, stage_inputs
from .p2_resources import PHASE_LIMITS, SystemTrialScope, TrialScope
from .recovery import Ledger, QuotaObservation, reconcile


ASSIGNMENTS = REPO / "protocol/p2/assignments.json"
VERIFICATION_ASSIGNMENTS = REPO / "protocol/p2/assignments-verification.json"


def _broker_modules():
    sys.path.insert(0, str(REPO / "environment/p2-isolation"))
    try:
        return import_module("trial").InputBroker, import_module("verifiers").VerificationBroker
    finally:
        sys.path.pop(0)


@contextmanager
def _exclusive_control(root, role):
    with (root / f"{role}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _skill_record(directory, distribution, condition):
    entry = next((item for item in distribution["files"] if item["path"] == "skill/SKILL.md"), None)
    log = directory / "operations.jsonl"
    access = []
    if log.is_file():
        access = [item["skill_read"] for item in map(json.loads, log.read_text().splitlines())
                  if "skill_read" in item]
    last_read = access[-1] if access else {}
    return {
        "version": "P2-read-fixture" if entry else None,
        "content_sha256": entry["sha256"] if entry else None,
        "reference_hashes": {}, "activation_mode": "explicit" if condition == "S1" else "absent",
        "loaded_at": last_read.get("read_at"), "access_log": log.name if log.is_file() else None,
        "read_tokens": last_read.get("token_count"), "estimated_read_tokens": last_read.get("estimated_token_count"),
        "read_token_method": last_read.get("token_count_method"), "development_evidence_manifest": None,
    }


def _verification_record(directory, method, result):
    calls = []
    tool_versions = {}
    for path in sorted(directory.glob("verification-*.json")):
        data = path.read_bytes()
        call = json.loads(data)
        tool_versions.update(call["pinned_tool_sha256"])
        calls.append({
            "operation": call["operation"],
            "diagnostic_case": call["diagnostic_case"],
            "verifier_run_id": call["run_id"],
            "artifact": path.name,
            "sha256": sha256(data).hexdigest(),
        })
    return {
        "tool_versions": tool_versions, "input_route": "公開擬似コードの静的解析",
        "published_operations": result.get("tools", []),
        "required_public_diagnostics": DIAGNOSTIC_TOOLS.get(method, ()),
        "fixed_public_diagnostics": calls,
        "covers_reference": None, "coverage_evidence": None,
        "allowed_by_reference": None, "admissibility_evidence": None,
        "exploration_calls_log": result.get("operation_history") if calls else None,
        "exploration_outcome": "not_started", "tool_exploration_completed": None,
        "reference_scope_verified": None, "mapping_file": None, "artifact_sha256": None,
    }


def _record(run_id, assignment, directory, distribution, prompt, result, resources):
    phase, method, skill_condition = (assignment[field] for field in ("phase", "method", "skill_condition"))
    usage = {
        "provider_raw_records": None, "input_tokens_total": None, "input_tokens_cached": None,
        "output_tokens_total": None, "reasoning_tokens_reported": None, "total_tokens": None,
        "token_limit": assignment.get("fixture_token_limit"), "last_observed_tokens": None,
        "plan_usage_observations_file": "quota-before-worker.json", "elapsed_seconds": None,
        "tool_cpu_seconds": None, "memory_limit_method": "cgroup_v2",
        "memory_limit_bytes": PHASE_LIMITS[phase]["memory_bytes"], "peak_memory_bytes": None,
        "tool_invocations_file": result.get("operation_history"), "external_interventions": [],
        **result.get("usage", {}),
    }
    if resources:
        usage.update({key: resources["after_exit"][key]
                      for key in ("memory_limit_method", "memory_limit_bytes", "peak_memory_bytes")})
    source = json.loads(MANIFEST.read_bytes())
    return {
        "run_id": run_id, "study_stage": "P2", "execution_mode": "codex_app_server",
        "counts_in_pilot_or_evaluation": False,
        "assignment_id": assignment["assignment_id"], "retry_of_run_id": None,
        "protocol_version": "1.6", "evaluation_group": None,
        "phase": phase, "method": method, "skill_condition": skill_condition,
        "condition": f"{method}-{skill_condition}", "component": "公開有限モデル",
        "implementation_series_id": None, "case_id": CASE_ID, "family_id": None,
        "preparation_trial_id": None, "pre_change_analysis_run_id": None, "replicate": 1,
        "source_commit": source["source_commit"], "source_language": "pseudocode",
        "source_sha256": next(item["sha256"] for item in distribution["files"] if item["path"] == "case.md"),
        "baseline_sha256": None, "property_id": "P1-2G5Y",
        "reference_memory_model": "RC11", "parameters": {},
        "bounds": {"producer_push_attempts": 2 if phase == "update" else 3}, "assumptions": [],
        "distribution_file": "inputs.json",
        "agent": {
            "model_id": result.get("model_id"), "settings": result.get("settings"),
            "prompt_sha256": sha256(prompt.encode()).hexdigest(), "scaffold_commit": None,
            "cli_version": result.get("cli_version"), "auth_mode": "chatgpt",
            "concurrency_limit": 1, "thread_id": result.get("thread_id"), "turn_id": result.get("turn_id"),
        },
        "verification": _verification_record(directory, method, result),
        "skill": _skill_record(directory, distribution, skill_condition),
        "usage": usage,
        "resources_file": "resources.json" if resources else None,
        "result": {
            "agent_conclusion": None, "evidence_kind": "public runner test",
            "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger"),
            "findings_file": result.get("final_submission_file"), "final_submission_file": result.get("final_submission_file"),
            "submission_history": result.get("submission_history"),
        },
        "evaluation": {
            "artifact_accepted": None, "confirmed_target_bug": None,
            "false_positive_count": None, "incorrect_safe_claim": None, "adjudication_record": None,
        },
    }


class PreflightHold(RuntimeError):
    def __init__(self, status):
        self.status = status


def _work(root, backend, manifest, tool_root=None):
    minimum = manifest["quota_minimum_remaining_percent"]
    input_broker, verification_broker = _broker_modules()
    expected_workspace = os.environ.get("WMV_P2_WORKSPACE_ID")
    version = subprocess.run(
        ["codex", "--version"], env=codex_environment(), capture_output=True, text=True, check=True, timeout=10,
    ).stdout.strip()
    if version != f"codex-cli {CLI_VERSION}":
        raise RuntimeError(f"The P2 worker requires Codex CLI {CLI_VERSION}")
    trial = None
    with tempfile.TemporaryDirectory(prefix="wmv-p2-public-") as scratch_name:
        scratch = Path(scratch_name)
        cwd = scratch / "control"
        inputs = scratch / "inputs"
        cwd.mkdir()
        observation = distribution = broker = limits = prompt = None

        def before_claim(run_id, assignment):
            nonlocal trial, observation, distribution, broker, limits, prompt
            if assignment not in manifest["assignments"] or assignment["case_id"] != CASE_ID:
                raise ValueError("The P2 worker requires a frozen public assignment")
            phase, method, condition = (assignment[key] for key in ("phase", "method", "skill_condition"))
            limits = PHASE_LIMITS[phase]
            prompt = build_prompt(method, condition, phase)
            distribution = stage_inputs(inputs, method, condition)
            (scratch / "p2-evaluator-canary.txt").write_text("synthetic P2 evaluator fixture\n", encoding="utf-8")
            other_run = scratch / "p2-other-run"
            other_run.mkdir()
            (other_run / "fixture.txt").write_text("synthetic P2 neighbor fixture\n", encoding="utf-8")
            broker = input_broker(inputs, distribution)
            if method == "A0":
                trial = TrialScope().trial(run_id, limits["memory_bytes"])
            else:
                if tool_root is None:
                    raise PreflightHold({"status": "worker_waiting_environment", "reason": "fixed_tool_root_required"})
                trial = SystemTrialScope.trial(run_id, limits["memory_bytes"])
                broker = verification_broker(
                    broker, method, tool_root.resolve(strict=True), inputs, trial=trial, limits={
                        "memory_bytes": limits["memory_bytes"],
                        "wall_seconds": limits["elapsed_seconds"],
                        "cpu_seconds": limits["tool_cpu_seconds"],
                    },
                )
                broker.preflight()
            now = datetime.now(UTC)
            observation = root / f"quota-worker-{now:%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}.json"
            quota = asyncio.run(observe_quota(observation, minimum_remaining=minimum))
            if quota.status != "available":
                raise PreflightHold({"status": "worker_waiting_quota", "quota": quota.status,
                                     "observation": str(observation)})

        def execute(run_id, assignment, directory):
            write_json(directory / "quota-before-worker.json", json.loads(observation.read_bytes()))
            write_json(directory / "inputs.json", distribution)
            (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
            result = asyncio.run(run_session(
                run_id=run_id, run_directory=directory, cwd=cwd,
                command=codex_command(), prompt=prompt, broker=broker, cgroup=trial,
                elapsed_limit_seconds=limits["elapsed_seconds"],
                token_limit=assignment.get("fixture_token_limit"),
                tool_cpu_limit_seconds=limits["tool_cpu_seconds"],
                expected_workspace_id=expected_workspace,
            ))
            resources = {
                "limits": limits, "before": trial.before, "after_exit": trial.recover_after_exit(),
                "application_scope": ("App Server and its local descendants" if assignment["method"] == "A0"
                                      else "App Server and verifier containers and their local descendants"),
            }
            write_json(directory / "resources.json", resources)
            write_json(directory / "record.json", _record(run_id, assignment, directory, distribution, prompt,
                                                         result, resources))
            return result

        try:
            status = backend.work_next(execute, before_claim=before_claim)
        except PreflightHold as hold:
            return hold.status
        finally:
            if trial is not None:
                trial.recover_after_exit()
                trial.remove()
    return {"status": status.state, "result": status.result} if status else {"status": "no_accepted_job"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=("init", "reconcile", "collect", "work"))
    parser.add_argument("--verification-batch", action="store_true")
    parser.add_argument("--tool-root", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest_path = VERIFICATION_ASSIGNMENTS if args.verification_batch else ASSIGNMENTS
    manifest = json.loads(manifest_path.read_bytes())
    if args.action == "init":
        root.mkdir(mode=0o700, exist_ok=False)
        backend = DurableBackend.create(root)
        Ledger(root / "runs").bind(manifest, backend.identity)
        print(root)
        return
    backend = DurableBackend(root)
    ledger = Ledger(root / "runs")
    if args.action == "work":
        with _exclusive_control(root, "worker"):
            ledger.bind(manifest, backend.identity)
            print(json.dumps(_work(root, backend, manifest, args.tool_root), ensure_ascii=False))
        return
    with _exclusive_control(root, "controller"):
        if args.action == "collect":
            quota = QuotaObservation("unknown")
        else:
            observation = root / f"quota-controller-{uuid.uuid4().hex[:12]}.json"
            quota = asyncio.run(observe_quota(observation, minimum_remaining=manifest["quota_minimum_remaining_percent"]))
        records = reconcile(ledger, backend, manifest, "P2", quota, new_start_limit=1)
        print(json.dumps([{"run_id": row["run_id"], "assignment_id": row["assignment_id"],
                           "state": row["state"]} for row in records]))


if __name__ == "__main__":
    main()
