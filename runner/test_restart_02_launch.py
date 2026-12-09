"""Exercise the restart-02 session with the scripted CLI, the real relay and Landlock isolation."""

import asyncio
import json
import os
from pathlib import Path
import signal
import subprocess
from threading import Event
from tempfile import TemporaryDirectory
import unittest

from . import claude_launch
from .claude_launch import StreamMonitor
from .restart_02_fixture import SUBMISSION, SyntheticBroker, synthetic_builder
from .restart_02_launch import GENERATION, MEMORY_BYTES, assess_quota, run_session
from .restart_01_submission import validate_submission
from .restart_01_tools import RestartVerificationBroker


RUN_ID = "00000000-0000-4000-8000-000000000002"
REPO_FILE = Path(__file__).resolve()


class Cgroup:
    """A stand-in for the system slice: fixed counters, and kill by the scratch path in argv."""

    def __init__(self, marker):
        self.marker = str(marker)
        self.before = self.snapshot()
        self.killed = False

    def snapshot(self):
        return {"memory_limit_method": "synthetic", "memory_limit_bytes": MEMORY_BYTES,
                "effective_memory_limit_bytes": MEMORY_BYTES, "swap_limit_bytes": 0,
                "effective_swap_limit_bytes": 0, "peak_memory_bytes": 1, "cpu_usage_usec": 0,
                "memory_events": {"oom": 0, "oom_kill": 0}, "populated": False}

    def command(self, *command):
        return command

    def kill(self):
        self.killed = True
        for entry in Path("/proc").iterdir():
            if entry.name.isdigit() and int(entry.name) != os.getpid():
                try:
                    if self.marker.encode() in (entry / "cmdline").read_bytes():
                        os.kill(int(entry.name), signal.SIGKILL)
                except OSError:
                    pass

    recover_after_exit = snapshot


