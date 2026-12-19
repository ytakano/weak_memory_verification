"""Preregister and drive restart-02's test: fourteen cases, two arms, one serial trial per pair.

Usage:
  python3 -B -m runner.restart_02_test_run plan
  python3 -B -m runner.restart_02_test_run register --environment-check <json> --resume-check <json> \
      --long-wait-check <json> --cancel-check <json> --concurrency-check <json>
  python3 -B -m runner.restart_02_test_run collect | work | run
  python3 -B -m runner.restart_02_test_run supersede --reason <text>

`plan` prints the launch order without writing anything. `register` freezes the inputs and reserves one run
ID per trial. `work` advances one trial, `run` advances until something needs the operator, and `collect`
reconciles finished and interrupted trials without launching. `supersede` sets the registration aside with
its trials, for a change that amendments do not cover; the test is then registered anew.
"""

import argparse
import asyncio
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import random
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from . import claude_launch, p3_run
from . import restart_02_test_launch as launch
from .codex_launch import utc_now
from .p2_inputs import REPO
from .p2_resources import SystemTrialScope
from .p3_inputs import digest, load
from .p4_run import P4Backend, PreTurnHold, boot_id, publish, recovered_sample, sync_directory
from .recovery import BackendError, Ledger, QuotaObservation, connect, reconcile
from .restart_01 import normalized_metrics, open_slice, operator_directory, original_files
from .restart_01_addition import TOOL_VERSIONS
from .restart_01_inputs import FIXTURE_ID, checked_file, file_hash, file_ref
from .restart_01_tools import IMAGE, recover_tool_invocations
from .restart_02 import interrupted_result
from .restart_02_fixture import require_clean_scope
from .restart_02_inputs import ROOT as TRAINING_ROOT, TOOL_LABELS, inheritance
from .restart_02_launch import GENERATION, MEMORY_BYTES, QUOTA_MAX_UTILIZATION, QUOTA_WINDOW_MAX_UTILIZATION
from .restart_02_test import accepted_submission, inspect, stage_environment
from .restart_02_test_cases import (CASES, EDITS, EDITS_REVIEW, TEST_ROOT, UNCHANGED, WEAKENED, distributions,
                                    inspection_chain, stage_trial)
from .restart_02_test_inputs import (ARMS, COMMON_DOCS, SKILL_SOURCE, STAGE, TOOL_IDS, TestBroker, schema_digest,
                                     trial_prompt)
from .restart_02_test_submission import schema_bytes


RESULT = "claude-result.json"
ORDER_SEED = "restart-02-test-order-v1"
EVALUATION = REPO / "adjudication" / GENERATION
SKILL_ACCEPTANCE = REPO / "skills/evaluated/restart-02/v1/accepted_for_test.json"
SKILL_PROCEDURES = REPO / "skill_evidence/restart-02/v1/procedures.json"
USAGE_FIELDS = ("uncached_input_tokens_total", "cache_creation_input_tokens_total",
                "cache_read_input_tokens_total", "total_cost_usd", "usage_source", "responses", "turns")
# Files a trial runs without importing them, and the verifier modules that load only when a verifier runs.
# Every module of this repository that is imported by registration time is pinned as well.
SCAFFOLD = ("runner/claude_isolation.py", "runner/claude_mcp_relay.py", "runner/restart_02_test_amend.py",
            "runner/restart_02_test_watch.py",
            *(f"environment/p2-isolation/{name}.py" for name in (
                "p0_recheck", "p3_verifiers", "p4_verifiers", "smoke", "trial", "verifiers")))
CHECK_KINDS = {"environment_check": "test_environment_check", "resume_check": "resume",
               "long_wait_check": "long-wait", "cancel_check": "cancel", "concurrency_check": "concurrency"}
# Endings that are the trial's outcome as they stand. Any other ending waits for the operator's decision.
OUTCOME_REASONS = ("REVIEW_COMPLETED", "OOM", "TRIAL_TIME_LIMIT")
NO_SUBMISSION = ("UNKNOWN", "completed_without_submission")
EVALUATION_FILES = {"rubric": EVALUATION / "test-rubric.md", "grader_brief": EVALUATION / "test-grader-brief.md",
                    "assessment": REPO / "analysis/restart_02_test_assessment.py"}
