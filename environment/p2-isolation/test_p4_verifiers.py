"""Exercise P4 measurements with synthetic samples and the fixed public models."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from p4_verifiers import P4VerificationBroker
from test_p3_verifiers import FixtureInputs, REPO
from runner.p2_resources import SystemTrialScope


MEMORY = 16 * 2**30
TOOL_ROOT = os.environ.get("WMV_P2_TOOL_TEST_ROOT")
SLICE_IDS = os.environ.get("WMV_P4_FIXTURE_SLICE_IDS")
LIMITS = {"memory_bytes": MEMORY, "wall_seconds": None, "cpu_seconds": None}


def measurement(cpu, peak):
    return {"cpu.stat": {"usage_usec": cpu}, "memory.peak": peak}


class P4VerifierTest(unittest.TestCase):
    def test_peak_completeness_requires_post_exit_read(self):
        before, last, final = measurement(20, 100), measurement(50, 200), measurement(55, 250)
        for readings, expected in (
            ((last, final), ("complete", 250, 250, 35 / 1e6)),
            ((last, None), ("last_sample", None, 200, None)),
            ((None, None), ("missing", None, None, None)),
        ):
            with self.subTest(expected=expected), TemporaryDirectory() as temporary:
                broker = P4VerificationBroker(FixtureInputs(), "A1", temporary, trial=None, limits=LIMITS,
                                               assignment={"stage": "P4-fixture"}, input_root=temporary,
                                               run_directory=temporary)
                states = [{"Running": True}, {"Running": False, "ExitCode": 0, "OOMKilled": False}]
                with patch("p4_verifiers.inspect", side_effect=states), patch("p4_verifiers.reading", side_effect=readings):
                    result = broker._monitor(None, "fixture", Path(temporary), None, before)
                actual = tuple(result[key] for key in ("memory_peak_coverage", "peak_memory_bytes",
                                                       "last_observed_peak_memory_bytes", "tool_cpu_seconds"))
                self.assertEqual(actual, expected)

    @unittest.skipUnless(TOOL_ROOT and SLICE_IDS, "requires fixed tools and three P4 fixture slices")
    def test_public_models_in_p4_trial_cgroups(self):
        public = REPO / "benchmark/public/memory-model"
        c_source = (public / "litmus.c").read_text()
        routes = {
            "A1": [("verify_loom", "pub fn check(bound: usize) { let t = loom::thread::spawn(move || bound);"
                    " assert_eq!(t.join().unwrap(), 3); }", "3", 0)],
            "A2": [("verify_miri_genmc", (public / "rust/litmus.rs").read_text().replace("P0_MM_CASE", "WMV_BOUND"),
                    "2", 0), ("verify_genmc_c", "#define CASE 2\n" + c_source, "3", 42)],
            "A3": [("verify_dartagnan", "#define CASE 91\n" + c_source, "4", 0)],
        }
        measurements = []
        for (method, calls), run_id in zip(routes.items(), SLICE_IDS.split(","), strict=True):
            with self.subTest(method=method), TemporaryDirectory() as temporary:
                trial = SystemTrialScope.trial(run_id, MEMORY)
                broker = P4VerificationBroker(FixtureInputs(), method, TOOL_ROOT, trial=trial, limits=LIMITS,
                                               assignment={"stage": "P4-fixture"}, input_root=temporary,
                                               run_directory=temporary)
                broker.preflight()
                for operation, source, bound, code in calls:
                    result = broker.invoke(operation, {"source": source, "mapping": "public fixture", "bound": bound})
                    self.assertEqual(result["exit_code"], code, result["log"])
                    self.assertIsNone(result["budget_trigger"])
                    self.assertIn(f"/{trial.docker_parent}/", result["host_cgroup"])
                    self.assertIn(result["memory_peak_coverage"], ("complete", "last_sample", "missing"))
                    if result["memory_peak_coverage"] == "complete":
                        self.assertGreater(result["peak_memory_bytes"], 0)
                    self.assertEqual(result["cgroup_before"]["memory.max"], MEMORY)
                    self.assertEqual(result["cgroup_before"]["memory.swap.max"], 0)
                    measurements.append({"method": method, "operation": operation, **result})
                after = trial.recover_after_exit()
                self.assertGreater(after["cpu_usage_usec"], trial.before["cpu_usage_usec"])
                self.assertGreater(after["peak_memory_bytes"], 0)
                trial.remove()
        destination = os.environ.get("WMV_P4_FIXTURE_EVIDENCE")
        if destination is not None:
            with Path(destination).open("x", encoding="utf-8") as output:
                json.dump(measurements, output, ensure_ascii=False, indent=2)
                output.write("\n")
