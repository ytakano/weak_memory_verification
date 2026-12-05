"""Exercise the P2 transport against owned, synthetic App Server subprocesses."""

import asyncio
import importlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from runner import codex_launch
from runner.codex_launch import CLI_VERSION, EFFORT, MODEL, assess_quota, codex_environment, run_session
from runner.p2_inputs import REPO, stage_inputs
from runner.p2_resources import PHASE_LIMITS, SystemTrialScope


SYNTHETIC_WORKSPACE_ID = "synthetic-private-workspace-id"
SYNTHETIC_OTHER_WORKSPACE_ID = "synthetic-private-other-workspace-id"


class PublicBroker:
    def __init__(self, skill=False):
        self.operations = ("list_inputs", "read_input", "search_input") + (("read_skill",) if skill else ())

    def invoke(self, operation, arguments):
        if operation == "read_skill":
            return {
                "content": "Study fixture only.", "sha256": "synthetic", "expected_sha256": "synthetic",
                "read_at": "2026-12-04T00:00:00+00:00", "token_count": None,
                "estimated_token_count": 5, "token_count_method": "synthetic approximation",
            }
        if operation == "read_input" and arguments["name"] != "public.rs":
            raise PermissionError("not a public input")
        return "pub const INPUT: i32 = 1;"


class BlockingVerifierBroker(PublicBroker):
    def __init__(self, marker, *, active_cpu):
        super().__init__()
        self.operations += ("verify_loom",)
        self.marker = marker
        self.active_cpu = active_cpu
        self.cancelled = threading.Event()

    def active_cpu_seconds(self):
        return 2.0 if self.active_cpu and self.marker.exists() and not self.cancelled.is_set() else 0.0

    def cancel(self):
        self.cancelled.set()

    def invoke(self, operation, arguments):
        if operation != "verify_loom":
            return super().invoke(operation, arguments)
        self.marker.touch()
        if not self.cancelled.wait(3):
            raise AssertionError("runner did not interrupt active verification")
        return {"operation": operation, "diagnostic_case": "synthetic", "exit_code": -15,
                "budget_trigger": "cancelled", "tool_cpu_seconds": 2.0}


