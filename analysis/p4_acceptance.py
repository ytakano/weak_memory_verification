"""Bind independent E0 decisions to finished runs and produce the P5 handoff."""

import argparse
import fcntl
import hashlib
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
FROZEN = "adjudication/p3/P3c-frozen-manifest.json"
FROZEN_SHA256 = "6e03914026efee954eb9b36b34e5ce89b61980b0266577af5d7a94fdf02c8064"
AMENDMENT_SHA256 = "8c1a8771cb983776dae64872d34edfb898f2951f9816ec564dfa11fb54176744"
PLAN_SHA256 = "8ee4864a17c83fb9a08563fd7694921e59ff9a73c3bf6fd34ef33233418f36b8"
CONTROL = "runs/p4"
ADJUDICATION = "adjudication/p4"
STATUSES = {"accepted", "rejected", "no_submission", "unverified"}
MATCH_KEYS = ("component", "replicate", "method", "skill_condition")
LIMITS = {
    "token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
    "memory_bytes": 16 * 2**30, "swap_limit_bytes": 0,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(root, relative):
    path = root / relative
    require(path.resolve() == path and path.is_relative_to(root) and path.is_file(),
            f"missing or invalid file: {relative}")
    return path.read_bytes()


def reference(root, relative):
    return {"path": str(relative), "sha256": digest(read(root, relative))}


def frozen_assignments(root):
    data = read(root, FROZEN)
    require(digest(data) == FROZEN_SHA256, "frozen manifest hash mismatch")
    manifest = json.loads(data)
    return manifest, {
        row["assignment_id"]: row for row in manifest["assignments"]
        if (row["evaluation"], row["stage"]) == ("A", "E0")
    }


def db_rows(root, relative, query):
    path = root / relative
    require(path.resolve() == path and path.is_file(), f"missing database: {relative}")
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(query)]


def run_tables(root):
    ledger = db_rows(root, f"{CONTROL}/runs/ledger.sqlite3", "SELECT * FROM runs")
    retries = db_rows(root, f"{CONTROL}/runs/ledger.sqlite3", "SELECT * FROM p4_retries")
    jobs = db_rows(root, f"{CONTROL}/jobs.sqlite3", "SELECT * FROM jobs")
    return (
        {row["run_id"]: row for row in ledger},
        {row["run_id"]: row for row in jobs},
        {row["new_run_id"]: row for row in retries},
    )


def resource_evidence(root, run_dir, record, result):
    usage = record["usage"]
    require(usage == result["usage"] and
            (usage["last_observed_tokens"] is not None or usage["last_observed_missing_reason"])
            and (usage["total_tokens"] is not None or usage["total_missing_reason"]),
            "terminal usage evidence or missingness disagrees")
    require(record["effective_limits"] == LIMITS and record["stopping_amendment_sha256"] == AMENDMENT_SHA256
            and record["resources_file"] == "resources.json", "effective limits or resource evidence mismatch")
    path = run_dir / record["resources_file"]
    data = read(root, path)
    resources = json.loads(data)
    require(resources["limits"] == LIMITS and resources["sample_coverage"] and resources["elapsed_coverage"]
            and all(resources[field] == usage[usage_field] for field, usage_field in (
                ("elapsed_seconds", "elapsed_seconds"), ("trial_cpu_seconds", "trial_cpu_seconds"),
                ("effective_memory_limit_bytes", "memory_limit_bytes"),
                ("effective_swap_limit_bytes", "swap_limit_bytes"), ("peak_memory_bytes", "peak_memory_bytes"),
                ("memory_event_deltas", "memory_event_deltas"),
            )) and usage["tool_cpu_coverage"], "resource and usage records disagree")
    evidence = {"resources": {"path": str(path), "sha256": digest(data)}}
    if usage["provider_raw_records"] is not None:
        require(usage["provider_raw_records"] == "usage.raw.jsonl", "invalid raw usage path")
        evidence["provider_raw_usage"] = reference(root, run_dir / usage["provider_raw_records"])
    return evidence


