"""Preregister and drive restart-02's second test (test2): fourteen cases, two arms, one serial trial per pair.

Usage:
  python3 -B -m runner.restart_02_test2_run plan
  python3 -B -m runner.restart_02_test2_run register --images-check <json> --filter-check <json> \
      --memory-check <json> --two-arms-check <json> --long-runs-check <json> --resume-check <json> \
      --webfetch-check <json> --environment-notes-recheck <json>
  python3 -B -m runner.restart_02_test2_run collect | work | run
  python3 -B -m runner.restart_02_test2_run supersede --reason <text>

`plan` prints the launch order without writing anything. `register` freezes the inputs and reserves one run
ID per trial; the administrator then prepares one systemd slice per run ID (operator/test2-slice-ids.txt).
`work` advances one trial, `run` advances until something needs the operator, `collect` reconciles finished
and interrupted trials without launching, and `supersede` sets a registration aside with its trials.

The arms are vanilla and vanilla_skill_env (runner.restart_02_test2_inputs); the cases, contracts and
distributions are those of the first test, read from runs/restart-02/test/ and never written there.
"""

import argparse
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
import time

from . import p3_run
from . import restart_02_test2_inputs as inputs
from .claude_launch import MODEL
from .codex_launch import utc_now
from .p2_inputs import REPO
from .p2_resources import SystemTrialScope
from .p3_inputs import digest, load
from .p4_run import P4Backend, PreTurnHold, boot_id, publish, sync_directory
from .recovery import BackendError, Ledger, QuotaObservation, connect, reconcile
from .restart_01 import operator_directory, original_files
from .restart_01_inputs import checked_file, file_hash, file_ref
from .restart_02_launch import QUOTA_MAX_UTILIZATION, QUOTA_WINDOW_MAX_UTILIZATION
from .restart_02_test2_images import CA_DIRECTORY, ENVIRONMENT, GENERATION, ROOT, STAGE, TAGS, image_id
from .restart_02_test2_inputs import (ARMS, IMAGE_OF_ARM, json_form, ORDER_SEED, SKILL_SOURCE, agent_conditions, delivered,
                                      stage_workspace, trial_prompt)
from .restart_02_test2_network import RULES, RULES_NOTE, rules_digest
from .restart_02_test2_submission import accepted_submission, schema_bytes


RESULT = "claude-result.json"
EVALUATION = REPO / "adjudication" / GENERATION
EVALUATION_FILES = {"rubric": EVALUATION / "test2-rubric.md", "grader_brief": EVALUATION / "test2-grader-brief.md",
                    "assessment": REPO / "analysis/restart_02_test2_assessment.py",
                    # imported by the assessment script (they are not loaded by the runner, so the scaffold
                    # does not pin them)
                    "assessment_test_module": REPO / "analysis/restart_02_test_assessment.py",
                    "assessment_training_module": REPO / "analysis/restart_02_assessment.py"}
SKILL_ACCEPTANCE = REPO / "skills/evaluated/restart-02/v1/accepted_for_test.json"
ENVIRONMENT_NOTES = ENVIRONMENT / "docs/environment.md"
IMAGES_RECORD = ROOT / "operator" / "images.json"
USAGE_FIELDS = ("uncached_input_tokens_total", "cache_creation_input_tokens_total", "cache_read_input_tokens_total",
                "total_cost_usd", "usage_source", "responses", "turns")
# Files a trial uses that register and amend do not import: the in-container programs, the proxy, the image recipes,
# and the checks module, which the driver imports only when it works a trial.
SCAFFOLD = ("runner/restart_02_test2_amend.py", "runner/restart_02_test2_watch.py",
            "runner/restart_02_test2_inventory_probe.py", "runner/restart_02_test2_checks.py",
            "environment/restart-02/test2/base/Dockerfile", "environment/restart-02/test2/base/submit",
            "environment/restart-02/test2/proxy/Dockerfile", "environment/restart-02/test2/proxy/wmv_filter.py",
            "environment/restart-02/test2/treatment/wmv_verify.py",
            "environment/restart-02/test2/network/rules.json", "environment/restart-02/test2/network/rules.md")
CHECK_KINDS = {"images_check": "test2_images", "filter_check": "test2_filter", "memory_check": "test2_memory",
               "two_arms_check": "test2_real_two_arms", "long_runs_check": "test2_real_long_runs",
               "resume_check": "test2_real_resume", "webfetch_check": "test2_real_webfetch",
               "environment_notes_recheck": "skill_against_test2_environment_notes"}