class SessionTest(unittest.IsolatedAsyncioTestCase):
    async def run_scenario(self, steps, **scenario):
        self.temporary = TemporaryDirectory(prefix="wmv-restart-02-test-", dir="/tmp")
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        scratch, self.directory = root / "scratch", root / "run"
        scratch.mkdir()
        self.broker, self.cgroup = SyntheticBroker(root), Cgroup(scratch)
        self.broker.fault = getattr(self, "fault", None)
        self.broker.budget_trigger = getattr(self, "budget_trigger", None)

        marked = []
        result = await run_session(run_id=RUN_ID, run_directory=self.directory, scratch=scratch,
                                   prompt="Synthetic trial.", broker=self.broker, cgroup=self.cgroup,
                                   on_turn_request=lambda: marked.append(True),
                                   command_builder=synthetic_builder(steps, **scenario),
                                   shutdown_seconds=3)
        self.assertEqual(marked, [True])
        self.assertEqual(json.loads((self.directory / "claude-result.json").read_text()), result)
        return result

    def journal(self, name):
        return [json.loads(line) for line in (self.directory / name).read_text().splitlines()]

    async def test_complete_trial_with_corrected_submission(self):
        valid = json.dumps(SUBMISSION)
        result = await self.run_scenario([
            {"call": "list_inputs"},
            {"call": "read_input", "arguments": {"name": "contract.md"}, "repeat_line": True},
            {"call": "read_input", "arguments": {"name": "../evaluator.json"}},
            {"call": "verify_synthetic", "arguments": {"name": "model.c"}},
            {"call": "submit", "arguments": {"text": "{}"}},
            {"call": "submit", "arguments": {"text": valid}},
            {"call": "write_file", "arguments": {}},
            {"read": str(REPO_FILE)},
        ], unknown_method=True)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("REVIEW_COMPLETED", None))
        self.assertEqual(result["turn_delivery"], "confirmed")
        self.assertEqual(result["generation"], GENERATION)
        self.assertEqual(result["model_id"], claude_launch.MODEL)
        self.assertEqual(result["final_submission_file"], "assets/submission-0001.txt")
        usage = result["usage"]
        self.assertEqual((usage["usage_source"], usage["responses"]), ("result", 7))
        self.assertEqual(usage["uncached_input_tokens_total"], 21)
        self.assertEqual(usage["input_tokens_total"], 7 * 1103)
        self.assertEqual(usage["output_tokens_total"], 350)
        self.assertEqual(usage["total_tokens"], 7 * 1153)
        self.assertEqual(usage["last_observed_usage"]["output_tokens_total"], 140)
        self.assertEqual(usage["peak_memory_bytes"], 1)

        operations = self.journal("operations.jsonl")
        self.assertEqual([(row["operation"], row["allowed"]) for row in operations], [
            ("list_inputs", True), ("read_input", True), ("read_input", False), ("verify_synthetic", True),
            ("submit", False), ("submit", True), ("unavailable", False)])
        self.assertIn("submission_format_error", operations[4])
        self.assertEqual(operations[3]["verification_tool_cpu_seconds"], 0.25)
        self.assertEqual(json.loads((self.directory / "verification-0001.json").read_text())["private"], "hidden")

        raw = self.journal("provider-events.raw.jsonl")
        answers = [event["tool_use_result"] for event in raw if event["type"] == "user"]
        self.assertEqual(answers[1], {"content": [{"type": "text", "text": "synthetic contract"}], "isError": False})
        self.assertEqual(answers[2]["content"][0]["text"], "Operation denied.")
        self.assertNotIn("private", answers[3]["content"][0]["text"])
        self.assertTrue(answers[4]["content"][0]["text"].startswith("Submission format error."))
        self.assertTrue(answers[4]["isError"])
        probes = [event for event in raw if event["type"] == "probe"]
        self.assertEqual(probes[0]["method_error"]["code"], -32601)
        # Landlock leaves the repository unreadable from inside the session.
        self.assertEqual(probes[1]["outcome"], "PermissionError")
        self.assertEqual(self.journal("submissions.jsonl")[-1]["current_submission"]["path"], "submission-0001.txt")
        self.assertEqual((self.directory / "cli-stderr.log").read_text(), "")

    async def test_refused_verifier_request_does_not_stop_the_trial(self):
        """restart-01 ended a SPIN trial when the broker refused a harness name."""
        result = await self.run_scenario([
            {"call": "verify_synthetic", "arguments": {"name": "work/model.c"}},
            {"call": "verify_synthetic", "arguments": {"name": "model.c"}},
            {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}},
        ])
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        self.assertEqual([(row["operation"], row["allowed"]) for row in self.journal("operations.jsonl")],
                         [("verify_synthetic", False), ("verify_synthetic", True), ("submit", True)])
        refused = [event for event in self.journal("provider-events.raw.jsonl") if event["type"] == "user"][0]
        self.assertTrue(refused["tool_use_result"]["content"][0]["text"].startswith("Operation denied. Check that name"))
        self.assertFalse(any(event["event"] == "verification_error" for event in self.journal("session-events.jsonl")))

        denied = [row for row in self.journal("session-events.jsonl") if row["event"] == "verification_denied"]
        self.assertEqual([(row["operation"], row["error_type"]) for row in denied],
                         [("verify_synthetic", "PermissionError")])
        self.assertTrue(denied[0]["origin"][-1].startswith("restart_02_fixture.py:"))

    async def test_internal_verifier_failure_stops_the_trial_and_answers_the_call(self):
        """A failure after the arguments were accepted is the runner's: never an argument denial."""
        for fault in (RuntimeError("verifier run failed internally: ValueError"),
                      subprocess.TimeoutExpired("docker", 25)):
            with self.subTest(fault=type(fault).__name__):
                self.fault = fault
                result = await self.run_scenario([
                    {"call": "verify_synthetic", "arguments": {"name": "model.c"}}, {"sleep": 30}])
                self.assertEqual((result["stop_reason"], result["stop_trigger"]),
                                 ("INFRASTRUCTURE_ERROR", "verification"))
                self.assertEqual([(row["operation"], row["allowed"]) for row in self.journal("operations.jsonl")],
                                 [("verify_synthetic", False)])
                errors = [row for row in self.journal("session-events.jsonl") if row["event"] == "verification_error"]
                self.assertEqual(errors[0]["error_type"], type(fault).__name__)

    async def test_verifier_time_limit_ends_the_trial_with_its_record(self):
        self.budget_trigger = "time_limit"
        result = await self.run_scenario([
            {"call": "verify_synthetic", "arguments": {"name": "model.c"}}, {"sleep": 30}])
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("TIME_LIMIT", "verification_time_limit"))
        rows = self.journal("operations.jsonl")
        self.assertEqual([(row["operation"], row["allowed"], row["verification_evidence"]) for row in rows],
                         [("verify_synthetic", True, "verification-0001.json")])
        events = [row["event"] for row in self.journal("session-events.jsonl")]
        self.assertIn("verification_time_limit", events)

    async def test_exit_without_result_keeps_the_partial_usage(self):
        result = await self.run_scenario([{"call": "list_inputs"}, {"exit": 3}])
        self.assertEqual((result["stop_reason"], result["stop_trigger"]),
                         ("INFRASTRUCTURE_ERROR", "no_result_event"))
        self.assertEqual(result["exit_code"], 3)
        usage = result["usage"]
        self.assertIsNone(usage["total_tokens"])
        self.assertEqual(usage["total_missing_reason"], "session_ended_without_result_event")
        self.assertEqual(usage["last_observed_usage"]["input_tokens_total"], 1103)

    async def test_completion_without_submission_is_not_a_review(self):
        result = await self.run_scenario([{"call": "list_inputs"}])
        self.assertEqual((result["stop_reason"], result["stop_trigger"]),
                         ("UNKNOWN", "completed_without_submission"))

    async def test_provider_safety_stop_is_recorded_with_its_line(self):
        result = await self.run_scenario([{"call": "list_inputs"}, {"refuse": True}],
                                         result={"safety_stops": 1, "is_error": True, "subtype": "error"})
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("SAFETY_CHECK", "result_safety_stops"))
        notice = result["provider_safety_notice"]
        self.assertEqual(notice["raw_path"], "provider-events.raw.jsonl")
        raw = self.journal("provider-events.raw.jsonl")
        self.assertEqual(raw[notice["line"] - 1]["type"], "result")
        self.assertEqual(json.loads((self.directory / "session.json").read_text())["provider_safety_notice"], notice)

    async def test_plan_limit(self):
        result = await self.run_scenario([], result={"is_error": True, "subtype": "error", "api_error_status": 429})
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("PLAN_LIMIT_REACHED", "api_error_429"))
        self.assertEqual(result["turn_delivery"], "confirmed")

    async def test_unexpected_cli_version_stops_the_session(self):
        result = await self.run_scenario([{"sleep": 30}], version="0.0.0")
        self.assertEqual((result["stop_reason"], result["stop_trigger"]),
                         ("INFRASTRUCTURE_ERROR", "init_mismatch_claude_code_version"))
        self.assertTrue(self.cgroup.killed)

    async def test_operator_stop_keeps_the_submission(self):
        valid = json.dumps(SUBMISSION)

        async def request_stop():
            while not (self.directory / "submissions.jsonl").is_file() or not self.journal("submissions.jsonl"):
                await asyncio.sleep(0.05)
            (self.directory / "operator-stop.json").write_text(json.dumps(
                {"generation": GENERATION, "run_id": RUN_ID, "reason": "synthetic stop"}))

        scenario = asyncio.create_task(self.run_scenario(
            [{"call": "submit", "arguments": {"text": valid}}, {"sleep": 60}]))
        await asyncio.sleep(0.2)
        await request_stop()
        result = await asyncio.wait_for(scenario, timeout=20)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("OPERATOR_STOP", "synthetic stop"))
        self.assertEqual(result["final_submission_file"], "assets/submission-0001.txt")
        self.assertTrue(self.broker.cancelled)
        self.assertIsNone(result["usage"]["total_tokens"])