def submitted_model(root, run_dir, record, final, files):
    fields = json.loads(read(root, final["path"]))
    if isinstance(fields, dict) and "preparation" in fields:
        fields = fields["preparation"]
    require(isinstance(fields, dict) and isinstance(fields.get("summary"), str)
            and ("model_asset_id" in fields), "invalid preparation submission")
    if record["method"] == "A0":
        require(fields["model_asset_id"] is None, "A0 preparation must be a static submission")
        return
    model_id = fields["model_asset_id"]
    require(isinstance(model_id, str) and model_id, "no submitted verifier asset ID")
    models = []
    for call in record["verification"]["calls"]:
        path = Path(call["path"])
        require(len(path.parts) == 1, "invalid verifier evidence path")
        data = read(root, run_dir / path)
        require(digest(data) == call["sha256"], f"verifier evidence hash mismatch: {path}")
        evidence = json.loads(data)
        if evidence.get("model_asset_id") == model_id:
            models.append(evidence["model_asset_files"])
    require(len(models) == 1 and models[0], "no unique recorded verifier asset")
    for name, checksum in models[0].items():
        entry = files.get(Path(f"model-{name}"))
        require(entry and entry["sha256"] == checksum, f"missing verifier asset: {name}")


def snapshot(root, assignment, ledger, job, *, retry_of=None):
    run_id = ledger["run_id"]
    require(str(UUID(run_id)) == run_id, "invalid run ID")
    require(ledger["state"] == job["state"] == "finished" and job["starts"] == 1
            and job["run_id"] == run_id and ledger["assignment_id"] == assignment["assignment_id"],
            f"job or ledger is not terminal for {run_id}")
    expected = {**assignment, "phase": "preparation"}
    require(json.loads(ledger["assignment_json"]) == json.loads(job["assignment_json"]) == expected,
            f"job and ledger assignment mismatch for {run_id}")
    result = json.loads(job["result_json"])
    require(result == json.loads(ledger["result_json"]), f"terminal result mismatch for {run_id}")
    run_dir = Path(CONTROL) / "runs" / run_id
    record_path = run_dir / "record.json"
    raw = read(root, record_path)
    record = json.loads(raw)
    require(result["record_sha256"] == digest(raw) and record["run_id"] == run_id
            and record["study_stage"] == "P4" and record["run_state"] == "finished"
            and record["frozen_manifest_sha256"] == FROZEN_SHA256
            and record.get("retry_of_run_id") == retry_of
            and record["evaluation_group"] == expected["evaluation"]
            and all(record.get(key) == value for key, value in expected.items() if key != "evaluation"),
            f"record identity/hash mismatch for {run_id}")
    outcome = record["result"]
    require(outcome["stop_reason"] and outcome["stop_reason"] == result["stop_reason"],
            f"stop reason mismatch for {run_id}")
    refs = {"record": {"path": str(record_path), "sha256": digest(raw)},
            **resource_evidence(root, run_dir, record, result)}
    problems = []
    if record.get("distribution_file") is not None:
        try:
            require(record["distribution_file"] == "inputs.json", "invalid distribution receipt location")
            path = run_dir / record["distribution_file"]
            data = read(root, path)
            require(digest(data) == record["distribution_sha256"]
                    and record["baseline_sha256"] == record["source_sha256"],
                    "distribution receipt does not match terminal record")
            delivered = json.loads(data)
            require(all(delivered[key] == record[key] for key in (
                "assignment_id", "case_id", "baseline_sha256", "delivery_sha256", "frozen_manifest_sha256",
            )), "distribution identity mismatch")
            refs["distribution"] = {"path": str(path), "sha256": digest(data)}
        except (OSError, ValueError, KeyError, TypeError) as error:
            problems.append(str(error))
    final = None
    asset_manifest = None
    files = {}
    try:
        require(record["assets_manifest_file"] == "assets-manifest.json", "invalid asset manifest location")
        path = run_dir / record["assets_manifest_file"]
        raw = read(root, path)
        refs["asset_manifest"] = {"path": str(path), "sha256": digest(raw)}
        assets = json.loads(raw)
        require(digest(raw) == record["assets_manifest_sha256"]
                and assets["run_id"] == run_id and assets["assignment_id"] == assignment["assignment_id"]
                and assets["files"] == result["assets"], "asset manifest does not match terminal result")
        for asset in assets["files"]:
            path = Path(asset["path"])
            require(not path.is_absolute() and path.parts and ".." not in path.parts
                    and path.as_posix() == asset["path"] and path not in files,
                    f"invalid asset path: {path}")
            current = reference(root, run_dir / "assets" / path)
            require(current["sha256"] == asset["sha256"], f"asset hash mismatch: {path}")
            files[path] = current
        asset_manifest = refs["asset_manifest"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        problems.append(str(error))

    try:
        require(outcome["submission_history"] == "submissions.jsonl", "submission history unavailable")
        path = run_dir / outcome["submission_history"]
        raw = read(root, path)
        refs["submissions"] = {"path": str(path), "sha256": digest(raw)}
        events = [json.loads(line) for line in raw.splitlines()]
        for sequence, event in enumerate(events, 1):
            require(event["sequence"] == sequence and event["operation"] in {"submit", "withdraw"}
                    and (event["current_submission"] is None) == (event["operation"] == "withdraw"),
                    f"invalid submission event {sequence}")
            if event["operation"] == "submit":
                entry = event["current_submission"]
                name = f"submission-{sequence:04d}.txt"
                archive = reference(root, run_dir / "assets" / name)
                require(entry["path"] == name and entry["sha256"] == archive["sha256"],
                        f"submitted history bytes disagree for event {sequence}")
        submission = events[-1]["current_submission"] if events else None
        expected_path = f"assets/{submission['path']}" if submission else None
        expected_hash = submission["sha256"] if submission else None
        require(outcome["final_submission_file"] == result["final_submission_file"] == expected_path
                and outcome["final_submission_sha256"] == expected_hash, "final submission disagrees with journal")
        if submission:
            path = Path(submission["path"])
            require(path in files and files[path]["sha256"] == expected_hash,
                    "final submission is missing from the verified asset manifest")
            final = files[path]
        else:
            require(not files, "terminal assets exist without a current submission")
    except (OSError, ValueError, KeyError, TypeError) as error:
        problems.append(str(error))
    if final:
        try:
            require("distribution" in refs, "public input distribution is unavailable")
            submitted_model(root, run_dir, record, final, files)
        except (OSError, ValueError, KeyError, TypeError) as error:
            problems.append(str(error))
    return {
        "assignment_id": assignment["assignment_id"], "run_id": run_id,
        "retry_of_run_id": retry_of,
        "stop_reason": outcome["stop_reason"], "bindings": refs, "final_submission": final,
        "asset_manifest": asset_manifest, "asset_problems": problems,
        "last_observed_tokens": record["usage"]["last_observed_tokens"],
        "last_observed_missing_reason": record["usage"]["last_observed_missing_reason"],
        "source_sha256": record.get("source_sha256"),
    }


def decision(root, manifest, inspected, review):
    require(review["snapshot"] == inspected, "reviewed snapshot differs from current evidence")
    status = review["status"]
    require(status in STATUSES and review["judge"].strip() and review["reason"].strip(),
            "an independent judge, decision and rationale are required")
    if status == "accepted":
        require(inspected["final_submission"] and not inspected["asset_problems"],
                "only intact final submissions can be accepted")
        delivery = manifest["delivery_allowlists"][inspected["assignment_id"]]
        snapshot_hashes = {
            row["sha256"] for row in delivery["files"] if row["destination"].endswith("/snapshot.c")
        }
        require(snapshot_hashes == {inspected["source_sha256"]}, "public snapshot differs from frozen delivery")
    if status == "no_submission":
        require(not inspected["final_submission"] and not inspected["asset_problems"],
                "no_submission requires a verified empty or withdrawn final submission")
    evidence = review["evidence"]
    require(isinstance(evidence, list) and bool(evidence), "independent evidence is required")
    run_id = inspected["run_id"]
    roots = {Path(CONTROL) / "runs" / run_id, Path(ADJUDICATION) / "evidence" / run_id}
    files = {row["path"]: row["sha256"]
             for row in manifest["delivery_allowlists"][inspected["assignment_id"]]["files"]}
    for item in evidence:
        path = Path(item["path"])
        require((item["path"] in files and files[item["path"]] == item["sha256"])
                or any(path.is_relative_to(directory) for directory in roots),
                f"evidence outside this run's review scope: {path}")
        require(reference(root, item["path"]) == item, f"review evidence hash mismatch: {path}")
    rubric = reference(root, "plan.md")
    require(rubric["sha256"] == PLAN_SHA256, "fixed §7.3 rubric changed")
    return {
        "schema_version": 1, "frozen_manifest_sha256": FROZEN_SHA256, "review": review,
        "rubric": {**rubric, "section": "7.3"}, "reusable": status == "accepted",
    }


def retry_parent(run_id, retries):
    row = retries.get(run_id)
    return row["old_run_id"] if row is not None else None


def retry_history(root, assignment, run_id, jobs, retries):
    history = []
    visited = {run_id}
    while run_id in retries:
        link = retries[run_id]
        old_id = link["old_run_id"]
        require(old_id not in visited and link["new_run_id"] == run_id
                and link["assignment_id"] == assignment["assignment_id"],
                f"invalid retry link for {run_id}")
        visited.add(old_id)
        original = json.loads(link["original_ledger_row_json"])
        require(original["run_id"] == old_id, f"retry ledger run ID mismatch: {old_id}")
        old = snapshot(root, assignment, original, jobs[old_id], retry_of=retry_parent(old_id, retries))
        data = link["approval_json"].encode()
        approval = json.loads(data)
        require(digest(data) == link["approval_sha256"] and approval["run_id"] == old_id
                and approval["record_sha256"] == old["bindings"]["record"]["sha256"]
                and old["stop_reason"] == "INFRASTRUCTURE_ERROR" and old["final_submission"] is None
                and approval["verified_infrastructure_interruption"] is True
                and approval["prevented_interpretable_run"] is True
                and approval["valid_submission"] is False and approval["reason"].strip() and approval["evidence"],
                f"invalid infrastructure retry approval for {old_id}")
        directory = Path(CONTROL) / "runs" / old_id
        for evidence in approval["evidence"]:
            relative = Path(evidence["path"])
            require(not relative.is_absolute() and ".." not in relative.parts
                    and reference(root, directory / relative)["sha256"] == evidence["sha256"],
                    f"retry evidence SHA-256 mismatch for {old_id}: {relative}")
        history.append({
            "original_run_id": old_id, "retry_run_id": run_id,
            "approval_sha256": link["approval_sha256"],
            "reason": approval["reason"], "original_evidence": old,
        })
        run_id = old_id
    return list(reversed(history))


def handoff(root, manifest, assignments, ledger, jobs, retries=None):
    retries = retries or {}
    rows = sorted(ledger.values(), key=lambda row: row["assignment_id"])
    require(len(rows) == len(assignments) == 160
            and {row["assignment_id"] for row in rows} == assignments.keys(),
            "P4 completion requires all 160 frozen reservations")
    require(ledger.keys() <= jobs.keys()
            and all(row["state"] == jobs[run_id]["state"] == "finished" for run_id, row in ledger.items()),
            "P4 completion requires a finished ledger entry and durable job for every assignment")
    prepared = {}
    original_ids = set()
    for row in rows:
        assignment_id, run_id = row["assignment_id"], row["run_id"]
        assignment = assignments[assignment_id]
        history = retry_history(root, assignment, run_id, jobs, retries)
        for entry in history:
            original_id = entry["original_run_id"]
            require(original_id not in original_ids and original_id not in ledger,
                    f"retry history is shared by multiple primary runs: {original_id}")
            original_ids.add(original_id)
        current = snapshot(root, assignment, row, jobs[run_id], retry_of=retry_parent(run_id, retries))
        path = f"{ADJUDICATION}/{run_id}.json"
        saved = json.loads(read(root, path))
        review = saved["review"]
        require(saved == decision(root, manifest, current, review), f"invalid decision record: {path}")
        asset = current["asset_manifest"] if saved["reusable"] else None
        prepared[assignment_id] = {
            **{key: assignments[assignment_id][key] for key in MATCH_KEYS},
            "run_id": run_id, "stop_reason": current["stop_reason"],
            "last_observed_tokens": current["last_observed_tokens"],
            "last_observed_missing_reason": current["last_observed_missing_reason"],
            "decision": review["status"], "decision_record": reference(root, path),
            "asset_directory": f"{CONTROL}/runs/{run_id}/assets" if asset else None,
            "file_manifest": asset,
            "unavailable_reason": None if asset else review["reason"],
            "retry_history": history,
        }
    require(len(original_ids) == len(retries) and (original_ids | ledger.keys()) == jobs.keys(),
            "P4 does not account for all retry links and durable jobs")

    targets = []
    for row in manifest["assignments"]:
        if (row["evaluation"], row["stage"]) != ("A", "E1"):
            continue
        assignment_id = row["assignment_id"]
        source_id = row["preparation_assignment_id"]
        source = prepared[source_id]
        reference_spec, = manifest["delivery_allowlists"][assignment_id]["upstream_assets"]
        require(all(row[key] == source[key] for key in MATCH_KEYS)
                and reference_spec["source_assignment_id"] == source_id
                and reference_spec["artifact_kind"] == "preparation"
                and reference_spec["destination"] == "preparation/"
                and reference_spec["run_id"] is None and reference_spec["manifest_sha256"] is None,
                f"P5 preparation assignment mismatch: {assignment_id}")
        targets.append({
            "assignment_id": assignment_id, "preparation_assignment_id": source_id,
            "destination": reference_spec["destination"],
        })
    require(len(targets) == 1880 and {row["preparation_assignment_id"] for row in targets} == prepared.keys(),
            "incomplete P5 preparation mapping")
    return {
        "schema_version": 1, "frozen_manifest_sha256": FROZEN_SHA256,
        "preparation_assignments": prepared, "p5_assignments": targets,
    }


def publish(root, relative, data):
    path = root / relative
    require(path.resolve() == path, f"invalid output path: {relative}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="wb", dir=path.parent) as pending:
        pending.write((json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode())
        pending.flush()
        os.fsync(pending.fileno())
        try:
            os.link(pending.name, path)
        except FileExistsError:
            require(json.loads(read(root, relative)) == data, f"conflicting record: {relative}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inspect", help="print a finished run's review snapshot").add_argument("run_id")
    record = commands.add_parser("record", help="validate and save an independent review JSON")
    record.add_argument("run_id")
    record.add_argument("review", type=Path)
    commands.add_parser("handoff", help="save the P5 manifest after all 160 decisions are verified")
    args = parser.parse_args()

    try:
        manifest, assignments = frozen_assignments(ROOT)
        if args.command == "handoff":
            lock_path = ROOT / CONTROL / "controller.lock"
            with lock_path.open("rb") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                ledger, jobs, retries = run_tables(ROOT)
                data = handoff(ROOT, manifest, assignments, ledger, jobs, retries)
                output = f"{ADJUDICATION}/p5-handoff.json"
                publish(ROOT, output, data)
        else:
            ledger, jobs, retries = run_tables(ROOT)
            archived = {row["old_run_id"]: row for row in retries.values()}
            row = (ledger[args.run_id] if args.run_id in ledger
                   else json.loads(archived[args.run_id]["original_ledger_row_json"]))
            current = snapshot(ROOT, assignments[row["assignment_id"]], row, jobs[args.run_id],
                               retry_of=retry_parent(args.run_id, retries))
            if args.command == "inspect":
                print(json.dumps(current, indent=2, ensure_ascii=False))
                return
            data = decision(ROOT, manifest, current, json.loads(args.review.read_bytes()))
            output = f"{ADJUDICATION}/{args.run_id}.json"
            publish(ROOT, output, data)
        print(json.dumps(reference(ROOT, output), ensure_ascii=False))
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