# What ends a trial for good and what is run again. Fixed before the first launch.
POLICY = {
    "started_trial": "A trial whose turn request was sent counts as the outcome of its assignment, whatever "
                     "ended it. Its last valid submission before the end is graded.",
    "not_rerun": ["REVIEW_COMPLETED", "a turn that ended without a current submission (UNKNOWN with the "
                  "trigger completed_without_submission; this includes a retracted submission)", "OOM",
                  "TRIAL_TIME_LIMIT", "SAFETY_CHECK",
                  "a usage-limit pause, which is resumed in the same conversation"],
    "rerun": "Only a trial affected by a runner, host or infrastructure defect (INFRASTRUCTURE_ERROR, an "
             "interrupted worker, a host restart, a verification denied or cut short by the runner, a usage "
             "limit reached before the conversation could be resumed, PLAN_LIMIT_REACHED) is voided and run "
             "again under a new run ID, by an amendment that keeps the original record. The operator stops "
             "such a trial with OPERATOR_STOP when it is still running.",
    "review": "A trial that ended in any other way than REVIEW_COMPLETED, a turn without a submission, OOM or "
              "TRIAL_TIME_LIMIT holds every later launch until an amendment records the operator's decision "
              "for it: void and rerun (only for the rerun reasons), or keep it as the outcome. A provider "
              "safety stop is kept as the outcome.",
    "changed_host_files": "When a host update changes a pinned tool file, the pins are amended with the "
                          "update log as evidence and the run continues.",
    "launch_quota": "A trial starts only while every subscription window is allowed and below its threshold.",
}


def is_outcome(result):
    return result["stop_reason"] in OUTCOME_REASONS or (
        result["stop_reason"], result.get("stop_trigger")) == NO_SUBMISSION


def loaded_modules():
    """Repository files imported into this process; a trial may run any of them."""
    paths = set()
    for module in list(sys.modules.values()):
        file = getattr(module, "__file__", None)
        path = Path(file).resolve() if file else None
        if path and path.suffix == ".py" and path.is_relative_to(REPO) and not path.name.startswith("test_"):
            paths.add(path.relative_to(REPO).as_posix())
    return paths


def scaffold_files():
    return sorted(set(SCAFFOLD) | loaded_modules())


def trial_order():
    """A seeded order of the cases; both arms of a case run back to back, each arm first for half the cases."""
    cases = [(target, variant) for target, ids in CASES.items()
             for variant, case in zip(("unchanged", "weakened"), ids) if case]
    generator = random.Random(ORDER_SEED)
    generator.shuffle(cases)
    first = [ARMS[index % 2] for index in range(len(cases))]
    generator.shuffle(first)
    return [(target, variant, arm) for (target, variant), lead in zip(cases, first)
            for arm in (lead, next(arm for arm in ARMS if arm != lead))]


def agent_conditions():
    if file_hash(launch.CLI_PATH) != launch.CLI_SHA256:
        raise ValueError("The fixed Claude Code CLI binary of the test is missing or changed")
    return {
        "agent": "claude-code-headless", "cli_version": launch.CLI_VERSION, "cli_path": str(launch.CLI_PATH),
        "cli_sha256": launch.CLI_SHA256, "model": claude_launch.MODEL, "effort": claude_launch.EFFORT,
        "system_prompt_sha256": hashlib.sha256(claude_launch.SYSTEM_PROMPT.encode()).hexdigest(),
        "environment": claude_launch.ENVIRONMENT, "builtin_tools": [],
        "authentication": "subscription_long_lived_token_file", "session_persistence": True,
        "resume_prompt": launch.RESUME_PROMPT, "resume_condition": "every reported window is allowed",
        "quota_max_utilization": QUOTA_MAX_UTILIZATION,
        "quota_window_max_utilization": QUOTA_WINDOW_MAX_UTILIZATION,
    }


def delivered():
    """What each arm sees and receives, as the registration freezes it."""
    inspection = inspect()
    return {"arms": inspection["arms"], "documentation": inspection["documentation"],
            "skill": inspection["skill"], "submission_schema_sha256": inspection["submission_schema_sha256"]}


def current_pins():
    """Every route's pinned assets, read through the real brokers inside the fixture slice."""
    require_clean_scope()
    with TemporaryDirectory(prefix="wmv-restart-02-test-pins-", dir="/tmp") as temporary:
        staged = Path(temporary) / "input"
        inputs = stage_environment(staged, ARMS[1])
        trial = SystemTrialScope.trial(FIXTURE_ID, MEMORY_BYTES)
        try:
            return TestBroker(staged, inputs, trial=trial, run_directory=Path(temporary) / "run",
                              wait_minutes=round(launch.VERIFY_WAIT_SECONDS / 60)).preflight()
        finally:
            trial.recover_after_exit()
            trial.remove()