class MonitorTest(unittest.TestCase):
    def test_transient_unreadable_sample_does_not_end_the_run(self):
        """A systemd reload left a cgroup value unreadable for a moment and ended a Loom run."""
        with TemporaryDirectory(prefix="wmv-restart-02-monitor-", dir="/tmp") as temporary:
            root = Path(temporary)
            cgroup, control, invocation = root / "cgroup", root / "control", root / "invocation"
            for directory in (cgroup, control, invocation):
                directory.mkdir()
            for name, text in (("memory.max", "8589934592"), ("memory.swap.max", "0"), ("memory.peak", "7"),
                               ("memory.current", "5"), ("memory.events", "oom 0\noom_kill 0"),
                               ("cpu.stat", "usage_usec 100")):
                (cgroup / name).write_text(text + "\n")
            calls = []

            def inspect(docker, container, expression):
                calls.append(expression)
                (cgroup / "memory.max").write_text("max\n" if len(calls) == 2 else "8589934592\n")
                (cgroup / "cpu.stat").write_text(f"usage_usec {100 + 10 * len(calls)}\n")
                return {"Running": len(calls) < 4, "ExitCode": 0, "OOMKilled": False}

            broker = object.__new__(RestartVerificationBroker)
            broker.cancelled, broker.active_cpu = Event(), 0.0
            result = broker.monitor(None, inspect, "container", control, cgroup, invocation)
            self.assertEqual((result["exit_code"], result["sample_read_errors"]), (0, 1))
            self.assertEqual(result["memory_peak_coverage"], "complete")
            self.assertTrue((control / "start").is_file())

    def test_run_past_the_time_limit_is_killed_and_recorded(self):
        with TemporaryDirectory(prefix="wmv-restart-02-monitor-", dir="/tmp") as temporary:
            root = Path(temporary)
            cgroup, control, invocation = root / "cgroup", root / "control", root / "invocation"
            for directory in (cgroup, control, invocation):
                directory.mkdir()
            for name, text in (("memory.max", "8589934592"), ("memory.swap.max", "0"), ("memory.peak", "7"),
                               ("memory.current", "5"), ("memory.events", "oom 0\noom_kill 0"),
                               ("cpu.stat", "usage_usec 100")):
                (cgroup / name).write_text(text + "\n")
            killed = []
            broker = object.__new__(RestartVerificationBroker)
            broker.cancelled, broker.active_cpu, broker.time_limit_seconds = Event(), 0.0, 0.2
            result = broker.monitor(
                lambda *arguments: killed.append(arguments),
                lambda docker, container, expression: {"Running": not killed, "ExitCode": 137, "OOMKilled": False},
                "container", control, cgroup, invocation)
            self.assertEqual(killed, [("kill", "--signal", "KILL", "container")])
            self.assertEqual((result["budget_trigger"], result["exit_code"]), ("time_limit", 137))
            self.assertGreaterEqual(result["elapsed_seconds"], 0.2)

    def test_internal_failure_is_not_an_argument_error(self):
        broker = object.__new__(RestartVerificationBroker)

        def fail(*arguments):
            raise KeyError("Running")

        broker.start_and_monitor = fail
        with self.assertRaisesRegex(RuntimeError, "failed internally: KeyError"):
            broker.run_container(*[None] * 6)


