"""Reconcile and work the fixed P2 App Server assignments, one at a time."""

import argparse
import asyncio
from contextlib import contextmanager
from datetime import UTC, datetime
import fcntl
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

from .codex_launch import CLI_VERSION, codex_command, codex_environment, observe_quota, run_session, write_json
from .durable_backend import DurableBackend
from .p2_inputs import CASE_ID, MANIFEST, REPO, build_prompt, stage_inputs
from .p2_resources import PHASE_LIMITS, TrialScope
from .recovery import Ledger, QuotaObservation, reconcile


ASSIGNMENTS = REPO / "protocol/p2/assignments.json"


def _input_broker():
    module_spec = spec_from_file_location("p2_trial_broker", REPO / "environment/p2-isolation/trial.py")
    module = module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module.InputBroker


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
        "verification": {
            "tool_versions": {}, "input_route": "公開擬似コードの静的解析",
            "covers_reference": None, "coverage_evidence": None,
            "allowed_by_reference": None, "admissibility_evidence": None,
            "exploration_calls_log": None, "exploration_outcome": "not_started",
            "tool_exploration_completed": None, "reference_scope_verified": None,
            "mapping_file": None, "artifact_sha256": None,
        },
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


def _work(root, backend, manifest):
    minimum = manifest["quota_minimum_remaining_percent"]
    scope = TrialScope()
    version = subprocess.run(
        ["codex", "--version"], env=codex_environment(), capture_output=True, text=True, check=True, timeout=10,
    ).stdout.strip()
    if version != f"codex-cli {CLI_VERSION}":
        raise RuntimeError(f"The P2 worker requires Codex CLI {CLI_VERSION}")
    broker_class = _input_broker()
    now = datetime.now(UTC)
    observation = root / f"quota-worker-{now:%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}.json"
    quota = asyncio.run(observe_quota(observation, minimum_remaining=minimum))
    if quota.status != "available":
        return {"status": "worker_waiting_quota", "quota": quota.status, "observation": str(observation)}

    def execute(run_id, assignment, directory):
        if (assignment.get("case_id"), assignment.get("method")) != (CASE_ID, "A0"):
            raise ValueError("The fixed P2 live worker expects the public A0 small case")
        phase, condition = assignment["phase"], assignment["skill_condition"]
        limits = PHASE_LIMITS[phase]
        prompt = build_prompt("A0", condition, phase)
        write_json(directory / "quota-before-worker.json", json.loads(observation.read_bytes()))
        with tempfile.TemporaryDirectory(prefix="wmv-p2-public-") as scratch:
            scratch = Path(scratch)
            cwd = scratch / "control"
            cwd.mkdir()
            distribution = stage_inputs(scratch / "inputs", "A0", condition)
            (scratch / "p2-evaluator-canary.txt").write_text("synthetic P2 evaluator fixture\n", encoding="utf-8")
            other_run = scratch / "p2-other-run"
            other_run.mkdir()
            (other_run / "fixture.txt").write_text("synthetic P2 neighbor fixture\n", encoding="utf-8")
            write_json(directory / "inputs.json", distribution)
            (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
            broker = broker_class(scratch / "inputs", distribution)
            trial = scope.trial(run_id, limits["memory_bytes"])
            try:
                result = asyncio.run(run_session(
                    run_id=run_id, run_directory=directory, cwd=cwd,
                    command=codex_command(), prompt=prompt, broker=broker, cgroup=trial,
                    elapsed_limit_seconds=limits["elapsed_seconds"],
                    token_limit=assignment.get("fixture_token_limit"),
                    tool_cpu_limit_seconds=limits["tool_cpu_seconds"],
                    expected_workspace_id=os.environ.get("WMV_P2_WORKSPACE_ID"),
                ))
                resources = {"limits": limits, "before": trial.before, "after_exit": trial.recover_after_exit(),
                             "application_scope": "App Server and its local descendants"}
            finally:
                trial.recover_after_exit()
                trial.remove()
        write_json(directory / "resources.json", resources)
        write_json(directory / "record.json", _record(run_id, assignment, directory, distribution, prompt, result, resources))
        return result

    status = backend.work_next(execute)
    return {"status": status.state, "result": status.result} if status else {"status": "no_accepted_job"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=("init", "reconcile", "collect", "work"))
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = json.loads(ASSIGNMENTS.read_bytes())
    if args.action == "init":
        root.mkdir(mode=0o700, exist_ok=False)
        DurableBackend.create(root)
        print(root)
        return
    backend = DurableBackend(root)
    if args.action == "work":
        with _exclusive_control(root, "worker"):
            print(json.dumps(_work(root, backend, manifest), ensure_ascii=False))
        return
    ledger = Ledger(root / "runs")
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
