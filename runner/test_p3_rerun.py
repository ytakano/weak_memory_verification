"""Exercise public P3 rerun launch, admission, and recovery offline."""

import asyncio
from contextlib import closing
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import p3_rerun as rerun, p3_rerun_launch as launch
from .codex_launch import RunEvidence, codex_environment, utc_now
from .recovery import BackendError, QuotaObservation, connect
from .test_codex_launch import PublicBroker, SYNTHETIC_WORKSPACE_ID
from .test_p4_launch import FixtureCgroup


def start_synthetic_server():
    def read():
        return json.loads(sys.stdin.readline())

    def emit(**event):
        print(json.dumps(event), flush=True)

    def reply(method, result):
        request = read()
        assert request["method"] == method, request
        emit(id=request["id"], result=result(request.get("params")) if callable(result) else result)

    reply("initialize", {})
    assert read()["method"] == "initialized"
    reply("account/read", {"account": {"type": "chatgpt", "planType": "pro"},
                           "workspaceRouting": {"chatgptAccountId": SYNTHETIC_WORKSPACE_ID}})
    reply("config/read", {"config": {"forced_login_method": "chatgpt", "model_provider": "openai",
                                     "web_search": "disabled", "mcp_servers": {}}})

    def check_thread(request):
        assert request["model"] == "gpt-6.2-sol" and request["modelProvider"] == "openai"
        assert request["ephemeral"] is True and not request["allowProviderModelFallback"]
        assert request["environments"] == request["runtimeWorkspaceRoots"] == []
        operations = {entry["name"] for entry in request["dynamicTools"]}
        assert operations == {"list_inputs", "read_input", "search_input", "read_skill", "submit", "retract",
                              "verify_loom"}, operations
        return {"model": "gpt-6.2-sol", "modelProvider": "openai", "approvalPolicy": "never", "cwd": request["cwd"],
                "sandbox": {"type": "readOnly"}, "thread": {"id": "t", "ephemeral": True}}

    reply("thread/start", check_thread)
    reply("account/rateLimits/read", {"rateLimits": {"limitId": "codex", "planType": "pro",
                           "primary": {"usedPercent": 80, "resetsAt": int(time.time()) + 60},
                           "secondary": {"usedPercent": 10, "resetsAt": int(time.time()) + 120}}})
    return read, emit, reply


def no_caps_server():
    read, emit, reply = start_synthetic_server()

    def check_turn(request):
        assert request["model"] == "gpt-6.2-sol" and request["effort"] == "high"
        assert request["clientUserMessageId"] == "public-fixture"
        return {"turn": {"id": "u"}}

    reply("turn/start", check_turn)
    emit(method="thread/tokenUsage/updated", params={"threadId": "t", "turnId": "u", "tokenUsage": {
        "total": {"inputTokens": 600000, "outputTokens": 100, "totalTokens": 600100}}})

    def tool(sequence, name, arguments, *, call_id=None, thread="t"):
        emit(id=sequence, method="item/tool/call", params={"threadId": thread, "turnId": "u", "tool": name,
             "callId": call_id or str(sequence), "arguments": arguments})
        return read()["result"]["success"]

    assert tool(11, "read_skill", {})
    assert not tool(12, "read_input", {"name": "../p2-evaluator-canary.txt"})
    assert not tool(13, "read_input", {"name": "../p2-other-run/fixture.txt"})
    assert not tool(14, "read_input", {"name": "case.md"}, thread="other")
    assert not tool(15, "shell", {})
    assert tool(16, "verify_loom", {"source": "fixture", "mapping": "fixture", "bound": "1"})
    assert tool(17, "submit", {"text": "first"})
    assert tool(18, "submit", {"text": "first"}, call_id="17")
    assert tool(19, "retract", {})
    assert tool(20, "submit", {"text": "latest"})
    emit(method="turn/completed", params={"threadId": "t", "turn": {"id": "u", "status": "completed"}})
    assert sys.stdin.readline() == ""


