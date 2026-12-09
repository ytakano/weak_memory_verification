"""Unit checks and an opt-in Docker check using only public synthetic inputs."""

import argparse
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from .codex_launch import write_json
from .p2_resources import SystemTrialScope
from .restart_01_launch import RestartEvidence, explicit_safety_error, run_session
from .restart_01_tools import (DARTAGNAN_MODELS, GENERATION, IMAGE, MEMORY_BYTES, TOOL_IDS, TOOL_OPERATIONS,
                               RestartVerificationBroker, digest, tool_recipe)
from .submission_feedback import SubmissionFormatError
from .test_codex_launch import SYNTHETIC_WORKSPACE_ID
from .test_p3_rerun import SyntheticCgroup
from .test_restart_01_submission import fixture_submission


PUBLIC = Path(__file__).resolve().parents[1] / "benchmark" / "public" / "memory-model"
TSO_SB = r"""X86 public-SB
{ x=0; y=0; }
 P0          | P1          ;
 MOV [x],$1  | MOV [y],$1  ;
 MOV EAX,[y] | MOV EAX,[x] ;
~exists (0:EAX=0 /\ 1:EAX=0)
"""
LKMM_MP = r"""C public-release-acquire
{}
P0(int *x, int *y) {
  WRITE_ONCE(*x, 1);
  smp_store_release(y, 1);
}
P1(int *x, int *y) {
  int r0 = smp_load_acquire(y);
  int r1 = READ_ONCE(*x);
}
~exists (1:r0=1 /\ 1:r1=0)
"""


def fixture_inputs(directory):
    source = directory / "inputs"
    source.mkdir()
    fixture = source / "fixture.txt"
    fixture.write_text("public synthetic fixture\n", encoding="utf-8")
    distribution = {"files": [{"path": fixture.name, "bytes": fixture.stat().st_size, "sha256": digest(fixture)}]}
    return source, distribution


def provider_safety_server():
    def send(**message):
        print(json.dumps(message), flush=True)

    def reply(method, result):
        request = json.loads(sys.stdin.readline())
        assert request["method"] == method
        send(id=request["id"], result=result(request["params"]) if callable(result) else result)

    reply("initialize", {})
    assert json.loads(sys.stdin.readline())["method"] == "initialized"
    reply("account/read", {"account": {"type": "chatgpt", "planType": "pro"},
                           "workspaceRouting": {"chatgptAccountId": SYNTHETIC_WORKSPACE_ID}})
    reply("config/read", {"config": {"forced_login_method": "chatgpt", "model_provider": "openai",
                                     "web_search": "disabled", "mcp_servers": {}}})

    def open_thread(params):
        assert params["ephemeral"] and not params["runtimeWorkspaceRoots"] and not params["environments"]
        operations = {tool["name"] for tool in params["dynamicTools"]}
        assert {"write_work", "verify_loom", "submit"} <= operations
        assert {"verify_genmc_c", "shell", "read_skill"}.isdisjoint(operations)
        return {"model": "gpt-6.2-sol", "modelProvider": "openai", "cwd": params["cwd"], "approvalPolicy": "never",
                "sandbox": {"type": "readOnly"}, "thread": {"id": "fixture-thread", "ephemeral": True}}

    reply("thread/start", open_thread)
    reply("account/rateLimits/read", {"rateLimits": {"limitId": "codex", "planType": "pro",
                           "primary": {"usedPercent": 1, "resetsAt": int(time.time()) + 60}}})
    reply("turn/start", {"turn": {"id": "fixture-turn"}})
    send(method="thread/tokenUsage/updated", params={"threadId": "fixture-thread", "turnId": "fixture-turn",
                                                    "tokenUsage": {"total": {"inputTokens": 7, "outputTokens": 2}}})
    send(method="turn/completed", params={"threadId": "fixture-thread", "turn": {
        "id": "fixture-turn", "status": "failed", "error": {"codexErrorInfo": "contentPolicyViolation",
                                                            "message": "synthetic policy event"},
    }})
    assert sys.stdin.readline() == ""


class RestartRuntimeTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        source, distribution = fixture_inputs(directory)
        self.run_directory = directory / "run"
        self.broker = RestartVerificationBroker(source, distribution, "loom", directory,
                                                trial=SimpleNamespace(), run_directory=self.run_directory)

    def test_broker_preparation_and_work_are_separate(self):
        self.assertFalse(self.run_directory.exists())
        self.assertIn("verify_loom", self.broker.operations)
        self.assertNotIn("verify_genmc_c", self.broker.operations)
        self.assertEqual(self.broker.invoke("read_input", {"name": "fixture.txt"}), "public synthetic fixture\n")
        self.broker.invoke("write_work", {"name": "nested/model.rs", "text": "before"})
        self.broker.invoke("patch_work", {"name": "nested/model.rs", "old": "before", "new": "after"})
        self.assertEqual(self.broker.invoke("read_work", {"name": "nested/model.rs"}), "after")
        self.assertEqual(self.broker.invoke("list_work", {}), ["nested/model.rs"])

    def test_traversal_link_and_protected_artifact_denied(self):
        self.broker.invoke("write_work", {"name": "model.rs", "text": "work"})
        (self.run_directory / "work/link").symlink_to(self.run_directory.parent / "inputs/fixture.txt")
        for name in ("../inputs/fixture.txt", "/etc/passwd", "./model.rs", "link"):
            with self.subTest(name=name), self.assertRaises(PermissionError):
                self.broker.invoke("read_work", {"name": name})
        with self.assertRaises(PermissionError):
            self.broker.invoke("verify_genmc_c", {})
        with self.assertRaises(PermissionError):
            self.broker.artifact("session.json")

    def test_submission_reports_missing_evidence_then_accepts_present_evidence(self):
        evidence = RestartEvidence(self.run_directory, "test-run", self.broker)
        payload = json.dumps(fixture_submission())
        with self.assertRaisesRegex(SubmissionFormatError, "Referenced trial artifact is unavailable"):
            evidence.edit_submission("submit", {"text": payload}, "bad")
        self.broker.invoke("write_work", {"name": "model.c", "text": "fixture"})
        log = self.run_directory / "tools/synthetic-call/output.log"
        log.parent.mkdir(parents=True)
        log.write_text("fixture completion\n", encoding="utf-8")
        result = evidence.edit_submission("submit", {"text": payload}, "good")
        pins = self.run_directory / "assets/submission-0001-artifacts.json"
        self.assertEqual(result["sequence"], 1)
        self.assertEqual(json.loads(pins.read_text())["tools/synthetic-call/output.log"], digest(log))

    def test_only_explicit_provider_safety_statuses_are_classified(self):
        error = {"method": "error", "params": {"threadId": "t", "error": {
            "codexErrorInfo": "contentPolicyViolation", "message": "fixture",
        }}}
        self.assertEqual(explicit_safety_error(error, 1, "t"), "contentPolicyViolation")
        self.assertIsNone(explicit_safety_error(error, 1, "other"))
        error["params"]["error"]["codexErrorInfo"] = "other"
        self.assertIsNone(explicit_safety_error(error, 1, "t"))

    def test_fresh_launch_preserves_provider_safety_terminal(self):
        control = self.run_directory.parent / "control"
        control.mkdir()
        script = ("import sys; sys.path.insert(0, sys.argv[1]); "
                  "from runner.test_restart_01_tools import provider_safety_server; provider_safety_server()")
        command = (sys.executable, "-B", "-c", script, str(Path(__file__).resolve().parents[1]))
        sent = []
        result = asyncio.run(run_session(
            run_id="fixture-run", run_directory=self.run_directory, cwd=control, command=command,
            prompt="local synthetic transport", broker=self.broker, cgroup=SyntheticCgroup("analysis"),
            expected_workspace_id=SYNTHETIC_WORKSPACE_ID, on_turn_request=lambda: sent.append(True),
        ))
        self.assertEqual(sent, [True])
        self.assertEqual(result["stop_reason"], "SAFETY_CHECK")
        self.assertEqual(result["provider_safety_notice"]["request_id"], None)
        self.assertEqual(result["provider_safety_notice"]["error_code"], "contentPolicyViolation")
        raw = self.run_directory / result["provider_safety_notice"]["raw_path"]
        self.assertIn("synthetic policy event", raw.read_text(encoding="utf-8"))

    def test_memory_model_argv_is_explicit_and_native_modes_keep_litmus(self):
        root = self.run_directory.parent
        cat = root / "dat3m/cat"
        cat.mkdir(parents=True)
        for _, spec, dependencies in DARTAGNAN_MODELS.values():
            for name in (spec, *dependencies):
                (cat / name).write_text("public format fixture", encoding="utf-8")

        def recipe(operation, path, bound, compiler):
            miri = ("/tools/miri", "-Zmiri-genmc", "-Zmiri-disable-weak-memory-emulation", "/model/model.rs")
            return {}, {}, miri if operation == "verify_miri_genmc" else (), {}

        with patch("runner.restart_01_tools.broker_class", return_value=recipe):
            self.assertIn("--tso", tool_recipe("genmc-c", root, "model.c", "1", "TSO")[2])
            self.assertIn("-Zmiri-disable-weak-memory-emulation",
                          tool_recipe("miri-genmc", root, "model.rs", "1", "SC")[2])
            self.assertNotIn("-Zmiri-disable-weak-memory-emulation",
                             tool_recipe("miri-genmc", root, "model.rs", "1", "RC11")[2])
            for model in ("LKMM", "TSO"):
                mounts, _, argv, _ = tool_recipe("dartagnan", root, "model.litmus", "1", model)
                self.assertIn(f"--target={model.lower()}", argv)
                self.assertEqual(argv[-1], "/work/model.litmus")
                _, spec, dependencies = DARTAGNAN_MODELS[model]
                self.assertTrue(all(f"/tools/cat/{name}" in mounts for name in (spec, *dependencies)))


