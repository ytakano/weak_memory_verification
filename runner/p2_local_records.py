"""Index the recorded public P2 fixtures using the common run fields."""

import argparse
import json
from pathlib import Path

from .p2_inputs import CASE_ID, REPO


def base(run_id, mode, *, phase, case_id, method, condition, source_sha256):
    return {
        "run_id": run_id, "study_stage": "P2", "execution_mode": mode,
        "counts_in_pilot_or_evaluation": False, "assignment_id": None, "retry_of_run_id": None,
        "protocol_version": "1.6", "evaluation_group": None, "phase": phase, "method": method,
        "skill_condition": condition, "condition": f"{method}-{condition}" if condition else None,
        "component": "公開試験fixture", "implementation_series_id": None, "case_id": case_id,
        "family_id": None, "preparation_trial_id": None, "pre_change_analysis_run_id": None,
        "replicate": 1, "source_commit": None, "source_language": None, "source_sha256": source_sha256,
        "baseline_sha256": None, "property_id": None, "reference_memory_model": None,
        "parameters": {}, "bounds": {}, "assumptions": [],
        "agent": {
            "model_id": None, "settings": {}, "prompt_sha256": None, "scaffold_commit": None,
            "cli_version": None, "auth_mode": None, "concurrency_limit": None,
        },
        "verification": {
            "tool_versions": {}, "input_route": None, "covers_reference": None,
            "coverage_evidence": None, "allowed_by_reference": None, "admissibility_evidence": None,
            "exploration_calls_log": None, "exploration_outcome": "not_started",
            "tool_exploration_completed": None, "reference_scope_verified": None,
            "mapping_file": None, "artifact_sha256": None,
        },
        "skill": {
            "version": None, "content_sha256": None, "reference_hashes": {},
            "activation_mode": "explicit" if condition == "S1" else "absent",
            "loaded_at": None, "access_log": None, "development_evidence_manifest": None,
        },
        "usage": {
            "provider_raw_records": None, "input_tokens_total": None, "input_tokens_cached": None,
            "output_tokens_total": None, "reasoning_tokens_reported": None, "total_tokens": None,
            "token_limit": None, "last_observed_tokens": None, "plan_usage_observations_file": None,
            "elapsed_seconds": None, "tool_cpu_seconds": None, "memory_limit_method": None,
            "memory_limit_bytes": None, "peak_memory_bytes": None, "tool_invocations_file": None,
            "external_interventions": [],
        },
        "result": {
            "agent_conclusion": None, "evidence_kind": "public runner fixture", "stop_reason": None,
            "findings_file": None, "final_submission_file": None,
        },
        "evaluation": {
            "artifact_accepted": None, "confirmed_target_bug": None, "false_positive_count": None,
            "incorrect_safe_claim": None, "adjudication_record": None,
        },
    }


def isolation_runs(path, *, staged):
    evidence = json.loads((REPO / path).read_bytes())
    for index, trial in enumerate(evidence["runs"]):
        result = trial["result"]
        run_id = result["run_id"]
        condition = trial["condition"] if trial["condition"] in ("S0", "S1") else "S0"
        source_sha256 = result.get("read_case_sha256") if staged else evidence["public_input_sha256"]["litmus.c"]
        entry = base(run_id, "docker_fixture", phase="analysis", case_id=CASE_ID if staged else "public-litmus",
                     method="A0", condition=condition, source_sha256=source_sha256)
        reference = f"{path}#/runs/{index}"
        entry["fixture_evidence"] = reference
        cgroup = trial["cgroup_after_workload_exit"]
        entry["usage"].update(
            elapsed_seconds=trial.get("elapsed_seconds_until_recovery"),
            memory_limit_method="cgroup_v2", memory_limit_bytes=cgroup["memory.max"],
            peak_memory_bytes=cgroup["memory.peak"],
            trial_cpu_seconds=cgroup["cpu.stat"]["usage_usec"] / 1_000_000,
            tool_invocations_file=reference if "reaped_after_stop" in result else None,
            total_missing_reason="no_model_in_local_fixture",
        )
        skill = result.get("skill") or {}
        if condition == "S1":
            entry["skill"].update(
                version="P2-read-fixture", content_sha256=skill.get("sha256"),
                loaded_at=skill.get("read_at") or skill.get("loaded_at"), access_log=reference,
                read_tokens=None, estimated_read_tokens=skill.get("estimated_token_count"),
                read_token_method=skill.get("token_count_method"),
            )
        stop = trial.get("stop_reason") if staged else ("OOM" if trial["condition"] == "OOM" else "REVIEW_COMPLETED")
        final = "last_valid_submission" if staged else "result/final_submission"
        entry["result"].update(stop_reason=stop, final_submission_file=f"{reference}/{final}")
        yield entry


def recovery_runs(path):
    evidence = json.loads((REPO / path).read_bytes())
    for run_id, job in evidence["jobs"].items():
        assignment = json.loads(job["assignment_json"])
        result = json.loads(job["result_json"])
        entry = base(run_id, "durable_local_worker", phase=assignment["phase"], case_id=assignment["case_id"],
                     method=assignment["method"], condition=assignment["skill_condition"],
                     source_sha256=assignment["case_sha256"])
        entry.update(assignment_id=assignment["assignment_id"], fixture_evidence=f"{path}#/jobs/{run_id}")
        directory = Path(path).parent / "runs" / run_id
        entry["usage"].update(simulated_usage=result["usage"], total_missing_reason="no_model_in_local_fixture")
        entry["result"].update(
            stop_reason=result["stop_reason"], stop_trigger=result["target_stop_trigger"],
            final_submission_file=(directory / result["final_submission_file"]).as_posix(),
            submission_history=(directory / result["submission_history_file"]).as_posix(),
        )
        yield entry


def verifier_runs(path):
    evidence = json.loads((REPO / path).read_bytes())
    for method, grouped in evidence["methods"].items():
        for index, call in enumerate(grouped["runs"]):
            source_name, source_digest = next(iter(call["input_sha256"].items()))
            entry = base(call["run_id"], "docker_fixed_verifier", phase="analysis", case_id=call["diagnostic_case"],
                         method=method, condition="S0", source_sha256=source_digest)
            reference = f"{path}#/methods/{method}/runs/{index}"
            entry["fixture_evidence"] = reference
            entry["verification"].update(input_route=source_name, exploration_calls_log=reference)
            entry["usage"].update(
                elapsed_seconds=call["elapsed_seconds_at_last_sample"], tool_cpu_seconds=call["tool_cpu_seconds"],
                memory_limit_method="cgroup_v2", memory_limit_bytes=call["cgroup_last_sample"]["memory.max"],
                peak_memory_bytes=call["cgroup_last_sample"]["memory.peak"],
                tool_invocations_file=reference, total_missing_reason="no_model_in_local_fixture",
            )
            entry["result"].update(stop_reason="TOOL_EXPLORATION_COMPLETED" if call["exit_code"] == 0 else "UNKNOWN",
                                   diagnostic_exit_code=call["exit_code"])
            yield entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recovery_evidence", type=Path, help="public recovery evidence, relative to the repo")
    args = parser.parse_args()
    rows = [
        *isolation_runs("environment/p2-isolation/staged-evidence.json", staged=True),
        *isolation_runs("environment/p2-isolation/oom-replay.json", staged=False),
        *verifier_runs("environment/p2-isolation/verifier-evidence.json"),
        *recovery_runs(args.recovery_evidence.as_posix()),
    ]
    for row in rows:
        print(json.dumps(row, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
