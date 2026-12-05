"""Record independently checked missing submissions for completed pilot jobs.

Run from the repository root: python3 -B -m adjudication.p3.grade_missing
Use --write to publish receipts. Submission-bearing runs need separate review.
For P3c, supply --stage P3c --skill-manifest PATH. Select a version-bound
runner directory with --control-root PATH when it differs from runs/p3/P3c.
"""

import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import UUID

from runner import p3_inputs


ROOT = Path(__file__).resolve().parents[2]
RUBRIC = Path("adjudication/p3/README.md")
IDENTITY_FIELDS = ("run_id", "assignment_id", "study_stage", "phase", "case_id", "source_sha256")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    path = ROOT / path
    require(path.resolve(strict=True) == path and path.is_file(), "invalid evidence file")
    return path.read_bytes()


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def evidence(path, data):
    return {"path": path.as_posix(), "sha256": checksum(data)}


def finished_jobs(control):
    database = ROOT / control / "jobs.sqlite3"
    require(database.resolve(strict=True) == database and database.is_file(), "invalid job database")
    with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        return {
            row["run_id"]: row for row in connection.execute(
                "SELECT run_id, assignment_json, starts, result_json FROM jobs WHERE state = 'finished' ORDER BY rowid"
            )
        }


def inherited_files(record, assignment, jobs, control):
    preparation = record["preparation"]
    parent_assignment = assignment["preparation_assignment_id"]
    if parent_assignment is None:
        require(preparation is None, "unexpected preparation lineage")
        return {}
    require(preparation["assignment_id"] == parent_assignment, "incorrect preparation assignment")
    parent = jobs[preparation["run_id"]]
    parent_result = json.loads(parent["result_json"])
    require(parent["starts"] == 1 and json.loads(parent["assignment_json"])["assignment_id"] == parent_assignment,
            "no matching completed preparation job")
    require(parent_result.get("stop_reason") == preparation["stop_reason"], "preparation stop state mismatch")
    assets = {item["path"]: item["sha256"] for item in parent_result["assets"]}
    checks = {item["path"]: item for item in preparation["files"]}
    require({name: item["expected_sha256"] for name, item in checks.items()} == assets,
            "preparation asset inventory mismatch")
    files = {}
    for name, item in checks.items():
        if item["status"] == "verified":
            require(Path(name).name == name and name not in ("", ".", ".."), "invalid preparation asset name")
            source = control / "runs" / parent["run_id"] / "assets" / name
            data = read(source)
            require(checksum(data) == item["actual_sha256"] == assets[name], "preparation asset digest mismatch")
            files[name] = data
    return files


def verify_s1_read(recorded, distributed, operations):
    for field in ("version", "content_sha256", "reference_hashes", "development_evidence_manifest"):
        require(recorded[field] == distributed[field], f"S1 record differs from the distributed {field}")
    require(recorded["activation_mode"] == "explicit" and recorded["access_log"] == "operations.jsonl",
            "missing explicit S1 read evidence")
    actual = next((row["skill_read"] for row in operations if "skill_read" in row), None)
    has_read = actual is not None
    matched = has_read and actual.get("sha256") == distributed["content_sha256"]
    actual = actual or {}
    observed = {
        "read_status": "matched" if matched else "mismatch" if has_read else "not_read",
        "read_sha256": actual.get("sha256"),
        "loaded_at": actual.get("read_at") if matched else None,
        "read_first": matched and operations[0]["operation"] == "read_skill",
        "read_tokens": actual.get("token_count"),
        "estimated_read_tokens": actual.get("estimated_token_count"),
        "read_token_method": actual.get("token_count_method"),
        "used_reference_paths": sorted({
            row["input_path"] for row in operations if row.get("input_path") in distributed["reference_hashes"]
        }),
    }
    require(all(recorded[key] == value for key, value in observed.items())
            and (not matched or observed["loaded_at"]), "S1 read record disagrees with the operation journal")