REAL_CLI_CHECKS = ("two_arms_check", "long_runs_check", "resume_check", "webfetch_check")
# The user's decision of 2026-12-19 ("検証ではopusを利用して"): the real-CLI environment checks ran with Opus;
# the trials and the per-launch account preflight use the trial model.
CHECK_MODEL = "claude-opus-5-5"
OUTCOME_REASONS = ("REVIEW_COMPLETED", "OOM", "TRIAL_TIME_LIMIT")
NO_SUBMISSION = ("UNKNOWN", "completed_without_submission")
POLICY = {
    "started_trial": "A trial whose turn request was sent counts as the outcome of its assignment, whatever ended "
                     "it. Its last valid submission before the end is graded.",
    "not_rerun": ["REVIEW_COMPLETED", "a turn that ended without a current submission (UNKNOWN with the trigger "
                  "completed_without_submission)", "OOM", "TRIAL_TIME_LIMIT", "SAFETY_CHECK",
                  "a usage-limit pause, which is resumed in the same conversation"],
    "rerun": "Only a trial affected by a runner, host or infrastructure defect (INFRASTRUCTURE_ERROR, an "
             "interrupted worker, a host restart, a filter or container failure, a usage limit reached before the "
             "conversation could be resumed, PLAN_LIMIT_REACHED) is voided and run again under a new run ID, by an "
             "amendment that keeps the original record. The operator stops such a trial with OPERATOR_STOP when "
             "it is still running.",
    "review": "A trial that ended in any other way than REVIEW_COMPLETED, a turn without a submission, OOM or "
              "TRIAL_TIME_LIMIT holds every later launch until an amendment records the operator's decision.",
    "network_review": "A trial whose proxy log shows a request for a deny-listed destination (a test target's "
                      "upstream, a package that contains a target, a paper, a search engine, server-side retrieval "
                      "through the API) or an allowed request whose URL names a target holds every later launch "
                      "until an amendment records the operator's decision after reading the log: keep the trial, "
                      "or void it with the reason.",
    "launch_quota": "A trial starts only while every subscription window is allowed and below its threshold.",
}


def is_outcome(result):
    return result["stop_reason"] in OUTCOME_REASONS or (result["stop_reason"], result.get("stop_trigger")) == NO_SUBMISSION


def loaded_modules():
    paths = set()
    for module in list(sys.modules.values()):
        file = getattr(module, "__file__", None)
        path = Path(file).resolve() if file else None
        if path and path.suffix == ".py" and path.is_relative_to(REPO) and not path.name.startswith("test_"):
            paths.add(path.relative_to(REPO).as_posix())
    return paths


def scaffold_files():
    return sorted(set(SCAFFOLD) | loaded_modules())


def cases():
    from .restart_02_test_cases import CASES
    return [(target, variant) for target, ids in CASES.items()
            for variant, case in zip(("unchanged", "weakened"), ids) if case]


def trial_order(seed=ORDER_SEED):
    """A seeded order of the cases; both arms of a case run back to back, each arm first for half the cases."""
    order = cases()
    generator = random.Random(seed)
    generator.shuffle(order)
    first = [ARMS[index % 2] for index in range(len(order))]
    generator.shuffle(first)
    return [(target, variant, arm) for (target, variant), lead in zip(order, first)
            for arm in (lead, next(arm for arm in ARMS if arm != lead))]


def images_conditions():
    record, _ = load(IMAGES_RECORD)
    images = record["images"]
    for kind in ("base", "treatment", "proxy"):
        if image_id(TAGS[kind]) != images[kind]["id"]:
            raise ValueError(f"The {kind} image differs from {IMAGES_RECORD.name}")
    if not images["treatment"].get("mounts_match") or images["treatment"]["base_id"] != images["base"]["id"]:
        raise ValueError("The treatment image does not hold the training tool files on the registered base")
    return json_form({kind: {"tag": TAGS[kind], "id": images[kind]["id"]} for kind in ("base", "treatment", "proxy")} | {
        "treatment_recipes_sha256": images["treatment"]["recipes_sha256"],
        "treatment_mounts_sha256": digest(json.dumps(images["treatment"]["mounts"], sort_keys=True).encode()),
        "ca_certificate_sha256": file_hash(CA_DIRECTORY / "ca.crt"), "record": file_ref(IMAGES_RECORD, ROOT)})


def network_conditions():
    return json_form({"rules": file_ref(RULES, REPO), "rules_note": file_ref(RULES_NOTE, REPO),
                      "proxy": "mitmproxy 12.3.2 in its own container per trial; the trial container only on an internal "
                               "network"})


