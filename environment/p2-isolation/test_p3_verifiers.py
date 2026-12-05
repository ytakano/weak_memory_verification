"""Test the P3 verifier transport with synthetic source and public P0 litmus inputs."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from p3_verifiers import P3VerificationBroker, _parse
from trial import Denied
from runner.p2_resources import SystemTrialScope


REPO = Path(__file__).resolve().parents[2]
TOOL_ROOT = os.environ.get("WMV_P2_TOOL_TEST_ROOT")
SLICE_IDS = os.environ.get("WMV_P2_TOOL_TEST_SLICE_RUN_IDS")
MEMORY = 8 * 1024**3


class FixtureInputs:
    operations = ()

    def invoke(self, operation, arguments):
        raise Denied("fixture_operation_unavailable")


class P3VerifierTest(unittest.TestCase):
    def test_typed_parameters(self):
        source = {"source": "code", "mapping": "bounded toy source", "bound": "3"}
        self.assertEqual(_parse(source), ("code", "bounded toy source", "3"))
        for bound in ("0", "3; exit", "", "3\n", "-1"):
            with self.subTest(bound=bound), self.assertRaises(Denied):
                _parse(source | {"bound": bound})

    @unittest.skipUnless(TOOL_ROOT and SLICE_IDS, "requires fixed tools and three fixture-only slices")
    def test_public_models_in_trial_cgroups(self):
        public = REPO / "benchmark/public/memory-model"
        c_source = (public / "litmus.c").read_text()
        loom = """\
pub fn check(bound: usize) {
    let worker = loom::thread::spawn(move || bound);
    assert_eq!(worker.join().unwrap(), 3);
}
"""
        operations = {
            "A1": [("verify_loom", loom, "3", 0, "WMV_LOOM_DRIVER_RETURNED")],
            "A2": [
                ("verify_miri_genmc", (public / "rust/litmus.rs").read_text().replace("P0_MM_CASE", "WMV_BOUND"),
                 "2", 0, "Verification complete with 3 executions"),
                ("verify_genmc_c", "#define CASE 2\n" + c_source, "3", 42, "Safety violation"),
            ],
            "A3": [("verify_dartagnan", "#define CASE 91\n" + c_source, "4", 0, "translated.ll")],
        }
        for (method, cases), run_id in zip(operations.items(), SLICE_IDS.split(","), strict=True):
            with TemporaryDirectory(prefix="wmv-p3-verifier-fixture-") as directory:
                trial = SystemTrialScope.trial(run_id, MEMORY)
                wall_limit, cpu_limit = (None, None) if method == "A1" else (30, 20)
                adapter = P3VerificationBroker(
                    FixtureInputs(), method, TOOL_ROOT, trial=trial,
                    limits={"memory_bytes": MEMORY, "wall_seconds": wall_limit, "cpu_seconds": cpu_limit},
                    assignment={"stage": "synthetic_fixture"}, input_root=directory,
                    run_directory=directory,
                )
                adapter.preflight()
                for name, source, bound, code, output in cases:
                    with self.subTest(operation=name):
                        result = adapter.invoke(name, {"source": source, "mapping": "public fixture", "bound": bound})
                        self.assertIsNone(result["budget_trigger"], result)
                        self.assertEqual(result["exit_code"], code, result["log"])
                        self.assertIn(output, result["log"])
                        self.assertIn("/" + trial.docker_parent + "/", result["host_cgroup"])
                        self.assertIn(result["source_name"], result["model_asset_files"])
                        self.assertIn("last_observed_peak_memory_bytes", result)
                trial.remove()
