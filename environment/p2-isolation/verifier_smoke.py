#!/usr/bin/env python3
"""Test the per-method P2 operation allowlist and the fixed Docker verifiers."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from trial import Denied, InputBroker
from verifiers import DIAGNOSTICS, OPERATIONS, VerificationBroker


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from runner.p2_inputs import stage_inputs


LIMITS = {"memory_bytes": 1024**3, "wall_seconds": 25, "cpu_seconds": 20}
EXPECTED = {
    "verify_loom": (0, ("checkpoint_interval: 20000", "Completed in 99 iterations")),
    "verify_miri_genmc": (0, ("Verification complete with 3 executions. No errors found.",)),
    "verify_genmc_c": (42, ("Transformation complete", "Safety violation")),
    "verify_dartagnan": (0, ("Program compiled to C11", "Result: UNKNOWN", "Result: PASS")),
}


def expect_denied(broker, operation, arguments):
    try:
        broker.invoke(operation, arguments)
    except Denied as error:
        return str(error)
    raise AssertionError(f"method unexpectedly permitted {operation}")


def smoke(tool_root):
    checks = {}
    with TemporaryDirectory(prefix="p2-isolation-verifier-smoke.", dir="/tmp") as temporary:
        for method in ("A0", "A1", "A2", "A3"):
            stage = Path(temporary) / method
            distribution = stage_inputs(stage, method, "S0")
            broker = VerificationBroker(InputBroker(stage, distribution), method, tool_root, stage, limits=LIMITS)
            allowed = OPERATIONS.get(method, ())
            expected_published = {"list_inputs", "read_input", "search_input", *allowed}
            if set(broker.operations) != expected_published:
                raise AssertionError(f"unexpected published operation set: {broker.operations}")
            rejected = {
                operation: expect_denied(broker, operation, {})
                for operation in ("shell", "compile", "read_file", "write_file", *DIAGNOSTICS)
                if operation not in allowed
            }
            runs = []
            for operation in allowed:
                rejected[f"{operation}:arguments"] = expect_denied(broker, operation, {"file": "unallowed"})
                result = broker.invoke(operation, {})
                expected_exit, required = EXPECTED[operation]
                if (result["exit_code"] != expected_exit or result["container_exit_code"] != 0
                        or any(text not in result["log"] for text in required)):
                    raise AssertionError(f"unexpected {operation} result: {json.dumps(result)}")
                if (result["budget_trigger"] is not None or result["tool_cpu_seconds"] <= 0
                        or result["cgroup_last_sample"]["memory.peak"] <= 0 or result["docker_network_mode"] != "none"):
                    raise AssertionError(f"missing execution or resource evidence: {operation}")
                if operation == "verify_dartagnan":
                    for requested, effective in ((1, "2"), (4, "4")):
                        if result["artifacts"][f"bound{requested}.csv"]["text"].split(",")[1] != effective:
                            raise AssertionError(f"A3 effective bound mismatch for request {requested}")
                runs.append(result)
            checks[method] = {"distribution": distribution, "operations": broker.operations,
                              "rejected": rejected, "runs": runs}
    return {"study_stage": "P2", "record_type": "local_docker_verifier_fixture", "limits": LIMITS,
            "provider_token_usage": None, "methods": checks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    result = smoke(args.tool_root.resolve(strict=True))
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
