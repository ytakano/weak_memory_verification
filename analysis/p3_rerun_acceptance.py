"""Independently inspect and receive evidence for the P3-rerun-01 public pilots."""

import argparse
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
from uuid import UUID

from runner.codex_launch import assess_quota
from runner.p3_inputs import RESULT_SCHEMA
from runner.p3_skill import method_documents, reference_catalog


ROOT = Path(__file__).resolve().parents[1]
GENERATION = "P3-rerun-01"
CONTROL = Path("runs/p3-rerun-01")
ADJUDICATION = Path("adjudication/p3-rerun-01")
REGISTRATION = Path("protocol/p3/rerun-01/preregistration.json")
PUBLIC = Path("protocol/p3/public-inputs.json")
PUBLIC_SHA = "c37817f0beb34b49be72b2639ec5454ce6e1567fa5001be7dd3e0f9762acd1f3"
ALLOCATION_SHA = {
    "P3a": "8e3310c00f24aaadff2619190a89ef25a24a3a992dedaaaa3182c1fb566796aa",
    "P3c": "2a0d4aebd673f7d9305b215c79c3ff21b804c66d84655cd37fa4a70957c020c4",
}
RUBRIC = {"path": "adjudication/p3/README.md",
          "sha256": "5106ff555894d601c8b5d8ec9cc247bd182b1d87dfe4ed5b7f11145eb4a7c633"}
PLAN = {"path": "plan.md", "sha256": "8ee4864a17c83fb9a08563fd7694921e59ff9a73c3bf6fd34ef33233418f36b8"}
STATUSES = {"accepted", "rejected", "missing", "not_applicable"}
CONCLUSIONS = set(RESULT_SCHEMA["analysis"]["conclusion"].split(" | "))
ASSIGNMENT_FIELDS = ("assignment_id", "stage", "phase", "method", "skill_condition", "component", "case_id",
                     "replicate", "preparation_assignment_id")
IDENTITY_FIELDS = ("phase", "method", "component", "replicate", "skill_condition")
OBS_FIELDS = {"observation_id", "run_ids", "mechanism", "observation", "applicability"}
HIDDEN_DETAIL = re.compile(r"\b(?:P1-[A-Z0-9]{4}|E[AB]\d{3})\b|benchmark/sealed|adjudication/(?:p3/|p4/)", re.I)
MEMORY = {"preparation": 16 * 1024**3, "analysis": 8 * 1024**3}
AMENDMENT_SHA = "8c1a8771cb983776dae64872d34edfb898f2951f9816ec564dfa11fb54176744"


class PreparationPending(RuntimeError):
    """A terminal preparation has no independent decision yet."""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def digest(data):
    return sha256(data).hexdigest()


def reject_constant(value):
    raise ValueError(f"non-JSON number: {value}")


def decode(data):
    return json.loads(data, parse_constant=reject_constant)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(root, relative):
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts and relative.parts, f"unsafe path: {relative}")
    path = root / relative
    require(path.resolve(strict=True) == path and path.is_file(), f"not a regular evidence path: {relative}")
    return path.read_bytes()


def reference(root, relative):
    return {"path": Path(relative).as_posix(), "sha256": digest(read(root, relative))}


def pinned(root, ref, *, under=None):
    require(set(ref) == {"path", "sha256"} and Path(ref["path"]).as_posix() == ref["path"], "invalid reference")
    if under is not None:
        require(Path(ref["path"]).is_relative_to(under), f"evidence is outside {under}: {ref['path']}")
    data = read(root, ref["path"])
    require(digest(data) == ref["sha256"], f"SHA-256 mismatch: {ref['path']}")
    return data


def publish(root, relative, value):
    """Publish once, including after interruption or an identical repeated request."""
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts, f"unsafe publication path: {relative}")
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    require(path.parent.resolve(strict=True) == path.parent, f"unsafe publication directory: {relative}")
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with NamedTemporaryFile(dir=path.parent) as pending:
        pending.write(data)
        pending.flush()
        os.fsync(pending.fileno())
        try:
            os.link(pending.name, path)
        except FileExistsError:
            require(read(root, relative) == data, f"refusing to replace a different published record: {relative}")
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return {"path": relative.as_posix(), "sha256": digest(data)}


def run_directory(run_id):
    require(isinstance(run_id, str) and str(UUID(run_id)) == run_id, "run ID must be a canonical UUID")
    return CONTROL / "runs" / run_id


def journal(data):
    # The emitter fsyncs each successful line. A torn final append has no receipt.
    return [decode(line) for line in data.split(b"\n")[:-1] if line]


def registered_assignments(root, stage):
    require(stage in ALLOCATION_SHA, "unknown public pilot stage")
    ref = {"path": f"protocol/p3/{stage}-assignments.json", "sha256": ALLOCATION_SHA[stage]}
    manifest = decode(pinned(root, ref))
    require(manifest["study_stage"] == stage and manifest["public_inputs_sha256"] == PUBLIC_SHA,
            "allocation and public-input manifest differ")
    rows = {row["assignment_id"]: row for row in manifest["assignments"]}
    require(len(rows) == 72 and Counter(row["phase"] for row in rows.values()) == {"preparation": 24, "analysis": 48},
            "public pilot allocations must contain 24 preparation and 48 analysis rows")
    return rows


def public_case(root, record):
    public = decode(pinned(root, {"path": PUBLIC.as_posix(), "sha256": PUBLIC_SHA}))
    stage = public["stages"][record["study_stage"]]
    component, = [item for item in stage["components"] if item["component"] == record["component"]]
    source, = [item for item in component["cases"] if item["case_id"] == record["case_id"]]
    baseline, = [item for item in component["cases"] if item["case_id"] == component["baseline_case_id"]]
    require(record["source_sha256"] == source["sha256"], "wrong public snapshot SHA-256")
    pinned(root, {key: source[key] for key in ("path", "sha256")}, under="benchmark/public/train-development")
    return source, baseline


def verify_public_delivery(root, assignment, record, distributed, source, baseline):
    registration_ref = reference(root, REGISTRATION)
    registration = decode(pinned(root, registration_ref))
    allowlist = decode(pinned(root, registration["allowlist"], under=CONTROL / "operator" / "distribution"))
    pin_values = {"preregistration_sha256": registration_ref["sha256"], "public_inputs_sha256": PUBLIC_SHA,
                  "assignment_sha256": ALLOCATION_SHA[assignment["stage"]], "allowlist_sha256": registration["allowlist"]["sha256"]}
    require(all(distributed[key] == value for key, value in pin_values.items()) and record["input_pins"] == pin_values
            and distributed["generation"] == GENERATION and distributed["assignment_id"] == assignment["assignment_id"],
            "distribution receipt does not bind this generation's public allowlist and assignment")
    fixed = {item["path"]: item["sha256"] for item in allowlist["common_references"] + allowlist["calibration_files"]
             + allowlist["methods"][assignment["method"]]["references"]}
    expected = {**fixed, "case.md": source["sha256"],
                "result-schema.json": allowlist["destinations"]["result_schema"]["sha256"]}
    if assignment["phase"] == "analysis" and baseline != source:
        expected["baseline.md"] = baseline["sha256"]
    if assignment["skill_condition"] == "S1":
        expected["skill/SKILL.md"] = record["skill"]["content_sha256"]
    files = distributed["files"]
    delivered = {item["path"]: item["sha256"] for item in files
                 if "derived_from_sha256" not in item and not item["path"].startswith("preparation/")}
    require(delivered == expected and len({item["path"] for item in files}) == len(files)
            and (assignment["phase"] == "analysis" or not any(item["path"].startswith("preparation/") for item in files)),
            "public pilot delivery differs from its per-method allowlist")
    converted = {item["path"]: item["derived_from_sha256"] for item in files if "derived_from_sha256" in item}
    require(converted == {f"{path}.txt": checksum for path, checksum in fixed.items() if path.endswith(".pdf")},
            "derived primary materials are missing or were not based on the registered PDFs")