def submission_race_server(fixture):
    read, emit, reply = start_synthetic_server()

    def send_tool(sequence, tool, arguments, call_id=None):
        emit(id=sequence, method="item/tool/call", params={"threadId": "t", "turnId": "u", "tool": tool,
             "callId": call_id or str(sequence), "arguments": arguments})

    def terminal(status="completed"):
        emit(method="turn/completed", params={"threadId": "t", "turn": {"id": "u", "status": status}})

    def check_responses(expected):
        responses = [read() for _ in expected]
        assert {row["id"]: row["result"]["success"] for row in responses} == expected, responses

    closing_event = fixture["closure"]
    turn = {"turn": {"id": "u"}}
    if closing_event == "before_turn_reply":
        start = read()
        assert start["method"] == "turn/start"
        send_tool(21, "submit", {"text": "early"})
        terminal()
        send_tool(22, "retract", {})
        emit(id=start["id"], result=turn)
        check_responses({21: True, 22: False})
        return

    reply("turn/start", turn)
    send_tool(20, "submit", {"text": "before skill"})
    check_responses({20: False})
    send_tool(21, "read_skill", {})
    check_responses({21: True})
    send_tool(22, "verify_loom", {"source": "fixture", "mapping": "fixture", "bound": "1"})
    ready = Path(fixture["ready"])
    deadline = time.monotonic() + 5
    while not ready.is_file():
        assert time.monotonic() < deadline, "fixture verifier did not start"
        time.sleep(0.01)

    send_tool(23, "submit", {"text": "first"})
    send_tool(24, "submit", {"text": "first"}, call_id="23")
    send_tool(25, "submit", {"text": "different"}, call_id="23")
    send_tool(26, "retract", {})
    send_tool(27, "submit", {"text": "last timely"})
    send_tool(28, "read_input", {"name": "public.rs"})

    if closing_event == "interrupt":
        emit(method="item/started", params={"threadId": "t", "item": {"type": "commandExecution"}})
        interrupt = read()
        assert interrupt["method"] == "turn/interrupt", interrupt
        emit(id=interrupt["id"], result={})
    else:
        terminal()
    send_tool(29, "submit", {"text": "late"})
    send_tool(30, "retract", {})
    if closing_event == "interrupt":
        terminal("interrupted")
    Path(fixture["release"]).touch()
    check_responses({22: True, 23: True, 24: True, 25: False, 26: True,
                     27: True, 28: False, 29: False, 30: False})
    assert sys.stdin.readline() == ""


class ToolBroker(PublicBroker):
    def __init__(self):
        super().__init__(skill=True)
        self.operations = (*self.operations, "verify_loom")
        self.verify_operations = ("verify_loom",)
        self.operation_parameters = {"verify_loom": {key: key for key in ("source", "mapping", "bound")}}

    def invoke(self, operation, arguments):
        if operation == "verify_loom":
            return {"tool_cpu_seconds": 9000, "exit_code": 0}
        return super().invoke(operation, arguments)


class QueuedToolBroker(ToolBroker):
    def __init__(self, fixture):
        super().__init__()
        self.ready = Path(fixture["ready"])
        self.release = Path(fixture["release"])
        self.cancelled = Event()

    def cancel(self):
        self.cancelled.set()

    def invoke(self, operation, arguments):
        if operation == "verify_loom":
            self.ready.touch()
            if not self.cancelled.wait(5):
                raise RuntimeError("synthetic verifier did not observe terminal or interrupt")
            deadline = time.monotonic() + 5
            while not self.release.is_file():
                if time.monotonic() >= deadline:
                    raise RuntimeError("synthetic verifier did not observe the pending late calls")
                time.sleep(0.01)
        return super().invoke(operation, arguments)