def accepted_check(path, name):
    record, _ = load(path)
    if (record.get("generation") != GENERATION or record.get("stage") != STAGE
            or record.get("check") != CHECK_KINDS[name] or record.get("accepted") is not True):
        raise ValueError(f"The {name} is not an accepted restart-02 test check of its kind")
    if name == "environment_check" and {key: record["inspection"][key] for key in (
            "arms", "documentation", "skill", "submission_schema_sha256")} != delivered():
        raise ValueError("The environment check ran with other documents, skill, operations or prompts")
    return file_ref(path, REPO)


MOVED = ("registration.json", P4Backend.database, "operator", "runs")


def superseded(root):
    """The folders of earlier registrations of this test that were set aside, oldest first.

    A folder whose move was cut short stops everything until `supersede` has finished it."""
    folders = sorted(root.glob("superseded-[0-9][0-9]"))
    for folder in folders:
        if not (folder / "superseded.json").is_file():
            raise ValueError(f"{folder.name} was not completed; run supersede again before anything else")
    return folders


def supersede(root, reason):
    """Set a registration aside with everything that ran under it, so that the test can be registered anew.

    For a change the amendments do not cover (operations, documents, limits). Its trials stay as originals in
    the folder and count for nothing; the next registration names the folder's record. The intent is written
    before anything moves, so a call that was cut short is finished by calling again."""
    pending = [folder for folder in sorted(root.glob("superseded-[0-9][0-9]"))
               if not (folder / "superseded.json").is_file()]
    if pending:
        folder = pending[0]
        if not (folder / "intent.json").is_file():
            (folder / "intent.json.tmp").unlink(missing_ok=True)
            folder.rmdir()  # Cut before the intent was written: nothing has moved.
            return supersede(root, reason)
        note, _ = load(folder / "intent.json")
    else:
        if not reason or not reason.strip():
            raise ValueError("Superseding a registration needs a reason")
        manifest, sha = load(root / "registration.json")
        started = sorted(path for path in (root / "runs").iterdir() if path.is_dir())
        unfinished = [path.name for path in started if not (path / "record.json").is_file()]
        if unfinished:
            raise ValueError(f"Trials without a terminal record: {unfinished}")
        runs = []
        for path in started:
            record, record_sha = load(path / "record.json")
            runs.append({"run_id": path.name, "assignment_id": record["assignment"]["assignment_id"],
                         "stop_reason": record["stop_reason"], "stop_trigger": record["stop_trigger"],
                         "record_sha256": record_sha})
        note = {"generation": GENERATION, "stage": STAGE, "schema_version": 1, "at_utc": utc_now(),
                "reason": reason, "registration_sha256": sha, "amendments": len(manifest.get("amendments", [])),
                "planned_trials": manifest["planned_trials"], "started_runs": runs, "moved": list(MOVED)}
        folder = root / f"superseded-{len(superseded(root)) + 1:02d}"
        folder.mkdir(mode=0o700)
        publish(folder / "intent.json", note)
    for name in note["moved"]:
        source, target = root / name, folder / name
        if target.exists():
            if source.is_dir() and not any(source.iterdir()):
                source.rmdir()  # An empty folder that a later command created again.
            if source.exists():
                raise ValueError(f"{name} exists both in the test folder and in {folder.name}; compare them by hand")
        elif source.exists():
            os.replace(source, target)
        else:
            raise ValueError(f"{name} is neither in the test folder nor in {folder.name}")
    sync_directory(folder)
    publish(folder / "superseded.json", note)
    return note | {"folder": str(folder)}


def environment_notes_recheck(skill):
    """The skill was accepted against earlier environment notes; a later independent recheck must cover the
    notes as they are delivered now, unless they are still the accepted ones."""
    acceptance, _ = load(SKILL_ACCEPTANCE)
    notes = COMMON_DOCS / "environment.md"
    changed = sorted(item["path"] for item in acceptance["common_docs"]
                     if file_hash(REPO / item["path"]) != item["sha256"])
    if not changed:
        return None
    if changed != [str(notes.relative_to(REPO))]:
        raise ValueError(f"Common documents changed after the skill's acceptance: {changed}")
    records = sorted(SKILL_ACCEPTANCE.parent.glob("environment-notes-recheck-*.json"))
    if not records:
        raise ValueError("The environment notes changed after the skill's acceptance and were not rechecked")
    record, _ = load(records[-1])
    if (record.get("generation") != GENERATION or record.get("check") != "skill_against_revised_environment_notes"
            or record["skill"]["sha256"] != skill["sha256"] or record["environment_notes"]["sha256"] != file_hash(notes)
            or record["verdict"] not in ("consistent", "consistent_with_notes")):
        raise ValueError("The recheck of the skill against the environment notes does not cover the present files")
    return file_ref(records[-1], REPO)