def assets(root, directory, record, *, metadata_only=False):
    require(record["assets_manifest_file"] == "assets-manifest.json", "missing asset manifest")
    manifest_ref = reference(root, directory / "assets-manifest.json")
    require(manifest_ref["sha256"] == record["assets_manifest_sha256"], "asset manifest SHA-256 mismatch")
    manifest = decode(pinned(root, manifest_ref))
    require(manifest["stage"] == record["study_stage"] and all(
        manifest[key] == record[key] for key in ("generation", "run_id", "assignment_id")
    ), "asset manifest belongs to a different run")
    files = {}
    for item in manifest["files"]:
        name = item["path"]
        require(isinstance(name, str) and name == Path(name).name and name not in {"", ".", ".."}
                and name not in files, f"invalid or duplicate asset name: {name}")
        relative = directory / "assets" / name
        if metadata_only:
            path = root / relative
            require(path.resolve(strict=True) == path and path.is_file(), f"missing retained asset: {name}")
            ref = {"path": relative.as_posix(), "sha256": item["sha256"]}
        else:
            ref = reference(root, relative)
            require(ref["sha256"] == item["sha256"], f"asset SHA-256 mismatch: {name}")
        files[name] = ref
    return manifest_ref, files


def final_submission(root, directory, events, saved, outcome, *, metadata_only=False):
    current = None
    last_sequence = 0
    call_ids = set()
    for event in events:
        sequence = event["sequence"]
        operation = event["operation"]
        call_id = event["call_id"]
        require(type(sequence) is int and sequence > last_sequence and nonblank(call_id) and call_id not in call_ids
                and operation in {"submit", "retract"}, "invalid submission journal order or operation")
        last_sequence = sequence
        call_ids.add(call_id)
        current = event["current_submission"]
        if operation == "retract":
            require(current is None, "retraction left a current submission")
            continue
        name = f"submission-{sequence:04d}.txt"
        require(current["path"] == name, "invalid submission archive name")
        if not metadata_only:
            archived = reference(root, directory / "assets" / name)
            require(archived["sha256"] == current["sha256"], "submission journal SHA-256 mismatch")
    expected_path = f"assets/{current['path']}" if current else None
    expected_hash = current["sha256"] if current else None
    require(outcome.get("final_submission_file") == expected_path
            and outcome.get("final_submission_sha256") == expected_hash, "terminal submission disagrees with journal")
    if current is None:
        require(not saved, "terminal assets exist without a current submission")
        return None
    require(current["path"] in saved and saved[current["path"]]["sha256"] == expected_hash,
            "current submission is missing from the verified asset manifest")
    return saved[current["path"]]


def phase_payload(payload, phase):
    # The delivered result guide displays both phase objects under their names.
    if isinstance(payload, dict) and set(payload) == {phase}:
        return payload[phase]
    return payload


def outcome_schema(payload, phase):
    payload = phase_payload(payload, phase)
    if not isinstance(payload, dict) or not RESULT_SCHEMA[phase].keys() <= payload.keys():
        return False
    model = payload["model_asset_id"]
    if model is not None and not nonblank(model):
        return False
    if phase == "preparation":
        return nonblank(payload["summary"])
    return (payload["conclusion"] in sorted(CONCLUSIONS) and payload["evidence_kind"] in
            ("static", "verifier", "combined", "none") and nonblank(payload["property"])
            and isinstance(payload["bounds"], dict) and isinstance(payload["assumptions"], list)
            and isinstance(payload["evidence"], (str, list)) and isinstance(payload["limitations"], str))


def db_rows(root, relative, query):
    db = root / relative
    require(db.resolve(strict=True) == db and db.is_file(), f"invalid database path: {relative}")
    with closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(query)]


def controller_rows(root):
    runs = db_rows(root, CONTROL / "runs" / "ledger.sqlite3", "SELECT * FROM runs")
    jobs = db_rows(root, CONTROL / "jobs.sqlite3", "SELECT * FROM jobs")
    return {row["assignment_id"]: row for row in runs}, {row["run_id"]: row for row in jobs}


def verify_job(run_id, assignment, job, ledger=None):
    require(job["run_id"] == run_id and job["state"] == "finished" and job["starts"] == 1,
            f"worker has no single terminal trial for {run_id}")
    queued = decode(job["assignment_json"])
    require(queued.get("generation") == GENERATION and all(queued.get(key) == assignment[key]
            for key in ASSIGNMENT_FIELDS), f"worker assignment mismatch for {run_id}")
    result = decode(job["result_json"])
    if ledger is not None:
        require(ledger["run_id"] == run_id and ledger["state"] == "finished"
                and decode(ledger["assignment_json"]) == queued and decode(ledger["result_json"]) == result,
                f"controller and worker disagree for {run_id}")
    return result


