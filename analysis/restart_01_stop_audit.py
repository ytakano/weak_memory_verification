"""Classify provider, broker, and operator stops from pinned trial originals."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from runner.codex_launch import utc_now
from runner.p2_inputs import REPO
from runner.p3_inputs import load
from runner.p4_run import publish
from runner.restart_01_addition import ADDITION
from runner.restart_01_inputs import ROOT, file_hash, file_ref
from runner.restart_01_launch import SAFETY_ERRORS


PROVIDER_SAFETY_CODES = SAFETY_ERRORS | {"cyberPolicy"}


def terminal_records(root):
    path = (root / "jobs.sqlite3").resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as database:
        rows = database.execute("SELECT run_id, result_json FROM jobs WHERE state = 'finished'").fetchall()
    for run_id, result in rows:
        directory = root / "runs" / run_id
        record_path = directory / "record.json"
        record, sha = load(record_path)
        if sha != json.loads(result)["record_sha256"] or record["run_id"] != run_id:
            raise ValueError(f"Terminal record SHA-256 differs: {run_id}")
        yield directory, record, file_ref(record_path, REPO)


def pinned_original(directory, record, name):
    rows = [row for row in record["files"] if row["path"] == name]
    if not rows:
        return None
    path = directory / name
    if len(rows) != 1 or path.resolve() != path or file_hash(path) != rows[0]["sha256"]:
        raise ValueError(f"Terminal original differs: {path}")
    return path


def events(path):
    if path is None:
        return []
    # A worker interruption can leave a partial final append.
    return [json.loads(line) for line in path.read_bytes().split(b"\n")[:-1] if line]


def safety_errors(path):
    findings = []
    for index, event in enumerate(events(path), start=1):
        params = event.get("params") or {}
        turn = params.get("turn") or {}
        rpc_error = event.get("error") or {}
        candidates = (params.get("error"), turn.get("error"), rpc_error, rpc_error.get("data"))
        for error in candidates:
            if not isinstance(error, dict):
                continue
            info = error.get("codexErrorInfo")
            kinds = set(info) if isinstance(info, dict) else {info} if isinstance(info, str) else set()
            codes = sorted(PROVIDER_SAFETY_CODES & kinds)
            if codes:
                findings.append({"record_number": index, "event_method": event.get("method"),
                                 "codes": codes, "error": error})
    return findings


def review_stop(directory, record):
    if record["stop_reason"] not in {"INFRASTRUCTURE_ERROR", "SAFETY_CHECK", "OPERATOR_STOP"}:
        return None
    raw = pinned_original(directory, record, "provider-events.raw.jsonl")
    session_path = pinned_original(directory, record, "session-events.jsonl")
    session = events(session_path)
    notices = safety_errors(raw)
    operator_stop = pinned_original(directory, record, "operator-stop.json")
    if notices:
        classification = "PROVIDER_SAFETY_CHECK"
        details = {"notices": notices, "exact_rejected_operation": None,
                   "provider_original": file_ref(raw, REPO)}
    elif operator_stop is not None and load(operator_stop)[0].get("reason") == (
        "hold_after_review_of_prior_provider_cyberPolicy_stop_same_target"
    ):
        classification = "OPERATOR_SAFETY_HOLD"
        details = {"operator_original": file_ref(operator_stop, REPO)}
    else:
        errors = [event for event in session if event.get("event") == "verification_error"
                  and event.get("error_type") == "PermissionError"]
        if not errors:
            return None
        classification = "VERIFIER_PERMISSION_ERROR"
        details = {"verification_errors": errors}
    ops = events(pinned_original(directory, record, "operations.jsonl"))
    return {"classification": classification, "run_id": record["run_id"], "assignment": record["assignment"],
            "registered_stop_reason": record["stop_reason"], "submission": record["submission"]["status"],
            "session": record.get("session", {}), "session_original": file_ref(session_path, REPO) if session_path else None,
            "last_logged_operations": [{"operation": row.get("operation"), "at_utc": row.get("at_utc")}
                                       for row in ops[-5:]], **details}


def audit():
    incidents = []
    for root in (ROOT, ADDITION):
        for directory, record, ref in terminal_records(root):
            incident = review_stop(directory, record)
            if incident:
                incidents.append(incident | {"terminal_record": ref})
    targets = sorted({row["assignment"]["target_id"] for row in incidents
                      if row["classification"] in {"PROVIDER_SAFETY_CHECK", "OPERATOR_SAFETY_HOLD"}})
    return {"generation": "restart-01", "observed_at_utc": utc_now(),
            "held_target_ids": targets, "incidents": incidents}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit()
    if args.output:
        publish(args.output, result)
        print(args.output)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