def registration(root, checks):
    """Freeze the test: inputs, conditions, order and policy. Written once; later changes are amendments."""
    if (root / "registration.json").exists():
        raise ValueError("The test is already registered; use an amendment")
    fixed = inheritance()
    if set(fixed["test"]) != set(CASES):
        raise ValueError("The test targets differ from the frozen split")
    both = distributions(root)
    distribution_check, _ = load(root / "distribution-check.json")
    inspection, _ = load(root / "contract-inspection.json")
    chain = inspection_chain(root)
    if (distribution_check["accepted"] is not True
            or distribution_check["unchanged_manifest_sha256"] != both[UNCHANGED][1]
            or distribution_check["weakened_manifest_sha256"] != both[WEAKENED][1]
            or distribution_check["edit_proposal_sha256"] != file_hash(EDITS)
            or distribution_check["edit_review_sha256"] != file_hash(EDITS_REVIEW)):
        raise ValueError("The distribution check does not cover the present distributions")
    # The summary must be what the per-target inspection records and the present distributions give now.
    if chain["accepted"] is not True or inspection != chain:
        raise ValueError("The contract inspection does not accept the distributed contracts")
    acceptance, _ = load(SKILL_ACCEPTANCE)
    skill = file_ref(SKILL_SOURCE, REPO)
    if acceptance["release_status"] != "accepted_for_test" or acceptance["skill"]["sha256"] != skill["sha256"]:
        raise ValueError("The skill acceptance covers a different skill text")
    training, training_sha = load(TRAINING_ROOT / "registration.json")
    pins = current_pins()
    entries = {(entry["target_id"], entry["variant"]): (folder, entry)
               for folder in (UNCHANGED, WEAKENED) for entry in both[folder][0]["entries"]}
    assignments = []
    for target, variant, arm in trial_order():
        folder, entry = entries[target, variant]
        assignments.append({
            "assignment_id": f"{entry['neutral_id']}/{arm}", "stage": STAGE, "target_id": target,
            "case_id": entry["neutral_id"], "variant": variant, "arm": arm, "distribution": folder,
            "source_sha256": entry["source_sha256"], "contract_sha256": entry["contract_sha256"],
            "launch_rank": len(assignments)})
    value = {
        "generation": GENERATION, "stage": STAGE, "schema_version": 1, "registered_at_utc": utc_now(),
        "baseline": fixed, "training_registration_sha256": training_sha,
        "distributions": {folder: {"path": f"{folder}/manifest.json", "sha256": both[folder][1]}
                          for folder in (UNCHANGED, WEAKENED)},
        "distribution_check": file_ref(root / "distribution-check.json", root),
        "contract_inspection": file_ref(root / "contract-inspection.json", root),
        "agent": agent_conditions(), "host": "hx90", "limits": launch.LIMITS, "concurrency": 1,
        **delivered(),
        "skill_freeze": {"skill": skill, "acceptance": file_ref(SKILL_ACCEPTANCE, REPO),
                         "procedures": file_ref(SKILL_PROCEDURES, REPO),
                         "environment_notes_recheck": environment_notes_recheck(skill),
                         "frozen_at_utc": utc_now()},
        "tools": [{"tool_id": tool_id, "name": TOOL_LABELS[tool_id], "version": TOOL_VERSIONS.get(tool_id),
                   "asset_pins": pins[tool_id]} for tool_id in TOOL_IDS],
        "support_asset_pins": pins["support"],
        "pins_match_training_registration": all(
            pins[tool["tool_id"]] == tool["asset_pins"] for tool in training["tools"]),
        "runtime_image": IMAGE, "tool_roots": training["tool_roots"],
        "tool_versions": file_ref(REPO / "environment/p0-tools/versions.txt", REPO),
        "evaluation": {name: file_ref(path, REPO) for name, path in EVALUATION_FILES.items()},
        "environment_checks": {name: accepted_check(path, name) for name, path in checks.items()},
        "scaffold": [file_ref(REPO / name, REPO) for name in scaffold_files()],
        "order": {"seed": ORDER_SEED, "method": "random.Random(seed): shuffle the fourteen cases, then shuffle "
                                                "which arm leads (seven each); both arms of a case run back "
                                                "to back"},
        "policy": POLICY, "assignments": assignments, "planned_trials": len(assignments),
        "supersedes": [file_ref(folder / "superseded.json", root) for folder in superseded(root)],
    }
    publish(root / "registration.json", value)
    return value