def inspect_run(root, run_id, assignment, envelope, *, metadata_only=False):
    directory = run_directory(run_id)
    record_ref = reference(root, directory / "record.json")
    require(record_ref["sha256"] == envelope["record_sha256"], f"wrong terminal record SHA-256: {run_id}")
    record = decode(pinned(root, record_ref))
    stage = assignment["stage"]
    require(record["generation"] == GENERATION and record["run_id"] == run_id and record["study_stage"] == stage
            and record["run_state"] == "finished" and all(record.get(key) == assignment[key]
            for key in ASSIGNMENT_FIELDS), f"terminal record identity mismatch: {run_id}")
    outcome = record["result"]
    require(nonblank(outcome["stop_reason"]) and envelope["stop_reason"] == outcome["stop_reason"],
            f"terminal stop reason mismatch: {run_id}")
    source, baseline = public_case(root, record)
    assets_ref, saved = assets(root, directory, record, metadata_only=metadata_only)
    require(envelope["assets"] == [{"path": name, "sha256": ref["sha256"]} for name, ref in saved.items()],
            f"terminal assets disagree with their manifest: {run_id}")
    bindings = {"record": record_ref, "assets": assets_ref}
    for name in ("submissions.jsonl", "operations.jsonl", "usage.raw.jsonl", "provider-events.raw.jsonl",
                 "resources.json", "codex-result.json", "quota-before-turn.json", "turn-request.json", "session.json"):
        if (root / directory / name).exists():
            bindings[name] = reference(root, directory / name)
    history = bindings.get("submissions.jsonl")
    require(history or not record.get("agent", {}).get("turn_id"), "a started trial lacks a submission journal")
    final = final_submission(root, directory, journal(pinned(root, history)) if history else [], saved, outcome,
                             metadata_only=metadata_only)
    require(envelope.get("final_submission_file") == outcome.get("final_submission_file"),
            "worker and terminal record differ on the final submission")
    if record.get("distribution_file") is not None:
        require(record["distribution_file"] == "inputs.json", "invalid distribution receipt path")
        delivery = reference(root, directory / "inputs.json")
        require(delivery["sha256"] == record["distribution_sha256"], "distribution receipt SHA-256 mismatch")
        distributed = decode(pinned(root, delivery))
        files = {row["path"]: row["sha256"] for row in distributed["files"]}
        require(len(files) == len(distributed["files"]) and files.get("case.md") == source["sha256"]
                and distributed["case_id"] == assignment["case_id"] and distributed["baseline_sha256"] == baseline["sha256"],
                "distribution receipt does not describe the selected public case")
        verify_public_delivery(root, assignment, record, distributed, source, baseline)
        bindings["distribution"] = delivery
    else:
        require(final is None and not record.get("agent", {}).get("turn_id"), "a started trial lacks a distribution receipt")
    if final and not metadata_only:
        try:
            schema_ok = outcome_schema(decode(pinned(root, final)), assignment["phase"])
        except (TypeError, ValueError, UnicodeError):
            schema_ok = False
    else:
        schema_ok = None
    verify_measurements(root, directory, record, envelope, bindings, metadata_only=metadata_only)
    return {"record": record, "record_ref": record_ref, "bindings": bindings, "files": saved,
            "final_submission": final, "schema_ok": schema_ok, "metadata_only": metadata_only}


def verify_measurements(root, directory, record, envelope, bindings, *, metadata_only=False):
    usage = record["usage"]
    require(usage == envelope["usage"] and "resources.json" in bindings, "terminal usage or resource record missing")
    phase = record["phase"]
    required_limits = {"token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
                       "memory_bytes": MEMORY[phase], "swap_limit_bytes": 0}
    resources = decode(pinned(root, bindings["resources.json"]))
    require(resources["limits"] == record["effective_limits"] == required_limits
            and record["stopping_amendment_sha256"] == AMENDMENT_SHA, "wrong effective stopping policy")
    require(usage["token_limit"] is None and usage["observed_token_overrun"] is None
            and record["result"]["stop_reason"] != "BUDGET_EXHAUSTED", "a disabled ceiling was reported as active")
    for key in ("elapsed_seconds", "trial_cpu_seconds", "tool_cpu_seconds", "peak_memory_bytes", "last_observed_tokens",
                "total_tokens"):
        value = usage[key]
        require(value is None or (type(value) in (int, float) and math.isfinite(value) and value >= 0),
                f"invalid measured value for {key}")
    require(usage["total_tokens"] is not None or nonblank(usage["total_missing_reason"]), "official usage missing reason")
    require(usage["last_observed_tokens"] is not None or nonblank(usage["last_observed_missing_reason"]),
            "final observation missing reason")
    require((usage.get("tool_cpu_coverage") or (usage["tool_cpu_seconds"] is None
             and nonblank(usage["tool_cpu_missing_reason"]))) and nonblank(resources["sample_coverage"])
            and nonblank(resources["elapsed_coverage"]), "missing resource measurement coverage")
    require(all(resources[key] == usage[key] for key in (
        "elapsed_seconds", "trial_cpu_seconds", "peak_memory_bytes", "memory_event_deltas",
    )), "resource and usage records disagree")
    before = resources["before"] or {}
    sample = resources["sample"] or {}
    if before:
        require(resources["effective_memory_limit_bytes"] == MEMORY[phase]
                and resources["effective_swap_limit_bytes"] == 0, "cgroup effective limits differ")
    if before and sample:
        baseline = before["memory_events"]
        events = {key: value - baseline[key] for key, value in sample["memory_events"].items() if key in baseline}
        elapsed_cpu = (sample["cpu_usage_usec"] - before["cpu_usage_usec"]) / 1_000_000
        require(all(delta >= 0 for delta in events.values()) and resources["memory_event_deltas"] == (events or None)
                and resources["trial_cpu_seconds"] == elapsed_cpu, "trial CPU or memory deltas differ from cgroup samples")
    require(resources["last_observed_peak_memory_bytes"] == usage["last_observed_peak_memory_bytes"]
            == sample.get("peak_memory_bytes"), "trial peak observation differs from its cgroup sample")
    if resources["after_exit"] is not None:
        require(usage["peak_memory_bytes"] == sample.get("peak_memory_bytes"), "wrong final cgroup peak")
    else:
        require(usage["peak_memory_bytes"] is None and nonblank(resources["peak_missing_reason"]),
                "unfinished peak was presented as final or has no missingness reason")
    if usage["provider_raw_records"] is not None:
        require(usage["provider_raw_records"] == "usage.raw.jsonl" and "usage.raw.jsonl" in bindings,
                "raw provider usage record missing")
    if record.get("agent", {}).get("turn_id"):
        require({"provider-events.raw.jsonl", "operations.jsonl", "usage.raw.jsonl"} <= bindings.keys(),
                "a started turn has missing raw records")
        agent = record["agent"]
        require((agent["cli_version"], agent["model_id"], agent["auth_mode"], agent["model_provider"],
                 agent["settings"]["model_reasoning_effort"], agent["concurrency_limit"]) ==
                ("0.174.0", "gpt-6.2-sol", "chatgpt", "openai", "high", 1), "started trial agent settings differ")
    if "turn-request.json" in bindings:
        request = decode(pinned(root, bindings["turn-request.json"]))
        quota = decode(pinned(root, bindings["quota-before-turn.json"]))
        identity = decode(pinned(root, bindings["session.json"]))
        observed = assess_quota(quota, now=datetime.fromisoformat(request["requested_at_utc"]), minimum_remaining=20)
        require(request["generation"] == GENERATION and request["run_id"] == record["run_id"]
                and request["assignment_id"] == record["assignment_id"] and identity["workspace_match_status"] == "matched"
                and identity["plan_type"] == quota["rate_limits"]["codex"]["planType"] == "pro"
                and observed.status == quota["status"] == "available" and quota["minimum_remaining_percent"] == 20,
                "turn admission lacks matching Pro workspace or fresh official quota evidence")
    for item in record["verification"]["invocations"]:
        if not metadata_only:
            archived = {"path": (directory / item["input_file"]).as_posix(), "sha256": item["input_sha256"]}
            pinned(root, archived, under=directory / "verification-inputs")
            if item["evidence_file"] is not None:
                file = {"path": (directory / item["evidence_file"]).as_posix(), "sha256": item["evidence_sha256"]}
                pinned(root, file, under=directory)
        coverage = item["memory_peak_coverage"]
        require(coverage in {"complete", "last_sample", "missing"}
                and (item["memory_peak_bytes"] is not None) == (coverage == "complete")
                and (coverage == "complete" or nonblank(item["peak_missing_reason"]))
                and (item["last_observed_peak_memory_bytes"] is None) == (coverage == "missing"),
                "invalid verifier peak coverage")


