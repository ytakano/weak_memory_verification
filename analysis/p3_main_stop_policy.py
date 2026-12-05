"""Validate the main resource policy without loading case inputs or launching a run."""

import argparse
import hashlib
import json
from pathlib import Path

from runner.p2_resources import PHASE_LIMITS


ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "protocol/p3/main-stopping-amendment-03.json"
POLICY_ID = "P3-main-stopping-amendment-03"
REFERENCE_PATHS = {
    "prior_main_stopping_amendment": "protocol/p3/main-stopping-amendment-02.json",
    "initial_main_stopping_amendment": "protocol/p3/main-stopping-amendment-01.json",
    "plan": "plan.md",
    "pilot_preregistration": "protocol/p3/preregistration.json",
    "base_analysis_settings": "protocol/p3/analysis-settings.json",
    "historical_freeze_evidence": "adjudication/p3/P3c-freeze-evidence.json",
    "historical_freeze_decision_draft": "adjudication/p3/P3c-freeze-decision-draft.json",
}


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_main_stop_policy(path=None):
    """Load the main-only amendment and verify its immutable provenance."""
    policy = json.loads(Path(path or POLICY_PATH).read_bytes())
    if (policy["schema_version"] != 1 or policy["id"] != POLICY_ID
            or policy["protocol_version"] != "1.7" or policy["authorized_by"] != "user"
            or policy["authorization"] != "CPU上限も不要。時間、トークン量、CPU利用料がわかればよい。メモリ上限は必要。"
            or policy["measurement_authorizations"] != ["メモリ使用量も記録。", "CPU秒でよい"]):
        raise ValueError("Unexpected main stopping amendment identity or authorization")
    if policy["scope"] != {"A": ["E0", "E1", "E2", "X7", "X13"], "B": ["E1"]}:
        raise ValueError("Main stopping amendment scope differs from approved scope")
    if set(policy["references"]) != set(REFERENCE_PATHS):
        raise ValueError("Main stopping amendment provenance is incomplete")
    for name, relative_path in REFERENCE_PATHS.items():
        reference = policy["references"][name]
        if reference["path"] != relative_path or reference["sha256"] != _sha256(ROOT / relative_path):
            raise ValueError(f"Main stopping amendment reference mismatch: {name}")

    expected_phases = {
        phase: {
            "token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
            "memory_bytes": limits["memory_bytes"], "swap_limit_bytes": 0,
        }
        for phase, limits in PHASE_LIMITS.items()
    }
    if policy["phases"] != expected_phases:
        raise ValueError("Main phases must enforce the registered memory limit with zero swap and no token, elapsed-time or Tool CPU ceiling")
    schedule = policy["schedule"]
    if (schedule["concurrency"] != 1 or schedule["minimum_remaining_percent"] != 20
            or schedule["elapsed_hours_upper_bound"] is not None):
        raise ValueError("Main schedule requires the registered quota floor and no elapsed-hours ceiling")
    if policy["usage"]["role"] != "secondary_cost_outcome" or policy["primary_rq1"]["case_analysis_limits"] != "analysis":
        raise ValueError("Main analysis requires a resource-limited RQ1 with token cost as a secondary outcome")
    if set(policy["usage"]["resource_accounting"]) != {
        "elapsed_seconds", "trial_cpu_seconds", "tool_cpu_seconds", "trial_memory_peak_bytes",
        "verification_memory_peak_bytes", "memory_enforcement",
    }:
        raise ValueError("Main measurements must cover elapsed time, CPU seconds and memory")

    x7 = policy["auxiliary"]["X7"]
    x13 = policy["auxiliary"]["X13"]
    if set(policy["auxiliary"]) != {"X7", "X13"} or x7["phase"] != "analysis" or x13["phase"] != "analysis":
        raise ValueError("Auxiliary trials must share main analysis limits")
    if x7["static_triage_elapsed_seconds"] != 600 or any("token" in key for key in (*x7, *x13)):
        raise ValueError("X7 triage must use 600 elapsed seconds and no auxiliary token limit")
    return policy


def main_runtime_limits(policy, phase):
    """Return a copy of the amended main runtime limits for a registered phase."""
    return dict(policy["phases"][phase])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, default=POLICY_PATH)
    args = parser.parse_args()
    try:
        policy = load_main_stop_policy(args.policy)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Invalid main stopping policy: {error}\n")
    print(json.dumps({"sha256": _sha256(args.policy), "policy": policy}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