def validate_registration(root, *, check_scaffold):
    manifest, sha = load(root / "registration.json")
    if manifest["generation"] != GENERATION or manifest["stage"] != STAGE or manifest["limits"] != launch.LIMITS:
        raise ValueError("Registration scope or limits changed")
    if check_scaffold:
        for reference in (*manifest["scaffold"], *manifest["evaluation"].values(), manifest["tool_versions"],
                          *manifest["skill_freeze"].values(), *manifest["environment_checks"].values()):
            if isinstance(reference, dict):
                checked_file(REPO, reference)
        for reference in (manifest["distribution_check"], manifest["contract_inspection"],
                          *manifest.get("supersedes", ())):
            checked_file(root, reference)
        if len(manifest.get("supersedes", ())) != len(superseded(root)):
            raise ValueError("A registration was set aside that this registration does not name")
        for row in load(root / manifest["contract_inspection"]["path"])[0]["cases"]:
            checked_file(root, row["record"])
        for folder, reference in manifest["distributions"].items():
            if file_hash(root / reference["path"]) != reference["sha256"]:
                raise ValueError(f"The {folder} manifest changed after preregistration")
        if manifest["agent"] != agent_conditions():
            raise ValueError("The agent conditions differ from the preregistration")
        if {key: manifest[key] for key in ("arms", "documentation", "skill", "submission_schema_sha256")
                } != delivered() or manifest["submission_schema_sha256"] != digest(schema_bytes()):
            raise ValueError("The delivered documents, skill, operations or prompts differ from the preregistration")
    return manifest, sha


def databases(root, manifest, *, initialize):
    backend_path, ledger_path = root / P4Backend.database, root / "runs" / "ledger.sqlite3"
    if not initialize and not (backend_path.is_file() and ledger_path.is_file()):
        raise BackendError("The test registration has no reservation ledger or job store")
    backend = P4Backend(root) if backend_path.is_file() else P4Backend.create(root)
    ledger = Ledger(root / "runs")
    ledger.bind(manifest, backend.identity)
    if initialize:
        reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    return backend, ledger


def reserved_runs(manifest, ledger):
    """Run IDs in launch order; each needs its own trial slice before `run`."""
    rows = {row["assignment_id"]: row for row in ledger.stage_records(STAGE)}
    return [rows[item["assignment_id"]]["run_id"] for item in manifest["assignments"]]


def write_slice_ids(root, manifest, ledger):
    """Every reserved run ID in launch order; the administrator prepares one trial slice for each."""
    path = operator_directory(root) / "test-slice-ids.txt"
    path.write_text("".join(f"{item}\n" for item in reserved_runs(manifest, ledger)))
    return path


def account_preflight(root):
    """Confirm host, CLI, model and login, and read the subscription windows, before each launch."""
    if socket.gethostname().split(".", 1)[0] != "hx90":
        raise PreTurnHold("The registered host of the test is hx90")
    operator = operator_directory(root)
    with TemporaryDirectory(prefix="wmv-restart-02-test-account-", dir="/tmp") as scratch:
        account, quota = asyncio.run(launch.check_account(Path(scratch), p3_run.observation_path(operator, "quota")))
    publish(p3_run.observation_path(operator, "account"), account)
    if not account["accepted"]:
        raise PreTurnHold("The fixed CLI, model or subscription login did not pass the account preflight")
    return quota


def finalize(run_id, assignment, directory, checkpoint, result):
    record_path = directory / "record.json"
    if record_path.is_file():
        record, sha = load(record_path)
        if record["run_id"] != run_id or record["assignment"] != assignment:
            raise ValueError("Existing test terminal record has different identity")
        return result_from_record(record, sha)
    usage = result.get("usage") or {}
    metrics = normalized_metrics(directory, checkpoint, result) | {key: usage.get(key) for key in USAGE_FIELDS}
    paused = result.get("usage_limit_paused_seconds")
    metrics["usage_limit_paused_seconds"] = paused
    metrics["active_elapsed_seconds"] = (metrics["elapsed_seconds"] - paused
                                         if metrics["elapsed_seconds"] is not None and paused is not None else None)
    stop_reason, stop_trigger = result.get("stop_reason", "UNKNOWN"), result.get("stop_trigger")
    notice = result.get("provider_safety_notice")
    if notice and stop_reason in {"INFRASTRUCTURE_ERROR", "UNKNOWN"}:
        stop_reason, stop_trigger = "SAFETY_CHECK", notice.get("trigger")
    events = metrics["memory_event_deltas"] or {}
    if stop_reason in {"UNKNOWN", "INFRASTRUCTURE_ERROR"} and (events.get("oom_kill", 0)
                                                             or events.get("oom_group_kill", 0)):
        stop_reason, stop_trigger = "OOM", "cgroup_memory_events"
    record = {
        "generation": GENERATION, "stage": STAGE, "run_id": run_id, "assignment": assignment,
        "registration_sha256": checkpoint.get("registration_sha256"),
        "stop_reason": stop_reason, "stop_trigger": stop_trigger,
        "session": {key: result.get(key) for key in
                    ("session_id", "cli_version", "cli_sha256", "model_id", "arm", "turn_delivery", "segments",
                     "verification_runs", "usage_limit_paused_seconds", "provider_safety_notice",
                     "provider_result", "exit_code")},
        "metrics": metrics, "submission": accepted_submission(directory), "files": original_files(directory),
    }
    publish(record_path, record)
    return result_from_record(record, file_hash(record_path))