def evidence_file(root, inspection, ref):
    record = inspection["record"]
    relative = Path(ref["path"])
    if inspection.get("metadata_only") and relative.is_relative_to(run_directory(record["run_id"])):
        require(ref in inspection["files"].values() or ref in inspection["bindings"].values(),
                "metadata-only review cites bytes outside the declared receipt")
        return None
    case_id = record["case_id"]
    source, baseline = public_case(root, record)
    allowed = {Path(source["path"]), Path(baseline["path"]), Path(f"adjudication/public-proofs/{case_id}.md"),
               Path("adjudication/public-proofs/semantics.md"), Path("adjudication/oracle/public-results.json"),
               Path(RUBRIC["path"]), Path(PLAN["path"])}
    if record["phase"] == "preparation":
        public = decode(pinned(root, {"path": PUBLIC.as_posix(), "sha256": PUBLIC_SHA}))
        component, = [row for row in public["stages"][record["study_stage"]]["components"]
                      if row["component"] == record["component"]]
        allowed.update(Path(item["path"]) for item in component["cases"] if item["sha256"] == ref["sha256"])
    local = (run_directory(record["run_id"]), ADJUDICATION / "evidence" / record["run_id"])
    require(relative in allowed or any(relative.is_relative_to(path) for path in local)
            or relative.is_relative_to("references/preflight") or relative.is_relative_to("benchmark/public/memory-model"),
            f"evidence is outside the public pilot review scope: {relative}")
    return pinned(root, ref)


def validate_review(root, inspection, review):
    record = inspection["record"]
    phase = record["phase"]
    status = review["artifact_status"]
    require(not inspection.get("metadata_only") or status in {"rejected", "missing"},
            "metadata-only review cannot authorize acceptance")
    require(status in STATUSES and nonblank(review["judge"]) and nonblank(review["graded_at"])
            and nonblank(review["reason"]), "independent judge, UTC date and rationale are required")
    require(datetime.fromisoformat(review["graded_at"]).utcoffset() == UTC.utcoffset(None), "grading time must be UTC")
    require((status == "missing") == (inspection["final_submission"] is None),
            "missing status requires a verified empty or withdrawn submission")
    if status == "accepted":
        require(inspection["schema_ok"], "accepted submission must match the fixed phase result schema")
    checked = review["evidence"]
    require(isinstance(checked, list) and checked, "independent evidence is required")
    for item in checked:
        require(nonblank(item["kind"]) and nonblank(item["reason"]) and type(item["accepted"]) is bool
                and isinstance(item["files"], list) and item["files"], "incomplete independent evidence item")
        for ref in item["files"]:
            evidence_file(root, inspection, ref)
    accepted_files = review["accepted_files"]
    require(isinstance(accepted_files, list), "accepted files must be a list")
    reusable = phase == "preparation" and status == "accepted"
    require(bool(accepted_files) == reusable and review["reusable"] is reusable, "grade and asset reuse disagree")
    if reusable:
        require(len({item["path"] for item in accepted_files}) == len(accepted_files)
                and all(ref in inspection["files"].values() for ref in accepted_files),
                "reusable files must belong to this run's verified final asset manifest")
        if record["method"] == "A0":
            require(inspection["final_submission"] in accepted_files, "A0 reuse requires the reviewed static memo")
        else:
            validate_runnable_asset(root, inspection, accepted_files, own_model=True)
    conclusion = review["conclusion"]
    evaluation = review.get("evaluation")
    if phase == "analysis" and inspection["schema_ok"]:
        payload = phase_payload(decode(pinned(root, inspection["final_submission"])), phase)
        require(conclusion in CONCLUSIONS and conclusion == payload["conclusion"],
                "graded conclusion differs from the final submission")
    else:
        require(conclusion is None, "no conclusion can be recovered from this submission")
    if phase == "analysis":
        require(isinstance(evaluation, dict) and all(type(evaluation[key]) is bool for key in (
            "target_counterexample_confirmed", "in_scope_safety_confirmed",
        )), "analysis grade requires independent target and safety outcomes")
        require(not evaluation["target_counterexample_confirmed"] or (inspection["final_submission"] is not None
                and any(item["accepted"] for item in checked)), "confirmed target counterexample lacks a submitted witness")
        require(not evaluation["in_scope_safety_confirmed"] or (conclusion == "NO_VIOLATION_IN_STATED_SCOPE"
                and any(item["accepted"] for item in checked)), "confirmed in-scope safety requires a supported safety claim")
        findings = evaluation["findings"]
        require(isinstance(findings, list) and all(nonblank(item["root_cause"]) and type(item["confirmed"]) is bool
                and type(item["target_property"]) is bool for item in findings)
                and len({item["root_cause"] for item in findings}) == len(findings), "invalid or duplicate root-cause finding")
        require(any(item["confirmed"] and item["target_property"] for item in findings)
                == evaluation["target_counterexample_confirmed"], "target finding count disagrees with grade")
        require(not inspection.get("metadata_only") or not findings, "metadata-only review cannot grade findings")
    else:
        require(evaluation is None, "preparation grades cannot have analysis outcomes")


def validate_runnable_asset(root, inspection, accepted_files, *, own_model=False):
    record = inspection["record"]
    run_id = record["run_id"]
    final = phase_payload(decode(pinned(root, inspection["final_submission"])), record["phase"])
    payload_id = final["model_asset_id"]
    require(nonblank(payload_id), "runnable asset is not linked to the final submission")
    matched = []
    for ref in record["verification"]["calls"]:
        call_path = run_directory(run_id) / ref["path"]
        call = decode(pinned(root, {"path": call_path.as_posix(), "sha256": ref["sha256"]}, under=run_directory(run_id)))
        if call.get("model_asset_id") == payload_id:
            matched.append(call)
    require(len(matched) == 1 and matched[0]["parent_run_id"] == run_id, "runnable asset lacks unique verifier provenance")
    if own_model:
        hashes = {Path(item["path"]).name: item["sha256"] for item in accepted_files}
        expected = matched[0]["model_asset_files"]
        require(expected and all(hashes.get(f"model-{name}") == value for name, value in expected.items()),
                "reusable verifier package is incomplete")