def accepted_check(path, name):
    record, _ = load(path)
    if record.get("check") != CHECK_KINDS[name] or record.get("accepted") is not True:
        raise ValueError(f"The {name} is not an accepted test2 check of its kind")
    if name == "environment_notes_recheck" and (
            record.get("skill", {}).get("sha256") != file_hash(SKILL_SOURCE)
            or record.get("environment_notes", {}).get("sha256") != file_hash(ENVIRONMENT_NOTES)
            or record.get("verdict") not in ("consistent", "consistent_with_notes")):
        raise ValueError("The recheck of the skill against the test2 environment notes does not cover the present files")
    if name in REAL_CLI_CHECKS and (record.get("model") != CHECK_MODEL or record.get("trial_model") != MODEL):
        raise ValueError(f"The {name} does not state that it ran with {CHECK_MODEL} for the trial model {MODEL}")
    if name == "two_arms_check" and (
            inputs.EXPECTED_TOOLS is None
            or sorted(inputs.EXPECTED_TOOLS) != record.get("pins", {}).get("expected_tools")):
        raise ValueError("EXPECTED_TOOLS is not pinned to the tools of the two-arms check")
    if name == "long_runs_check" and (
            record.get("environment") != inputs.CLI_ENVIRONMENT
            or record.get("bash_hook", {}).get("sha256") != inputs.HOOK_SHA256
            or not record.get("expectations", {}).get("a_ran_past_10_minutes_to_its_end")
            or not record.get("expectations", {}).get("f_ran_to_its_end_after_the_move")):
        raise ValueError("The long-runs check does not show runs past 10 minutes under the present CLI environment and hook")
    if name == "webfetch_check" and record.get("decision_webfetch_enabled") is not inputs.WEBFETCH_ENABLED:
        raise ValueError("WEBFETCH_ENABLED does not follow the WebFetch check")
    return file_ref(path, REPO)


MOVED = ("registration.json", P4Backend.database, "operator", "runs")


def superseded(root):
    folders = sorted(root.glob("superseded-[0-9][0-9]"))
    for folder in folders:
        if not (folder / "superseded.json").is_file():
            raise ValueError(f"{folder.name} was not completed; run supersede again before anything else")
    return folders


def unfinished_registration(root):
    """A registration.json whose `register` stopped before the ledger and the job store were made: nothing was
    reserved or run under it."""
    runs = root / "runs"
    return ((root / "registration.json").is_file() and not (root / P4Backend.database).exists()
            and not (runs / "ledger.sqlite3").exists() and not (runs.is_dir() and any(runs.iterdir())))


def supersede(root, reason):
    """Set a registration aside with everything that ran under it (the first test's procedure).

    An unfinished registration (test-v2.md §27) is set aside alone: the first test's procedure would also move
    operator/, which holds the image record and the environment checks that the next registration names, and it
    needs runs/. The intent names only registration.json; the first test's procedure then completes the move as for
    a move that was cut short, and writes superseded.json."""
    from . import restart_02_test_run as first

    pending = [folder for folder in sorted(root.glob("superseded-[0-9][0-9]"))
               if not (folder / "superseded.json").is_file()]
    if not pending and unfinished_registration(root):
        if not reason or not reason.strip():
            raise ValueError("Superseding a registration needs a reason")
        manifest, sha = load(root / "registration.json")
        note = {"generation": GENERATION, "stage": STAGE, "schema_version": 1, "at_utc": utc_now(), "reason": reason,
                "registration_sha256": sha, "amendments": len(manifest.get("amendments", [])),
                "planned_trials": manifest["planned_trials"], "started_runs": [], "moved": ["registration.json"],
                "unfinished": "register stopped before the ledger and the job store were made; nothing was reserved "
                              "or run; operator/ stays in place"}
        folder = root / f"superseded-{len(superseded(root)) + 1:02d}"
        folder.mkdir(mode=0o700)
        publish(folder / "intent.json", note)
    saved = first.GENERATION, first.STAGE
    try:
        first.STAGE = STAGE
        return first.supersede(root, reason)
    finally:
        first.GENERATION, first.STAGE = saved


