"""Measure both public P3 rerun phases on dedicated fixture cgroups."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID

from p4_verifiers import P4VerificationBroker
from test_p3_verifiers import FixtureInputs, REPO
from runner.p2_resources import SystemTrialScope, TrialScope
from runner.p3_rerun_launch import GENERATION, PHASE_LIMITS


TOOL_ROOT = os.environ.get("WMV_P2_TOOL_TEST_ROOT")
SLICE_IDS = os.environ.get("WMV_P3_RERUN_FIXTURE_IDS")
DESTINATION = os.environ.get("WMV_P3_RERUN_FIXTURE_EVIDENCE")


@unittest.skipUnless(TOOL_ROOT and SLICE_IDS, "requires the pinned public tools and six dedicated fixture slices")
class P3RerunVerifierFixture(unittest.TestCase):
    def test_public_models_in_both_resource_phases(self):
        public = REPO / "benchmark/public/memory-model"
        c_source = (public / "litmus.c").read_text()
        rust_source = (public / "rust/litmus.rs").read_text()
        routes = {
            "A1": [("verify_loom", "pub fn check(bound: usize) { let t = loom::thread::spawn(move || bound);"
                    " assert_eq!(t.join().unwrap(), 3); }", "3", 0)],
            "A2": [("verify_miri_genmc", rust_source.replace("P0_MM_CASE", "WMV_BOUND"), "2", 0),
                   ("verify_genmc_c", "#define CASE 2\n" + c_source, "3", 42)],
            "A3": [("verify_dartagnan", "#define CASE 91\n" + c_source, "4", 0)],
        }
        ids = SLICE_IDS.split(",")
        self.assertEqual(len(ids), 6)
        self.assertEqual(len(set(ids)), 6)
        self.assertTrue(all(str(UUID(run_id)) == run_id for run_id in ids))
        pairs = [(phase, method) for phase in PHASE_LIMITS for method in routes]
        measurements = []
        for (phase, method), run_id in zip(pairs, ids, strict=True):
            with self.subTest(phase=phase, method=method), TemporaryDirectory() as temporary:
                limits = PHASE_LIMITS[phase]
                memory = limits["memory_bytes"]
                trial = SystemTrialScope.trial(run_id, memory)
                broker = P4VerificationBroker(FixtureInputs(), method, TOOL_ROOT, trial=trial,
                                               limits={"memory_bytes": memory, "wall_seconds": None, "cpu_seconds": None},
                                               assignment={"stage": "P3-rerun-01-fixture"}, input_root=temporary,
                                               run_directory=temporary)
                broker.preflight()
                calls = []
                for operation, source, bound, code in routes[method]:
                    result = broker.invoke(operation, {"source": source, "mapping": "public fixture", "bound": bound})
                    self.assertEqual(result["exit_code"], code, result["log"])
                    self.assertIsNone(result["budget_trigger"])
                    self.assertIn(f"/{trial.docker_parent}/", result["host_cgroup"])
                    self.assertEqual(result["docker_network_mode"], "none")
                    self.assertTrue(all(mode is False for mode in result["mount_writable"].values()))
                    self.assertIn(result["memory_peak_coverage"], ("complete", "last_sample", "missing"))
                    if result["memory_peak_coverage"] == "complete":
                        self.assertGreater(result["peak_memory_bytes"], 0)
                        self.assertGreaterEqual(result["tool_cpu_seconds"], 0)
                    else:
                        self.assertIsNone(result["peak_memory_bytes"])
                        self.assertIsNone(result["tool_cpu_seconds"])
                    self.assertEqual(result["cgroup_before"]["memory.max"], memory)
                    self.assertEqual(result["cgroup_before"]["memory.swap.max"], 0)
                    calls.append(result | {"operation": operation})
                after = trial.recover_after_exit()
                trial.remove()
                self.assertGreater(after["cpu_usage_usec"], trial.before["cpu_usage_usec"])
                self.assertGreater(after["peak_memory_bytes"], 0)
                measurements.append({"phase": phase, "method": method, "run_id": run_id, "effective_limits": limits,
                                     "before": trial.before, "after_exit": after, "calls": calls})

        static = []
        for phase, limits in PHASE_LIMITS.items():
            with self.subTest(phase=phase, method="A0"):
                trial = TrialScope().trial(f"fixture-{phase}-{os.getpid()}", limits["memory_bytes"])
                try:
                    # Read membership inside the controlled process and touch pages for peak accounting.
                    process = subprocess.run(trial.command(sys.executable, "-I", "-B", "-c",
                        "from pathlib import Path\n"
                        "data = bytearray(4 * 2**20)\n"
                        "for i in range(0, len(data), 4096): data[i] = 7\n"
                        "print(Path('/proc/self/cgroup').read_text().strip())\n"),
                        check=True, capture_output=True, text=True, timeout=10)
                    after = trial.recover_after_exit()
                    self.assertTrue(process.stdout.strip().endswith(f"/{trial.path.name}"))
                    self.assertEqual(after["effective_memory_limit_bytes"], limits["memory_bytes"])
                    self.assertEqual(after["effective_swap_limit_bytes"], 0)
                    self.assertGreater(after["cpu_usage_usec"], trial.before["cpu_usage_usec"])
                    self.assertGreater(after["peak_memory_bytes"], 0)
                    static.append({"phase": phase, "method": "A0", "effective_limits": limits,
                                   "host_cgroup": process.stdout.strip(), "before": trial.before, "after_exit": after})
                finally:
                    trial.remove()
        self.assertEqual(len(measurements), 6)
        self.assertEqual(len(static), 2)
        if DESTINATION is not None:
            path = Path(DESTINATION)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as output:
                json.dump({"generation": GENERATION, "fixture": True, "verification": measurements, "static": static},
                          output, ensure_ascii=False, indent=2)
                output.write("\n")