def run_tool_smoke(run_id, tool_root, directory):
    """Capture real Docker results from four routes without creating a model turn."""
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    trial = SystemTrialScope.trial(run_id, MEMORY_BYTES)
    public_c = (PUBLIC / "litmus.c").read_text()
    public_rs = (PUBLIC / "rust/litmus.rs").read_text().replace("P0_MM_CASE", "WMV_BOUND")
    loom = "pub fn check(bound: usize) { let t = loom::thread::spawn(move || bound); assert_eq!(t.join().unwrap(), 3); }"
    examples = {
        "loom": (("completion", "model.rs", loom, "Loom", "3", 0, "WMV_LOOM_DRIVER_RETURNED"),
                 ("assertion", "model.rs", loom, "Loom", "2", 101, "assertion")),
        "miri-genmc": (("MM02-RC11", "model.rs", public_rs, "RC11", "2", 1, "aborted execution"),
                       ("MM02-SC", "model.rs", public_rs, "SC", "2", 0, "Running GenMC Verification")),
        "genmc-c": (("MM02-RC11", "model.c", "#define CASE 2\n" + public_c, "RC11", "2", 42, "Assertion violation"),
                    ("MM02-TSO", "model.c", "#define CASE 2\n" + public_c, "TSO", "2", 42, "Assertion violation"),
                    ("MM03-RC11", "model.c", "#define CASE 3\n" + public_c, "RC11", "2", 0, "No errors")),
        "dartagnan": (("MM91-bound-4", "model.c", "#define CASE 91\n" + public_c, "RC11", "4", 0, "PASS"),
                      ("MM02-RC11", "model.c", "#define CASE 2\n" + public_c, "RC11", "2", 10, "FAIL"),
                      ("native-SB-TSO", "sb.litmus", TSO_SB, "TSO", "1", 10, "FAIL"),
                      ("native-MP-LKMM", "mp.litmus", LKMM_MP, "LKMM", "1", 0, "PASS")),
    }
    routes = []
    with TemporaryDirectory(prefix="wmv-restart-smoke-") as temporary:
        source, distribution = fixture_inputs(Path(temporary))
        for tool_id in TOOL_IDS:
            operation = TOOL_OPERATIONS[tool_id]
            broker = RestartVerificationBroker(source, distribution, tool_id, tool_root,
                                               trial=trial, run_directory=directory / tool_id)
            route = {"tool_id": tool_id, "operations": list(broker.operations), "status": "unavailable", "checks": []}
            try:
                route["asset_pins"] = broker.preflight()
                for name, model_file, text, model, bound, expected, marker in examples[tool_id]:
                    broker.invoke("write_work", {"name": model_file, "text": text})
                    result = broker.invoke(operation, {
                        "name": model_file, "model": model, "bound": bound, "mapping": f"Public fixture {name}",
                    })
                    actual = result.pop("log")
                    passed = result["exit_code"] == expected and marker.casefold() in actual.casefold()
                    route["checks"].append({"name": name, "model": model, "expected_exit_code": expected,
                                            "passed": passed, "result": result})
                if all(check["passed"] for check in route["checks"]):
                    route["status"] = "passed"
                else:
                    route["reason"] = "Public diagnostic exit code or expected output did not match"
            except (OSError, RuntimeError, ValueError) as error:
                route["reason"] = f"{type(error).__name__}: {error}"
            routes.append(route)
    after = trial.recover_after_exit()
    return {"schema_version": 1, "generation": GENERATION, "fixture": True, "fixture_id": run_id,
            "image_id": IMAGE, "path": str(directory), "cgroup_before": trial.before,
            "cgroup_after": after, "routes": routes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slice", required=True)
    parser.add_argument("--tool-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    receipt = run_tool_smoke(args.slice, args.tool_root, args.output.parent / "tool-smoke-assets")
    write_json(args.output, receipt)
    print(json.dumps({row["tool_id"]: row["status"] for row in receipt["routes"]}))
