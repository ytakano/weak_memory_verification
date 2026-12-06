"""Run the user-authorized rank 34 submission-order diagnostic once."""

import argparse
from contextlib import closing
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from . import p3_inputs, p3_rerun as rerun, p3_rerun_inputs, p3_run
from .codex_launch import write_json
from .p3_inputs import digest
from .recovery import BackendError, connect, json_text


ORIGINAL_RUN = "12574819-a648-4e90-a6eb-fcc5dc8bf88a"
RUN_ID = "cd6be4b1-91de-4f17-a091-06d9470ef5c1"
REQUEST = rerun.ROOT / "operator/diagnostics" / ORIGINAL_RUN / "request.json"
REQUEST_SHA256 = "e472dab66d9f7a963d3b86768935aa727bc341f08d777402fed810e26fae5e5d"
RECEIPT_PATCH = {
    "codex_launch.py": "c14c75c6317610937ffeaa9a843096fbaa23087707a7a0be66742d6ddee0742d",
    "p3_rerun_launch.py": "f50f6c1efe04437727d2171efb22c68059a2dc6f87e359bccb6106030a97359b",
}


def pinned(path, checksum):
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"unsafe diagnostic evidence path: {path}")
    contents = path.read_bytes()
    if digest(contents) != checksum:
        raise ValueError(f"invalid diagnostic SHA-256: {path}")
    return contents


def database_rows(path, query, parameters=()):
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"unsafe diagnostic database path: {path}")
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        return db.execute(query, parameters).fetchall()


@dataclass(frozen=True)
class Replay:
    root: Path
    request: dict
    registration: dict
    public: dict
    binding: dict
    original: dict

    @property
    def assignment(self):
        return self.binding["assignments"][0]

    def prepare_delivery(self, assignment, staged, release):
        from analysis.p3_rerun_acceptance import load_preparation_handoff

        if assignment != self.assignment or release is not None:
            raise ValueError("diagnostic must use the authorized S0 analysis allocation")
        stored_parent = self.original["preparation"]
        parent, assets = load_preparation_handoff(rerun.REPO, assignment, stored_parent["run_id"])
        if parent != stored_parent:
            raise ValueError("diagnostic preparation handoff differs from the original delivery")
        registered_assignment = {key: value for key, value in assignment.items()
                                 if key not in ("generation", "launch_rank", "supplemental_diagnostic", "primary_analysis_eligible")}
        distribution = p3_rerun_inputs.stage(self.public, registered_assignment, staged, None, assets)
        prompt = p3_inputs.prompt(registered_assignment)
        with TemporaryDirectory(prefix="wmv-p3-diagnostic-hash-") as temporary:
            receipt = Path(temporary) / "inputs.json"
            write_json(receipt, distribution)
            if digest(receipt.read_bytes()) != self.request["original_distribution"]["sha256"]:
                raise ValueError("restaged diagnostic input bytes differ from the original distribution")
        if digest(prompt.encode()) != self.request["original_prompt"]["sha256"]:
            raise ValueError("diagnostic prompt differs from the original prompt")
        return distribution, parent, prompt