def result_from_record(record, sha):
    return {"record_sha256": sha, "stop_reason": record["stop_reason"], "stop_trigger": record["stop_trigger"],
            "submission_status": record["submission"]["status"],
            "conclusion": record["submission"].get("conclusion"), "metrics": record["metrics"]}


def recover(root, backend, ledger):
    """Finish trials whose worker stopped, without launching anything. Such a trial cannot be resumed."""
    recovered = []
    with p3_run.control_lock(root, "worker", blocking=False) as inactive:
        if not inactive:
            return recovered
        for row in ledger.stage_records(STAGE):
            run_id = row["run_id"]
            status = backend.lookup(run_id)
            directory = ledger.directory / run_id
            marker = directory / "turn-request.json"
            if status and status.state == "accepted" and row["state"] == "running":
                if marker.is_file():
                    raise BackendError("An accepted trial already has a durable turn request")
                with closing(connect(ledger.path)) as db, db:
                    db.execute("UPDATE runs SET state = 'accepted' WHERE run_id = ? AND state = 'running'", (run_id,))
            if status is None or status.state != "running":
                continue
            checkpoint = p3_run.read_optional(directory / "run-checkpoint.json")
            sample, coverage, _ = recovered_sample(checkpoint, directory)
            if coverage in ("live_cgroup", "recovered_live_cgroup") and sample["populated"]:
                orphans = recover_tool_invocations(directory, run_id)
                if orphans:
                    publish(p3_run.observation_path(directory, "orphaned-verifiers"), orphans)
                sample, coverage, _ = recovered_sample(checkpoint, directory)
                if coverage in ("live_cgroup", "recovered_live_cgroup") and sample["populated"]:
                    continue
            if not marker.is_file():
                backend.release_unissued_turn(run_id, directory, "worker_interrupted_before_turn_request")
                with closing(connect(ledger.path)) as db, db:
                    db.execute("UPDATE runs SET state = 'accepted' WHERE run_id = ? AND state = 'running'", (run_id,))
                continue
            result = p3_run.read_optional(directory / RESULT)
            if not result:
                result = interrupted_result(directory, "worker_interrupted_after_turn_request")
                publish(directory / RESULT, result)
            terminal = finalize(run_id, json.loads(row["assignment_json"]), directory, checkpoint, result)
            backend.finish(run_id, terminal)
            recovered.append({"run_id": run_id, "stop_reason": terminal["stop_reason"],
                              "interrupted": result.get("stop_trigger") == "worker_interrupted_after_turn_request"})
    return recovered