def grade_payload(root, inspection, review):
    pinned(root, RUBRIC)
    pinned(root, PLAN)
    validate_review(root, inspection, review)
    record = inspection["record"]
    return {**review, "schema_version": 1, "generation": GENERATION, "study_stage": record["study_stage"],
            "assignment_id": record["assignment_id"], "run_id": record["run_id"],
            **{key: record[key] for key in IDENTITY_FIELDS}, "case_id": record["case_id"],
            "source_sha256": record["source_sha256"], "record_sha256": inspection["record_ref"]["sha256"],
            "final_submission": inspection["final_submission"], "bindings": inspection["bindings"],
            "rubric_sha256": RUBRIC["sha256"]}


def load_grade(root, inspection):
    record = inspection["record"]
    path = ADJUDICATION / record["study_stage"] / f"{record['run_id']}.json"
    ref = reference(root, path)
    grade = decode(pinned(root, ref))
    require(grade_payload(root, inspection, grade) == grade, f"independent grade does not match its evidence: {path}")
    return grade, ref


def load_preparation_handoff(root, assignment, preparation_run_id, *, adjudication_root=None):
    """Return evaluator-accepted bytes for this analysis's designated preparation only."""
    root = root.resolve()
    stage = assignment["stage"]
    require(assignment.get("generation") == GENERATION and assignment["phase"] == "analysis" and stage in ALLOCATION_SHA,
            "preparation handoff requires a new-generation analysis assignment")
    directory = run_directory(preparation_run_id)
    record_ref = reference(root, directory / "record.json")
    record = decode(pinned(root, record_ref))
    match = {"generation": GENERATION, "study_stage": stage, "assignment_id": assignment["preparation_assignment_id"],
             "run_id": preparation_run_id, "phase": "preparation",
             **{key: assignment[key] for key in IDENTITY_FIELDS if key != "phase"}}
    require(all(record.get(key) == value for key, value in match.items()) and record["run_state"] == "finished",
            "designated preparation identity mismatch")
    reviews = (adjudication_root or (root / ADJUDICATION)).resolve()
    require(reviews.is_relative_to(root), "preparation grade is outside the workspace")
    path = reviews.relative_to(root) / stage / f"{preparation_run_id}.json"
    try:
        grade = decode(read(root, path))
    except FileNotFoundError as error:
        raise PreparationPending(f"independent preparation decision is pending: {preparation_run_id}") from error
    require(all(grade.get(key) == value for key, value in match.items()) and grade["schema_version"] == 1
            and grade["record_sha256"] == record_ref["sha256"] and grade["rubric_sha256"] == RUBRIC["sha256"]
            and nonblank(grade["judge"]) and nonblank(grade["graded_at"]), "preparation grade does not match the original run")
    status = grade["artifact_status"]
    reusable = status == "accepted"
    _, saved = assets(root, directory, record, metadata_only=not reusable)
    refs = grade["accepted_files"]
    require(status in STATUSES and grade["reusable"] is reusable and bool(refs) == reusable
            and len({item["path"] for item in refs}) == len(refs) and all(ref in saved.values() for ref in refs),
            "preparation reusable files are inconsistent with the independent decision")
    files = {Path(ref["path"]).name: pinned(root, ref, under=directory / "assets") for ref in refs}
    metadata = {"record_sha256": record_ref["sha256"], "assignment_id": match["assignment_id"],
                "run_id": preparation_run_id, "stop_reason": record["result"]["stop_reason"],
                "files": [{"path": name, "sha256": digest(contents)} for name, contents in files.items()]}
    return metadata, files


def read_trial_grade(root, run_id, assignment, job, ledger=None):
    grade_path = ADJUDICATION / assignment["stage"] / f"{run_id}.json"
    stored = decode(read(root, grade_path))
    metadata_only = (stored.get("inspection_scope") == "declared_metadata_only"
                     or (assignment["phase"] == "preparation" and stored["artifact_status"] == "rejected"))
    inspected = inspect_run(root, run_id, assignment, verify_job(run_id, assignment, job, ledger), metadata_only=metadata_only)
    grade, grade_ref = load_grade(root, inspected)
    return inspected, grade, grade_ref


def retry_chain(root, run_id, assignment, jobs, retries):
    preceding = []
    seen = {run_id}
    while run_id in retries:
        link = retries[run_id]
        old_id = link["old_run_id"]
        require(old_id not in seen and link["assignment_id"] == assignment["assignment_id"], "invalid retry lineage")
        old, grade, grade_ref = read_trial_grade(root, old_id, assignment, jobs[old_id], decode(link["original_ledger_row_json"]))
        approval_bytes = link["approval_json"].encode()
        approval = decode(approval_bytes)
        require(digest(approval_bytes) == link["approval_sha256"] and approval["run_id"] == old_id
                and approval["generation"] == GENERATION and approval["study_stage"] == assignment["stage"]
                and approval["assignment_id"] == assignment["assignment_id"]
                and approval["record_sha256"] == old["record_ref"]["sha256"]
                and old["record"]["result"]["stop_reason"] == "INFRASTRUCTURE_ERROR" and old["final_submission"] is None
                and grade["artifact_status"] == "missing" and approval["verified_infrastructure_interruption"] is True
                and approval["prevented_interpretable_run"] is True and approval["valid_submission"] is False
                and nonblank(approval["reason"]) and approval["evidence"], "retry did not satisfy the preregistered rule")
        for ref in approval["evidence"]:
            path = Path(ref["path"])
            require(not path.is_absolute() and ".." not in path.parts, "unsafe retry evidence path")
            pinned(root, {"path": (run_directory(old_id) / path).as_posix(), "sha256": ref["sha256"]},
                   under=run_directory(old_id))
        original_link = retries.get(old_id)
        require(old["record"].get("retry_of_run_id") == (original_link["old_run_id"] if original_link else None),
                f"original retry record linkage disagrees: {old_id}")
        preceding.append({"run_id": old_id, "record": old["record_ref"], "grade": grade_ref,
                          "approval_sha256": link["approval_sha256"], "superseded_by": run_id})
        run_id = old_id
        seen.add(old_id)
    return list(reversed(preceding))