def registered_replay():
    request = json.loads(pinned(REQUEST, REQUEST_SHA256))
    expected = {"schema_version": 1, "generation": rerun.GENERATION, "study_stage": "P3a", "phase": "analysis",
                "launch_rank": 34, "method": "A1", "kind": "supplemental_submission_order_replay",
                "requested_by": "user", "original_run_id": ORIGINAL_RUN, "run_id": RUN_ID}
    if any(request.get(key) != value for key, value in expected.items()) or request.get("primary_analysis_eligible") is not False:
        raise ValueError("the diagnostic request identity differs from the authorized scope")
    for name, checksum in RECEIPT_PATCH.items():
        pinned(Path(__file__).with_name(name), checksum)
    original_dir = rerun.ROOT / "runs" / ORIGINAL_RUN
    source = {}
    for key, name in (("record", "record.json"), ("distribution", "inputs.json"), ("prompt", "prompt.txt")):
        ref = request[f"original_{key}"]
        path = original_dir / name
        if rerun.REPO / ref["path"] != path:
            raise ValueError("the diagnostic reference points outside its authorized original run")
        source[key] = pinned(path, ref["sha256"])
    original = json.loads(source["record"])

    registration, public, binding = rerun.registered_plan()
    assignment = next(row for row in binding["assignments"] if row["assignment_id"] == request["assignment_id"])
    if (any(original.get(key) != value for key, value in assignment.items())
            or (assignment["stage"], assignment["phase"], assignment["method"], assignment["skill_condition"],
                assignment["launch_rank"]) != ("P3a", "analysis", "A1", "S0", 34)
            or original["run_id"] != ORIGINAL_RUN or original["run_state"] != "finished"
            or original["distribution_sha256"] != request["original_distribution"]["sha256"]
            or original["agent"]["prompt_sha256"] != request["original_prompt"]["sha256"]
            or original["effective_limits"] != rerun.PHASE_LIMITS["analysis"]):
        raise ValueError("the original run does not match the authorized registered allocation")
    job = database_rows(rerun.ROOT / "jobs.sqlite3", "SELECT state, result_json FROM jobs WHERE run_id = ?", (ORIGINAL_RUN,))
    reserved = database_rows(rerun.ROOT / "runs/ledger.sqlite3", """
        SELECT run_id, state FROM runs WHERE assignment_id = ?
    """, (assignment["assignment_id"],))
    if (reserved != [(ORIGINAL_RUN, "finished")] or len(job) != 1 or job[0][0] != "finished"
            or json.loads(job[0][1])["record_sha256"] != request["original_record"]["sha256"]):
        raise ValueError("the original run's primary reservation and terminal record disagree")
    if database_rows(rerun.ROOT / "jobs.sqlite3", "SELECT 1 FROM jobs WHERE run_id = ?", (RUN_ID,)):
        raise ValueError("the diagnostic UUID already belongs to a primary job")
    provenance = {"kind": request["kind"], "original_run_id": ORIGINAL_RUN, "request_sha256": REQUEST_SHA256,
                  "original_record": request["original_record"], "original_distribution": request["original_distribution"],
                  "original_prompt": request["original_prompt"]}
    diagnostic = assignment | {"primary_analysis_eligible": False, "supplemental_diagnostic": provenance}
    binding = binding | {"assignments": [diagnostic], "diagnostic_run_id": RUN_ID}
    root = REQUEST.parent / "replay"
    if root.resolve() != root:
        raise ValueError("the diagnostic state root must not follow a symlink")
    return Replay(root, request, registration, public, binding, original)


def open_state(replay, *, initialize=False):
    backend, ledger = rerun.open_state(replay.root, replay.binding, initialize=initialize)
    assignment = replay.assignment
    expected = (assignment["assignment_id"], RUN_ID, assignment["stage"], json_text(assignment))
    with closing(connect(ledger.path)) as db, db:
        if initialize:
            db.execute("""
                INSERT INTO runs (assignment_id, run_id, stage, assignment_json)
                VALUES (?, ?, ?, ?) ON CONFLICT (assignment_id) DO NOTHING
            """, expected)
        rows = db.execute("SELECT assignment_id, run_id, stage, assignment_json FROM runs").fetchall()
        if [tuple(row) for row in rows] != [expected]:
            raise ValueError("the isolated ledger does not contain exactly the authorized diagnostic reservation")
    jobs = database_rows(backend.path, "SELECT run_id, assignment_json FROM jobs")
    if jobs not in ([], [(RUN_ID, expected[3])]):
        raise ValueError("the isolated job store does not match the diagnostic reservation")
    return backend, ledger


def collect(replay, backend, ledger):
    with p3_run.control_lock(replay.root, "controller"):
        rerun.recover(replay.root, backend, ledger, replay.public, replay.binding)
        status = backend.lookup(RUN_ID)
        if status is not None:
            ledger.observe_job(RUN_ID, status)
        elif ledger.stage_records("P3a")[0]["state"] != "reserved":
            raise BackendError("the previously observed diagnostic job is missing")
    return status