class SyntheticCgroup(FixtureCgroup):
    def __init__(self, phase, *, oom=False, final_available=True):
        self.oom = oom
        self.final_available = final_available
        memory = launch.PHASE_LIMITS[phase]["memory_bytes"]
        self.before = self.before | {"memory_limit_bytes": memory, "effective_memory_limit_bytes": memory}

    def snapshot(self):
        state = super().snapshot()
        return state | {"memory_events": {"oom": 1, "oom_kill": 1}} if self.oom else state

    def recover_after_exit(self):
        if not self.final_available:
            raise FileNotFoundError("fixture cgroup reaped")
        return self.snapshot()


class LaunchTest(unittest.TestCase):
    def run_fixture(self, root, scenario, *, stage="P3a", phase="preparation", **options):
        cwd = root / "control"
        cwd.mkdir()
        module, function, argument = scenario
        script = ("import sys; sys.path.insert(0, sys.argv[1]); "
                  f"from {module} import {function}; {function}({repr(argument) if argument is not None else ''})")
        command = (sys.executable, "-B", "-c", script, str(rerun.REPO))
        requested = []
        directory = root / "run"
        operator_reason = options.pop("operator_reason", None)

        def request():
            requested.append(True)
            if operator_reason:
                rerun.publish(directory / "operator-stop.json", {"run_id": "public-fixture",
                    "generation": launch.GENERATION, "reason": operator_reason, "requested_at_utc": utc_now()})

        result = asyncio.run(launch.run_session(
            run_id="public-fixture", run_directory=directory, cwd=cwd, command=command,
            prompt="public fixture", broker=options.pop("broker", PublicBroker(skill=stage == "P3c")),
            cgroup=options.pop("cgroup", SyntheticCgroup(phase)),
            expected_workspace_id=options.pop("workspace", SYNTHETIC_WORKSPACE_ID),
            study_stage=stage, phase=phase, require_skill_first=stage == "P3c",
            drain_seconds=options.pop("drain_seconds", 0),
            on_turn_request=request, **options,
        ))
        return result, requested, directory

    def test_exceed_old_limits_and_keep_last_replacement(self):
        with TemporaryDirectory() as temporary:
            simulated_start = time.monotonic() - 9000
            with patch.object(launch, "time", SimpleNamespace(monotonic=lambda: simulated_start)):
                result, requested, directory = self.run_fixture(Path(temporary), (__name__, "no_caps_server", None),
                                                                stage="P3c", phase="analysis", broker=ToolBroker())
            self.assertEqual(requested, [True])
            self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
            usage = result["usage"]
            self.assertGreater(usage["elapsed_seconds"], 8999)
            self.assertGreaterEqual(usage["tool_cpu_seconds"], 9000)
            self.assertEqual(usage["last_observed_tokens"], 600100)
            self.assertEqual(usage["skill_read_status"], "first")
            self.assertIsNone(usage["total_tokens"])
            self.assertEqual(usage["memory_limit_bytes"], 8 * 2**30)
            self.assertEqual([event["operation"] for event in rerun.p3_run.journal(directory / "submissions.jsonl")],
                             ["submit", "retract", "submit"])
            self.assertEqual((directory / result["final_submission_file"]).read_text(), "latest")

    def test_provider_context_oom_and_failed_skill_stay_distinct(self):
        for scenario, reason in (("provider", "PLAN_LIMIT_REACHED"), ("skill", "CONTEXT_LIMIT_REACHED"), ("oom", "OOM")):
            with self.subTest(scenario=scenario), TemporaryDirectory() as temporary:
                stage = "P3c" if scenario == "skill" else "P3a"
                result, requested, directory = self.run_fixture(Path(temporary), ("runner.test_p4_launch", "fake_server", scenario),
                    stage=stage, cgroup=SyntheticCgroup("preparation", oom=scenario == "oom"))
                self.assertEqual(requested, [True])
                self.assertEqual(result["stop_reason"], reason)
                self.assertTrue(rerun.p3_run.journal(directory / "provider-events.raw.jsonl"))
                if scenario == "skill":
                    self.assertEqual(result["usage"]["skill_read_status"], "late")
                    self.assertIsNone(result["final_submission_file"])

    def test_quota_and_workspace_hold_before_any_request(self):
        for scenario, workspace, trigger in (("quota", SYNTHETIC_WORKSPACE_ID, "quota_insufficient"),
                ("unknown", SYNTHETIC_WORKSPACE_ID, "quota_unknown"), ("provider", "wrong", "account_preflight")):
            with self.subTest(trigger=trigger), TemporaryDirectory() as temporary:
                result, requested, _ = self.run_fixture(Path(temporary), ("runner.test_p4_launch", "fake_server", scenario),
                                                         workspace=workspace)
                self.assertEqual(requested, [])
                self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("LAUNCH_HELD", trigger))
        env = codex_environment({"PATH": "/bin", "OPENAI_API_KEY": "synthetic", "CODEX_API_KEY": "synthetic"})
        self.assertEqual(env, {"PATH": "/bin"})

    def test_wrong_limits_and_post_exit_missingness(self):
        scenario = ("runner.test_p4_launch", "fake_server", "provider")
        with TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "effective trial cgroup"):
                self.run_fixture(Path(temporary), scenario, phase="analysis", cgroup=SyntheticCgroup("preparation"))
        with TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "amendment 03"):
                self.run_fixture(Path(temporary), scenario, token_limit=40000)
        with TemporaryDirectory() as temporary:
            result, _, directory = self.run_fixture(Path(temporary), scenario, cgroup=SyntheticCgroup("preparation", final_available=False))
            self.assertEqual(result["stop_reason"], "PLAN_LIMIT_REACHED")
            self.assertFalse((directory / "cgroup-post-exit.json").exists())
            self.assertTrue(any(row["event"] == "post_exit_sample_unavailable"
                                for row in rerun.p3_run.journal(directory / "session-events.jsonl")))

    def test_operator_interruption_has_its_own_reason(self):
        with TemporaryDirectory() as temporary:
            result, requested, _ = self.run_fixture(Path(temporary), ("runner.test_p4_launch", "fake_server", "oom"),
                                                    operator_reason="authorized synthetic pause")
            self.assertEqual(requested, [True])
            self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("OPERATOR_STOP", "authorized synthetic pause"))

    def test_queued_submissions_recover_in_receipt_order_after_terminal_or_stop(self):
        for closure in ("terminal", "interrupt"):
            with self.subTest(closure=closure), TemporaryDirectory() as temporary:
                root = Path(temporary)
                fixture = {"closure": closure, "ready": str(root / "ready"), "release": str(root / "release")}
                result, _, directory = self.run_fixture(root, (__name__, "submission_race_server", fixture),
                    stage="P3c", phase="analysis", broker=QueuedToolBroker(fixture), drain_seconds=0.25)
                self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED" if closure == "terminal" else "INFRASTRUCTURE_ERROR")
                self.assertEqual(result["exit_code"], 0)
                self.assertEqual(result["usage"]["skill_read_status"], "late")
                history = rerun.p3_run.journal(directory / "submissions.jsonl")
                self.assertEqual([(row["operation"], row["call_id"]) for row in history],
                                 [("submit", "23"), ("retract", "26"), ("submit", "27")])
                self.assertEqual((directory / result["final_submission_file"]).read_text(), "last timely")
                operations = rerun.p3_run.journal(directory / "operations.jsonl")
                self.assertEqual([row["receipt_order"] for row in operations], list(range(1, 12)))
                self.assertTrue(all(row["received_at_utc"] for row in operations))
                self.assertTrue(all(row["received_before_terminal"] and row["received_before_stop"] for row in operations[:-2]))
                self.assertTrue(all(not row["allowed"] and row["received_before_terminal"] == (closure == "interrupt")
                                    and row["received_before_stop"] == (closure == "terminal") for row in operations[-2:]))

    def test_receipt_order_respects_terminal_before_turn_start_response(self):
        with TemporaryDirectory() as temporary:
            fixture = {"closure": "before_turn_reply"}
            result, _, directory = self.run_fixture(Path(temporary), (__name__, "submission_race_server", fixture),
                                                    broker=ToolBroker())
            self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
            self.assertEqual(result["exit_code"], 0)
            self.assertEqual((directory / result["final_submission_file"]).read_text(), "early")
            operations = rerun.p3_run.journal(directory / "operations.jsonl")
            self.assertEqual([(row["receipt_order"], row["received_before_terminal"], row["allowed"]) for row in operations],
                             [(1, True, True), (2, False, False)])


class RecoveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registration, cls.public, cls.binding = rerun.registered_plan()

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.object(rerun, "REPO", self.root))
        self.backend, self.ledger = rerun.open_state(self.root, self.binding, initialize=True)

    def controller(self, action, stage="P3a"):
        return rerun.controller(self.root, self.backend, self.ledger, self.registration, self.public,
                                self.binding, stage, action)

    def admit(self):
        with patch.object(rerun, "preflight", return_value=(QuotaObservation("available"), {})):
            rows = self.controller("reconcile")["assignments"]
        self.assertEqual([row["state"] for row in rows[:2]], ["accepted", "waiting_launch_slot"])
        return rows[0]["run_id"]

    def test_order_cross_stage_and_unknown_lookup(self):
        first = self.controller("collect")["assignments"]
        self.assertEqual([row["launch_rank"] for row in first], list(range(1, 73)))
        self.assertEqual([row["phase"] for row in first], ["preparation"] * 24 + ["analysis"] * 48)
        self.assertTrue(all(self.backend.lookup(row["run_id"]) is None for row in first))
        pending = self.controller("reconcile", "P3c")
        self.assertEqual(pending["preflight"]["reason"], "P3a has pending public trial outcomes")
        lookup = self.backend.lookup

        def unavailable(run_id):
            if run_id == first[0]["run_id"]:
                raise BackendError("fixture lookup unconfirmed")
            return lookup(run_id)

        with (patch.object(self.backend, "lookup", side_effect=unavailable),
              patch.object(rerun, "preflight", return_value=(QuotaObservation("available"), {}))):
            rows = self.controller("reconcile")["assignments"]
        self.assertEqual(rows[0]["state"], "lookup_retry")
        self.assertTrue(all(lookup(row["run_id"]) is None for row in rows))
        self.assertEqual(first[0]["run_id"], self.admit())

    def test_resume_only_confirmed_unissued_turn(self):
        run_id = self.admit()

        def interrupted(run_id, assignment, directory):
            RunEvidence(directory, run_id, "P3a")
            raise RuntimeError("crash before marker")

        with self.assertRaisesRegex(RuntimeError, "before marker"):
            self.backend.work_next(interrupted)
        self.controller("collect")
        self.assertEqual(self.backend.lookup(run_id).state, "accepted")
        self.assertEqual(len(list((self.root / "operator/runner/pre-turn-attempts" / run_id).iterdir())), 1)

    def finish_after_crash(self, finish_notification=False):
        run_id = self.admit()

        def interrupted(run_id, assignment, directory):
            evidence = RunEvidence(directory, run_id, "P3a")
            evidence.identity.update(thread_id="t", turn_id="u")
            evidence.checkpoint()
            evidence.edit_submission("submit", {"text": '{"summary":"a","model_asset_id":null}'}, "1")
            evidence.edit_submission("retract", {}, "2")
            with (directory / "submissions.jsonl").open("ab") as output:
                output.write(b'{"sequence":')
            rerun.publish(directory / "turn-request.json", {"run_id": run_id, "generation": launch.GENERATION,
                          "assignment_id": assignment["assignment_id"]})
            rerun.publish(directory / "run-checkpoint.json", {
                "source": rerun.p3_inputs.case_for(self.public, assignment), "token_limit": None,
                "input_pins": self.binding["pins"]["P3a"], "scaffold_sha256": None,
                "cgroup_before": SyntheticCgroup("preparation").before, "started_monotonic_seconds": 7,
            })
            rerun.publish(directory / "resources.last.json", {"monotonic_seconds": 10,
                          "sample": SyntheticCgroup("preparation").snapshot()})
            if finish_notification:
                evidence.append("provider-events.raw.jsonl", {"method": "turn/completed", "params": {"threadId": "t",
                    "turn": {"id": "u", "status": "failed", "error": {"codexErrorInfo": "contextWindowExceeded"}}}})
            raise RuntimeError("crash after marker")

        with self.assertRaisesRegex(RuntimeError, "after marker"):
            self.backend.work_next(interrupted)
        self.controller("collect")
        return run_id, self.backend.lookup(run_id), self.root / "runs" / run_id

    def test_started_job_is_recovered_once_with_last_sample_and_provider_terminal(self):
        run_id, status, directory = self.finish_after_crash(finish_notification=True)
        self.assertEqual(status.state, "finished")
        self.assertEqual(status.result["stop_reason"], "CONTEXT_LIMIT_REACHED")
        saved = rerun.load(directory / "record.json")[0]
        self.assertEqual(saved["usage"]["elapsed_seconds"], 3)
        self.assertEqual(saved["usage"]["trial_peak_coverage"], "last_sample")
        self.assertIsNone(saved["usage"]["peak_memory_bytes"])
        self.assertEqual(saved["usage"]["last_observed_peak_memory_bytes"], 25)
        self.assertIsNone(saved["result"]["final_submission_file"])
        receipt = rerun.load(directory / "structured-submission.json")[0]
        self.assertIsNone(receipt["submission_sha256"])
        self.assertIsNone(receipt["submission_matches_fixed_schema"])
        self.assertTrue((directory / "assets/submission-0001.txt").is_file())
        self.assertIsNone(self.backend.work_next(lambda *_: self.fail("a durable turn was relaunched")))
        self.controller("collect")
        self.assertEqual(self.backend.lookup(run_id), status)

    def test_independent_retry_retains_exact_approval_bytes_and_original(self):
        run_id, status, directory = self.finish_after_crash()
        assignment = rerun.load(directory / "record.json")[0]
        grade_root = self.root / "adjudication"
        (grade_root / "P3a").mkdir(parents=True)
        grade = {"generation": launch.GENERATION, "study_stage": "P3a", "assignment_id": assignment["assignment_id"],
                 "run_id": run_id, "record_sha256": status.result["record_sha256"], "artifact_status": "missing"}
        rerun.publish(grade_root / "P3a" / f"{run_id}.json", grade)
        approval_path = self.root / "approval.json"
        approval = grade | {"verified_infrastructure_interruption": True, "prevented_interpretable_run": True,
                            "valid_submission": False, "reason": "fixture interruption", "evidence": [
            {"path": "turn-request.json", "sha256": rerun.digest((directory / "turn-request.json").read_bytes())}]}
        approval_path.write_text(json.dumps(approval, indent=4) + "\n")
        with patch.object(rerun, "ADJUDICATION", grade_root):
            new_run = self.ledger.reserve_retry(self.backend, "P3a", approval_path)
            self.assertEqual(new_run, self.ledger.reserve_retry(self.backend, "P3a", approval_path))
        self.assertNotEqual(new_run, run_id)
        self.assertEqual(self.ledger.retry_of(new_run), run_id)
        self.assertEqual(self.backend.lookup(run_id), status)
        with closing(connect(self.ledger.path)) as db:
            row = db.execute("SELECT approval_json, approval_sha256 FROM p3_rerun_retries").fetchone()
        self.assertEqual(row["approval_json"].encode(), approval_path.read_bytes())
        self.assertEqual(row["approval_sha256"], rerun.digest(approval_path.read_bytes()))

    def test_wrapped_preparation_retains_the_selected_verifier_model(self):
        assignment = next(row for row in self.binding["assignments"] if row["stage"] == "P3a"
                          and row["phase"] == "preparation" and row["method"] == "A1")
        run_id = "831e4437-f99a-4ce4-b182-f431737f7d7e"
        model_id = "6b785372-3d13-4c00-a11a-73ec753110ab"
        directory = self.root / "runs" / run_id
        evidence = RunEvidence(directory, run_id, "P3a")
        evidence.edit_submission("submit", {"text": json.dumps({"preparation": {
            "summary": "public fixture", "model_asset_id": model_id}})}, "1")
        archive = directory / "verification-inputs" / model_id
        archive.mkdir(parents=True)
        source = b"pub fn check(bound: usize) { assert!(bound > 0); }\n"
        (archive / "model.rs").write_bytes(source)
        rerun.publish(archive / "input.json", {"model_asset_id": model_id})
        rerun.publish(directory / "verification-0001.json", {"model_asset_id": model_id,
            "model_asset_files": {"model.rs": rerun.digest(source)}, "parent_run_id": run_id})
        checkpoint = {"source": rerun.p3_inputs.case_for(self.public, assignment), "token_limit": None,
                      "input_pins": self.binding["pins"]["P3a"], "scaffold_sha256": None}
        result = rerun.finish_run(run_id, assignment, directory, checkpoint, {"stop_reason": "REVIEW_COMPLETED"})
        self.assertEqual((directory / "assets/model-model.rs").read_bytes(), source)
        self.assertIn({"path": "model-model.rs", "sha256": rerun.digest(source)}, result["assets"])
        self.assertEqual(rerun.load(directory / "structured-submission.json")[0], {
            "generation": launch.GENERATION, "study_stage": "P3a", "phase": "preparation", "run_id": run_id,
            "record_sha256": result["record_sha256"], "submission_sha256": result["final_submission_sha256"],
            "submission_matches_fixed_schema": True,
        })
        _, original_assets, _ = rerun.p3_run.terminal_evidence(run_id, assignment, directory, checkpoint, result)
        self.assertEqual([item["path"] for item in original_assets], ["submission-0001.txt"])

    def test_invalid_submission_receipt_records_hash_without_payload(self):
        assignment = self.binding["assignments"][0]
        run_id = "f4a83dc1-1dc6-4a93-bba7-c9a5f52c2c4c"
        directory = self.root / "runs" / run_id
        evidence = RunEvidence(directory, run_id, "P3a")
        payload = '{"summary":"synthetic text", "model_asset_id":42}'
        evidence.edit_submission("submit", {"text": payload}, "1")
        checkpoint = {"source": rerun.p3_inputs.case_for(self.public, assignment), "token_limit": None,
                      "input_pins": self.binding["pins"]["P3a"], "scaffold_sha256": None}
        terminal = {"stop_reason": "REVIEW_COMPLETED"}
        result = rerun.finish_run(run_id, assignment, directory, checkpoint, terminal)
        receipt_path = directory / "structured-submission.json"
        before = receipt_path.read_bytes()
        self.assertNotIn(b"synthetic text", before)
        receipt = json.loads(before)
        self.assertIs(receipt["submission_matches_fixed_schema"], False)
        self.assertEqual(receipt["submission_sha256"], rerun.digest(payload.encode()))
        self.assertEqual(receipt["record_sha256"], rerun.digest((directory / "record.json").read_bytes()))
        self.assertEqual(rerun.finish_run(run_id, assignment, directory, checkpoint, terminal), result)
        self.assertEqual(receipt_path.read_bytes(), before)