def work(root, backend, ledger, manifest, registration_sha):
    with TemporaryDirectory(prefix="wmv-restart-02-test-", dir="/tmp") as temporary:
        scratch = Path(temporary)
        staged, session_scratch = scratch / "input", scratch / "session"
        session_scratch.mkdir(mode=0o700)
        trial = broker = inputs = None

        def admit(run_id, assignment):
            nonlocal trial, broker, inputs
            directory = ledger.directory / run_id
            if directory.exists():
                raise PreTurnHold("The original run directory already exists. Reconcile before launching.")
            if file_hash(launch.CLI_PATH) != launch.CLI_SHA256:
                raise PreTurnHold("The fixed CLI of the test is missing or changed")
            try:
                inputs = stage_trial(root, assignment, staged, manifest)
            except ValueError as error:
                raise PreTurnHold(f"The trial's inputs could not be staged as registered: {error}") from error
            trial = open_slice(run_id)
            broker = TestBroker(staged, inputs, trial=trial, run_directory=directory,
                                wait_minutes=round(launch.VERIFY_WAIT_SECONDS / 60))
            pins = broker.preflight()
            registered = {tool["tool_id"]: tool["asset_pins"] for tool in manifest["tools"]} | {
                "support": manifest["support_asset_pins"]}
            changed = sorted(name for name in registered if pins.get(name) != registered[name])
            if changed or set(pins) != set(registered):
                raise PreTurnHold(f"Pinned tool files differ from preregistration: {changed}")
            tools = launch.session_tools(broker)
            arm = manifest["arms"][assignment["arm"]]
            if list(tools) != arm["operations"] or schema_digest(tools) != arm["operation_schema_sha256"]:
                raise PreTurnHold("The permitted operations differ from preregistration")
            unpinned = sorted(loaded_modules() - {reference["path"] for reference in manifest["scaffold"]})
            if unpinned:
                raise PreTurnHold(f"The trial would run files the registration does not pin: {unpinned}")

        def execute(run_id, assignment, directory):
            prompt = trial_prompt(assignment["case_id"], assignment["arm"])
            checkpoint = {"generation": GENERATION, "stage": STAGE, "run_id": run_id, "assignment": assignment,
                          "registration_sha256": registration_sha, "prompt_sha256": digest(prompt.encode()),
                          "cgroup_path": str(trial.path), "cgroup_before": trial.before,
                          "boot_id": boot_id(), "started_monotonic_seconds": time.monotonic()}
            publish(directory / "run-checkpoint.json", checkpoint)
            publish(directory / "inputs.json", inputs)
            (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
            marker = directory / "turn-request.json"

            def mark_turn():
                publish(marker, {"generation": GENERATION, "stage": STAGE, "run_id": run_id,
                                 "requested_at_utc": utc_now()})

            try:
                result = asyncio.run(launch.run_test_session(
                    run_id=run_id, run_directory=directory, scratch=session_scratch, prompt=prompt,
                    broker=broker, cgroup=trial, arm=assignment["arm"], on_turn_request=mark_turn))
            except (RuntimeError, OSError, ValueError) as error:
                if not marker.is_file():
                    raise PreTurnHold(f"launch_failure_before_turn: {type(error).__name__}: {error}") from error
                result = p3_run.read_optional(directory / RESULT)
                if not result:
                    result = interrupted_result(directory, f"launch_failure_{type(error).__name__}")
                    publish(directory / RESULT, result)
            if not (directory / "cgroup-post-exit.json").is_file():
                publish(directory / "cgroup-post-exit.json", trial.recover_after_exit())
            unpinned = sorted(loaded_modules() - {reference["path"] for reference in manifest["scaffold"]})
            if unpinned:  # Loaded during the trial; the next launch is held for it.
                publish(p3_run.observation_path(directory, "unpinned-modules"), {"files": unpinned})
            return finalize(run_id, assignment, directory, checkpoint, result)

        try:
            return backend.work_next(execute, before_claim=admit)
        finally:
            if trial is not None:
                trial.recover_after_exit()
                trial.remove()


def needs_review(rows, manifest):
    """Terminal trials whose ending is not an outcome as it stands and that no amendment has decided yet."""
    decided = {item["run_id"] for key in ("void_runs", "reviewed_runs") for item in manifest.get(key, [])}
    pending = []
    for row in rows:
        if row["state"] == "finished" and row["run_id"] not in decided:
            result = json.loads(row["result_json"])
            if not is_outcome(result):
                pending.append({"run_id": row["run_id"], "assignment_id": row["assignment_id"],
                                "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger")})
    return pending


def present(rows, manifest):
    """The ledger rows of the registration's assignments; a withdrawn assignment keeps a row that never runs."""
    assignments = {item["assignment_id"] for item in manifest["assignments"]}
    return [row for row in rows if row["assignment_id"] in assignments]


