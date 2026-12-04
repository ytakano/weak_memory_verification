import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import p2_run
from .durable_backend import DurableBackend
from .recovery import Ledger, QuotaObservation, reconcile


class P2WorkerTest(unittest.TestCase):
    def test_shared_scope_preflight_holds_the_id_and_worker_publishes_only_its_method(self):
        manifest = json.loads(p2_run.VERIFICATION_ASSIGNMENTS.read_bytes())
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            backend = DurableBackend.create(root)
            ledger = Ledger(root / "runs")
            before = {"memory_limit_method": "cgroup_v2", "memory_limit_bytes": 8 * 2**30,
                      "peak_memory_bytes": 0}
            trial = Mock()
            trial.before = before
            trial.recover_after_exit.return_value = before | {"peak_memory_bytes": 4096}
            broker_class = p2_run._broker_modules()[1]

            async def quota(path, **kwargs):
                p2_run.write_json(path, {"status": "available"})
                return QuotaObservation("available")

            async def session(**kwargs):
                method = kwargs["broker"].method
                self.assertIs(kwargs["cgroup"], trial)
                self.assertEqual(tuple(tool for tool in kwargs["broker"].operations if tool.startswith("verify_")),
                                 p2_run.DIAGNOSTIC_TOOLS[method])
                for index, operation in enumerate(p2_run.DIAGNOSTIC_TOOLS[method], 1):
                    self.assertIn(operation, kwargs["prompt"])
                    p2_run.write_json(kwargs["run_directory"] / f"verification-{index:04d}.json", {
                        "operation": operation, "diagnostic_case": "fixture", "run_id": f"fixture-{operation}",
                        "pinned_tool_sha256": {},
                    })
                return {"tools": list(kwargs["broker"].operations), "stop_reason": "UNKNOWN"}

            with (
                patch.object(p2_run.subprocess, "run",
                             return_value=SimpleNamespace(stdout=f"codex-cli {p2_run.CLI_VERSION}\n")),
                patch.object(p2_run.SystemTrialScope, "trial", return_value=trial) as open_trial,
                patch.object(broker_class, "preflight"),
                patch.object(p2_run, "observe_quota", side_effect=quota) as quota_read,
                patch.object(p2_run, "run_session", side_effect=session),
            ):
                for assignment in manifest["assignments"]:
                    method = assignment["method"]
                    rows = reconcile(ledger, backend, manifest, "P2", QuotaObservation("available"), new_start_limit=1)
                    accepted, = [row for row in rows if row["state"] == "accepted"]
                    self.assertEqual(accepted["assignment_id"], assignment["assignment_id"])
                    run_id = accepted["run_id"]
                    if method == "A1":
                        open_trial.side_effect = RuntimeError("scope unavailable")
                        with self.assertRaisesRegex(RuntimeError, "scope unavailable"):
                            p2_run._work(root, backend, manifest, root)
                        self.assertEqual(backend.lookup(run_id).state, "accepted")
                        quota_read.assert_not_called()
                        open_trial.side_effect = None
                    self.assertEqual(p2_run._work(root, backend, manifest, root)["status"], "finished")
                    record = json.loads((root / "runs" / run_id / "record.json").read_bytes())
                    self.assertEqual(record["study_stage"], "P2")
                    self.assertFalse(record["counts_in_pilot_or_evaluation"])
                    self.assertEqual(record["run_id"], run_id)
                    self.assertEqual([call["operation"] for call in record["verification"]["fixed_public_diagnostics"]],
                                     list(p2_run.DIAGNOSTIC_TOOLS[method]))
                    self.assertEqual(record["usage"]["peak_memory_bytes"], 4096)