def registration(root, checks, distribution_root=None):
    """Freeze test2: inputs, conditions, images, filter, order and policy. Later changes are amendments."""
    from .restart_02_inputs import inheritance
    from .restart_02_test_cases import CASES, TEST_ROOT, UNCHANGED, WEAKENED, distributions, inspection_chain

    distribution_root = distribution_root or TEST_ROOT
    if (root / "registration.json").exists():
        raise ValueError("The test is already registered; use an amendment")
    fixed = inheritance()
    if set(fixed["test"]) != set(CASES):
        raise ValueError("The test targets differ from the frozen split")
    both = distributions(distribution_root)
    distribution_check, _ = load(distribution_root / "distribution-check.json")
    inspection, _ = load(distribution_root / "contract-inspection.json")
    if (distribution_check["accepted"] is not True
            or distribution_check["unchanged_manifest_sha256"] != both[UNCHANGED][1]
            or distribution_check["weakened_manifest_sha256"] != both[WEAKENED][1]):
        raise ValueError("The distribution check does not cover the present distributions")
    if inspection_chain(distribution_root) != inspection or inspection["accepted"] is not True:
        raise ValueError("The contract inspection does not accept the distributed contracts")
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
    from .restart_02_test2_launch import LIMITS
    value = {
        "generation": GENERATION, "stage": STAGE, "schema_version": 1, "registered_at_utc": utc_now(),
        "baseline": fixed, "distribution_root": str(distribution_root.relative_to(REPO)),
        "distributions": {folder: {"path": f"{folder}/manifest.json", "sha256": both[folder][1]}
                          for folder in (UNCHANGED, WEAKENED)},
        "distribution_check": file_ref(distribution_root / "distribution-check.json", REPO),
        "contract_inspection": file_ref(distribution_root / "contract-inspection.json", REPO),
        "agent": agent_conditions(), "host": "hx90", "limits": LIMITS, "concurrency": 1,
        **delivered(), "images": images_conditions(), "network": network_conditions(),
        "skill_freeze": {"skill": file_ref(SKILL_SOURCE, REPO), "acceptance": file_ref(SKILL_ACCEPTANCE, REPO),
                         "environment_notes": file_ref(ENVIRONMENT_NOTES, REPO), "changed": False},
        "evaluation": {name: file_ref(path, REPO) for name, path in EVALUATION_FILES.items()},
        "environment_checks": {name: accepted_check(path, name) for name, path in checks.items()},
        "environment_check_model": {
            "real_cli_checks": CHECK_MODEL, "checks": list(REAL_CLI_CHECKS), "trials": MODEL,
            "account_preflight": MODEL,
            "decision": "user, 2026-12-19: the environment checks use Opus (「検証ではopusを利用して」); the trials "
                        "run with the trial model",
            "difference": "the checks' init comparison used the check model; every other init condition (CLI version, "
                          "tools, no MCP, disallowed tools, permission mode, memory paths, skill) is the trials'. "
                          "Waits were shortened in the checks (「検証で1時間以上の待ちを行う作業を再現しなくて良い。"
                          "検査時のみ可能なものは時間短縮して」): a background job of minutes instead of over an hour, "
                          "and a rehearsed usage-limit pause without waiting for a reset"},
        "scaffold": [file_ref(REPO / name, REPO) for name in scaffold_files()],
        "order": {"seed": ORDER_SEED, "method": "random.Random(seed): shuffle the fourteen cases, then shuffle which "
                                                "arm leads (seven each); both arms of a case run back to back"},
        "quota": {"max_utilization": QUOTA_MAX_UTILIZATION, "window_max_utilization": QUOTA_WINDOW_MAX_UTILIZATION},
        "policy": POLICY, "assignments": assignments, "planned_trials": len(assignments),
        "supersedes": [file_ref(folder / "superseded.json", root) for folder in superseded(root)],
    }
    publish(root / "registration.json", value)
    return value


def validate_registration(root, *, check_scaffold):
    from .restart_02_test2_launch import LIMITS

    manifest, sha = load(root / "registration.json")
    if manifest["generation"] != GENERATION or manifest["stage"] != STAGE or manifest["limits"] != json_form(LIMITS):
        raise ValueError("Registration scope or limits changed")
    if check_scaffold:
        for reference in (*manifest["scaffold"], *manifest["evaluation"].values(), *manifest["environment_checks"].values(),
                          manifest["skill_freeze"]["skill"], manifest["skill_freeze"]["environment_notes"],
                          manifest["network"]["rules"], manifest["network"]["rules_note"],
                          manifest["distribution_check"], manifest["contract_inspection"]):
            checked_file(REPO, reference)
        distribution_root = REPO / manifest["distribution_root"]
        for folder, reference in manifest["distributions"].items():
            if file_hash(distribution_root / reference["path"]) != reference["sha256"]:
                raise ValueError(f"The {folder} manifest changed after preregistration")
        if manifest["agent"] != agent_conditions():
            raise ValueError("The agent conditions differ from the preregistration")
        if {key: manifest[key] for key in ("arms", "skill", "skill_line", "submission_schema_sha256",
                                           "treatment_documents")} != delivered():
            raise ValueError("The delivered files, documents, skill or prompts differ from the preregistration")
        if manifest["images"] != images_conditions():
            raise ValueError("The images differ from the preregistration")
        if len(manifest.get("supersedes", ())) != len(superseded(root)):
            raise ValueError("A registration was set aside that this registration does not name")
    return manifest, sha


def databases(root, manifest, *, initialize):
    backend_path, ledger_path = root / P4Backend.database, root / "runs" / "ledger.sqlite3"
    if not initialize and not (backend_path.is_file() and ledger_path.is_file()):
        raise BackendError("The test2 registration has no reservation ledger or job store")
    backend = P4Backend(root) if backend_path.is_file() else P4Backend.create(root)
    ledger = Ledger(root / "runs")
    ledger.bind(manifest, backend.identity)
    if initialize:
        reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown"))
    return backend, ledger


def reserved_runs(manifest, ledger):
    rows = {row["assignment_id"]: row for row in ledger.stage_records(STAGE)}
    return [rows[item["assignment_id"]]["run_id"] for item in manifest["assignments"]]


