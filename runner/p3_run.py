"""Reserve, admit, execute and collect the registered P3 public pilots."""

import argparse
import asyncio
from contextlib import contextmanager
from datetime import UTC, datetime
import fcntl
from importlib import import_module
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from . import p3_inputs
from .app_usage import UsageMonitor
from .codex_launch import (
    CLI_VERSION, check_workspace, codex_command, codex_environment, observe_quota,
    run_session, write_json,
)
from .durable_backend import DurableBackend
from .p2_inputs import REPO
from .p2_resources import CGROUP_FS, PHASE_LIMITS, SystemTrialScope, TrialScope
from .p3_inputs import digest, load
from .recovery import BackendError, Ledger, QuotaObservation, check_asset, reconcile


TOKEN_LIMITS = REPO / "protocol/p2/token-limits.json"


@contextmanager
def control_lock(root, role, *, blocking=True):
    with (root / f"{role}.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
        else:
            yield True


def observation_path(root, name):
    return root / f"{name}-{datetime.now(UTC):%Y%m%dT%H%M%S}-{uuid4().hex[:8]}.json"


def preflight(root, minimum):
    """No model turn is opened by either account observation."""
    expected = os.environ.get("WMV_P2_WORKSPACE_ID")
    workspace = asyncio.run(check_workspace(expected))
    path = observation_path(root, "workspace")
    write_json(path, workspace)
    quota_path = observation_path(root, "quota")
    quota = asyncio.run(observe_quota(quota_path, minimum_remaining=minimum))
    effective_quota = quota if workspace["workspace_match_status"] == "matched" else QuotaObservation("unknown")
    return effective_quota, {
        "workspace": path.name, "quota_observation": quota_path.name,
        "workspace_match_status": workspace["workspace_match_status"],
        "quota_status": quota.status if workspace["workspace_match_status"] == "matched" else "held_workspace",
        "resets_at": quota.resets_at,
    }


def journal(path):
    if not path.is_file():
        return []
    data = path.read_bytes()
    # A hard process stop can leave an incomplete final append.
    lines = data.split(b"\n")[:-1]
    return [json.loads(line) for line in lines if line]


def read_optional(path):
    return load(path)[0] if path.is_file() else {}


def found_asset(directory, asset):
    if not asset or check_asset(directory / "assets", asset)["status"] != "verified":
        return None
    candidate = directory / "assets" / asset["path"]
    if candidate.resolve() != candidate:
        return None
    return candidate.read_bytes()


def inherited_assets(root, ledger, assignment):
    parent_id = assignment["preparation_assignment_id"]
    if parent_id is None:
        return None, {}
    parent = next(row for row in ledger.stage_records(assignment["stage"])
                  if row["assignment_id"] == parent_id)
    if parent["state"] != "finished":
        raise RuntimeError("paired preparation has no terminal record")
    directory = root / "runs" / parent["run_id"]
    result = json.loads(parent["result_json"])
    materials = []
    files = {}
    for asset in result.get("assets", []):
        check = check_asset(directory / "assets", asset)
        contents = found_asset(directory, asset)
        if contents is not None:
            files[asset["path"]] = contents
        materials.append(check)
    return {
        "assignment_id": parent_id, "run_id": parent["run_id"],
        "stop_reason": result["stop_reason"], "files": materials,
    }, files


def final_submission(directory):
    events = journal(directory / "submissions.jsonl")
    return events[-1]["current_submission"] if events else None


def submission_fields(directory, asset):
    data = found_asset(directory, asset)
    if not data:
        return {}
    try:
        payload = json.loads(data)
    except (ValueError, UnicodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def verification_records(directory):
    return [
        (path, *load(path)) for path in sorted(directory.glob("verification-[0-9][0-9][0-9][0-9].json"))
    ]


def assets_for_handoff(directory, submission, fields, calls):
    if not submission:
        return []
    assets = [submission]
    if not fields:
        return assets
    selected = fields.get("model_asset_id")
    if not isinstance(selected, str) or not re.fullmatch(r"[0-9a-f-]{36}", selected):
        return assets
    matching = [data for _, data, _ in calls if data.get("model_asset_id") == selected]
    if len(matching) != 1:
        return assets
    call = matching[0]
    archive = directory / "verification-inputs" / selected
    if archive.resolve() != archive:
        return assets
    for name, expected in call.get("model_asset_files", {}).items():
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or name in (".", ".."):
            raise ValueError("invalid verifier archive file name")
        file = archive / name
        if not file.is_file() or file.resolve() != file:
            continue
        contents = file.read_bytes()
        if digest(contents) != expected:
            continue
        distributed_name = f"model-{name}"
        target = directory / "assets" / distributed_name
        if not target.exists():
            with target.open("xb") as output:
                output.write(contents)
                output.flush()
                os.fsync(output.fileno())
        if digest(target.read_bytes()) != expected:
            raise ValueError("saved verification asset hash mismatch")
        assets.append({"path": distributed_name, "sha256": expected})
    return assets


def terminal_evidence(run_id, assignment, directory, checkpoint, result, *, allow_phase_wrapper=False):
    """Build the public-trial record and collect its selected submission assets."""
    submission = final_submission(directory)
    fields = submission_fields(directory, submission)
    phase = assignment["phase"]
    if allow_phase_wrapper and set(fields) == {phase} and isinstance(fields[phase], dict):
        fields = fields[phase]
    calls = verification_records(directory)
    assets = assets_for_handoff(directory, submission, fields, calls)
    valid_submission = submission if found_asset(directory, submission) is not None else None
    distribution = read_optional(directory / "inputs.json")
    operations = journal(directory / "operations.jsonl")
    skill = distribution.get("skill") or {}
    reads = [row["skill_read"] for row in operations if "skill_read" in row]
    actual = reads[0] if reads else {}
    matched = bool(actual and actual.get("sha256") == skill.get("content_sha256"))
    first_operation = operations[0]["operation"] if operations else None
    used_references = sorted({
        row["input_path"] for row in operations
        if row.get("input_path") in skill.get("reference_hashes", {})
    })
    metadata = checkpoint["source"]
    usage = {
        "provider_raw_records": None, "total_tokens": None,
        "total_missing_reason": "no_usable_usage_observed",
        "last_observed_tokens": None, "last_observed_usage": None,
        "observed_token_overrun": None, "tokens_at_stop_request": None,
        "token_limit": checkpoint["token_limit"], "elapsed_seconds": None,
        "tool_cpu_seconds": None, "memory_limit_method": "cgroup_v2",
        "memory_limit_bytes": PHASE_LIMITS[phase]["memory_bytes"], "peak_memory_bytes": None,
        "plan_usage_observations_file": (
            "quota-before-worker.json" if (directory / "quota-before-worker.json").is_file() else None
        ),
        **result.get("usage", {}),
    }
    final_path = f"assets/{valid_submission['path']}" if valid_submission else None
    record = {
        **assignment, "study_stage": assignment["stage"], "protocol_version": "1.7",
        "run_id": run_id, "run_state": "finished", "retry_of_run_id": None, "evaluation_group": None,
        "condition": f"{assignment['method']}-{assignment['skill_condition']}",
        "implementation_series_id": None, "family_id": None, "pre_change_analysis_run_id": None,
        "preparation_trial_id": (checkpoint.get("preparation") or {}).get("run_id"),
        "preparation": checkpoint.get("preparation"),
        "source_commit": metadata.get("source_commit"), "source_language": metadata.get("source_language"),
        "source_sha256": metadata["sha256"], "baseline_sha256": distribution.get("baseline_sha256"),
        "property_id": metadata.get("property_id"), "reference_memory_model": metadata.get("reference_memory_model"),
        "parameters": metadata.get("parameters", {}), "bounds": metadata.get("bounds", {}),
        "assumptions": metadata.get("assumptions", []),
        "distribution_file": "inputs.json" if distribution else None,
        "distribution_sha256": digest((directory / "inputs.json").read_bytes()) if distribution else None,
        "agent": {
            "model_id": result.get("model_id"), "settings": result.get("settings"),
            "prompt_sha256": checkpoint.get("prompt_sha256"), "cli_version": result.get("cli_version"),
            "auth_mode": result.get("auth_mode"), "model_provider": result.get("model_provider"),
            "concurrency_limit": 1, "thread_id": result.get("thread_id"), "turn_id": result.get("turn_id"),
        },
        "skill": {
            "version": skill.get("version"), "content_sha256": skill.get("content_sha256"),
            "reference_hashes": skill.get("reference_hashes", {}), "used_reference_paths": used_references,
            "activation_mode": "explicit" if assignment["skill_condition"] == "S1" else "absent",
            "loaded_at": actual.get("read_at") if matched else None,
            "read_sha256": actual.get("sha256"), "read_first": matched and first_operation == "read_skill",
            "read_status": ("matched" if matched else "mismatch" if reads else
                            "not_read" if assignment["skill_condition"] == "S1" else "absent"),
            "access_log": "operations.jsonl" if (directory / "operations.jsonl").is_file() else None,
            "read_tokens": actual.get("token_count"), "estimated_read_tokens": actual.get("estimated_token_count"),
            "read_token_method": actual.get("token_count_method"),
            "development_evidence_manifest": skill.get("development_evidence_manifest"),
        },
        "verification": {
            "tool_versions": {key: pin for _, call, _ in calls
                              for key, pin in call.get("pinned_tool_sha256", {}).items()},
            "exploration_calls_log": "operations.jsonl" if calls else None,
            "calls": [{"path": path.name, "sha256": checksum} for path, _, checksum in calls],
            "input_route": (calls[-1][1].get("input_route") if calls else "static"),
            "covers_reference": "unknown" if calls else None, "coverage_evidence": None,
            "allowed_by_reference": "unknown" if calls else None, "admissibility_evidence": None,
            "exploration_outcome": "neither" if calls else "not_started",
            "tool_exploration_completed": False if calls else None, "reference_scope_verified": None,
            "mapping_file": None, "artifact_sha256": None,
        },
        "usage": usage, "resources_file": "resources.json" if (directory / "resources.json").is_file() else None,
        "result": {
            "agent_conclusion": fields.get("conclusion"), "evidence_kind": fields.get("evidence_kind"),
            "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger"),
            "findings_file": final_path, "final_submission_file": final_path,
            "final_submission_sha256": valid_submission["sha256"] if valid_submission else None,
            "submission_history": "submissions.jsonl" if (directory / "submissions.jsonl").is_file() else None,
        },
        "evaluation": {
            "artifact_accepted": None, "confirmed_target_bug": None, "false_positive_count": None,
            "incorrect_safe_claim": None, "adjudication_record": None,
        },
    }
    return record, assets, final_path


def terminal_record(run_id, assignment, directory, checkpoint, result):
    """Save the same evidence envelope for normal exit and interrupted-worker recovery."""
    record, assets, final_path = terminal_evidence(run_id, assignment, directory, checkpoint, result)
    record_path = directory / "record.json"
    if not record_path.is_file():
        write_json(record_path, record)
    elif load(record_path)[0] != record:
        raise RuntimeError(f"terminal record for {run_id} conflicts with recovery evidence")
    return {**result, "assets": assets, "final_submission_file": final_path,
            "record_sha256": digest(record_path.read_bytes())}


def broker_class(module, name):
    sys.path.insert(0, str(REPO / "environment/p2-isolation"))
    try:
        return getattr(import_module(module), name)
    finally:
        sys.path.pop(0)


class Hold(RuntimeError):
    pass


def work(root, backend, ledger, pilot, public, skill, tool_root, token_limits):
    input_broker = broker_class("trial", "InputBroker")
    trial = None
    directory = None
    with TemporaryDirectory(prefix="wmv-p3-public-") as scratch_name:
        scratch = Path(scratch_name)
        cwd = scratch / "control"
        cwd.mkdir()
        staged = scratch / "input"

        def admit(run_id, assignment):
            nonlocal trial, broker, distribution, checkpoint, quota_record, directory
            method, phase = assignment["method"], assignment["phase"]
            limits = PHASE_LIMITS[phase]
            quota, inspection = preflight(root, pilot["quota_minimum_remaining_percent"])
            if quota.status != "available":
                raise Hold(inspection["quota_status"])
            quota_record = read_optional(root / inspection["quota_observation"])
            quota_record["workspace_match"] = read_optional(root / inspection["workspace"])
            preparation, files = inherited_assets(root, ledger, assignment)
            distribution = p3_inputs.stage(public, assignment, staged, skill, files)
            directory = root / "runs" / run_id
            broker = input_broker(staged, distribution)
            if method == "A0":
                trial = TrialScope().trial(run_id, limits["memory_bytes"])
            else:
                if tool_root is None:
                    raise Hold("fixed_verifier_tool_root_required")
                trial = SystemTrialScope.trial(run_id, limits["memory_bytes"])
                verification_broker = broker_class("p3_verifiers", "P3VerificationBroker")
                broker = verification_broker(broker, method, tool_root, trial=trial, limits={
                    "memory_bytes": limits["memory_bytes"], "wall_seconds": limits["elapsed_seconds"],
                    "cpu_seconds": limits["tool_cpu_seconds"],
                }, assignment=assignment, input_root=staged, run_directory=directory)
                broker.preflight()
            checkpoint = {
                "source": p3_inputs.case_for(public, assignment), "preparation": preparation,
                "token_limit": token_limits[phase], "prompt_sha256": digest(p3_inputs.prompt(assignment).encode()),
                "cgroup_path": str(trial.path),
            }

        broker = distribution = checkpoint = quota_record = None

        def execute(run_id, assignment, directory):
            limits = PHASE_LIMITS[assignment["phase"]]
            write_json(directory / "run-checkpoint.json", checkpoint)
            write_json(directory / "quota-before-worker.json", quota_record)
            write_json(directory / "inputs.json", distribution)
            (directory / "prompt.txt").write_text(p3_inputs.prompt(assignment), encoding="utf-8")
            try:
                result = asyncio.run(run_session(
                    run_id=run_id, run_directory=directory, cwd=cwd, command=codex_command(),
                    prompt=p3_inputs.prompt(assignment), broker=broker, cgroup=trial,
                    token_limit=checkpoint["token_limit"], elapsed_limit_seconds=limits["elapsed_seconds"],
                    tool_cpu_limit_seconds=limits["tool_cpu_seconds"],
                    expected_workspace_id=os.environ.get("WMV_P2_WORKSPACE_ID"),
                    study_stage=assignment["stage"],
                ))
            except (OSError, RuntimeError) as error:
                result = interrupted_result(directory, f"launch_failure_{type(error).__name__}")
                write_json(directory / "codex-result.json", result)
            write_json(directory / "resources.json", {
                "limits": limits, "before": trial.before, "after_exit": trial.recover_after_exit(),
            })
            return terminal_record(run_id, assignment, directory, checkpoint, result)

        try:
            status = backend.work_next(execute, before_claim=admit)
        except Hold as hold:
            return {"status": "worker_waiting", "reason": str(hold)}
        finally:
            if trial is not None:
                trial.recover_after_exit()
                trial.remove()
    return {"status": status.state, "result": status.result} if status else {"status": "no_accepted_job"}


def interrupted_result(directory, reason):
    session = read_optional(directory / "session.json")
    usage = read_optional(directory / "usage.normalized.json")
    checkpoint = read_optional(directory / "run-checkpoint.json")
    thread, turn = session.get("thread_id"), session.get("turn_id")
    events = journal(directory / "session-events.jsonl")
    stop = next((event for event in events if event["event"] == "stop_requested"), {})
    if thread and turn:
        monitor = UsageMonitor(thread, checkpoint.get("token_limit"))
        monitor.start_turn(turn)
        for message in journal(directory / "usage.raw.jsonl"):
            monitor.observe(message)
        usage = monitor.report()
    if usage:
        usage["provider_raw_records"] = "usage.raw.jsonl"
        usage["total_tokens"] = None
        usage["total_missing_reason"] = "worker_interrupted_before_final_usage"
        usage["tokens_at_stop_request"] = stop.get("observed_tokens")
    return {
        **session, "usage": usage,
        "stop_reason": stop.get("reason", "INFRASTRUCTURE_ERROR"), "stop_trigger": stop.get("trigger", reason),
    }


def recover(root, backend, ledger, pilot, public, token_limits):
    with control_lock(root, "worker", blocking=False) as inactive:
        if not inactive:
            return
        for row in ledger.stage_records(pilot["study_stage"]):
            run_id = row["run_id"]
            try:
                status = backend.lookup(run_id)
            except BackendError:
                continue
            if status is None or status.state != "running":
                continue
            directory = root / "runs" / run_id
            directory.mkdir(exist_ok=True)
            assignment = json.loads(row["assignment_json"])
            checkpoint = read_optional(directory / "run-checkpoint.json")
            cgroup_name = checkpoint.get("cgroup_path")
            if cgroup_name:
                cgroup = Path(cgroup_name)
                if not cgroup.is_relative_to(CGROUP_FS):
                    raise ValueError("invalid cgroup checkpoint")
                events = cgroup / "cgroup.events"
                if events.is_file() and "populated 1" in events.read_text().splitlines():
                    continue
            if not checkpoint:
                checkpoint = {"source": p3_inputs.case_for(public, assignment),
                              "token_limit": token_limits[assignment["phase"]]}
            # A former worker can leave a temporary file before atomic publication.
            for name in ("codex-result.json.tmp", "record.json.tmp"):
                (directory / name).unlink(missing_ok=True)
            result = read_optional(directory / "codex-result.json")
            if not result:
                result = interrupted_result(directory, "worker_interrupted")
                write_json(directory / "codex-result.json", result)
            result = terminal_record(run_id, assignment, directory, checkpoint, result)
            backend.finish(run_id, result)


def require_cli_version():
    version = subprocess.run(
        ["codex", "--version"], env=codex_environment(), capture_output=True, text=True, check=True, timeout=10,
    ).stdout.strip()
    if version != f"codex-cli {CLI_VERSION}":
        raise RuntimeError(f"P3 requires the accepted Codex CLI {CLI_VERSION}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Private operational control root beneath runs/")
    parser.add_argument("action", choices=("manifest", "init", "preflight", "collect", "reconcile", "work"))
    parser.add_argument("--stage", choices=p3_inputs.STAGES)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--public-inputs", type=Path, default=p3_inputs.PUBLIC_INPUTS)
    parser.add_argument("--skill-manifest", type=Path)
    parser.add_argument("--tool-root", type=Path)
    parser.add_argument("--registered-assignment-sha256", help="Byte digest from the accepted preregistration")
    args = parser.parse_args()
    public, public_sha = load(args.public_inputs)
    if args.action == "manifest":
        if args.stage is None:
            parser.error("--stage is required to generate an assignment manifest")
        print(json.dumps(p3_inputs.allocation(public, public_sha, args.stage), ensure_ascii=False, indent=2))
        return
    if args.manifest is None:
        parser.error("--manifest is required")
    pilot, pilot_sha = load(args.manifest)
    stage = pilot["study_stage"]
    if pilot != p3_inputs.allocation(public, public_sha, stage):
        parser.error("assignment manifest differs from the frozen public inputs and seed")
    if args.action in ("reconcile", "work") and args.registered_assignment_sha256 != pilot_sha:
        parser.error("live admission requires the assignment SHA-256 from the accepted preregistration")
    token_record, token_sha = load(TOKEN_LIMITS)
    token_limits = {phase: value["registered_initial_cap_tokens"]
                    for phase, value in token_record["phases"].items()}
    skill = skill_hash = None
    if stage == "P3c":
        if args.skill_manifest is None:
            parser.error("P3c requires the evaluated skill manifest")
        skill, skill_hash = load(args.skill_manifest)
    elif args.skill_manifest is not None:
        parser.error("P3a excludes the evaluated skill manifest")
    binding = {**pilot, "assignment_file_sha256": pilot_sha, "skill_manifest_sha256": skill_hash,
               "token_limits_sha256": token_sha}
    root = args.root.resolve()
    if args.action == "init":
        root.mkdir(mode=0o700, exist_ok=False)
        backend = DurableBackend.create(root)
        Ledger(root / "runs").bind(binding, backend.identity)
        write_json(root / "binding.json", binding)
        print(root)
        return
    if args.action == "preflight":
        require_cli_version()
        print(json.dumps(preflight(root, pilot["quota_minimum_remaining_percent"])[1]))
        return
    backend = DurableBackend(root)
    ledger = Ledger(root / "runs")
    ledger.bind(binding, backend.identity)
    if args.action == "work":
        require_cli_version()
        with control_lock(root, "worker"):
            print(json.dumps(work(root, backend, ledger, pilot, public, skill, args.tool_root, token_limits),
                             ensure_ascii=False))
        return
    with control_lock(root, "controller"):
        if args.action == "collect":
            quota, inspection = QuotaObservation("unknown"), None
        else:
            require_cli_version()
            quota, inspection = preflight(root, pilot["quota_minimum_remaining_percent"])
        recover(root, backend, ledger, pilot, public, token_limits)
        rows = reconcile(ledger, backend, binding, stage, quota, new_start_limit=1)
        print(json.dumps({"preflight": inspection, "assignments": [
            {"assignment_id": row["assignment_id"], "run_id": row["run_id"], "state": row["state"],
             "grading_state": row["grading_state"]} for row in rows
        ]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