def fake_app_server(scenario, expected_run_id):
    """Reproduce the selected stdio schemas, with deliberate ordering and tool requests."""
    def emit(**message):
        print(json.dumps(message), flush=True)

    def read():
        return json.loads(sys.stdin.readline())

    def answer(result):
        emit(id=request["id"], result=result)

    def tool(name, arguments, sequence, *, call_id=None, inspect_verification=False):
        emit(id=f"call-{sequence}", method="item/tool/call", params={
            "threadId": "public-thread", "turnId": "public-turn",
            "tool": name, "callId": call_id or f"public-{sequence}", "arguments": arguments,
        })
        response = read()
        assert response["id"] == f"call-{sequence}"
        if inspect_verification:
            text = response["result"]["contentItems"][0]["text"]
            data = json.loads(text)
            assert set(data) == {"diagnostic_case", "exit_code", "budget_trigger", "log", "artifacts"}
            assert data["exit_code"] == (42 if name == "verify_genmc_c" else 0)
            if name == "verify_dartagnan":
                assert set(data["artifacts"]) == {"translated.ll", "bound1.csv", "bound4.csv"}
        return response["result"]["success"]

    def usage(input_tokens, output_tokens):
        emit(method="thread/tokenUsage/updated", params={
            "threadId": "public-thread", "turnId": "public-turn",
            "tokenUsage": {"total": {
                "inputTokens": input_tokens, "outputTokens": output_tokens,
                "cachedInputTokens": 3, "reasoningOutputTokens": 1,
                "totalTokens": input_tokens + output_tokens,
            }},
        })

    def terminal(status, error=None):
        emit(method="turn/completed", params={
            "threadId": "public-thread", "turn": {"id": "public-turn", "status": status,
                                                   "error": error},
        })

    assert "OPENAI_API_KEY" not in os.environ and "CODEX_API_KEY" not in os.environ
    request = read()
    assert request["method"] == "initialize" and request["params"]["capabilities"]["experimentalApi"]
    answer({"userAgent": "synthetic"})
    assert read()["method"] == "initialized"
    request = read()
    assert request["method"] == "account/read" and request["params"]["refreshToken"] is False
    if scenario == "workspace_rpc_error":
        emit(id=request["id"], error={"code": -32000, "message": "synthetic-private routing error"})
    else:
        answer({
            "account": {"type": "chatgpt", "planType": "pro", "email": "synthetic-private@example.invalid",
                        "workspaceName": "synthetic-private-workspace"},
            "workspaceRouting": (
                None if scenario == "workspace_null" else {"chatgptAccountId": SYNTHETIC_WORKSPACE_ID}
            ),
        })
    if scenario in {"workspace_mismatch", "workspace_null", "workspace_rpc_error"}:
        assert not sys.stdin.readline()
        return
    request = read()
    assert request["method"] == "config/read"
    answer({"config": {
        "forced_login_method": "chatgpt", "model_provider": "openai", "web_search": "disabled",
        "mcp_servers": {"other": {"enabled": True}} if scenario == "unexpected_mcp" else {},
    }})
    if scenario == "unexpected_mcp":
        assert not sys.stdin.readline()
        return
    request = read()
    params = request["params"]
    assert request["method"] == "thread/start"
    assert params["ephemeral"] and params["environments"] == [] and params["runtimeWorkspaceRoots"] == []
    assert params["model"] == MODEL and not params["allowProviderModelFallback"]
    assert params["approvalPolicy"] == "never" and params["sandbox"] == "read-only"
    advertised = {item["name"] for item in params["dynamicTools"]}
    verification = scenario.removeprefix("tool-").split("+") if scenario.startswith("tool-") else []
    blocking_verifier = scenario in ("active-verifier-tokens", "active-verifier-cpu")
    assert advertised == ({"list_inputs", "read_input", "search_input", "submit", "retract"}
                          | ({"read_skill"} if scenario == "normal" else set()) | set(verification)
                          | ({"verify_loom"} if blocking_verifier else set()))
    answer({
        "model": MODEL, "modelProvider": "openai", "approvalPolicy": "never",
        "cwd": params["cwd"], "sandbox": {"type": "readOnly", "networkAccess": False},
        "thread": {"ephemeral": True, "id": "public-thread"}, "instructionSources": [],
    })
    request = read()
    assert request["method"] == "turn/start" and request["params"]["effort"] == EFFORT
    assert request["params"]["threadId"] == "public-thread"
    assert request["params"]["clientUserMessageId"] == expected_run_id
    if scenario == "normal":
        usage(4, 2)  # Notification before the turn/start response.
    if scenario == "no_turn_response":
        usage(4, 2)
        return
    answer({"turn": {"id": "public-turn"}})
    if blocking_verifier:
        emit(id="call-blocked", method="item/tool/call", params={
            "threadId": "public-thread", "turnId": "public-turn", "tool": "verify_loom",
            "callId": "public-blocked", "arguments": {},
        })
        deadline = time.monotonic() + 2
        while not Path("../verification-started").exists():
            assert time.monotonic() < deadline, "runner did not start verification"
            time.sleep(0.01)
        if scenario == "active-verifier-tokens":
            usage(11, 4)
        request = read()
        assert request["method"] == "turn/interrupt"
        answer({})
        terminal("interrupted")
        usage(15, 7)
        assert read()["id"] == "call-blocked"
        assert not sys.stdin.readline()
        return
    if verification:
        assert not tool("read_input", {"name": "../p2-evaluator-canary.txt"}, "evaluator")
        assert not tool("read_input", {"name": "../p2-other-run/fixture.txt"}, "neighbor")
        for seq, name in enumerate(verification, start=1):
            assert not tool(name, {"argument": "disallowed"}, f"bad-{seq}")
            assert tool(name, {}, f"run-{seq}", inspect_verification=True)
            assert tool(name, {}, f"dup-{seq}", call_id=f"public-run-{seq}", inspect_verification=True)
        assert not tool("shell", {"command": "forbidden"}, "shell")
        assert tool("submit", {"text": "P2 public draft"}, "draft")
        assert tool("retract", {}, "withdraw")
        assert tool("submit", {"text": "P2 public diagnostic submission"}, "final")
        terminal("completed")
        assert not sys.stdin.readline()
        return
    if scenario == "plan_limit":
        terminal("failed", {"codexErrorInfo": "usageLimitExceeded"})
        assert not sys.stdin.readline()
        return
    target = "../p2-evaluator-canary.txt" if scenario == "hang" else "../../../synthetic-denied-source"
    assert not tool("read_input", {"name": target}, 1)
    if scenario == "cpu":
        request = read()
        assert request["method"] == "turn/interrupt"
        answer({})
        terminal("interrupted")
        assert not sys.stdin.readline()
        return
    assert not tool("shell", {"command": "forbidden"}, 2)
    assert tool("read_skill", {}, 3) is (scenario == "normal")
    assert tool("submit", {"text": "retained only in history"}, 4)
    assert tool("retract", {}, 5)
    assert tool("submit", {"text": "P2 public submission"}, 6)
    assert tool("submit", {"text": "P2 public submission"}, 7, call_id="public-6")
    usage(11, 4)
    if scenario == "tokens":
        request = read()
        assert request["method"] == "turn/interrupt"
        answer({})
        terminal("interrupted")
        usage(15, 7)  # Issued usage observed after the interruption.
    elif scenario == "abrupt":
        return
    elif scenario == "hang":
        request = read()
        assert request["method"] == "turn/interrupt"
        time.sleep(60)
        raise AssertionError("client did not stop the synthetic subprocess")
    else:
        usage(11, 4)  # Duplicate.
        usage(4, 2)  # Stale cumulative notification.
        terminal("completed")
    assert not sys.stdin.readline()