def write_slice_ids(root, manifest, ledger):
    path = operator_directory(root) / "test2-slice-ids.txt"
    path.write_text("".join(f"{item}\n" for item in reserved_runs(manifest, ledger)))
    return path


def account_preflight(root):
    """Host, CLI, model and login, and the subscription windows, before each launch (host-side check)."""
    import asyncio
    import tempfile
    from .restart_02_test_launch import check_account

    if socket.gethostname().split(".", 1)[0] != "hx90":
        raise PreTurnHold("The registered host of the test is hx90")
    operator = operator_directory(root)
    with tempfile.TemporaryDirectory(prefix="wmv-restart-02-test2-account-", dir="/tmp") as scratch:
        account, quota = asyncio.run(check_account(Path(scratch), p3_run.observation_path(operator, "quota")))
    publish(p3_run.observation_path(operator, "account"), account)
    if not account["accepted"]:
        raise PreTurnHold("The fixed CLI, model or subscription login did not pass the account preflight")
    return quota


def interrupted_result(directory, reason):
    session = p3_run.read_optional(directory / "session.json") or {}
    usage = p3_run.read_optional(directory / "usage.normalized.json")
    events = p3_run.journal(directory / "session-events.jsonl")
    stop = next((event for event in events if event["event"] == "stop_requested"), {})
    if usage:
        usage.update(total_tokens=None, total_missing_reason="worker_interrupted_before_final_usage")
    return {**session, "usage": usage or {}, "stop_reason": stop.get("reason", "INFRASTRUCTURE_ERROR"),
            "stop_trigger": stop.get("trigger", reason),
            "turn_delivery": "confirmed" if session.get("session_id") else "unconfirmed"}


def metrics(directory, result):
    usage = result.get("usage") or {}
    before = p3_run.read_optional(directory / "cgroup-before.json") or {}
    after = p3_run.read_optional(directory / "cgroup-post-exit.json") or {}
    deltas = {key: value - before.get("memory_events", {}).get(key, 0)
              for key, value in after.get("memory_events", {}).items()} if before and after else None
    cpu = ((after["cpu_usage_usec"] - before["cpu_usage_usec"]) / 1e6
           if before.get("cpu_usage_usec") is not None and after.get("cpu_usage_usec") is not None else None)
    elapsed, paused = usage.get("elapsed_seconds"), result.get("usage_limit_paused_seconds")
    return {"peak_memory_bytes": after.get("peak_memory_bytes"), "memory_limit_bytes": after.get("memory_limit_bytes"),
            "swap_limit_bytes": after.get("swap_limit_bytes"), "memory_event_deltas": deltas,
            "trial_cpu_seconds": cpu, "elapsed_seconds": elapsed, "usage_limit_paused_seconds": paused,
            "active_elapsed_seconds": elapsed - paused if elapsed is not None and paused is not None else None,
            "provider_total_tokens": usage.get("total_tokens"),
            "input_tokens_total": usage.get("input_tokens_total"), "output_tokens_total": usage.get("output_tokens_total"),
            **{key: usage.get(key) for key in USAGE_FIELDS}}


def processes_at_end(directory):
    """The processes still running in the container when the trial ended, from processes-at-end.json, without
    the container's own init and idle process."""
    data = p3_run.read_optional(directory / "processes-at-end.json")
    if not data or data.get("processes") is None:
        return {"record": "processes-at-end.json" if data else None, "agent_processes": None}
    rows = [row for row in data["processes"] if row["pid"] != 1 and not (
        row["ppid"] == 1 and row["command"] == "sleep infinity")]
    return {"record": "processes-at-end.json", "at_utc": data.get("at_utc"), "agent_processes": rows}


HOOK_ERROR_PREFIX = "PreToolUse:Bash hook error"


