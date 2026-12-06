"""Verify the single authorized diagnostic controller with local fixtures."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import p3_rerun as rerun, p3_rerun_diagnostic as diagnostic
from .codex_launch import RunEvidence
from .p3_inputs import case_for, digest, prompt
from .recovery import QuotaObservation


class DiagnosticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registration, cls.public, cls.binding = rerun.registered_plan()

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.primary = self.root / "primary"
        self.primary_backend, self.primary_ledger = rerun.open_state(self.primary, self.binding, initialize=True)
        self.original = next(row for row in self.binding["assignments"]
                             if row["stage"] == "P3a" and row["launch_rank"] == 34)
        self.assignment = self.original | {"primary_analysis_eligible": False, "supplemental_diagnostic": {"fixture": True}}
        self.preparation = {"run_id": "synthetic-parent"}
        self.replay = diagnostic.Replay(self.root / "diagnostic", {"kind": "synthetic"}, self.registration,
            self.public, self.binding | {"assignments": [self.assignment]}, {"preparation": self.preparation})
        self.backend, self.ledger = diagnostic.open_state(self.replay, initialize=True)

    def test_exact_reconstructed_distribution_and_prompt_are_required(self):
        distribution = {"files": [{"path": "case.md", "sha256": "synthetic"}]}
        receipt = self.root / "synthetic-inputs.json"
        diagnostic.write_json(receipt, distribution)
        request = self.replay.request
        request.update(original_distribution={"sha256": digest(receipt.read_bytes())},
                       original_prompt={"sha256": digest(prompt(self.original).encode())})
        with (patch("analysis.p3_rerun_acceptance.load_preparation_handoff", return_value=(self.preparation, {})),
              patch.object(rerun.p3_rerun_inputs, "stage", return_value=distribution) as stage):
            staged = self.root / "inputs"
            actual = self.replay.prepare_delivery(self.assignment, staged, None)
            self.assertEqual(actual, (distribution, self.preparation, prompt(self.original)))
            self.assertEqual(stage.call_args.args[1], {key: value for key, value in self.original.items()
                                                      if key not in ("generation", "launch_rank")})
            for key in ("original_distribution", "original_prompt"):
                with self.subTest(key=key), patch.dict(request, {key: {"sha256": "wrong"}}):
                    with self.assertRaisesRegex(ValueError, "differ"):
                        self.replay.prepare_delivery(self.assignment, staged, None)

    def test_shared_worker_and_pending_primary_job_hold_diagnostic(self):
        with (patch.object(rerun, "ROOT", self.primary), patch.object(rerun, "preflight") as preflight,
              rerun.p3_run.control_lock(self.primary, "worker")):
            with self.assertRaisesRegex(rerun.PreTurnHold, "primary worker"):
                diagnostic.run(self.replay, self.backend, self.ledger, self.root)
            preflight.assert_not_called()
        primary_run = self.primary_ledger.reserve(self.original)["run_id"]
        self.primary_backend.accept(primary_run, self.original)
        with patch.object(rerun, "ROOT", self.primary):
            with self.assertRaisesRegex(rerun.PreTurnHold, "primary worker"):
                diagnostic.run(self.replay, self.backend, self.ledger, self.root)
        self.assertIsNone(self.backend.lookup(diagnostic.RUN_ID))

    def test_separate_fixed_reservation_and_single_terminal_start(self):
        def work_fixture(root, backend, ledger, registration, public, binding, stage, tool_root, release_path, **options):
            self.assertEqual(root, self.replay.root)
            self.assertEqual(options["workspace_root"], self.primary)
            self.assertEqual(options["prepare_delivery"], self.replay.prepare_delivery)
            self.assertEqual((stage, release_path), ("P3a", None))

            def finish(run_id, assignment, directory):
                self.assertEqual(run_id, diagnostic.RUN_ID)
                self.assertEqual(assignment, self.assignment)
                evidence = RunEvidence(directory, run_id, stage)
                evidence.edit_submission("submit", {"text": '{"conclusion":"UNKNOWN"}'}, "fixture")
                rerun.publish(directory / "turn-request.json", {"generation": rerun.GENERATION, "run_id": run_id,
                              "assignment_id": assignment["assignment_id"]})
                checkpoint = {"token_limit": None, "source": case_for(public, assignment),
                              "input_pins": binding["pins"][stage], "scaffold_sha256": None}
                return rerun.finish_run(run_id, assignment, directory, checkpoint, {"stop_reason": "REVIEW_COMPLETED"})

            result = backend.work_next(finish)
            return {"status": result.state}

        primary_before = {path: path.read_bytes() for path in (self.primary_backend.path, self.primary_ledger.path)}
        with (patch.object(rerun, "ROOT", self.primary), patch.object(rerun, "work", side_effect=work_fixture) as work,
              patch.object(rerun, "preflight", side_effect=[(QuotaObservation("unknown"), {}),
                                                           (QuotaObservation("available"), {})]) as preflight):
            first = diagnostic.run(self.replay, self.backend, self.ledger, self.root)
            self.assertEqual(first["status"], "waiting_quota")
            self.assertIsNone(self.backend.lookup(diagnostic.RUN_ID))
            result = diagnostic.run(self.replay, self.backend, self.ledger, self.root)
            again = diagnostic.run(self.replay, self.backend, self.ledger, self.root)
        self.assertEqual(work.call_count, 1)
        self.assertEqual(preflight.call_count, 2)
        self.assertEqual((result["status"], again["status"]), ("finished", "finished"))
        self.assertEqual(result["record_sha256"], again["record_sha256"])
        self.assertIs(result["primary_analysis_eligible"], False)
        self.assertIs(result["submission_matches_fixed_schema"], False)
        self.assertIsNone(self.primary_backend.lookup(diagnostic.RUN_ID))
        self.assertEqual({path: path.read_bytes() for path in primary_before}, primary_before)
        row = diagnostic.database_rows(self.backend.path, "SELECT run_id, starts FROM jobs")
        self.assertEqual(row, [(diagnostic.RUN_ID, 1)])

    def test_recovers_sent_diagnostic_without_second_launch(self):
        self.backend.accept(diagnostic.RUN_ID, self.assignment)

        def interrupted(run_id, assignment, directory):
            RunEvidence(directory, run_id, "P3a")
            rerun.publish(directory / "turn-request.json", {"generation": rerun.GENERATION, "run_id": run_id,
                          "assignment_id": assignment["assignment_id"]})
            raise RuntimeError("synthetic interruption after the durable turn marker")

        with self.assertRaisesRegex(RuntimeError, "after the durable turn marker"):
            self.backend.work_next(interrupted)
        status = diagnostic.collect(self.replay, self.backend, self.ledger)
        self.assertEqual(status.state, "finished")
        recovered = diagnostic.report(self.replay, status)
        self.assertEqual(recovered["stop_reason"], "INFRASTRUCTURE_ERROR")
        self.assertIsNone(recovered["submission_sha256"])
        self.assertIsNone(self.backend.work_next(interrupted))