def adjudicate(job, jobs, public, assignments, rubric_hash, control, skill, skill_evidence):
    run_id = job["run_id"]
    require(str(UUID(run_id)) == run_id and job["starts"] == 1, "invalid run identity or launch count")
    directory = control / "runs" / run_id
    record_path = directory / "record.json"
    record_data = read(record_path)
    record = json.loads(record_data)
    assignment = assignments[record["assignment_id"]]
    terminal = json.loads(job["result_json"])
    stage = assignment["stage"]
    require(record["run_id"] == run_id and record["study_stage"] == stage
            and record["run_state"] == "finished" and record["protocol_version"] == "1.7"
            and terminal["record_sha256"] == checksum(record_data), "terminal record does not match job result")
    require(json.loads(job["assignment_json"]) == assignment
            and all(record[key] == value for key, value in assignment.items()), "registered assignment mismatch")

    outcome = record["result"]
    result_path = directory / "codex-result.json"
    result_data = read(result_path)
    result = json.loads(result_data)
    require(result["run_id"] == run_id and result["study_stage"] == stage
            and outcome["stop_reason"] and outcome["stop_reason"] == result["stop_reason"] == terminal["stop_reason"],
            "terminal stop evidence disagrees")
    require(outcome["submission_history"] == result["submission_history"] == "submissions.jsonl",
            "recorded submission journal is missing or differs")
    journal_path = directory / "submissions.jsonl"
    journal_data = read(journal_path)
    # Any submission history or purported asset goes to the independent reviewer.
    if journal_data or any(item["final_submission_file"] for item in (outcome, result, terminal)):
        return None
    require(outcome["final_submission_sha256"] is None and not result["assets"] and not terminal["assets"],
            "asset inventory contradicts missing submission")
    assets_path = ROOT / directory / "assets"
    require(assets_path.is_dir() and assets_path.resolve() == assets_path and not any(assets_path.iterdir()),
            "submitted asset directory is absent or nonempty")

    events_path = directory / "session-events.jsonl"
    events = read(events_path)
    turn_ids = record["agent"]
    require(result["turn_id"] and result["thread_id"]
            and all(turn_ids[key] == result[key] == terminal[key] for key in ("thread_id", "turn_id"))
            and any(event.get("event") == "turn_started"
                    and all(event.get(key) == turn_ids[key] for key in ("thread_id", "turn_id"))
                    for event in map(json.loads, events.splitlines())), "no matching real-model turn evidence")

    case = p3_inputs.case_for(public, assignment)
    case_path = Path(case["path"])
    case_data = read(case_path)
    require(checksum(case_data) == case["sha256"] == record["source_sha256"], "public snapshot hash mismatch")
    require(record["distribution_file"] == "inputs.json", "missing distribution evidence")
    distribution_path = directory / "inputs.json"
    distribution_data = read(distribution_path)
    require(checksum(distribution_data) == record["distribution_sha256"], "distribution digest mismatch")
    with TemporaryDirectory(prefix="p3-adjudication-") as temp:
        expected = p3_inputs.stage(public, assignment, Path(temp) / "input", skill,
                                   inherited_files(record, assignment, jobs, control))
    require(json.loads(distribution_data) == expected and record["baseline_sha256"] == expected["baseline_sha256"],
            "recorded and reconstructed distributions differ")
    refs = [evidence(path, data) for path, data in (
        (record_path, record_data), (result_path, result_data), (journal_path, journal_data),
        (events_path, events), (distribution_path, distribution_data), (case_path, case_data),
    )]
    if skill is None:
        require(record["skill"]["read_status"] == "absent" and not record["skill"]["content_sha256"],
                "missing S0 distribution evidence")
    else:
        operations_path = directory / "operations.jsonl"
        operations = read(operations_path)
        verify_s1_read(record["skill"], expected["skill"], list(map(json.loads, operations.splitlines())))
        refs.extend([*skill_evidence, evidence(operations_path, operations)])

    return {
        "schema_version": 1,
        **{key: record[key] for key in IDENTITY_FIELDS},
        "final_submission": None,
        "artifact_status": "missing",
        "conclusion": None,
        "evidence": [{
            "kind": "preparation_asset" if record["phase"] == "preparation" else "submission",
            "accepted": False,
            "reason": "終了記録と永続ジョブ結果で停止状態を照合した。提出履歴と資産一覧は空だった。",
            "files": refs,
        }],
        "rubric_sha256": rubric_hash,
        "judge": "independent-public-inputs",
        "graded_at": datetime.now(timezone.utc).isoformat(),
    }