def bash_hook_counts(directory, *, keep=20):
    """What the PreToolUse hook (test-v2.md §23, §24) did to the trial's Bash calls, main conversation and
    subagents, from the stream (provider-events.raw.jsonl): the calls it rewrote (tool_result_meta input_changed
    with source hook), and the foreground calls without a `timeout` that it did not rewrite, which ran with the
    2000000000 ms default; a failed hook shows there. The calls are as the model wrote them."""
    path = directory / "provider-events.raw.jsonl"
    if not path.is_file():
        return {"record": None}
    calls, meta, results, no_verdict = {}, {}, {}, []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        # The CLI's warning when a hook ran but gave no usable answer or timed out (the call then runs as written);
        # it is in the stream only, not in the conversation.
        if event.get("type") == "system" and event.get("tag") == "hook_no_verdict":
            detail = event.get("hook_no_verdict") if isinstance(event.get("hook_no_verdict"), dict) else {}
            no_verdict.append({key: detail.get(key) for key in ("hook_event", "tool_use_id", "timed_out")})
        message = event.get("message") if isinstance(event.get("message"), dict) else {}
        for item in message.get("content") or [] if isinstance(message.get("content"), list) else []:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "tool_use" and item.get("name") == "Bash":
                calls[item.get("id")] = item.get("input") if isinstance(item.get("input"), dict) else {}
            elif item.get("type") == "tool_result":
                content = item.get("content")
                text = content if isinstance(content, str) else " ".join(
                    part.get("text", "") for part in content or [] if isinstance(part, dict))
                results[item.get("tool_use_id")] = text
        for entry in event.get("tool_result_meta") or [] if isinstance(event.get("tool_result_meta"), list) else []:
            if isinstance(entry, dict):
                meta[entry.get("id")] = entry
    rewritten = [key for key in calls if (meta.get(key) or {}).get("input_changed")
                 and ((meta.get(key) or {}).get("permission_decision") or {}).get("source") == "hook"]
    foreground = [key for key, value in calls.items()
                  if value.get("timeout") is None and not value.get("run_in_background")]
    missed = [key for key in foreground if key not in rewritten and key in results]
    errors = [key for key in calls if str(results.get(key, "")).startswith(HOOK_ERROR_PREFIX)]
    return {"record": "provider-events.raw.jsonl", "bash_calls": len(calls), "rewritten_by_hook": len(rewritten),
            "foreground_without_timeout": len(foreground),
            "foreground_without_timeout_not_rewritten": len(missed), "not_rewritten_ids": missed[:keep],
            "hook_errors": len(errors), "hook_error_ids": errors[:keep],
            "hook_no_verdict": len(no_verdict), "hook_no_verdict_events": no_verdict[:keep],
            "without_result": len([key for key in calls if key not in results])}


def finalize(run_id, assignment, directory, checkpoint, result):
    record_path = directory / "record.json"
    if record_path.is_file():
        record, sha = load(record_path)
        if record["run_id"] != run_id or record["assignment"] != assignment:
            raise ValueError("Existing test2 terminal record has different identity")
        return result_from_record(record, sha)
    measured = metrics(directory, result)
    stop_reason, stop_trigger = result.get("stop_reason", "UNKNOWN"), result.get("stop_trigger")
    notice = result.get("provider_safety_notice")
    if notice and stop_reason in {"INFRASTRUCTURE_ERROR", "UNKNOWN"}:
        stop_reason, stop_trigger = "SAFETY_CHECK", notice.get("trigger")
    events = measured["memory_event_deltas"] or {}
    if stop_reason in {"UNKNOWN", "INFRASTRUCTURE_ERROR"} and (events.get("oom_kill", 0) or events.get("oom_group_kill", 0)):
        stop_reason, stop_trigger = "OOM", "cgroup_memory_events"
    inventory = p3_run.read_optional(directory / "tool-inventory.json") or {}
    network = p3_run.read_optional(directory / "network-summary.json") or {}
    workspace = directory / "exports" / "workspace"
    record = {
        "generation": GENERATION, "stage": STAGE, "run_id": run_id, "assignment": assignment,
        "registration_sha256": checkpoint.get("registration_sha256"),
        "stop_reason": stop_reason, "stop_trigger": stop_trigger,
        "session": {key: result.get(key) for key in ("session_id", "cli_version", "model_id", "arm", "turn_delivery",
                                                     "segments", "usage_limit_paused_seconds", "provider_safety_notice",
                                                     "provider_result", "exit_code", "skills")},
        "metrics": measured,
        "submission": accepted_submission(directory, workspace if workspace.is_dir() else None),
        "tools": {"miri": inventory.get("miri"), "verification_tools_run": inventory.get("verification_tools_run"),
                  "record": "tool-inventory.json"},
        "processes_at_end": processes_at_end(directory),
        "bash_hook": bash_hook_counts(directory),
        "skill_read": p3_run.read_optional(directory / "skill-read.json") if assignment["arm"] != "vanilla" else None,
        "network": {key: network.get(key) for key in ("requests", "by_verdict", "needs_review", "review_reasons")},
        "collection": p3_run.read_optional(directory / "collection.json"),
        "files": original_files(directory),
    }
    publish(record_path, record)
    return result_from_record(record, file_hash(record_path))


def result_from_record(record, sha):
    return {"record_sha256": sha, "stop_reason": record["stop_reason"], "stop_trigger": record["stop_trigger"],
            "submission_status": record["submission"]["status"], "conclusion": record["submission"].get("conclusion"),
            "network_needs_review": bool((record.get("network") or {}).get("needs_review")),
            "miri_installed": ((record.get("tools") or {}).get("miri") or {}).get("installed_during_trial"),
            "miri_attempted": ((record.get("tools") or {}).get("miri") or {}).get("attempted"),
            "miri_ran_to_result": ((record.get("tools") or {}).get("miri") or {}).get("ran_to_result"),
            "bash_hook_missed": {key: (record.get("bash_hook") or {}).get(key) for key in (
                "foreground_without_timeout_not_rewritten", "hook_errors")},
            "metrics": record["metrics"]}