def verify_skill_read(root, checked, release):
    record = checked["record"]
    skill = record["skill"]
    operation_ref = checked["bindings"].get("operations.jsonl")
    operations = journal(pinned(root, operation_ref)) if operation_ref else []
    delivery_ref = checked["bindings"].get("distribution")
    distribution = decode(pinned(root, delivery_ref)) if delivery_ref else {}
    reads = [item["skill_read"] for item in operations if "skill_read" in item]
    if record["skill_condition"] == "S0":
        require(not reads and not distribution.get("skill") and skill["read_status"] == "absent"
                and skill["activation_mode"] == "absent" and not skill.get("version") and not skill.get("content_sha256")
                and not any(item["path"].startswith("skill/") for item in distribution.get("files", [])),
                "the evaluated skill is visible to S0")
        return "absent"
    if not distribution:
        require(not reads and skill["read_status"] == "not_read", "S1 read evidence exists without distribution")
        return "not_read"
    entry = release["methods"][record["method"]]
    expected_refs = {item["path"]: item["sha256"] for item in entry["references"]}
    require(skill["activation_mode"] == "explicit" and skill["version"] == entry["version"]
            and skill["content_sha256"] == entry["sha256"] and skill["reference_hashes"] == expected_refs
            and [item["sha256"] for item in distribution["files"] if item["path"] == "skill/SKILL.md"] == [entry["sha256"]],
            "distributed S1 version does not match the accepted release")
    actual = reads[0] if reads else {}
    matching = actual.get("sha256") == entry["sha256"]
    status = "matched" if matching else "mismatch" if reads else "not_read"
    require(skill["read_status"] == status and skill["read_sha256"] == actual.get("sha256")
            and skill["read_first"] is (matching and operations[0]["operation"] == "read_skill"), "S1 read log disagrees")
    if matching:
        require(nonblank(skill["loaded_at"]) and skill["loaded_at"] == actual["read_at"]
                and skill["read_tokens"] == actual.get("token_count")
                and skill["estimated_read_tokens"] == actual.get("estimated_token_count")
                and skill["read_token_method"] == actual.get("token_count_method"), "incomplete S1 read evidence")
    return "matched_late" if matching and not skill["read_first"] else status


def audit_stage(root, stage):
    root = root.resolve()
    expected = registered_assignments(root, stage)
    registration_ref = reference(root, REGISTRATION)
    registration = decode(pinned(root, registration_ref))
    require(registration["generation"] == GENERATION and registration["allocation"][stage]["manifest"]["sha256"]
            == ALLOCATION_SHA[stage] and registration["fixed"][RUBRIC["path"]] == RUBRIC["sha256"],
            "new preregistration does not bind the allocation and rubric")
    ledger, jobs = controller_rows(root)
    relevant = {key: value for key, value in ledger.items() if value["stage"] == stage}
    require(set(relevant) == set(expected), f"{stage} has {len(set(expected) - set(relevant))} unreserved allocations")
    all_links = db_rows(root, CONTROL / "runs" / "ledger.sqlite3", "SELECT * FROM p3_rerun_retries")
    retries = {row["new_run_id"]: row for row in all_links if row["assignment_id"] in expected}
    release = load_skill_release(root, "v1", "released_for_P3c") if stage == "P3c" else None
    output = {}
    inspected = {}
    accounted = set()
    for rank, (assignment_id, assignment) in enumerate(expected.items(), 1):
        row = relevant[assignment_id]
        run_id = row["run_id"]
        require(run_id in jobs, f"no worker record for {assignment_id}")
        require(decode(row["assignment_json"])["launch_rank"] == rank, f"changed launch rank for {assignment_id}")
        checked, grade, grade_ref = read_trial_grade(root, run_id, assignment, jobs[run_id], row)
        record = checked["record"]
        lineage = retry_chain(root, run_id, assignment, jobs, retries)
        require(record.get("retry_of_run_id") == (lineage[-1]["run_id"] if lineage else None),
                f"primary retry record linkage disagrees: {run_id}")
        require(not (accounted & {run_id, *(item["run_id"] for item in lineage)}), "one run was recorded twice")
        accounted.update({run_id, *(item["run_id"] for item in lineage)})
        inspected[assignment_id] = checked
        output[assignment_id] = {
            "run_id": run_id, "phase": record["phase"], "record": checked["record_ref"], "grade": grade_ref,
            "attempts": lineage, "artifact_status": grade["artifact_status"],
            "inspection_scope": grade.get("inspection_scope", "content_review"),
            "stop_reason": record["result"]["stop_reason"], "skill_read_status": verify_skill_read(root, checked, release),
            "observed_tokens": record["usage"]["last_observed_tokens"], "total_tokens": record["usage"]["total_tokens"],
        }
    require(accounted == {run_id for run_id, job in jobs.items() if decode(job["assignment_json"]).get("stage") == stage},
            f"unaccounted worker trial in {stage}")
    require(set(retries) <= accounted, f"unaccounted retry link in {stage}")
    for assignment_id, assignment in expected.items():
        prep_id = assignment["preparation_assignment_id"]
        if prep_id is None:
            continue
        checked = inspected[assignment_id]
        record = checked["record"]
        expected_run = output[prep_id]["run_id"]
        require(record["preparation_trial_id"] == expected_run, f"wrong preparation lineage for {assignment_id}")
        if "distribution" in checked["bindings"]:
            _, reusable_files = load_preparation_handoff(root, {**assignment, "generation": GENERATION}, expected_run)
            delivery = decode(pinned(root, checked["bindings"]["distribution"]))
            distributed = {item["path"]: item["sha256"] for item in delivery["files"] if item["path"].startswith("preparation/")}
            require(distributed == {f"preparation/{name}": digest(data) for name, data in reusable_files.items()},
                    f"preparation files differ from the accepted handoff for {assignment_id}")
    phase_summary = {}
    for phase in MEMORY:
        assigned = [item for item in output.values() if item["phase"] == phase]
        phase_summary[phase] = {"assigned": len(assigned), "grades": dict(Counter(row["artifact_status"] for row in assigned)),
                                "inspection_scope": dict(Counter(row["inspection_scope"] for row in assigned)),
                                "stops": dict(Counter(row["stop_reason"] for row in assigned)),
                                "skill_reads": dict(Counter(row["skill_read_status"] for row in assigned)),
                                "observed_tokens_missing": sum(row["observed_tokens"] is None for row in assigned),
                                "official_totals_missing": sum(row["total_tokens"] is None for row in assigned)}
    return {"schema_version": 1, "generation": GENERATION, "study_stage": stage, "status": "independently_accepted",
            "registration": registration_ref, "assignment_sha256": ALLOCATION_SHA[stage], "rubric": RUBRIC,
            "phase_summary": phase_summary, "records": output}


def publish_stage_audit(root, stage):
    return publish(root.resolve(), ADJUDICATION / f"{stage}-audit.json", audit_stage(root, stage))


def require_stage_audit(root, stage):
    root = root.resolve()
    ref = reference(root, ADJUDICATION / f"{stage}-audit.json")
    stored = decode(pinned(root, ref))
    require(stored == audit_stage(root, stage), f"published {stage} audit differs from terminal evidence")
    return ref, stored


def public_observations(root, approval, stage="P3a"):
    audit_ref, audit = require_stage_audit(root, stage)
    require(nonblank(approval["approved_by"]) and nonblank(approval["approved_at"]) and approval["observations"],
            "public observations need evaluator approval and at least one observation")
    refs = {row["run_id"]: row["grade"] for row in audit["records"].values()}
    cited = {}
    seen = set()
    for row in approval["observations"]:
        require(set(row) == OBS_FIELDS and all(nonblank(row[key]) and not HIDDEN_DETAIL.search(row[key])
                for key in OBS_FIELDS - {"run_ids"}) and isinstance(row["run_ids"], list) and row["run_ids"]
                and len(set(row["run_ids"])) == len(row["run_ids"]) and set(row["run_ids"]) <= refs.keys(),
                f"public observation must be sanitized and tied to independently graded new {stage} runs")
        require(row["observation_id"] not in seen, "duplicate public observation ID")
        seen.add(row["observation_id"])
        for run_id in row["run_ids"]:
            cited[run_id] = refs[run_id]
    status = "approved_for_skill_authoring" if stage == "P3a" else "approved_for_skill_revision"
    return {"schema_version": 1, "generation": GENERATION, "study_stage": stage, "status": status,
            "approved_by": approval["approved_by"], "approved_at": approval["approved_at"], "stage_audit": audit_ref,
            "observations": approval["observations"], "evaluator_grade_refs": cited}


