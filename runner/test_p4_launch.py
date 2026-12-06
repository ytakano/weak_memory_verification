"""Check P4 admission and evidence against a synthetic App Server."""

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

from runner.p4_launch import run_session
from runner.test_codex_launch import PublicBroker, SYNTHETIC_WORKSPACE_ID


def fake_server(scenario):
    import time

    def read():
        line = sys.stdin.readline()
        return json.loads(line) if line else None

    def emit(**message):
        print(json.dumps(message), flush=True)

    def reply(method, result):
        request = read()
        assert request["method"] == method
        emit(id=request["id"], result=result(request.get("params")) if callable(result) else result)

    reply("initialize", {})
    assert read()["method"] == "initialized"
    reply("account/read", {"account": {"type": "chatgpt", "planType": "pro"},
                           "workspaceRouting": {"chatgptAccountId": SYNTHETIC_WORKSPACE_ID}})
    reply("config/read", {"config": {"forced_login_method": "chatgpt", "model_provider": "openai",
                                     "web_search": "disabled", "mcp_servers": {}}})
    reply("thread/start", lambda p: {"model": "gpt-6.2-sol", "modelProvider": "openai",
                                      "approvalPolicy": "never", "sandbox": {"type": "readOnly"},
                                      "thread": {"id": "t", "ephemeral": True}, "cwd": p["cwd"]})
    default = {"limitId": "codex", "planType": "pro",
               "primary": {"usedPercent": 80, "resetsAt": int(time.time()) + 60}}
    model = {"limitId": "sol", "normalModelSlug": "gpt-6.2-sol",
             "primary": {"usedPercent": 81 if scenario == "quota" else 25,
                         "resetsAt": None if scenario == "unknown" else int(time.time()) + 120}}
    reply("account/rateLimits/read", {"rateLimits": default, "rateLimitsByLimitId": {"sol": model}})
    if scenario in ("quota", "unknown"):
        assert read() is None
        return
    reply("turn/start", {"turn": {"id": "u"}})
    if scenario == "oom":
        reply("turn/interrupt", {})
        emit(method="turn/completed", params={"threadId": "t", "turn": {"id": "u", "status": "interrupted"}})
        assert read() is None
        return

    def tool_result(sequence, name, arguments):
        emit(id=sequence, method="item/tool/call",
             params={"threadId": "t", "turnId": "u", "tool": name, "callId": str(sequence),
                     "arguments": arguments})
        return read()["result"]

    def tool(sequence, name, arguments):
        return tool_result(sequence, name, arguments)["success"]

    if scenario == "skill":
        assert not tool(6, "submit", {"text": "denied before skill"})
        assert tool(7, "read_skill", {})
        assert tool(8, "submit", {"text": '{"summary":"after skill","model_asset_id":null}'})
        assert tool(9, "retract", {})
    if scenario == "submission":
        for sequence, payload, expected in (
            (6, "{", "line 1, column 2"),
            (7, '{"summary":3}', "Missing required field `model_asset_id`."),
        ):
            result = tool_result(sequence, "submit", {"text": payload})
            assert not result["success"] and expected in result["contentItems"][0]["text"]
        assert "Field `summary` must be a nonempty string." in result["contentItems"][0]["text"]
        corrected = '{"preparation":{"summary":"public fixture","model_asset_id":null}}'
        result = tool_result(8, "submit", {"text": corrected})
        assert result["success"] and json.loads(result["contentItems"][0]["text"])["sequence"] == 1
        assert not tool(9, "submit", {"text": "{}"})
        emit(method="turn/completed", params={"threadId": "t", "turn": {"id": "u", "status": "completed"}})
        assert read() is None
        return
    emit(method="thread/tokenUsage/updated", params={"threadId": "t", "turnId": "u", "tokenUsage": {
        "total": {"inputTokens": 9, "outputTokens": 3, "cachedInputTokens": 1, "reasoningOutputTokens": 1,
                  "totalTokens": 12},
    }})
    emit(method="turn/completed", params={"threadId": "t", "turn": {
        "id": "u", "status": "failed", "error": {
            "codexErrorInfo": "usageLimitExceeded" if scenario == "provider" else "contextWindowExceeded",
        },
    }})
    assert read() is None