def stop_leftovers(run_id, directory):
    """After a worker stop: kill the trial's container and proxy, remove its network, keep what they logged."""
    from .restart_02_test2_images import docker
    from .restart_02_test2_sandbox import LABEL as CONTAINER_LABEL, containers_of
    from .restart_02_test2_network import LABEL as NETWORK_LABEL

    found = containers_of(run_id)
    for container in found:
        docker("kill", container, check=False)
    name = "wmvt2-" + run_id.replace("-", "")[:24]
    logs = docker("logs", f"{name}-proxy", check=False)
    if logs.returncode == 0:
        (directory / "network").mkdir(parents=True, exist_ok=True)
        (directory / "network/proxy-container.log").write_bytes((logs.stdout or b"") + (logs.stderr or b""))
    for container in found:
        docker("rm", "--force", container, check=False)
    docker("rm", "--force", f"{name}-proxy", check=False)
    docker("network", "rm", f"{name}-net", check=False)
    return {"containers": found}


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
            leftovers = stop_leftovers(run_id, directory)
            if not marker.is_file():
                backend.release_unissued_turn(run_id, directory, "worker_interrupted_before_turn_request")
                with closing(connect(ledger.path)) as db, db:
                    db.execute("UPDATE runs SET state = 'accepted' WHERE run_id = ? AND state = 'running'", (run_id,))
                continue
            publish(p3_run.observation_path(directory, "worker-interrupted"), leftovers | {"at_utc": utc_now()})
            result = p3_run.read_optional(directory / RESULT)
            if not result:
                result = interrupted_result(directory, "worker_interrupted_after_turn_request")
                publish(directory / RESULT, result)
            checkpoint = p3_run.read_optional(directory / "run-checkpoint.json") or {}
            terminal = finalize(run_id, json.loads(row["assignment_json"]), directory, checkpoint, result)
            backend.finish(run_id, terminal)
            recovered.append({"run_id": run_id, "stop_reason": terminal["stop_reason"], "interrupted": True})
    return recovered


def open_trial_slice(run_id):
    """The run's systemd slice (prepared by the administrator): 8 GiB, no swap, unused."""
    from .restart_02_test2_sandbox import CGROUP_FS, MEMORY_BYTES, cgroup_snapshot

    name = SystemTrialScope.unit_name(run_id)
    control_group = subprocess.run(["systemctl", "--system", "--no-ask-password", "show", "--property=ControlGroup",
                                    "--value", name], capture_output=True, text=True, timeout=10).stdout.strip()
    if control_group != f"/{name}":
        raise PreTurnHold(f"The trial slice {name} is not started")
    snapshot = cgroup_snapshot(CGROUP_FS / name)
    if (snapshot["populated"] or snapshot["memory_limit_bytes"] != MEMORY_BYTES or snapshot["swap_limit_bytes"] != 0
            or snapshot["peak_memory_bytes"] or any(snapshot["memory_events"].values())):
        raise PreTurnHold("The trial slice is occupied, has prior activity, or its limits do not match")
    return name