def advance(root, backend, ledger, manifest, sha):
    recover(root, backend, ledger)
    rows = present(reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown")), manifest)
    # Decided from the records each time, so that neither a restart nor `collect` lets the next trial start.
    if needs_review(rows, manifest):
        return "trial_needs_review", rows
    if all(row["state"] == "finished" for row in rows):
        return "complete", rows
    if any(row["state"] == "running" for row in rows):
        return "trial_still_running", rows
    try:
        if validate_registration(root, check_scaffold=True)[1] != sha:
            raise ValueError("The registration changed while the driver was running")
    except (ValueError, OSError) as error:
        raise PreTurnHold(f"A registered file differs before the launch: {error}") from error
    quota = account_preflight(root)
    if quota.status != "available":
        return f"provider_quota_{quota.status}", rows
    reconcile(ledger, backend, manifest, STAGE, quota, new_start_limit=1)
    with p3_run.control_lock(root, "worker"):
        status = work(root, backend, ledger, manifest, sha)
    rows = present(reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown")), manifest)
    if needs_review(rows, manifest):
        return "trial_needs_review", rows
    return status.state if status else "no_accepted_job", rows


def overview(rows, manifest):
    by_id = {row["assignment_id"]: row for row in rows}
    runs = []
    for assignment in manifest["assignments"]:
        row = by_id[assignment["assignment_id"]]
        run = {"run_id": row["run_id"], "state": row["state"], "last_error": row["last_error"]}
        if row["result_json"]:
            result = json.loads(row["result_json"])
            run.update({key: result.get(key) for key in ("stop_reason", "stop_trigger", "submission_status",
                                                        "conclusion")})
            run["metrics"] = {key: result["metrics"].get(key) for key in (
                "peak_memory_bytes", "trial_cpu_seconds", "elapsed_seconds", "active_elapsed_seconds",
                "provider_total_tokens", "total_cost_usd")}
        runs.append({key: assignment.get(key) for key in ("assignment_id", "target_id", "variant", "arm",
                                                          "launch_rank", "replaces_run_id")} | run)
    void = [item["run_id"] for item in manifest.get("void_runs", [])]
    # A voided trial keeps its record but is not one of the planned trials.
    terminal = [row for row in runs if row["state"] == "finished" and row["run_id"] not in void]
    return {"generation": GENERATION, "stage": STAGE, "planned": manifest["planned_trials"],
            "terminal": len(terminal), "states": dict(Counter(row["state"] for row in runs)),
            "stop_reasons": dict(Counter(row["stop_reason"] for row in terminal)),
            "submissions": dict(Counter(row["submission_status"] for row in terminal)),
            "void_runs": void, "needs_review": needs_review(rows, manifest),
            "withdrawn": [item["assignment_id"] for item in manifest.get("withdrawn_assignments", [])],
            "runs": runs}


def main():
    os.umask(0o077)
    os.environ["WMV_P2_USE_SCOPE_HELPER"] = "1"
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("plan", "register", "supersede", "collect", "work", "run"))
    parser.add_argument("--root", type=Path, default=TEST_ROOT)
    parser.add_argument("--reason")
    for name in CHECK_KINDS:
        parser.add_argument(f"--{name.replace('_', '-')}", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == "plan":
        print(json.dumps({"generation": GENERATION, "stage": STAGE, "seed": ORDER_SEED,
                          "order": [f"{target}/{variant}/{arm}" for target, variant, arm in trial_order()]},
                         ensure_ascii=False, indent=2))
        return
    if args.action == "supersede":
        with p3_run.control_lock(root, "controller", blocking=False) as controller, \
                p3_run.control_lock(root, "worker", blocking=False) as worker:
            if not (controller and worker):
                raise SystemExit("A driver or a trial of this test is running; stop it first")
            print(json.dumps(supersede(root, args.reason), ensure_ascii=False, indent=2))
        return
    superseded(root)  # An unfinished supersede stops every other action.
    operator = operator_directory(root)
    with p3_run.control_lock(root, "controller"):
        if args.action == "register":
            checks = {name: getattr(args, name) for name in CHECK_KINDS}
            if any(path is None for path in checks.values()):
                parser.error("register requires " + ", ".join(f"--{name.replace('_', '-')}" for name in CHECK_KINDS))
            unfinished = (root / "registration.json").is_file() and not (root / "runs/ledger.sqlite3").is_file()
            if not unfinished:  # A registration cut short before its ledger existed is completed, not redone.
                registration(root, {name: path.resolve(strict=True) for name, path in checks.items()})
        manifest, sha = validate_registration(root, check_scaffold=args.action != "collect")
        backend, ledger = databases(root, manifest, initialize=args.action == "register")
        if args.action == "register":
            write_slice_ids(root, manifest, ledger)
        if args.action in {"work", "run"}:
            while True:
                try:
                    state, rows = advance(root, backend, ledger, manifest, sha)
                except (PreTurnHold, OSError, RuntimeError, ValueError, LookupError, StopIteration,
                        subprocess.SubprocessError) as error:
                    state, rows = "held", ledger.stage_records(STAGE)
                    publish(p3_run.observation_path(operator, "hold"), {
                        "generation": GENERATION, "stage": STAGE, "at_utc": utc_now(),
                        "reason": f"{type(error).__name__}: {error}"})
                    result = overview(rows, manifest) | {"status": state,
                                                         "reason": f"{type(error).__name__}: {error}"}
                    break
                result = overview(rows, manifest) | {"status": state}
                if args.action == "work" or state != "finished":
                    break
        else:
            recover(root, backend, ledger)
            rows = reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
            result = overview(rows, manifest) | {"registration_sha256": sha}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