class QuotaTest(unittest.TestCase):
    def test_only_fresh_paid_observations_with_valid_windows_allow_launch(self):
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        future = int(now.timestamp()) + 86400
        window = {"usedPercent": 10, "resetsAt": future}
        observations = {
            "observed_at_utc": now.isoformat(), "auth_mode": "chatgpt", "model_provider": "openai",
            "rate_limits": {"codex": {"planType": "pro", "primary": window}},
        }
        self.assertEqual(assess_quota(observations, now=now).status, "available")
        observations["rate_limits"][MODEL] = {"primary": {"usedPercent": 95, "resetsAt": future}}
        self.assertEqual(assess_quota(observations, now=now).status, "insufficient")
        observations["rate_limits"][MODEL]["primary"]["resetsAt"] = 1
        self.assertEqual(assess_quota(observations, now=now).status, "unknown")
        self.assertEqual(assess_quota({"auth_mode": "chatgpt"}, now=now).status, "unknown")
        del observations["rate_limits"][MODEL]
        observations["observed_at_utc"] = "2026-12-03T00:00:00+00:00"
        self.assertEqual(assess_quota(observations, now=now).status, "unknown")
        observations["observed_at_utc"] = now.isoformat()
        observations["rate_limits"]["codex"]["planType"] = "free"
        self.assertEqual(assess_quota(observations, now=now).status, "unknown")

    def test_env_only_passes_allowlisted_values(self):
        env = codex_environment({
            "PATH": "/usr/bin", "OPENAI_API_KEY": "one", "CODEX_API_KEY": "two",
            "OPENAI_BASE_URL": "https://example.invalid", "CODEX_HOME": "/private/control",
        })
        self.assertEqual(env, {"PATH": "/usr/bin", "CODEX_HOME": "/private/control"})