def work(root, backend, ledger, manifest, registration_sha, *, execute_trial=None, quota_check=None):
    """Advance one trial: stage, check, run in its container, collect, finalize."""
    import tempfile
    from .restart_02_test2_checks import account_quota_check
    from .restart_02_test2_launch import STATE_ROOT, execute_trial as default_execute
    from .restart_02_test_launch import CLI_PATH, CLI_SHA256

    execute_trial = execute_trial or default_execute
    prepared = {}

    def admit(run_id, assignment):
        directory = ledger.directory / run_id
        if directory.exists():
            raise PreTurnHold("The original run directory already exists. Reconcile before launching.")
        if file_hash(CLI_PATH) != CLI_SHA256:
            raise PreTurnHold("The fixed CLI of the test is missing or changed")
        if rules_digest() != manifest["network"]["rules"]["sha256"]:
            raise PreTurnHold("The filter rules differ from preregistration")
        prepared["slice"] = open_trial_slice(run_id)
        with tempfile.TemporaryDirectory(prefix="stage-check-", dir=Path.home() / ".cache") as temporary:
            try:
                stage_workspace(REPO / manifest["distribution_root"], assignment, Path(temporary) / "work", manifest)
            except ValueError as error:
                raise PreTurnHold(f"The trial's inputs could not be staged as registered: {error}") from error
        unpinned = sorted(loaded_modules() - {reference["path"] for reference in manifest["scaffold"]})
        if unpinned:
            raise PreTurnHold(f"The trial would run files the registration does not pin: {unpinned}")

    def execute(run_id, assignment, directory):
        prompt = trial_prompt(assignment["case_id"], assignment["arm"])
        checkpoint = {"generation": GENERATION, "stage": STAGE, "run_id": run_id, "assignment": assignment,
                      "registration_sha256": registration_sha, "prompt_sha256": digest(prompt.encode()),
                      "slice": prepared["slice"], "boot_id": boot_id(), "started_monotonic_seconds": time.monotonic()}
        publish(directory / "run-checkpoint.json", checkpoint)
        (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
        marker = directory / "turn-request.json"
        staged = {}

        def stage(workspace):
            staged.update(stage_workspace(REPO / manifest["distribution_root"], assignment, workspace, manifest))
            publish(directory / "inputs.json", staged)

        def mark_turn():
            publish(marker, {"generation": GENERATION, "stage": STAGE, "run_id": run_id, "requested_at_utc": utc_now()})

        try:
            result, _ = execute_trial(
                run_id=run_id, directory=directory, arm=assignment["arm"], prompt=prompt, stage=stage,
                image=manifest["images"][IMAGE_OF_ARM[assignment["arm"]]]["id"],
                proxy_image=manifest["images"]["proxy"]["id"], slice_name=prepared["slice"],
                quota_check=quota_check or account_quota_check(), on_turn_request=mark_turn, state_root=STATE_ROOT)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
            if not marker.is_file():
                raise PreTurnHold(f"launch_failure_before_turn: {type(error).__name__}: {error}") from error
            result = None
        if result is None:
            result = p3_run.read_optional(directory / RESULT) or interrupted_result(directory, "launch_failure")
            if not (directory / RESULT).is_file():
                publish(directory / RESULT, result)
        unpinned = sorted(loaded_modules() - {reference["path"] for reference in manifest["scaffold"]})
        if unpinned:
            publish(p3_run.observation_path(directory, "unpinned-modules"), {"files": unpinned})
        return finalize(run_id, assignment, directory, checkpoint, result)

    return backend.work_next(execute, before_claim=admit)


def needs_review(rows, manifest):
    """Terminal trials that are not an outcome as they stand, or whose network log needs reading, and that no
    amendment has decided yet."""
    decided = {item["run_id"] for key in ("void_runs", "reviewed_runs") for item in manifest.get(key, [])}
    pending = []
    for row in rows:
        if row["state"] == "finished" and row["run_id"] not in decided:
            result = json.loads(row["result_json"])
            reasons = ([] if is_outcome(result) else ["ending"]) + (["network"] if result.get("network_needs_review") else [])
            if reasons:
                pending.append({"run_id": row["run_id"], "assignment_id": row["assignment_id"], "reasons": reasons,
                                "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger")})
    return pending


def present(rows, manifest):
    assignments = {item["assignment_id"] for item in manifest["assignments"]}
    return [row for row in rows if row["assignment_id"] in assignments]


def advance(root, backend, ledger, manifest, sha):
    recover(root, backend, ledger)
    rows = present(reconcile(ledger, backend, manifest, STAGE, QuotaObservation("unknown")), manifest)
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
            run.update({key: result.get(key) for key in ("stop_reason", "stop_trigger", "submission_status", "conclusion",
                                                        "network_needs_review", "miri_installed", "miri_attempted",
                                                        "miri_ran_to_result", "bash_hook_missed")})
            run["metrics"] = {key: result["metrics"].get(key) for key in (
                "peak_memory_bytes", "trial_cpu_seconds", "elapsed_seconds", "active_elapsed_seconds",
                "provider_total_tokens", "total_cost_usd")}
        runs.append({key: assignment.get(key) for key in ("assignment_id", "target_id", "variant", "arm", "launch_rank",
                                                          "replaces_run_id")} | run)
    void = [item["run_id"] for item in manifest.get("void_runs", [])]
    terminal = [row for row in runs if row["state"] == "finished" and row["run_id"] not in void]
    return {"generation": GENERATION, "stage": STAGE, "planned": manifest["planned_trials"], "terminal": len(terminal),
            "states": dict(Counter(row["state"] for row in runs)),
            "stop_reasons": dict(Counter(row["stop_reason"] for row in terminal)),
            "submissions": dict(Counter(row["submission_status"] for row in terminal)),
            "void_runs": void, "needs_review": needs_review(rows, manifest),
            "withdrawn": [item["assignment_id"] for item in manifest.get("withdrawn_assignments", [])], "runs": runs}


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("plan", "register", "supersede", "collect", "work", "run"))
    parser.add_argument("--root", type=Path, default=ROOT)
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
    superseded(root)
    operator = operator_directory(root)
    with p3_run.control_lock(root, "controller"):
        if args.action == "register":
            checks = {name: getattr(args, name) for name in CHECK_KINDS}
            if any(path is None for path in checks.values()):
                parser.error("register requires " + ", ".join(f"--{name.replace('_', '-')}" for name in CHECK_KINDS))
            unfinished = (root / "registration.json").is_file() and not (root / "runs/ledger.sqlite3").is_file()
            if not unfinished:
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
                    result = overview(rows, manifest) | {"status": state, "reason": f"{type(error).__name__}: {error}"}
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