def load_public_observations(root, stage):
    path = ADJUDICATION / f"{stage}-public-observations.json"
    ref = reference(root, path)
    stored = decode(pinned(root, ref))
    require(stored == public_observations(root, stored, stage), f"public observations broke their {stage} evidence binding")
    return ref, stored


def collect_skill_run(root, phase, artifact):
    directory = CONTROL / "P3b" / phase
    record_ref = reference(root, directory / "record.json")
    record = decode(pinned(root, record_ref))
    input_ref = reference(root, directory / "inputs.json")
    artifact_ref = reference(root, directory / artifact)
    hash_field = "candidate_sha256" if artifact == "candidate.json" else "verdict_sha256"
    require(record["generation"] == GENERATION and record["study_stage"] == "P3b" and record["phase"] == phase
            and record["run_state"] == "finished" and record["role"] == phase
            and record["inputs_sha256"] == input_ref["sha256"] and record[hash_field] == artifact_ref["sha256"]
            and record["final_submission_file"]["sha256"] == artifact_ref["sha256"], "P3b run identity, inputs or final bytes differ")
    pinned(root, record["final_submission_file"], under=directory / "attempts")
    run_directory(record["run_id"])
    usage = record["usage"]
    require(all(record["limits"][key] is None for key in ("token_limit", "elapsed_seconds", "tool_cpu_seconds"))
            and usage.get("token_limit") is None and record["stop_reason"] == "REVIEW_COMPLETED",
            "P3b did not complete its measured work with the registered ceilings disabled")
    require("last_observed_tokens" in usage and "total_tokens" in usage
            and (usage["total_tokens"] is not None or nonblank(usage["total_missing_reason"])), "P3b usage not recorded")
    return record, {"record": record_ref, "inputs": input_ref, "artifact": artifact_ref}


def skill_review(root, version, reviewer, reviewed_at):
    """Bind an edit-free assessment to exact authoring bytes and the public source receipts."""
    require(version in {"v1", "v2"} and nonblank(reviewer) and nonblank(reviewed_at), "invalid P3b review identity")
    require(datetime.fromisoformat(reviewed_at).utcoffset() == UTC.utcoffset(None), "skill review time must be UTC")
    obs_ref, observations = load_public_observations(root, "P3a")
    observation_ids = {row["observation_id"] for row in observations["observations"]}
    sources = {"P3a": obs_ref}
    rows = {"S0": observations["observations"]}
    if version == "v2":
        revision_ref, revision_observations = load_public_observations(root, "P3c")
        revision_ids = {row["observation_id"] for row in revision_observations["observations"]}
        require(not observation_ids & revision_ids, "S0 and S1 observation IDs must be distinct")
        observation_ids |= revision_ids
        sources["P3c"] = revision_ref
        rows["S1"] = revision_observations["observations"]
    phase = "draft" if version == "v1" else "revision"
    review_phase = "review" if version == "v1" else "revision-review"
    author, authored = collect_skill_run(root, phase, "candidate.json")
    assessor, assessed = collect_skill_run(root, review_phase, "verdict.json")
    require(author["run_id"] != assessor["run_id"], "skill author and assessor must use separate runs")
    author_thread = author.get("thread_id") or author.get("agent", {}).get("thread_id")
    assessor_thread = assessor.get("thread_id") or assessor.get("agent", {}).get("thread_id")
    require(nonblank(author_thread) and nonblank(assessor_thread) and author_thread != assessor_thread,
            "skill author and assessor need distinct recorded fresh threads")
    candidate = decode(pinned(root, authored["artifact"]))
    verdict = decode(pinned(root, assessed["artifact"]))
    require(verdict["candidate_sha256"] == authored["artifact"]["sha256"]
            and verdict["verdict"] in {"accepted", "rejected"} and isinstance(verdict["findings"], list)
            and verdict["findings"] and all(nonblank(item) for item in verdict["findings"]), "invalid independent P3b verdict")
    catalogs = reference_catalog(decode(pinned(root, {"path": PUBLIC.as_posix(), "sha256": PUBLIC_SHA})))
    expected_hashes = {path: checksum for catalog in catalogs.values() for path, checksum in catalog.items()}
    expected_hashes.update({f"observations/{condition}.json": digest(
        (json.dumps(items, ensure_ascii=False, indent=2) + "\n").encode()) for condition, items in rows.items()})
    for record, receipt, is_review in ((author, authored, False), (assessor, assessed, True)):
        files = decode(pinned(root, receipt["inputs"]))["files"]
        expected = {**expected_hashes}
        if is_review:
            expected["candidate.json"] = authored["artifact"]["sha256"]
        elif version == "v2":
            expected["candidate.json"] = reference(root, CONTROL / "P3b" / "draft" / "candidate.json")["sha256"]
        require(record["version"] == version and record["subject_sha256"] == expected.get("candidate.json")
                and record["s0_observations_sha256"] == obs_ref["sha256"]
                and record["s1_observations_sha256"] == sources.get("P3c", {}).get("sha256")
                and set(record["observation_ids"]) == observation_ids, "P3b run cites a different public observation release")
        require({item["path"]: item["sha256"] for item in files if "derived_from_sha256" not in item} == expected
                and len({item["path"] for item in files}) == len(files)
                and all(item["path"].endswith(".pdf.txt") and expected.get(item["path"][:-4]) == item["derived_from_sha256"]
                        for item in files if "derived_from_sha256" in item), "P3b received files outside its public allowlist")
    methods = method_documents(candidate, catalogs, observation_ids)
    versioned = {}
    for method, item in methods.items():
        body = item["body"]
        require(not HIDDEN_DETAIL.search(body), f"{method} skill contains a case identifier or prohibited path")
        versioned[method] = {"sha256": digest(body.encode()), "references": [
            {"path": path, "sha256": catalogs[method][path]} for path in item["references"]
        ]}
    return {"schema_version": 1, "generation": GENERATION, "study_stage": "P3b", "version": version,
            "candidate_sha256": authored["artifact"]["sha256"], "verdict": verdict["verdict"],
            "findings": verdict["findings"], "reviewer": reviewer, "reviewed_at": reviewed_at,
            "author_run_id": author["run_id"], "review_run_id": assessor["run_id"], "authoring": authored,
            "assessment": assessed, "observation_sources": sources, "methods": versioned,
            "usage": {phase: author["usage"], review_phase: assessor["usage"]}}