def publish(path, receipt):
    path = ROOT / path
    path.parent.mkdir(exist_ok=True)
    require(path.parent.resolve() == path.parent, "invalid grading directory")
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as pending:
        pending.write(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
        pending.flush()
        os.fsync(pending.fileno())
        os.link(pending.name, path)


def pilot_config(stage, control, skill_manifest):
    prereg = json.loads(read(Path("protocol/p3/preregistration.json")))
    assignment_ref = prereg["allocation"][stage]["manifest"]
    allocation = read(Path(assignment_ref["path"]))
    input_path = Path("protocol/p3/public-inputs.json")
    input_data = read(input_path)
    rubric_hash = checksum(read(RUBRIC))
    require(checksum(allocation) == assignment_ref["sha256"], "preregistered allocation digest mismatch")
    manifest = json.loads(allocation)
    require(manifest["study_stage"] == stage, "registered assignment stage mismatch")
    require(checksum(input_data) == manifest["public_inputs_sha256"] == prereg["fixed"][input_path.as_posix()]
            and rubric_hash == prereg["fixed"][RUBRIC.as_posix()], "preregistered inputs or rubric digest mismatch")
    renderer = Path("runner/p3_inputs.py")
    require(checksum(read(renderer)) == prereg["fixed"][renderer.as_posix()], "preregistered renderer digest mismatch")
    assignments = {entry["assignment_id"]: entry for entry in manifest["assignments"]}
    skill, skill_evidence = None, []
    if skill_manifest is not None:
        path = (ROOT / skill_manifest).relative_to(ROOT)
        require((ROOT / path).is_file(), f"P3c skill manifest does not exist: {path}")
        skill_data = read(path)
        skill = json.loads(skill_data)
        binding_path = control / "binding.json"
        binding_data = read(binding_path)
        binding = json.loads(binding_data)
        require(all(binding.get(key) == value for key, value in manifest.items())
                and binding["assignment_file_sha256"] == assignment_ref["sha256"],
                "control directory is not bound to the registered P3c allocation")
        require(binding["skill_manifest_sha256"] == checksum(skill_data),
                "S1 manifest hash differs from the bound distribution version")
        skill_evidence = [evidence(path, skill_data), evidence(binding_path, binding_data)]
    return json.loads(input_data), assignments, rubric_hash, skill, skill_evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("P3a", "P3c"), default="P3a")
    parser.add_argument("--control-root", type=Path, help="runner control directory under the repository's runs/")
    parser.add_argument("--skill-manifest", type=Path, help="exact P3c skill sidecar used by this control directory")
    parser.add_argument("--write", action="store_true", help="publish new immutable grading receipts")
    args = parser.parse_args()
    if args.stage == "P3c" and args.skill_manifest is None:
        parser.error("P3c requires --skill-manifest to verify the bound S1 version")
    if args.stage == "P3a" and args.skill_manifest is not None:
        parser.error("P3a excludes --skill-manifest")
    try:
        control = (ROOT / (args.control_root or Path("runs/p3") / args.stage)).relative_to(ROOT)
        require(control.is_relative_to("runs") and ".." not in control.parts, "control root must be under runs/")
        require((ROOT / control).is_dir(), f"no {args.stage} run records at {control}")
        public, assignments, rubric_hash, skill, skill_evidence = pilot_config(args.stage, control, args.skill_manifest)
        jobs = finished_jobs(control)
        require(jobs or args.stage == "P3a", "no completed P3c jobs to grade")
    except (KeyError, OSError, TypeError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
    counts = Counter()
    for run_id, job in jobs.items():
        output = Path("adjudication/p3") / args.stage / f"{run_id}.json"
        if os.path.lexists(ROOT / output):
            counts["existing"] += 1
            continue
        try:
            receipt = adjudicate(job, jobs, public, assignments, rubric_hash, control, skill, skill_evidence)
            if receipt is None:
                status = "manual_review"
            elif args.write:
                publish(output, receipt)
                status = "published"
            else:
                status = "verified_missing"
        except FileExistsError:
            status = "existing"
        except (KeyError, OSError, TypeError, ValueError) as error:
            counts["held"] += 1
            print(json.dumps({"run_id": run_id, "status": "held", "reason": str(error)}))
            continue
        counts[status] += 1
        entry = {"run_id": run_id, "status": status}
        if status == "published":
            entry.update(evidence(output, read(output)))
        print(json.dumps(entry))
    print(json.dumps({"terminal_job_count": len(jobs), **counts}))
    return bool(counts["held"])


if __name__ == "__main__":
    raise SystemExit(main())