class FixtureCgroup:
    before = {"memory_limit_method": "cgroup_v2", "memory_limit_bytes": 16 * 2**30,
              "effective_memory_limit_bytes": 16 * 2**30, "swap_limit_bytes": 0,
              "effective_swap_limit_bytes": 0, "peak_memory_bytes": 0, "cpu_usage_usec": 0,
              "memory_events": {"oom": 0, "oom_kill": 0}, "populated": False}

    def command(self, *command):
        return command

    def snapshot(self):
        return self.before | {"peak_memory_bytes": 25, "cpu_usage_usec": 10}

    recover_after_exit = snapshot


class OomCgroup(FixtureCgroup):
    def snapshot(self):
        return super().snapshot() | {"memory_events": {"oom": 1, "oom_kill": 1}}

    recover_after_exit = snapshot


class P4LaunchTest(unittest.TestCase):
    def execute(self, scenario):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cwd = root / "empty"
            cwd.mkdir()
            records = root / "evidence"
            requested = []
            test_root = Path(__file__).resolve().parents[1]
            fake = ("import sys; sys.path.insert(0, sys.argv[1]); "
                    "from runner.test_p4_launch import fake_server; fake_server(sys.argv[2])")
            result = asyncio.run(run_session(
                run_id="synthetic", run_directory=records, cwd=cwd,
                command=(sys.executable, "-B", "-c", fake, str(test_root), scenario),
                prompt="synthetic public fixture", broker=PublicBroker(skill=scenario == "skill"),
                cgroup=OomCgroup() if scenario == "oom" else FixtureCgroup(),
                expected_workspace_id=SYNTHETIC_WORKSPACE_ID,
                require_skill_first=scenario == "skill", on_turn_request=lambda: requested.append(True),
                drain_seconds=0,
            ))
            return (result, requested, json.loads((records / "quota-before-turn.json").read_text()),
                    (records / "submissions.jsonl").read_text().splitlines())

    def test_holds_on_model_specific_quota_or_unknown_reset(self):
        for scenario, trigger in (("quota", "quota_insufficient"), ("unknown", "quota_unknown")):
            with self.subTest(scenario=scenario):
                result, requested, quota, _ = self.execute(scenario)
                self.assertEqual(result["stop_reason"], "LAUNCH_HELD")
                self.assertEqual(result["stop_trigger"], trigger)
                self.assertEqual(requested, [])
                self.assertEqual(quota["windows"][0]["bucket"], "sol")

    def test_skill_admission_retraction_and_context_stop(self):
        result, requested, _, history = self.execute("skill")
        self.assertEqual(requested, [True])
        self.assertEqual(result["stop_reason"], "CONTEXT_LIMIT_REACHED")
        self.assertEqual(result["usage"]["skill_read_status"], "late")
        self.assertEqual(result["usage"]["last_observed_tokens"], 12)
        self.assertEqual(result["usage"]["trial_cpu_seconds"], 0.00001)
        self.assertIsNone(result["usage"]["total_tokens"])
        self.assertIsNone(result["final_submission_file"])
        self.assertEqual([json.loads(line)["operation"] for line in history], ["submit", "retract"])

    def test_provider_limit_distinct_from_context_stop(self):
        result, requested, _, _ = self.execute("provider")
        self.assertEqual(requested, [True])
        self.assertEqual(result["stop_reason"], "PLAN_LIMIT_REACHED")

    def test_submission_diagnostics_allow_correction_and_keep_last_valid_submission(self):
        result, requested, _, history = self.execute("submission")
        self.assertEqual(requested, [True])
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        self.assertEqual(result["final_submission_file"], "assets/submission-0001.txt")
        self.assertEqual([json.loads(line)["operation"] for line in history], ["submit"])

    def test_trial_oom_stops_with_the_cgroup_reason(self):
        result, requested, _, _ = self.execute("oom")
        self.assertEqual(requested, [True])
        self.assertEqual(result["stop_reason"], "OOM")
        self.assertEqual(result["stop_trigger"], "oom")
        self.assertEqual(result["usage"]["memory_limit_bytes"], 16 * 2**30)