def load_skill_release(root, version, status):
    require(version in {"v1", "v2"} and status in {"released_for_P3c", "accepted_for_main"}
            and (version == "v1" or status == "accepted_for_main"), "unregistered skill release")
    directory = Path("skills/evaluated") / GENERATION.lower() / version
    release = decode(read(root, directory / f"{status}.json"))
    require(release["generation"] == GENERATION and release["version"] == version
            and release.get("release_status", release.get("status")) == status, "wrong skill release generation or status")
    review_ref = release["independent_review"]
    require(review_ref["path"] == (ADJUDICATION / "P3b" / f"{version}.json").as_posix(), "wrong skill review path")
    review = decode(pinned(root, review_ref))
    require(review["generation"] == GENERATION and review["version"] == version and review["verdict"] == "accepted"
            and review["candidate_sha256"] == release["candidate_sha256"], "skill release is not independently accepted")
    require(review == skill_review(root, version, review["reviewer"], review["reviewed_at"]), "published skill review evidence changed")
    require(release["methods"].keys() == review["methods"].keys(), "a skill method is missing from its release")
    for method, entry in release["methods"].items():
        pinned(root, {"path": entry["path"], "sha256": entry["sha256"]}, under=directory)
        require(entry["version"] == version and Path(entry["path"]) == directory / method / "SKILL.md"
                and {"sha256": entry["sha256"], "references": entry["references"]} == review["methods"][method],
                f"released skill bytes or references differ for {method}")
        for ref in entry["references"]:
            pinned(root, ref, under="references/preflight")
    evidence_ref = release["development_evidence_manifest"]
    evidence = decode(pinned(root, evidence_ref, under=Path("skill_evidence/p3-rerun-01") / version))
    require(evidence["generation"] == GENERATION and evidence["version"] == version
            and evidence["candidate"] == review["authoring"]["artifact"] and evidence["authoring"] == review["authoring"]["record"]
            and evidence["review_session"] == review["assessment"]["record"] and evidence["independent_review"] == review_ref
            and evidence["s0_observations_sha256"] == review["observation_sources"]["P3a"]["sha256"]
            and evidence["s1_observations_sha256"] == review["observation_sources"].get("P3c", {}).get("sha256"),
            "skill procedure evidence differs from the review")
    candidate = decode(pinned(root, review["authoring"]["artifact"]))
    observations = {row["observation_id"]: row for ref in review["observation_sources"].values()
                    for row in decode(pinned(root, ref))["observations"]}
    expected_procedures = {
        method: [step | {"run_ids": sorted({run_id for observation_id in step["observation_ids"]
                                          for run_id in observations[observation_id]["run_ids"]})} for step in item["steps"]]
        for method, item in candidate["methods"].items()
    }
    require(evidence["procedures"] == expected_procedures, "skill procedural provenance does not match the authored candidate")
    return release


def active_inspection(root, run_id, *, metadata_only=False):
    directory = run_directory(run_id)
    record = decode(read(root, directory / "record.json"))
    stage = record["study_stage"]
    assignment = registered_assignments(root, stage)[record["assignment_id"]]
    ledger, jobs = controller_rows(root)
    row = ledger[assignment["assignment_id"]]
    require(row["run_id"] == run_id, "run is outside the current independent review slot")
    return inspect_run(root, run_id, assignment, verify_job(run_id, assignment, jobs[run_id], row), metadata_only=metadata_only)


def publish_metadata_receipt(root, run_id):
    """Preserve a terminal delivery without issuing or replacing an independent grade."""
    checked = active_inspection(root, run_id, metadata_only=True)
    record = checked["record"]
    stage = record["study_stage"]
    grade_path = ADJUDICATION / stage / f"{run_id}.json"
    previous = reference(root, grade_path) if (root / grade_path).exists() else None
    profile = record["usage"]
    value = {"schema_version": 1, "generation": GENERATION, "study_stage": stage, "phase": record["phase"],
             "assignment_id": record["assignment_id"], "launch_rank": record["launch_rank"], "run_id": run_id,
             "status": "terminal_metadata_received", "inspection_scope": "declared_metadata_only",
             "stop_reason": record["result"]["stop_reason"], "record": checked["record_ref"],
             "asset_manifest": checked["bindings"]["assets"], "declared_final_submission": checked["final_submission"],
             "submission_history": checked["bindings"].get("submissions.jsonl"),
             "distribution": checked["bindings"].get("distribution"), "existing_grade": previous,
             "usage": {key: profile[key] for key in ("elapsed_seconds", "trial_cpu_seconds", "tool_cpu_seconds",
                                                        "last_observed_tokens", "total_tokens", "total_missing_reason",
                                                        "trial_peak_coverage")},
             "content_review": "not_performed_in_this_receipt", "independent_grade": None,
             "stage_acceptance": "unchanged", "statement": "A receipt of declared hashes and terminal evidence. "
             "This record issues no independent finding, authorizes no reuse and leaves any prior grade intact."}
    return publish(root, ADJUDICATION / f"{stage}-receipts" / f"{run_id}.json", value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("run_id")
    inspect.add_argument("--metadata-only", action="store_true")
    grade = commands.add_parser("grade")
    grade.add_argument("run_id")
    grade.add_argument("review", type=Path)
    grade.add_argument("--metadata-only", action="store_true")
    receipt = commands.add_parser("receipt")
    receipt.add_argument("run_id")
    receipt.add_argument("--metadata-only", action="store_true", required=True)
    audit = commands.add_parser("audit-stage")
    audit.add_argument("stage", choices=ALLOCATION_SHA)
    observations = commands.add_parser("export-observations")
    observations.add_argument("stage", choices=ALLOCATION_SHA)
    observations.add_argument("approval", type=Path)
    skill = commands.add_parser("accept-skill")
    skill.add_argument("version", choices=("v1", "v2"))
    skill.add_argument("--reviewer", required=True)
    skill.add_argument("--reviewed-at", required=True)
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            value = active_inspection(ROOT, args.run_id, metadata_only=args.metadata_only)
        elif args.command == "grade":
            checked = active_inspection(ROOT, args.run_id, metadata_only=args.metadata_only)
            grade = grade_payload(ROOT, checked, decode(args.review.read_bytes()))
            value = publish(ROOT, ADJUDICATION / grade["study_stage"] / f"{args.run_id}.json", grade)
        elif args.command == "receipt":
            value = publish_metadata_receipt(ROOT, args.run_id)
        elif args.command == "audit-stage":
            value = publish_stage_audit(ROOT, args.stage)
        elif args.command == "export-observations":
            value = publish(ROOT, ADJUDICATION / f"{args.stage}-public-observations.json",
                            public_observations(ROOT, decode(args.approval.read_bytes()), args.stage))
        else:
            review = skill_review(ROOT, args.version, args.reviewer, args.reviewed_at)
            value = publish(ROOT, ADJUDICATION / "P3b" / f"{args.version}.json", review)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(1, f"P3 independent acceptance: {error}\n")
    print(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