def report(replay, status):
    output = {"generation": rerun.GENERATION, "kind": replay.request["kind"], "study_stage": "P3a",
              "original_run_id": ORIGINAL_RUN, "run_id": RUN_ID, "primary_analysis_eligible": False,
              "status": status.state if status is not None else "reserved"}
    if status is not None and status.state == "finished":
        directory = replay.root / "runs" / RUN_ID
        receipt, checksum = p3_inputs.load(directory / "structured-submission.json")
        if (receipt["run_id"] != RUN_ID or receipt["record_sha256"] != status.result["record_sha256"]
                or receipt["submission_sha256"] != status.result["final_submission_sha256"]):
            raise ValueError("the diagnostic terminal submission receipt does not match its backend result")
        output.update(stop_reason=status.result["stop_reason"], record_sha256=status.result["record_sha256"],
                      submission_sha256=receipt["submission_sha256"],
                      submission_matches_fixed_schema=receipt["submission_matches_fixed_schema"],
                      submission_receipt_sha256=checksum,
                      operation_receipts_sha256=digest((directory / "operations.jsonl").read_bytes()))
    return output


def run(replay, backend, ledger, tool_root):
    with p3_run.control_lock(rerun.ROOT, "controller", blocking=False) as controlling:
        if not controlling:
            raise rerun.PreTurnHold("the primary controller is active")
        with p3_run.control_lock(rerun.ROOT, "worker", blocking=False) as idle:
            if not idle or database_rows(rerun.ROOT / "jobs.sqlite3", "SELECT 1 FROM jobs WHERE state IN ('accepted', 'running')"):
                raise rerun.PreTurnHold("the primary worker or an accepted primary run is active")
            status = collect(replay, backend, ledger)
            if status is not None and status.state in ("running", "finished"):
                return report(replay, status)
            quota, observation = rerun.preflight(replay.root, workspace_root=rerun.ROOT)
            ledger.record_quota("P3a", quota)
            if quota.status != "available":
                return report(replay, status) | {"preflight": observation, "status": "waiting_quota"}
            status = backend.accept(RUN_ID, replay.assignment)
            ledger.observe_job(RUN_ID, status)
            with p3_run.control_lock(replay.root, "worker"):
                result = rerun.work(replay.root, backend, ledger, replay.registration, replay.public, replay.binding,
                                    "P3a", tool_root, None, workspace_root=rerun.ROOT, prepare_delivery=replay.prepare_delivery)
            return report(replay, collect(replay, backend, ledger)) | {"worker_status": result["status"]} | (
                {"worker_hold": result["reason"]} if "reason" in result else {})


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "init", "collect", "run"))
    parser.add_argument("--tool-root", type=Path)
    args = parser.parse_args()
    if (args.action == "run") != (args.tool_root is not None):
        parser.error("--tool-root is required only for run")
    try:
        replay = registered_replay()
        if args.action == "verify":
            with TemporaryDirectory(prefix="wmv-p3-diagnostic-verify-") as temporary:
                _, parent, _ = replay.prepare_delivery(replay.assignment, Path(temporary) / "input", None)
            output = report(replay, None) | {"status": "verified", "preparation_run_id": parent["run_id"],
                "prompt_sha256": replay.request["original_prompt"]["sha256"],
                "distribution_sha256": replay.request["original_distribution"]["sha256"]}
        else:
            backend, ledger = open_state(replay, initialize=args.action == "init")
            output = (run(replay, backend, ledger, args.tool_root) if args.action == "run"
                      else report(replay, collect(replay, backend, ledger)))
    except rerun.PreTurnHold as hold:
        output = {"run_id": RUN_ID, "primary_analysis_eligible": False, "status": "held_preflight", "reason": str(hold)}
    except (BackendError, OSError, sqlite3.Error, ValueError, KeyError) as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