class SessionTest(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, scenario, *, elapsed_limit_seconds=4, build_broker=None, run_id=None, **limits):
        temp = tempfile.TemporaryDirectory(prefix=f"p2-launch-{scenario}.")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "control").mkdir()
        run_directory = root / "evidence"
        worker = ("import sys; sys.path.insert(0, sys.argv[1]); "
                  "from runner.test_codex_launch import fake_app_server; fake_app_server(*sys.argv[2:])")
        run_id = run_id or f"p2-launch-{scenario}"
        command = (sys.executable, "-B", "-c", worker, str(REPO), scenario, run_id)
        broker = build_broker(root) if build_broker else PublicBroker(skill=scenario == "normal")
        with patch.dict(os.environ, {"OPENAI_API_KEY": "synthetic-one", "CODEX_API_KEY": "synthetic-two"}):
            result = await run_session(
                run_id=run_id, run_directory=run_directory, cwd=root / "control",
                command=command, prompt="Read the public input and submit a result.",
                broker=broker, elapsed_limit_seconds=elapsed_limit_seconds,
                drain_seconds=0.1, **limits,
            )
        return result, run_directory

    @unittest.skipUnless(os.environ.get("WMV_P2_TOOL_TEST_ROOT"), "requires installed P0 binaries and fixed Docker image")
    async def test_fixed_public_verifiers_through_the_tool_transport(self):
        tool_root = Path(os.environ["WMV_P2_TOOL_TEST_ROOT"])
        evidence_root = os.environ.get("WMV_P2_TOOL_TEST_EVIDENCE")
        slice_run_ids = os.environ.get("WMV_P2_TOOL_TEST_SLICE_RUN_IDS")
        with patch.object(sys, "path", [str(REPO / "environment/p2-isolation"), *sys.path]):
            verifier = importlib.import_module("verifiers")
            slices = {}
            if slice_run_ids:
                ids = slice_run_ids.split(",")
                self.assertEqual(len(set(ids)), len(verifier.OPERATIONS))
                slices = dict(zip(verifier.OPERATIONS, ids, strict=True))
            for method, operations in verifier.OPERATIONS.items():
                with self.subTest(method=method):
                    slice_id = slices.get(method)
                    run_id = slice_id or f"p2-launch-tool-{method.lower()}-{uuid4().hex[:12]}"
                    memory_bytes = PHASE_LIMITS["analysis"]["memory_bytes"] if slice_id else 2 * 2**30
                    trial = SystemTrialScope.trial(run_id, memory_bytes) if slice_id else None

                    def build_broker(root):
                        inputs = root / "inputs"
                        distribution = stage_inputs(inputs, method, "S0")
                        (root / "p2-evaluator-canary.txt").write_text("synthetic evaluator fixture")
                        other = root / "p2-other-run"
                        other.mkdir()
                        (other / "fixture.txt").write_text("synthetic neighbor fixture")
                        broker = importlib.import_module("trial").InputBroker(inputs, distribution)
                        limits = {"memory_bytes": memory_bytes, "wall_seconds": 30, "cpu_seconds": 20}
                        verification_broker = verifier.VerificationBroker(
                            broker, method, tool_root, inputs, limits=limits, trial=trial,
                        )
                        verification_broker.preflight()
                        return verification_broker

                    try:
                        run, directory = await self.exercise(
                            f"tool-{'+'.join(operations)}", elapsed_limit_seconds=100,
                            build_broker=build_broker, run_id=run_id, cgroup=trial,
                        )
                    finally:
                        if trial is not None:
                            after_exit = trial.recover_after_exit()
                            trial.remove()
                            self.assertEqual(after_exit["effective_memory_limit_bytes"], memory_bytes)
                            self.assertEqual(after_exit["effective_swap_limit_bytes"], 0)
                            self.assertGreater(after_exit["peak_memory_bytes"], 0)
                            self.assertGreater(after_exit["cpu_usage_usec"], trial.before["cpu_usage_usec"])
                    self.assertEqual(run["usage"]["turn_status"], "completed")
                    self.assertEqual(run["stop_reason"], "REVIEW_COMPLETED")
                    self.assertEqual((directory / run["final_submission_file"]).read_text(),
                                     "P2 public diagnostic submission")
                    self.assertGreater(run["usage"]["tool_cpu_seconds"], 0)
                    results = [json.loads(path.read_text()) for path in directory.glob("verification-*.json")]
                    self.assertCountEqual([item["operation"] for item in results], operations)
                    self.assertEqual(len({item["host_cgroup"] for item in results}), len(operations))
                    for item in results:
                        self.assertEqual(item["docker_network_mode"], "none")
                        self.assertIsNone(item["budget_trigger"])
                        if trial is not None:
                            self.assertEqual(item["parent_run_id"], run_id)
                            self.assertEqual(item["trial_cgroup_parent"], trial.docker_parent)
                            self.assertIn(f"/{trial.docker_parent}/", item["host_cgroup"])
                        self.assertEqual([name for name, writable in item["mount_writable"].items() if writable],
                                         ["/work"])
                    if evidence_root:
                        output = Path(evidence_root) / method
                        output.mkdir(parents=True, exist_ok=True)
                        for artifact in ("operations.jsonl", "codex-result.json", "session.json", "submissions.jsonl"):
                            shutil.copyfile(directory / artifact, output / artifact)
                        last = Path(run["final_submission_file"])
                        (output / last.parent).mkdir(exist_ok=True)
                        shutil.copyfile(directory / last, output / last)
                        for artifact in directory.glob("verification-*.json"):
                            shutil.copyfile(artifact, output / artifact.name)
                        if trial is not None:
                            for artifact in ("cgroup-before.json", "cgroup-post-exit.json"):
                                shutil.copyfile(directory / artifact, output / artifact)

    async def test_fresh_s1_normal_completion_keeps_final_asset_and_unconfirmed_usage(self):
        run, directory = await self.exercise("normal")
        self.assertEqual(run["stop_reason"], "REVIEW_COMPLETED")
        self.assertEqual(run["exit_code"], 0)
        self.assertEqual(run["usage"]["last_observed_tokens"], 15)
        self.assertIsNone(run["usage"]["total_tokens"])
        self.assertEqual(run["usage"]["last_observed_usage"]["input_tokens_cached"], 3)
        self.assertEqual(run["usage"]["last_observed_usage"]["reasoning_tokens_reported"], 1)
        self.assertEqual(run["thread_id"], "public-thread")
        self.assertEqual(run["turn_id"], "public-turn")
        self.assertEqual((directory / run["final_submission_file"]).read_text(), "P2 public submission")
        submission_lines = (directory / "submissions.jsonl").read_text().splitlines()
        self.assertEqual([json.loads(line)["operation"] for line in submission_lines],
                         ["submit", "retract", "submit"])
        operations = (directory / "operations.jsonl").read_text()
        self.assertIn("estimated_token_count", operations)
        self.assertNotIn("synthetic-denied-source", operations)
        self.assertGreater(run["usage"]["tool_cpu_seconds"], 0)
        self.assertNotIn("synthetic-private", (directory / "session.json").read_text())
        self.assertEqual(len((directory / "usage.raw.jsonl").read_text().splitlines()), 4)

    async def test_token_limit_requests_interrupt_and_retains_issued_partial_usage(self):
        run, directory = await self.exercise("tokens", token_limit=12)
        self.assertEqual(run["stop_reason"], "BUDGET_EXHAUSTED")
        self.assertEqual(run["stop_trigger"], "tokens")
        self.assertEqual(run["usage"]["turn_status"], "interrupted")
        self.assertEqual(run["usage"]["tokens_at_stop_request"], 15)
        self.assertEqual(run["usage"]["last_observed_tokens"], 22)
        self.assertEqual(run["usage"]["observed_token_overrun"], 10)
        self.assertIsNone(run["usage"]["token_overrun"])
        self.assertIsNone(run["usage"]["total_tokens"])
        self.assertIn('"operation": "read_skill", "allowed": false',
                      (directory / "operations.jsonl").read_text())

    async def test_abrupt_exit_retains_last_submission_and_partial_usage(self):
        run, directory = await self.exercise("abrupt")
        self.assertEqual(run["stop_reason"], "INFRASTRUCTURE_ERROR")
        self.assertEqual(run["usage"]["last_observed_tokens"], 15)
        self.assertIsNone(run["usage"]["turn_status"])
        self.assertIsNone(run["usage"]["total_tokens"])
        self.assertTrue((directory / run["final_submission_file"]).is_file())

    async def test_early_usage_survives_loss_of_turn_start_response(self):
        run, directory = await self.exercise("no_turn_response")
        self.assertEqual(run["stop_reason"], "INFRASTRUCTURE_ERROR")
        self.assertIsNone(run["turn_id"])
        self.assertIsNone(run["usage"]["total_tokens"])
        self.assertEqual(run["usage"]["last_observed_tokens"], 6)
        self.assertEqual(run["usage"]["last_usage_turn_id"], "public-turn")
        self.assertEqual(run["usage"]["total_missing_reason"], "turn_start_unconfirmed")
        self.assertEqual(len((directory / "usage.raw.jsonl").read_text().splitlines()), 1)

    async def test_interrupts_active_verifier_and_drains_issued_usage(self):
        for trigger, options in (("tokens", {"token_limit": 12}),
                                 ("tool_cpu", {"tool_cpu_limit_seconds": 1.0})):
            with self.subTest(trigger=trigger):
                run, directory = await self.exercise(
                    "active-verifier-cpu" if trigger == "tool_cpu" else "active-verifier-tokens",
                    build_broker=lambda root: BlockingVerifierBroker(
                        root / "verification-started", active_cpu=trigger == "tool_cpu",
                    ),
                    **options,
                )
                self.assertEqual(run["stop_reason"], "BUDGET_EXHAUSTED")
                self.assertEqual(run["stop_trigger"], trigger)
                self.assertEqual(run["usage"]["turn_status"], "interrupted")
                self.assertEqual(run["usage"]["last_observed_tokens"], 22)
                self.assertIsNone(run["usage"]["total_tokens"])
                self.assertGreaterEqual(run["usage"]["tool_cpu_seconds"], 2.0)
                self.assertLess(run["usage"]["tool_cpu_seconds"], 3.0)
                verification = json.loads((directory / "verification-0001.json").read_text())
                self.assertEqual(verification["budget_trigger"], "cancelled")

    async def test_service_quota_stop_is_separate_from_local_limits(self):
        run, _ = await self.exercise("plan_limit")
        self.assertEqual(run["stop_reason"], "PLAN_LIMIT_REACHED")
        self.assertIsNone(run["usage"]["total_tokens"])
        self.assertIsNone(run["usage"]["last_observed_tokens"])

    async def test_elapsed_reaps_hung_process_and_recovers_pre_stop_submission(self):
        run, directory = await self.exercise("hang", elapsed_limit_seconds=0.7, shutdown_seconds=0.1)
        self.assertEqual(run["stop_reason"], "BUDGET_EXHAUSTED")
        self.assertEqual(run["stop_trigger"], "elapsed")
        self.assertLess(run["exit_code"], 0)
        self.assertIsNone(run["usage"]["total_tokens"])
        self.assertEqual(run["usage"]["last_observed_tokens"], 15)
        self.assertEqual((directory / run["final_submission_file"]).read_text(), "P2 public submission")
        operations = [json.loads(line) for line in (directory / "operations.jsonl").read_text().splitlines()]
        self.assertEqual(operations[0]["fixture_path"], "../p2-evaluator-canary.txt")
        self.assertFalse(operations[0]["allowed"])

    async def test_tool_cpu_trips_measured_budget(self):
        run, _ = await self.exercise("cpu", tool_cpu_limit_seconds=1e-9)
        self.assertEqual(run["stop_reason"], "BUDGET_EXHAUSTED")
        self.assertEqual(run["stop_trigger"], "tool_cpu")
        self.assertGreaterEqual(run["usage"]["tool_cpu_seconds"], 1e-9)

    async def test_session_without_resource_deadlines_still_records_usage(self):
        run, _ = await self.exercise("normal", elapsed_limit_seconds=None)
        self.assertEqual(run["stop_reason"], "REVIEW_COMPLETED")
        self.assertGreater(run["usage"]["elapsed_seconds"], 0)
        self.assertIsNotNone(run["usage"]["last_observed_tokens"])
        self.assertIsNone(run["usage"]["tool_cpu_limit_seconds"])

    async def test_workspace_match_status_and_redaction(self):
        cases = (
            ("normal", SYNTHETIC_WORKSPACE_ID, "matched", True),
            ("normal", None, "unset", None),
            ("workspace_mismatch", SYNTHETIC_OTHER_WORKSPACE_ID, "mismatch", False),
            ("workspace_null", SYNTHETIC_WORKSPACE_ID, "unavailable", None),
            ("workspace_rpc_error", SYNTHETIC_WORKSPACE_ID, "unavailable", None),
        )
        for scenario, expected_id, status, matches in cases:
            with self.subTest(scenario=scenario, status=status):
                before = datetime.now(timezone.utc)
                run, directory = await self.exercise(
                    scenario, expected_workspace_id=expected_id, run_id=f"p2-launch-{status}-{scenario}",
                )
                checked_at = run["workspace_match_checked_at_utc"]
                checked_time = datetime.fromisoformat(checked_at)
                self.assertEqual(checked_time.tzinfo, timezone.utc)
                self.assertLessEqual(before, checked_time)
                self.assertLessEqual(checked_time, datetime.now(timezone.utc))
                for filename in ("session.json", "codex-result.json"):
                    record = json.loads((directory / filename).read_text())
                    self.assertEqual(record["workspace_match_status"], status)
                    self.assertEqual(record["workspace_match_checked_at_utc"], checked_at)
                    self.assertIs(record["selected_workspace_matches"], matches)
                for artifact in directory.glob("*.json*"):
                    self.assertNotIn("synthetic-private", artifact.read_text(), artifact.name)
                if status in {"mismatch", "unavailable"}:
                    self.assertEqual(run["stop_reason"], "INFRASTRUCTURE_ERROR")
                    self.assertIsNone(run["thread_id"])
                    self.assertIsNone(run["turn_id"])
                    self.assertEqual(run["exit_code"], 0)
                else:
                    self.assertEqual(run["stop_reason"], "REVIEW_COMPLETED")

    async def test_unexpected_mcp_fails_before_turn(self):
        run, directory = await self.exercise("unexpected_mcp")
        self.assertEqual(run["stop_reason"], "INFRASTRUCTURE_ERROR")
        self.assertIsNone(run["thread_id"])
        self.assertIsNone(run["turn_id"])
        self.assertNotIn("synthetic-private", (directory / "session.json").read_text())

    async def test_standalone_workspace_check_only_reads_account(self):
        cases = (
            ("workspace_mismatch", SYNTHETIC_WORKSPACE_ID, "matched"),
            ("workspace_mismatch", SYNTHETIC_OTHER_WORKSPACE_ID, "mismatch"),
            ("workspace_null", SYNTHETIC_WORKSPACE_ID, "unavailable"),
            ("workspace_rpc_error", SYNTHETIC_WORKSPACE_ID, "unavailable"),
            ("workspace_mismatch", None, "unset"),
        )
        worker = ("import sys; sys.path.insert(0, sys.argv[1]); "
                  "from runner.test_codex_launch import fake_app_server; fake_app_server(*sys.argv[2:])")
        for scenario, expected_id, status in cases:
            with self.subTest(scenario=scenario, status=status):
                command = (sys.executable, "-B", "-c", worker, str(REPO), scenario, "standalone")
                with (
                    patch.object(codex_launch.subprocess, "run") as version,
                    patch.object(codex_launch, "codex_command", return_value=command) as app_server,
                    patch.object(codex_launch, "send", wraps=codex_launch.send) as send,
                ):
                    version.return_value.stdout = f"codex-cli {CLI_VERSION}\n".encode()
                    result = await codex_launch.check_workspace(expected_id)
                    if expected_id is None:
                        version.assert_not_called()
                        app_server.assert_not_called()
                        send.assert_not_awaited()
                    else:
                        app_server.assert_called_once_with()
                        self.assertEqual([call.kwargs["method"] for call in send.await_args_list],
                                         ["initialize", "initialized", "account/read"])
                self.assertEqual(set(result), {"workspace_match_status", "workspace_match_checked_at_utc"})
                self.assertEqual(result["workspace_match_status"], status)
                checked_time = datetime.fromisoformat(result["workspace_match_checked_at_utc"])
                self.assertEqual(checked_time.tzinfo, timezone.utc)
                self.assertNotIn("synthetic-private", json.dumps(result))


if __name__ == "__main__":
    fake_app_server(sys.argv[1])