class AccountingTest(unittest.TestCase):
    def test_fixture_submission_is_valid(self):
        self.assertEqual(validate_submission(json.dumps(SUBMISSION).encode()), SUBMISSION)

    def test_init_checks(self):
        monitor = StreamMonitor(("submit",))
        monitor.observe({"type": "system", "subtype": "init", "tools": ["mcp__trial__submit", "Bash"],
                         "mcp_servers": [{"name": "trial", "status": "failed"}], "model": claude_launch.MODEL,
                         "claude_code_version": claude_launch.CLI_VERSION, "apiKeySource": "ANTHROPIC_API_KEY",
                         "memory_paths": {"auto": "/x"}})
        self.assertEqual(monitor.init_mismatch(), ["apiKeySource", "mcp_servers", "memory_paths", "tools"])

    def test_policy_text_and_rejected_window(self):
        monitor = StreamMonitor(())
        monitor.observe({"type": "result", "is_error": True, "result": "This violates our Usage Policy."})
        self.assertEqual(monitor.classify(True), ("SAFETY_CHECK", "api_error_policy_text"))
        monitor = StreamMonitor(())
        monitor.observe({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}})
        monitor.observe({"type": "result", "is_error": True, "subtype": "error"})
        self.assertEqual(monitor.classify(True), ("PLAN_LIMIT_REACHED", "rate_limit_rejected"))

    def test_quota_admission(self):
        window = lambda used, status="allowed": {"utilization": used, "status": status, "resetsAt": 1900000000}
        self.assertEqual(assess_quota(None).status, "unknown")
        self.assertEqual(assess_quota({"unifiedWindows": {"five_hour": window(0.5), "seven_day": window(0.79)}}).status,
                         "available")
        held = assess_quota({"unifiedWindows": {"five_hour": window(0.5), "seven_day": window(0.95)}})
        self.assertEqual((held.status, held.resets_at), ("insufficient", "2030-03-17T17:46:40+00:00"))
        self.assertEqual(assess_quota({"unifiedWindows": {"five_hour": window(0.1, "rejected")}}).status, "insufficient")
        self.assertEqual(assess_quota({"unifiedWindows": {"five_hour": window(0.8), "seven_day": window(0.1)}}).status,
                         "insufficient")
        self.assertEqual(assess_quota({"unifiedWindows": {
            "five_hour": window(0.79), "seven_day": window(0.94), "seven_day_overage_included": window(0.94)}}).status,
            "available")
        self.assertEqual(assess_quota({"status": "allowed", "rateLimitType": "five_hour", "utilization": 0.85}).status,
                         "insufficient")
        self.assertEqual(assess_quota({"status": "allowed", "rateLimitType": "five_hour"}).status, "available")
        self.assertEqual(assess_quota({"unifiedWindows": {"five_hour": {"utilization": "x", "status": "allowed"}}}).status,
                         "unknown")


if __name__ == "__main__":
    unittest.main()
