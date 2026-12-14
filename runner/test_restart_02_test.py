"""Check the restart-02 test session, inputs and submission schema with the scripted CLI.

Run: python3 -B -m unittest runner.test_restart_02_test
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest import mock

from . import restart_02_test_launch as launch
from .p2_inputs import REPO
from .restart_01_submission import RESULT_SCHEMA as TRAINING_SCHEMA, validate_submission as validate_training
from .restart_02_test_fixture import SUBMISSION, SyntheticTestBroker, synthetic_builder
from .restart_02_test_inputs import (
    ARMS, SKILL_PATH, SKILL_SOURCE, TOOL_IDS, VERIFIER_CEILING_SECONDS, VERIFY_OPERATIONS, TestBroker,
    add_common_files, manifest, schema_digest, trial_prompt,
)
from .restart_02_test_submission import RESULT_SCHEMA, validate_submission
from .recovery import QuotaObservation
from .submission_feedback import SubmissionFormatError
from .test_restart_02_launch import Cgroup


RUN_ID = "00000000-0000-4000-8000-000000000003"
UNDETERMINED = dict(SUBMISSION, conclusion="undetermined")


class TestSessionTest(unittest.IsolatedAsyncioTestCase):
    async def run_scenario(self, scenario, *, durations=None, wait_seconds=60.0, trial_seconds=600.0,
                           quota_check=None, rehearsed_pauses=0, **broker):
        self.temporary = TemporaryDirectory(prefix="wmv-restart-02-test-session-", dir="/tmp")
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        scratch, self.directory = root / "scratch", root / "run"
        scratch.mkdir()
        self.broker, self.cgroup = SyntheticTestBroker(root, durations=durations, **broker), Cgroup(scratch)
        self.launches = []
        result = await launch.run_test_session(
            run_id=RUN_ID, run_directory=self.directory, scratch=scratch, prompt="Synthetic test trial.",
            broker=self.broker, cgroup=self.cgroup, arm="no_skill_no_docs",
            command_builder=synthetic_builder(scenario, self.launches), shutdown_seconds=3,
            wait_seconds=wait_seconds, trial_seconds=trial_seconds, quota_check=quota_check,
            rehearsed_pauses=rehearsed_pauses)
        self.assertEqual(json.loads((self.directory / "claude-result.json").read_text()), result)
        return result

    def journal(self, name):
        return [json.loads(line) for line in (self.directory / name).read_text().splitlines()]

    def answers(self):
        return [(event["call"], event["tool_use_result"]) for event in self.journal("provider-events.raw.jsonl")
                if event["type"] == "user"]

    def events(self, name):
        return [row for row in self.journal("session-events.jsonl") if row["event"] == name]

    async def test_completed_verification_and_contract_dependent_submission(self):
        result = await self.run_scenario({"steps": [
            {"call": "list_inputs"},
            {"call": "verify_alpha", "arguments": {"name": "model.c"}},
            {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
        ]})
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("REVIEW_COMPLETED", None))
        self.assertEqual((result["segments"], result["verification_runs"]), (1, 1))
        answer = json.loads(self.answers()[1][1]["content"][0]["text"])
        self.assertEqual((answer["status"], answer["run"], answer["exit_code"]), ("completed", "v0001", 0))
        self.assertNotIn("private", answer)
        self.assertIn("elapsed_seconds", answer)
        rows = self.journal("operations.jsonl")
        self.assertEqual([(row["operation"], row["allowed"]) for row in rows],
                         [("list_inputs", True), ("verify_alpha", True), ("submit", True)])
        self.assertEqual(rows[1]["verification_evidence"], "verification-0001.json")
        self.assertEqual(json.loads((self.directory / "verification-0001.json").read_text())["run"], "v0001")
        session = json.loads((self.directory / "session.json").read_text())
        self.assertEqual((session["stage"], session["arm"], session["submission_validation"]["version"]),
                         ("test", "no_skill_no_docs", 2))
        self.assertEqual(session["cli_version"], launch.CLI_VERSION)
        self.assertEqual(session["effective_limits"]["verification_time_limit_seconds"], None)
        # The files a submission references are kept as they were at submission.
        saved = self.directory / "assets/submission-0001-files/work/model.c"
        self.assertEqual(saved.read_text(), "work/model.c")
        # Session persistence is on so that a paused session can be resumed.
        self.assertNotIn("--no-session-persistence", self.launches[0])

    async def test_long_run_returns_running_and_wait_delivers_the_result(self):
        result = await self.run_scenario({"steps": [
            {"call": "verify_alpha", "arguments": {"name": "model.c"}},
            {"call": "verify_beta", "arguments": {"name": "model.c"}},
            {"call": "read_input", "arguments": {"name": "contract.md"}},
            {"call": "submit", "arguments": {"text": json.dumps(UNDETERMINED)}},
            {"call": "wait_verification", "arguments": {"run": "v0001", "note": "about half done"}},
            {"call": "wait_verification", "arguments": {"run": "v0001", "note": ""}},
            {"call": "wait_verification", "arguments": {"run": "v0009", "note": ""}},
            {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
        ]}, durations={"verify_alpha": 1.5}, wait_seconds=0.6)
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        answers = self.answers()
        first = json.loads(answers[0][1]["content"][0]["text"])
        self.assertEqual((first["status"], first["run"], first["running"]), ("running", "v0001", ["v0001"]))
        # A second verification starts while the first one runs.
        second = json.loads(answers[1][1]["content"][0]["text"])
        self.assertEqual((second["status"], second["run"]), ("completed", "v0002"))
        self.assertFalse(answers[2][1]["isError"])
        self.assertFalse(answers[3][1]["isError"])
        statuses = [json.loads(answer["content"][0]["text"])["status"] for _, answer in answers[4:6]]
        self.assertEqual(statuses[-1], "completed")
        self.assertTrue(answers[6][1]["isError"])
        self.assertEqual(self.broker.started, ["verify_alpha", "verify_beta"])
        notes = [row["note"] for row in self.events("verification_wait")]
        self.assertEqual(notes, ["about half done", ""])
        self.assertEqual([row["run"] for row in self.events("verification_finished")], ["v0002", "v0001"])
        self.assertEqual(self.events("verification_started")[1]["running"], ["v0001", "v0002"])
        self.assertFalse(self.events("verification_time_limit"))
        self.assertAlmostEqual(result["usage"]["tool_cpu_seconds"], 0.5, delta=0.1)
        self.assertEqual(self.journal("submissions.jsonl")[-1]["current_submission"]["path"],
                         "submission-0002.txt")

    async def test_cancel_stops_one_run_and_leaves_the_others(self):
        result = await self.run_scenario({"steps": [
            {"call": "verify_alpha", "arguments": {"name": "model.c"}},
            {"call": "verify_alpha", "arguments": {"name": "model.c"}},
            {"call": "verify_beta", "arguments": {"name": "model.c"}},
            {"call": "verification_status", "arguments": {"run": "v0001"}},
            {"call": "verification_status", "arguments": {"run": "v0003"}},
            {"call": "verification_status", "arguments": {"run": "v0009"}},
            {"call": "cancel_verification", "arguments": {"run": "v0001", "note": "too large"}},
            {"call": "verification_status", "arguments": {"run": "v0001"}},
            {"call": "cancel_verification", "arguments": {"run": "v0003", "note": ""}},
            {"call": "cancel_verification", "arguments": {"run": "v0009", "note": ""}},
            {"call": "wait_verification", "arguments": {"run": "v0002", "note": ""}},
            {"call": "wait_verification", "arguments": {"run": "v0002", "note": ""}},
            {"call": "wait_verification", "arguments": {"run": "v0002", "note": ""}},
            {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
        ]}, durations={"verify_alpha": 1.6}, wait_seconds=0.5)
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        answers = [(answer["isError"], answer["content"][0]["text"]) for _, answer in self.answers()]
        text = [None if error else json.loads(body) for error, body in answers]
        self.assertEqual([(text[i]["status"], text[i]["run"]) for i in (0, 1, 2)],
                         [("running", "v0001"), ("running", "v0002"), ("completed", "v0003")])
        # The state of a run is answered at once: running with what is known, or the result of an ended run.
        self.assertEqual((text[3]["status"], text[3]["run"], text[3]["running"]), ("running", "v0001", ["v0001", "v0002"]))
        self.assertIn("verification_status", text[3]["next"])
        self.assertEqual((text[4]["status"], text[4]["run"], text[4]["exit_code"]), ("completed", "v0003", 0))
        self.assertTrue(answers[5][0])
        self.assertIn("No verification of this trial has that run identifier", answers[5][1])
        self.assertLess(self.journal("operations.jsonl")[3]["elapsed_seconds"], 0.2)
        self.assertEqual([(row["run"], row["running"]) for row in self.events("verification_status")],
                         [("v0001", True), ("v0003", False), ("v0001", False)])
        text, answers = text[3:], answers[3:]
        # The cancelled run returns what it produced; the same route's other run goes on.
        self.assertEqual((text[3]["status"], text[3]["run"], text[3]["exit_code"], text[3]["log"]),
                         ("cancelled", "v0001", 137, "verify_alpha ok"))
        self.assertEqual(text[4]["status"], "cancelled")
        # Cancelling a run that has ended returns its result unchanged; an unknown run is refused.
        self.assertEqual((text[5]["status"], text[5]["exit_code"]), ("completed", 0))
        self.assertTrue(answers[6][0])
        self.assertEqual((text[-2]["status"], text[-2]["run"], text[-2]["exit_code"]), ("completed", "v0002", 0))
        cancels = self.events("verification_cancel")
        self.assertEqual([(row["run"], row["running"], row["note"]) for row in cancels],
                         [("v0001", True, "too large"), ("v0003", False, "")])
        finished = {row["run"]: (row["status"], row["budget_trigger"]) for row in self.events("verification_finished")}
        self.assertEqual(finished, {"v0001": ("cancelled", "cancelled"), "v0002": ("completed", None),
                                    "v0003": ("completed", None)})
        self.assertEqual(json.loads((self.directory / "verification-0002.json").read_text())["run"], "v0001")
        self.assertEqual(result["verification_runs"], 3)

    async def test_the_ceiling_refuses_a_further_run_until_one_ends(self):
        with mock.patch.object(launch, "MAX_CONCURRENT_VERIFICATIONS", 2):
            result = await self.run_scenario({"steps": [
                {"call": "verify_alpha", "arguments": {"name": "model.c"}},
                {"call": "verify_alpha", "arguments": {"name": "model.c"}},
                {"call": "verify_beta", "arguments": {"name": "model.c"}},
                {"call": "cancel_verification", "arguments": {"run": "v0002", "note": ""}},
                {"call": "verify_beta", "arguments": {"name": "model.c"}},
                {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
            ]}, durations={"verify_alpha": 30.0}, wait_seconds=0.3)
        answers = self.answers()
        self.assertTrue(answers[2][1]["isError"])
        self.assertIn("2 verifications are running (v0001, v0002)", answers[2][1]["content"][0]["text"])
        self.assertEqual(self.journal("operations.jsonl")[2]["busy_runs"], ["v0001", "v0002"])
        self.assertEqual(json.loads(answers[4][1]["content"][0]["text"])["run"], "v0003")
        # The run still going when the agent finished is stopped with the trial and named in the record.
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        self.assertEqual(self.events("verification_running_at_end")[0]["runs"], ["v0001"])
        self.assertLess(result["usage"]["elapsed_seconds"], 20)
        # A run the end of the trial stopped is recorded as stopped, not as cancelled by the agent or completed.
        finished = {row["run"]: row["status"] for row in self.events("verification_finished")}
        self.assertEqual(finished, {"v0001": "stopped", "v0002": "cancelled", "v0003": "completed"})

    async def test_a_stop_that_meets_the_end_of_the_run_does_not_fail_the_trial(self):
        result = await self.run_scenario({"steps": [
            {"call": "verify_alpha", "arguments": {"name": "model.c"}},
            {"call": "verify_alpha", "arguments": {"name": "model.c"}},
            {"call": "cancel_verification", "arguments": {"run": "v0001", "note": ""}},
            {"call": "wait_verification", "arguments": {"run": "v0001", "note": ""}},
            {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
        ]}, durations={"verify_alpha": 30.0}, wait_seconds=0.3, fail_when_stopped=True)
        # Both the cancelled run and the one stopped with the trial raised while being stopped.
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("REVIEW_COMPLETED", None))
        answers = self.answers()
        self.assertEqual([json.loads(answers[i][1]["content"][0]["text"]) for i in (2, 3)],
                         [{"status": "cancelled", "run": "v0001"}] * 2)
        errors = self.events("verification_error")
        self.assertEqual([(row["run"], row["while_stopping"]) for row in errors], [("v0001", True), ("v0002", True)])
        self.assertEqual(result["verification_stop_errors"], 2)

    async def test_a_run_that_fails_by_itself_still_ends_the_trial(self):
        self.addCleanup(mock.patch.stopall)
        original = SyntheticTestBroker.invoke

        def failing(broker, tool, arguments, view=None):
            if tool == "verify_beta":
                raise RuntimeError("synthetic runner failure")
            return original(broker, tool, arguments, view)

        mock.patch.object(SyntheticTestBroker, "invoke", failing).start()
        result = await self.run_scenario({"steps": [
            {"call": "verify_beta", "arguments": {"name": "model.c"}}, {"sleep": 30}]})
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("INFRASTRUCTURE_ERROR", "verification"))
        self.assertFalse(self.events("verification_error")[0]["while_stopping"])

    async def test_a_write_waits_until_a_starting_run_has_copied_the_work_files(self):
        await self.run_scenario({"steps": [
            {"parallel": [{"call": "verify_alpha", "arguments": {"name": "model.c"}},
                          {"call": "write_work", "arguments": {"name": "model.c", "text": "changed"}}]},
            {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
        ]}, durations={"verify_alpha": 1.0}, copy_seconds=0.4)
        self.assertEqual(self.broker.timeline, [("copy_start", "verify_alpha"), ("copy_end", "verify_alpha"),
                                                ("write", "model.c")])
        # The write was answered while the run was still going: only the copy held it back.
        self.assertEqual([call for call, _ in self.answers()][:2], ["write_work", "verify_alpha"])

    async def test_trial_time_limit_keeps_the_submission_and_stops_the_verifier(self):
        result = await self.run_scenario({"steps": [
            {"call": "submit", "arguments": {"text": json.dumps(UNDETERMINED)}},
            {"call": "verify_alpha", "arguments": {"name": "model.c"}},
            {"sleep": 30},
        ]}, durations={"verify_alpha": 30}, wait_seconds=0.3, trial_seconds=2.0)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("TRIAL_TIME_LIMIT", "trial_wall_clock"))
        self.assertEqual(result["final_submission_file"], "assets/submission-0001.txt")
        # The stop cancels the running verifier; its record is still written.
        self.assertTrue(self.broker.cancelled.is_set())
        record = json.loads((self.directory / "verification-0001.json").read_text())
        self.assertEqual(record["budget_trigger"], "cancelled")

    async def test_usage_limit_pauses_and_resumes_the_same_conversation(self):
        checks = iter((QuotaObservation("insufficient"), QuotaObservation("available")))

        async def quota_check():
            return next(checks)

        limited = {"status": "rejected", "rateLimitType": "five_hour", "unifiedWindows": {
            "five_hour": {"utilization": 1.0, "resetsAt": time.time() + 1, "status": "rejected"}}}
        scenario = {
            "steps": [{"call": "verify_alpha", "arguments": {"name": "model.c"}}],
            "rate_limit": limited,
            "result": {"is_error": True, "subtype": "error", "terminal_reason": "error", "api_error_status": 429},
            "resume": {"steps": [
                {"call": "wait_verification", "arguments": {"run": "v0001", "note": "resumed"}},
                {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
            ]},
        }
        with mock.patch.multiple(launch, RESUME_MARGIN_SECONDS=0, QUOTA_RECHECK_SECONDS=0.3):
            result = await self.run_scenario(scenario, durations={"verify_alpha": 1.0}, wait_seconds=0.3,
                                             quota_check=quota_check)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("REVIEW_COMPLETED", None))
        self.assertEqual(result["segments"], 2)
        probes = [event for event in self.journal("provider-events.raw.jsonl") if event["type"] == "probe"]
        self.assertEqual(probes[1]["resume"], probes[0]["session_id"])
        self.assertEqual(probes[1]["prompt"], launch.RESUME_PROMPT)
        self.assertEqual([len(self.events(name)) for name in (
            "paused_for_usage_limit", "usage_limit_check", "resumed_after_usage_limit")], [1, 2, 1])
        # The verifier kept running while the session was paused.
        first = json.loads(self.answers()[0][1]["content"][0]["text"])
        waited = json.loads(self.answers()[1][1]["content"][0]["text"])
        self.assertEqual((first["status"], waited["status"]), ("running", "completed"))
        paused = self.events("paused_for_usage_limit")[0]["at_utc"]
        finished = self.events("verification_finished")[0]["at_utc"]
        self.assertLess(paused, finished)
        usage = result["usage"]
        self.assertEqual(usage["usage_source"], "sum_of_segments")
        self.assertEqual(usage["responses"], 3)
        self.assertEqual(len(usage["segments"]), 2)

    async def test_the_trial_clock_stops_during_a_usage_pause(self):
        calls = []

        async def quota_check():
            calls.append(time.monotonic())
            if len(calls) == 1:
                raise OSError("the account check failed")
            return QuotaObservation("available")

        limited = {"status": "rejected", "resetsAt": time.time() + 2.5}
        with mock.patch.multiple(launch, RESUME_MARGIN_SECONDS=0, QUOTA_RECHECK_SECONDS=0.3):
            result = await self.run_scenario({
                "steps": [{"call": "submit", "arguments": {"text": json.dumps(UNDETERMINED)}}],
                "rate_limit": limited, "result": {"is_error": True, "subtype": "error", "api_error_status": 429},
                "resume": {"steps": [{"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]},
            }, trial_seconds=2.0, quota_check=quota_check)
        # The pause outlasted the trial limit, but the clock did not run during it.
        self.assertEqual((result["stop_reason"], result["segments"]), ("REVIEW_COMPLETED", 2))
        self.assertGreater(result["usage_limit_paused_seconds"], 2.0)
        self.assertEqual(len(self.events("usage_limit_check_failed")), 1)
        self.assertEqual(self.journal("submissions.jsonl")[-1]["current_submission"]["path"], "submission-0002.txt")

    async def test_operator_stop_during_a_usage_pause_ends_the_trial(self):
        async def quota_check():
            (self.directory / "operator-stop.json").write_text(json.dumps(
                {"generation": "restart-02", "run_id": RUN_ID, "reason": "synthetic stop"}))
            return QuotaObservation("insufficient")

        limited = {"status": "rejected", "resetsAt": time.time()}
        with mock.patch.multiple(launch, RESUME_MARGIN_SECONDS=0, QUOTA_RECHECK_SECONDS=0.3):
            result = await self.run_scenario({
                "steps": [{"call": "submit", "arguments": {"text": json.dumps(UNDETERMINED)}},
                          {"call": "verify_alpha", "arguments": {"name": "model.c"}}],
                "rate_limit": limited, "result": {"is_error": True, "subtype": "error", "api_error_status": 429},
            }, durations={"verify_alpha": 30}, wait_seconds=0.2, quota_check=quota_check)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("OPERATOR_STOP", "synthetic stop"))
        self.assertEqual(result["final_submission_file"], "assets/submission-0001.txt")
        self.assertTrue(self.broker.cancelled.is_set())
        self.assertEqual(self.events("verification_running_at_stop")[0]["runs"], ["v0001"])

    async def test_the_cli_wording_alone_is_taken_as_a_usage_limit(self):
        async def quota_check():
            return QuotaObservation("available")

        with mock.patch.multiple(launch, RESUME_MARGIN_SECONDS=0, QUOTA_RECHECK_SECONDS=0.3):
            result = await self.run_scenario({
                "steps": [{"call": "list_inputs"}],
                "result": {"is_error": True, "subtype": "error", "result": "Usage limit reached. Resets at 5pm."},
                "resume": {"steps": [{"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]},
            }, quota_check=quota_check)
        self.assertEqual((result["stop_reason"], result["segments"]), ("REVIEW_COMPLETED", 2))
        self.assertEqual(self.events("paused_for_usage_limit")[0]["trigger"], "usage_limit_wording")

    async def test_repeated_pauses_resume_the_same_session(self):
        async def quota_check():
            return QuotaObservation("available")

        result = await self.run_scenario({
            "steps": [{"call": "submit", "arguments": {"text": json.dumps(UNDETERMINED)}}],
            "resume": {"steps": [{"call": "list_inputs"}]},
        }, quota_check=quota_check, rehearsed_pauses=2)
        self.assertEqual((result["stop_reason"], result["segments"]), ("REVIEW_COMPLETED", 3))
        probes = [event for event in self.journal("provider-events.raw.jsonl") if event["type"] == "probe"]
        self.assertEqual({probe["resume"] for probe in probes[1:]}, {probes[0]["session_id"]})
        self.assertTrue(all(event["rehearsal"] for event in self.events("paused_for_usage_limit")))

    async def test_other_calls_are_served_while_a_wait_is_open(self):
        result = await self.run_scenario({"steps": [
            {"parallel": [{"call": "verify_alpha", "arguments": {"name": "model.c"}},
                          {"call": "submit", "arguments": {"text": json.dumps(UNDETERMINED)}}]},
            {"call": "wait_verification", "arguments": {"run": "v0001", "note": ""}},
        ]}, durations={"verify_alpha": 1.0}, wait_seconds=0.6)
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        # The submission was answered while the verification call was still waiting.
        self.assertEqual([call for call, _ in self.answers()], ["submit", "verify_alpha", "wait_verification"])

    async def test_a_call_cancelled_by_the_cli_exit_is_recorded(self):
        async def quota_check():
            return QuotaObservation("available")

        with mock.patch.multiple(launch, RESUME_MARGIN_SECONDS=0, QUOTA_RECHECK_SECONDS=0.3):
            result = await self.run_scenario({
                "steps": [{"call": "list_inputs"}],
                "rate_limit": {"status": "rejected"},
                "result": {"is_error": True, "subtype": "error", "api_error_status": 429},
                "resume": {"steps": [{"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]},
            }, quota_check=quota_check)
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        self.assertEqual(self.events("pause_ended")[0]["trial_paused_seconds"], result["usage_limit_paused_seconds"])

    async def test_a_pause_without_answers_from_the_account_ends_the_trial(self):
        async def quota_check():
            return QuotaObservation("unknown")

        with mock.patch.multiple(launch, RESUME_MARGIN_SECONDS=0, QUOTA_RECHECK_SECONDS=0.2,
                                 UNKNOWN_QUOTA_LIMIT_SECONDS=0.5):
            result = await self.run_scenario({
                "steps": [{"call": "submit", "arguments": {"text": json.dumps(UNDETERMINED)}}],
                "rate_limit": {"status": "rejected"},
                "result": {"is_error": True, "subtype": "error", "api_error_status": 429},
            }, quota_check=quota_check)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]),
                         ("INFRASTRUCTURE_ERROR", "usage_limit_check_unknown"))
        self.assertEqual(result["final_submission_file"], "assets/submission-0001.txt")

    async def test_a_failure_before_the_cli_starts_still_writes_the_result(self):
        def broken(home, control, inner):
            raise OSError("the CLI cannot start")

        self.temporary = TemporaryDirectory(prefix="wmv-restart-02-test-session-", dir="/tmp")
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        (root / "scratch").mkdir()
        self.directory = root / "run"
        result = await launch.run_test_session(
            run_id=RUN_ID, run_directory=self.directory, scratch=root / "scratch", prompt="Synthetic test trial.",
            broker=SyntheticTestBroker(root), cgroup=Cgroup(root / "scratch"), arm="skill",
            command_builder=broken, shutdown_seconds=1)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("INFRASTRUCTURE_ERROR", "runner"))
        self.assertEqual(json.loads((self.directory / "claude-result.json").read_text()), result)
        self.assertEqual(self.events("session_error")[0]["error_type"], "OSError")


class LockTest(unittest.IsolatedAsyncioTestCase):
    async def test_wait_unlocked_holds_the_lock_again_after_repeated_cancels(self):
        import asyncio
        from types import SimpleNamespace
        lock = asyncio.Lock()
        fake = SimpleNamespace(operation_lock=lock, wait_seconds=10)
        verifier = asyncio.get_running_loop().create_future()
        await lock.acquire()  # held by the relay for this call
        waiter = asyncio.create_task(launch.TestSession.wait_unlocked(fake, verifier))
        await asyncio.sleep(0.05)
        self.assertFalse(lock.locked())  # released for the wait: another call takes it
        await lock.acquire()
        waiter.cancel()
        await asyncio.sleep(0.05)
        for _ in range(3):  # the reacquire is pending behind the other call
            waiter.cancel()
            await asyncio.sleep(0.01)
        self.assertFalse(waiter.done())
        lock.release()  # the other call ends
        with self.assertRaises(asyncio.CancelledError):
            await waiter
        self.assertTrue(lock.locked())  # held again, so the relay's release is balanced
        lock.release()


class HelpersTest(unittest.TestCase):
    def test_provider_open_ignores_launch_thresholds(self):
        allowed = {"unifiedWindows": {"five_hour": {"status": "allowed", "utilization": 0.1},
                                      "seven_day": {"status": "allowed_warning", "utilization": 0.97}}}
        self.assertEqual(launch.provider_open(allowed).status, "available")
        refused = {"unifiedWindows": {"seven_day": {"status": "rejected", "resetsAt": 1900000000}}}
        self.assertEqual(launch.provider_open(refused), QuotaObservation("insufficient", "2030-03-17T17:46:40+00:00"))
        self.assertEqual(launch.provider_open(None).status, "unknown")

    def test_reset_time_counts_only_for_refusing_windows(self):
        allowed = {"status": "allowed", "resetsAt": 1797195600, "unifiedWindows": {
            "five_hour": {"utilization": 0.22, "resetsAt": 1797195600, "status": "allowed"}}}
        self.assertIsNone(launch.reset_epoch(allowed))
        self.assertEqual(launch.reset_epoch({"status": "rejected", "resetsAt": 5}), 5)

    def test_combined_usage_is_missing_when_a_segment_total_is_missing(self):
        reports = [{"total_tokens": 10, "responses": 1}, {"total_tokens": None, "responses": 2}]
        combined = launch.combined_usage(reports)
        self.assertEqual((combined["total_tokens"], combined["responses"]), (None, 3))


class SubmissionTest(unittest.TestCase):
    def test_test_schema_adds_contract_dependent(self):
        self.assertEqual(validate_submission(json.dumps(SUBMISSION))["conclusion"], "contract_dependent")
        for conclusion in ("holds_within_bound", "violation_within_bound", "undetermined"):
            validate_submission(json.dumps(dict(SUBMISSION, conclusion=conclusion)))
        with self.assertRaisesRegex(SubmissionFormatError, "conclusion must be one of"):
            validate_submission(json.dumps(dict(SUBMISSION, conclusion="unknown")))
        with self.assertRaisesRegex(SubmissionFormatError, "schema_version must be 2"):
            validate_submission(json.dumps(dict(SUBMISSION, schema_version=1)))

    def test_training_schema_is_unchanged(self):
        self.assertEqual(TRAINING_SCHEMA["properties"]["conclusion"]["enum"],
                         ["holds_within_bound", "violation_within_bound", "undetermined"])
        with self.assertRaises(SubmissionFormatError):
            validate_training(json.dumps(SUBMISSION))
        self.assertEqual(RESULT_SCHEMA["properties"]["commands"]["items"]["properties"]["role"]["enum"],
                         ["verifier", "build", "support"])


class InputsTest(unittest.TestCase):
    def stage(self, root, arm):
        staged = root / arm / "input"
        (staged / "source").mkdir(parents=True)
        (staged / "source/example.c").write_text("int main(void) { return 0; }\n")
        (staged / "contract.md").write_text("# Synthetic contract\n")
        add_common_files(staged, arm)
        return staged, manifest(staged)

    def test_arms_differ_only_in_skill_and_documents(self):
        with TemporaryDirectory(prefix="wmv-restart-02-test-inputs-", dir="/tmp") as temporary:
            root = Path(temporary)
            tools = {}
            for arm in ARMS:
                staged, inputs = self.stage(root, arm)
                broker = TestBroker(staged, inputs, trial=None, run_directory=root / arm / "run", wait_minutes=60)
                tools[arm] = launch.session_tools(broker)
                self.assertEqual(broker.verifier_operations, VERIFY_OPERATIONS)
                self.assertEqual(len(VERIFY_OPERATIONS), 8)
                self.assertTrue(all(verifier.time_limit_seconds == VERIFIER_CEILING_SECONDS
                                    for verifier in broker.verifiers.values()))
                self.assertEqual(broker.support.time_limit_seconds, VERIFIER_CEILING_SECONDS)
                listed = broker.invoke("list_inputs", {})
                if arm == "skill":
                    self.assertIn("docs/environment.md", listed)
                    for folder in ("loom", "miri", "genmc", "dartagnan", "herd7", "rocq-iris", "spin",
                                   "z3-direct"):
                        self.assertIn(f"docs/{folder}/usage-notes.md", listed)
                else:
                    self.assertFalse([name for name in listed if name.startswith("docs/")])
                    self.assertEqual(sorted(listed), ["contract.md", "source/example.c", "submission-schema.json"])
                self.assertEqual(SKILL_PATH in listed, arm == "skill")
                record = root / arm / "run" / "tools" / "x" / "record.json"
                record.parent.mkdir(parents=True)
                record.write_text(json.dumps({"exit_code": 0, "time_limit_seconds": VERIFIER_CEILING_SECONDS}))
                shown = broker.invoke("read_evidence", {"name": "tools/x/record.json", "start": "1", "end": "20"})
                self.assertIn("exit_code", shown)
                self.assertNotIn("time_limit", shown)
                with self.assertRaises(PermissionError):
                    broker.invoke("read_input", {"name": SKILL_PATH})
                for operation in VERIFY_OPERATIONS:
                    self.assertNotIn("assigned", tools[arm][operation]["description"])
                    self.assertIn("wait_verification", tools[arm][operation]["description"])
            staged = root / "skill" / "input"
            skill = TestBroker(staged, manifest(staged), trial=None, run_directory=root / "skill" / "run2",
                               wait_minutes=60)
            self.assertEqual(skill.invoke("read_skill", {})["content"], SKILL_SOURCE.read_text())
            self.assertEqual(set(tools["skill"]) - set(tools["no_skill_no_docs"]), {"read_skill"})
            self.assertEqual(set(tools["no_skill_no_docs"]) - set(tools["skill"]), set())
            shared = {name: spec for name, spec in tools["skill"].items() if name != "read_skill"}
            self.assertEqual(schema_digest(shared), schema_digest(tools["no_skill_no_docs"]))

    def test_prompt_is_neutral_and_differs_only_by_the_skill_and_document_lines(self):
        skill, plain = trial_prompt("T-1", "skill"), trial_prompt("T-1", "no_skill_no_docs")
        self.assertIn("read_skill", skill)
        self.assertNotIn("read_skill", plain)
        self.assertNotIn("docs/", plain)
        self.assertEqual(skill.replace(
            "Start by reading the study skill with read_skill and apply it throughout the trial.\n", "").replace(
            "docs/environment.md, and submission-schema.json, and read the tool documentation under docs/ as you "
            "need it.", "and submission-schema.json."), plain)
        self.assertNotIn("Training", plain)
        self.assertEqual(len(TOOL_IDS), 8)


class AssessmentTest(unittest.TestCase):
    """The test grade checker accepts the four conclusions and enforces the D-08 to D-10 records."""

    def setUp(self):
        from analysis import restart_02_test_assessment as assessment
        self.assessment = assessment
        temporary = TemporaryDirectory(prefix="wmv-restart-02-test-grade-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        directory = self.root / assessment.RUNS / RUN_ID
        (directory / "assets").mkdir(parents=True)
        (directory / "inputs.json").write_text("{}")
        asset = directory / "assets/submission-0001.txt"
        asset.write_text(json.dumps(SUBMISSION))
        digest = assessment.sha
        record = {"assignment": {"assignment_id": "A-1", "case_id": "C-1", "variant": "unchanged", "arm": "skill",
                                 "target_id": "T-1", "distribution": "distribution-weakened"},
                  "files": [{"path": "inputs.json", "sha256": digest(directory / "inputs.json")}],
                  "submission": {"asset": {"path": "submission-0001.txt", "sha256": digest(asset)},
                                 "conclusion": "contract_dependent"}}
        (directory / "record.json").write_text(json.dumps(record))
        run = f"{assessment.RUNS}/{RUN_ID}"
        reference = {"path": f"{run}/record.json", "sha256": digest(directory / "record.json")}
        readings = {"A": {"reading": "One attempt per participant.", "independent_conclusion": "holds_within_bound",
                          "coverage": "full_contract", "reason": "The search completed with a violating mutant."},
                    "B": {"reading": "Retries are in scope.", "independent_conclusion": "violation_within_bound",
                          "coverage": "full_contract", "reason": "A two-step history breaks the property."}}
        self.grade = {
            "schema_version": 1, "generation": "restart-02", "stage": "test", "assignment_id": "A-1",
            "run_id": RUN_ID, "case_id": "C-1", "variant": "unchanged", "arm": "skill",
            "rubric": {"path": assessment.RUBRIC, "sha256": "r"}, "run_record": reference,
            "distribution_manifest": {"path": f"{run}/inputs.json", "sha256": digest(directory / "inputs.json")},
            "final_submission": {"path": f"{run}/assets/submission-0001.txt", "sha256": digest(asset)},
            "submission_status": "valid", "submitted_conclusion": "contract_dependent", "source_mapping": "matched",
            "independent_conclusion": "contract_dependent", "coverage": "full_contract", "open_issues": [],
            "tool_observation": {"applicability": "applicable", "status": "completed", "contribution": "supporting",
                                 "reason": "GenMC on both readings.", "files": []},
            "reference_comparison": {"status": "unavailable", "reason": "No reading matches the reference."},
            "evidence": [{"kind": "search", "accepted": True, "reason": "ok", "files": [], "scope": "all"}],
            "holds_acceptance": {"coverage_table": [{"part": "Reading A", "basis": "search", "accepted": True,
                                                     "reason": "Completed search."}],
                                 "mutant": "violation_found", "non_evidence": []},
            "by_reading": readings, "contract_dependent_support": "supported",
            "resources": reference, "termination": reference, "judge": "grader-1",
            "graded_at": "2026-12-14T00:00:00+00:00",
        }

    def check(self, **changes):
        grades = self.root / self.assessment.GRADES
        grades.mkdir(parents=True, exist_ok=True)
        (grades / f"{RUN_ID}.json").write_text(json.dumps(self.grade | changes))
        return self.assessment.check(self.root, RUN_ID, "r")

    def test_supported_contract_dependent_passes(self):
        self.check(holds_acceptance=None)

    def test_rules(self):
        with self.assertRaisesRegex(ValueError, "contract_dependent_support disagrees"):
            self.check(holds_acceptance=None, independent_conclusion="undetermined", coverage="partial")
        self.check(holds_acceptance=None, independent_conclusion="undetermined", coverage="partial",
                   contract_dependent_support="wording_decides")
        readings = json.loads(json.dumps(self.grade["by_reading"]))
        readings["B"]["independent_conclusion"] = "undetermined"
        with self.assertRaisesRegex(ValueError, "settled, differing readings"):
            self.check(holds_acceptance=None, by_reading=readings)
        both = {name: dict(reading, independent_conclusion="holds_within_bound")
                for name, reading in self.grade["by_reading"].items()}
        holds = {"independent_conclusion": "holds_within_bound", "contract_dependent_support": "same_conclusion",
                 "by_reading": both}
        self.check(**holds)
        weak = dict(self.grade["holds_acceptance"], mutant="no_violation")
        with self.assertRaisesRegex(ValueError, "violating mutant"):
            self.check(**holds, holds_acceptance=weak)
        static = {"coverage_table": [{"part": "All", "basis": "static_argument", "accepted": True, "reason": "x"}],
                  "mutant": "not_required", "non_evidence": []}
        self.check(**holds, holds_acceptance=static)
        with self.assertRaisesRegex(ValueError, "Identity differs"):
            self.check(holds_acceptance=None, arm="no_skill_no_docs")
        with self.assertRaisesRegex(ValueError, "not_settled requires"):
            self.check(holds_acceptance=None, independent_conclusion="violation_within_bound",
                       contract_dependent_support="not_settled")
        with self.assertRaisesRegex(ValueError, "only for a holds conclusion"):
            self.check()

    def test_evidence_may_name_the_trial_case_and_its_contract_inspection_only(self):
        test = self.root / self.assessment.TEST

        def reference(name):
            path = test / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
            return {"path": f"{self.assessment.TEST}/{name}", "sha256": self.assessment.sha(path)}

        def cite(item):
            return {"evidence": [dict(self.grade["evidence"][0], files=[item])], "holds_acceptance": None}

        for name in ("distribution-weakened/C-1/source/a.c", "distribution-weakened/manifest.json",
                     "contract-inspection/T-1.json"):
            self.check(**cite(reference(name)))
        for name in ("distribution/C-1/source/a.c", "distribution-weakened/C-2/source/a.c",
                     "contract-inspection/T-2.json", "weakened-edits.json"):
            with self.assertRaisesRegex(ValueError, "outside the permitted evidence"):
                self.check(**cite(reference(name)))


if __name__ == "__main__":
    unittest.main()
