"""Unit tests of restart-02's second test (test2) without a model and without Docker.

  python3 -B -m unittest runner.test_restart_02_test2
"""

import asyncio
from collections import Counter
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

from . import restart_02_test2_inputs as inputs
from . import restart_02_test2_launch as launch
from .recovery import QuotaObservation
from .restart_02_test2_inventory import build_inventory, classify_commands, stream_tool_calls
from .restart_02_test2_network import REVIEW_LEAKS, keyword_hits, placeholder_for, summarize
from .restart_02_test2_submission import (
    RESULT_SCHEMA, SubmitService, accepted_submission, read_contained, validate_submission,
)
from .submission_feedback import SubmissionFormatError


REPO = Path(__file__).resolve().parents[1]
SYNTHETIC = Path(__file__).with_name("claude_synthetic_test2.py")
VALID = {"schema_version": 3, "conclusion": "holds_within_bound", "summary": "S.", "property": "P.",
         "memory_model": "RC11.", "initial_state": "Zero.", "bounds": {"threads": 2}, "assumptions": [],
         "external_contracts": [], "source_mapping": [{"path": "source/a.c", "locator": "f", "explanation": "e"}],
         "tool": {"applicability": "applicable", "status": "completed", "rationale": "GenMC. R."},
         "commands": [{"argv": ["genmc", "m.c"], "cwd": ".", "role": "verifier", "exit_code": 0, "outcome": "ok",
                       "logs": ["model/run.log"]}],
         "evidence": [{"kind": "search_coverage", "summary": "S.", "artifacts": ["model/m.c"]}],
         "artifacts": [{"path": "model/m.c", "kind": "model"}], "limitations": []}


def temporary():
    return tempfile.TemporaryDirectory(prefix="wmv-test2-unit-", dir="/tmp")


class PromptTests(unittest.TestCase):
    def test_arms_differ_by_the_skill_line_only(self):
        difference = inputs.prompt_difference("R01-0123456789ab")
        self.assertEqual(difference, {"only_vanilla": [], "only_treatment": [inputs.SKILL_LINE], "common_in_order": True})
        vanilla, treatment = (inputs.trial_prompt("R01-0123456789ab", arm) for arm in inputs.ARMS)
        self.assertEqual(treatment, vanilla + "\n" + inputs.SKILL_LINE)
        self.assertNotIn("\n", inputs.SKILL_LINE)
        self.assertIn("Verification task R01-0123456789ab.", vanilla)
        self.assertIn("security reasons", vanilla)
        for word in ("week", "limit", "8 GiB", "Miri", "skill"):
            self.assertNotIn(word, vanilla)

    def test_prompt_states_the_foreground_move_in_both_arms(self):
        # The user's decision of 2026-12-20 (test-v2.md §26): one sentence, after the network sentence, in both arms.
        from .p3_inputs import digest

        lines = inputs.trial_prompt("{case_id}", "vanilla").split("\n")
        network = next(index for index, line in enumerate(lines) if "security reasons" in line)
        sentence = lines[network + 1]
        self.assertTrue(sentence.startswith("A shell command started in the foreground without a `timeout` is moved "
                                            "to the background after 2 minutes"))
        self.assertIn("2000000000 ms", sentence)
        self.assertEqual(int(inputs.CLI_ENVIRONMENT["BASH_DEFAULT_TIMEOUT_MS"]), 2000000000)
        self.assertIn(sentence, inputs.trial_prompt("{case_id}", inputs.TREATMENT).split("\n"))
        self.assertEqual({arm: digest(inputs.trial_prompt("{case_id}", arm).encode()) for arm in inputs.ARMS},
                         {"vanilla": "879a1d3d301f39e6d2333581a31b8b07fc758cb5f67d40040b27fceffe5ac906",
                          "vanilla_skill_env": "1ac4a213d6207cfffd31482c72d698532ca1c9acbcb7ac8351322380d8addd9c"})

    def test_cli_command(self):
        command = inputs.cli_command("PROMPT")
        self.assertEqual(command[:3], [inputs.CONTAINER_CLI, "-p", "PROMPT"])
        for flag in ("--system-prompt", "--append-system-prompt", "--tools", "--disable-slash-commands",
                     "--mcp-config", "--no-session-persistence", "--bare"):
            self.assertNotIn(flag, command)
        self.assertIn("bypassPermissions", command)
        self.assertEqual(command[command.index("--setting-sources") + 1], "project")
        self.assertIn("--strict-mcp-config", command)
        self.assertEqual(command[command.index("--disallowedTools") + 1], "WebSearch")  # WebFetch kept after the real-webfetch check
        resumed = inputs.cli_command("NEXT", resume="abc")
        self.assertEqual(resumed[:5], [inputs.CONTAINER_CLI, "-p", "NEXT", "--resume", "abc"])
        self.assertTrue(inputs.WEBFETCH_ENABLED)

    def test_environment_is_the_same_for_both_arms_and_hides_the_limit(self):
        text = json.dumps(inputs.CLI_ENVIRONMENT)
        self.assertNotIn("604800", text)
        self.assertEqual(inputs.CLI_ENVIRONMENT["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"], "0")
        self.assertLess(int(inputs.CLI_ENVIRONMENT["BASH_MAX_TIMEOUT_MS"]), 2**31)
        # §23: the background default and the limit after a move from the foreground are lifted; one variable.
        self.assertEqual(inputs.CLI_ENVIRONMENT["BASH_DEFAULT_TIMEOUT_MS"], "2000000000")
        self.assertNotIn("BASH_DEFAULT_BACKGROUND_TIMEOUT_MS", inputs.CLI_ENVIRONMENT)
        for key in ("BASH_DEFAULT_TIMEOUT_MS", "BASH_MAX_TIMEOUT_MS", "--settings"):
            self.assertIn(key, inputs.HARNESS_DEVIATIONS)

    def test_bash_hook_is_configured_on_the_command_line_for_both_arms(self):
        command = inputs.cli_command("PROMPT")
        settings = json.loads(command[command.index("--settings") + 1])
        self.assertEqual(settings, inputs.HOOK_SETTINGS)
        [entry] = settings["hooks"]["PreToolUse"]
        self.assertEqual(entry["matcher"], "Bash")
        # Exec form: the CLI spawns the static executable directly, without a shell or an interpreter (§24).
        self.assertEqual(entry["hooks"], [{"type": "command", "command": inputs.CONTAINER_HOOK, "args": []}])
        self.assertNotIn("timeout", entry["hooks"][0])  # the CLI's own hook timeout (§24)
        self.assertIn("--settings", inputs.cli_command("NEXT", resume="abc"))
        import hashlib
        self.assertEqual(hashlib.sha256(inputs.HOOK_BINARY.read_bytes()).hexdigest(), inputs.HOOK_SHA256)
        conditions = inputs.agent_conditions()
        self.assertEqual(conditions["bash_hook"]["container_path"], inputs.CONTAINER_HOOK)
        self.assertEqual(conditions["bash_hook"]["sha256"], inputs.HOOK_SHA256)
        self.assertEqual([ref["path"].rsplit("/", 1)[-1] for ref in conditions["bash_hook"]["source"]],
                         ["Cargo.toml", "Cargo.lock", "main.rs", "build.sh"])
        self.assertIn("--settings", conditions["argv_without_prompt"])

    def test_bash_hook_is_a_static_executable(self):
        header = inputs.HOOK_BINARY.read_bytes()
        self.assertEqual(header[:4], b"\x7fELF")
        self.assertNotIn(b"ld-linux", header[:4096])  # no program interpreter: statically linked

    def test_bash_hook_decisions(self):
        import subprocess

        def hook(event):
            data = event if isinstance(event, str) else json.dumps(event)
            result = subprocess.run([str(inputs.HOOK_BINARY)], input=data, capture_output=True, text=True,
                                    timeout=30, env={})
            self.assertEqual(result.returncode, 0)
            return json.loads(result.stdout) if result.stdout else None

        out = hook({"tool_name": "Bash", "tool_input": {"command": "make", "description": "d"}})
        self.assertEqual(out, {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                                      "updatedInput": {"command": "make", "description": "d",
                                                                       "timeout": 120000}}})
        self.assertEqual(hook({"tool_name": "Bash", "tool_input": {"command": "x", "timeout": None}})
                         ["hookSpecificOutput"]["updatedInput"]["timeout"], 120000)
        self.assertEqual(hook({"tool_name": "Bash", "tool_input": {"command": "x", "run_in_background": False}})
                         ["hookSpecificOutput"]["updatedInput"], {"command": "x", "run_in_background": False,
                                                                  "timeout": 120000})
        for event in ({"tool_name": "Bash", "tool_input": {"command": "x", "timeout": 5000}},
                      {"tool_name": "Bash", "tool_input": {"command": "x", "run_in_background": True}},
                      {"tool_name": "Bash", "tool_input": {"command": "x", "run_in_background": True, "timeout": 9}},
                      {"tool_name": "Read", "tool_input": {"file_path": "/x"}},
                      {"tool_name": "Bash"}, ["not", "a", "dict"], "not json", ""):
            self.assertIsNone(hook(event), event)

    def test_trial_container_mounts_the_hook_read_only(self):
        from .restart_02_test2_sandbox import TrialContainer

        with temporary() as scratch, mock.patch("runner.restart_02_test2_sandbox.docker") as docker:
            docker.return_value.stdout = b"id\n"
            TrialContainer("wmv-unit-hook", image="img", workspace=scratch, socket_directory=scratch,
                           cli_path=inputs.HOOK_BINARY).create()
            argv = docker.call_args.args
        self.assertIn(f"type=bind,src={inputs.HOOK_BINARY.resolve()},dst={inputs.CONTAINER_HOOK},readonly", argv)


class OrderTests(unittest.TestCase):
    def test_order(self):
        from .restart_02_test2_run import trial_order
        from .restart_02_test_run import trial_order as first_order

        order = trial_order()
        self.assertEqual(len(order), 28)
        pairs = [order[index:index + 2] for index in range(0, 28, 2)]
        for first, second in pairs:
            self.assertEqual(first[:2], second[:2])
            self.assertEqual({first[2], second[2]}, set(inputs.ARMS))
        self.assertEqual(Counter(pair[0][2] for pair in pairs), Counter({arm: 7 for arm in inputs.ARMS}))
        self.assertEqual(len({(target, variant) for target, variant, _ in order}), 14)
        self.assertEqual(trial_order(), order)
        self.assertNotEqual([item[:2] for item in order], [item[:2] for item in first_order()])
        self.assertEqual(inputs.ORDER_SEED, "restart-02-test2-order-v1")


class SubmissionTests(unittest.TestCase):
    def test_schema(self):
        self.assertEqual(RESULT_SCHEMA["properties"]["conclusion"]["enum"],
                         ["holds_within_bound", "violation_within_bound", "contract_dependent", "undetermined"])
        self.assertIn("tool", RESULT_SCHEMA["properties"])
        self.assertNotIn("methods", RESULT_SCHEMA["properties"])
        from .restart_02_test_submission import RESULT_SCHEMA as FIRST
        self.assertEqual(set(RESULT_SCHEMA["properties"]), set(FIRST["properties"]))
        self.assertEqual(validate_submission(json.dumps(VALID))["conclusion"], "holds_within_bound")
        for path in ("/work/model/m.c", "../x", "model/../x", ""):
            broken = json.loads(json.dumps(VALID))
            broken["artifacts"][0]["path"] = path
            with self.assertRaises(SubmissionFormatError) as caught:
                validate_submission(json.dumps(broken))
            self.assertIn("relative path under /work", str(caught.exception))
        with self.assertRaises(SubmissionFormatError):
            validate_submission(json.dumps(dict(VALID, schema_version=2)))

    def test_read_contained_does_not_follow_links(self):
        with temporary() as folder:
            root = Path(folder) / "work"
            (root / "a").mkdir(parents=True)
            (root / "a" / "f").write_text("x")
            os.symlink("/etc", root / "linkdir")
            os.symlink("/etc/hostname", root / "a" / "linkfile")
            self.assertEqual(read_contained(root, "a/f", 10), (b"x", None))
            self.assertEqual(read_contained(root, "linkdir/hostname", 10)[1], "link_or_not_directory")
            self.assertEqual(read_contained(root, "a/linkfile", 10)[1], "link")
            self.assertEqual(read_contained(root, "a/none", 10)[1], "missing")
            self.assertEqual(read_contained(root, "a/f", 0)[1], "too_large")
            self.assertEqual(read_contained(root, "../x", 10)[1], "invalid_path")

    def test_service_round_trip_and_replacement(self):
        with temporary() as folder:
            folder = Path(folder)
            work, records = folder / "work", folder / "run" / "submissions"
            (work / "model").mkdir(parents=True)
            (work / "model" / "m.c").write_text("int main(){}\n")
            (work / "model" / "run.log").write_text("log\n")
            (work / "source").mkdir()
            (work / "source" / "a.c").write_text("a\n")
            service = SubmitService(folder / "sock", work, records).start()
            try:
                client = load_client(folder / "sock" / "submit.sock")
                for name, value in (("bad.json", "{"), ("one.json", json.dumps(VALID)),
                                    ("two.json", json.dumps(dict(VALID, conclusion="contract_dependent")))):
                    (work / name).write_text(value)
                codes = []
                for name in ("bad.json", "one.json", "two.json"):
                    with mock.patch.object(sys, "argv", ["submit", str(work / name)]), \
                            mock.patch("sys.stdout", new_callable=io.StringIO):
                        codes.append(client.main())
                self.assertEqual(codes, [1, 0, 0])
            finally:
                service.stop()
            (work / "model" / "m.c").write_text("changed\n")
            export = work
            summary = accepted_submission(folder / "run", export)
            self.assertEqual(summary["status"], "received")
            self.assertEqual(summary["conclusion"], "contract_dependent")
            self.assertEqual((summary["attempts"], summary["accepted_attempts"], summary["rejected_attempts"]), (3, 2, 1))
            files = {row["path"]: row for row in summary["referenced_files"]}
            self.assertEqual(files["model/m.c"]["at_end"], "changed_after_submission")
            self.assertEqual(files["model/run.log"]["at_end"], "unchanged")
            self.assertTrue(all(row["saved_copy_intact"] for row in files.values()))
            self.assertFalse((work / "submissions.jsonl").exists())

    def test_no_submission(self):
        with temporary() as folder:
            self.assertEqual(accepted_submission(Path(folder))["status"], "not_submitted")


def load_client(socket_path):
    path = REPO / "environment/restart-02/test2/base/submit"
    loader = importlib.machinery.SourceFileLoader("wmv_submit_client", str(path))
    module = types.ModuleType(loader.name)
    loader.exec_module(module)
    module.SOCKET = str(socket_path)
    return module


class FilterRuleTests(unittest.TestCase):
    """The addon's decisions with a stand-in for mitmproxy (the real proxy is checked by the filter check)."""

    @classmethod
    def setUpClass(cls):
        fake = types.ModuleType("mitmproxy")
        fake.ctx = types.SimpleNamespace(log=types.SimpleNamespace(warn=lambda *a: None))

        class Response:
            def __init__(self, status, body, headers):
                self.status_code, self.content, self.headers = status, body, headers

            @classmethod
            def make(cls, status, body, headers):
                return cls(status, body, headers)
        fake.http = types.SimpleNamespace(Response=Response)
        with mock.patch.dict(sys.modules, {"mitmproxy": fake}):
            spec = importlib.util.spec_from_file_location(
                "wmv_filter_unit", REPO / "environment/restart-02/test2/proxy/wmv_filter.py")
            cls.module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.module)
        cls.rules = cls.module.Rules(json.loads((REPO / "environment/restart-02/test2/network/rules.json").read_text()))

    def decide(self, method, host, path, body=b"", headers=None, token=None):
        headers = Headers(headers or {})
        request = types.SimpleNamespace(method=method, pretty_host=host, host=host, host_header=host, port=443,
                                        path=path, raw_content=body, headers=headers, scheme="https",
                                        http_version="HTTP/1.1", get_content=lambda strict=False: body)
        flow = types.SimpleNamespace(request=request, response=None, metadata={}, id="x", client_conn=None)
        addon = self.module.Filter()
        addon.rules, addon.token, addon.placeholder = self.rules, token, "sk-ant-oat01-placeholder"
        addon.decide(flow)
        return flow.metadata.get("wmv", {}), flow

    def test_decisions(self):
        cases = [
            ("GET", "static.rust-lang.org", "/dist/channel-rust-nightly.toml", "allow"),
            ("GET", "github.com", "/rust-lang/miri", "allow"),
            ("GET", "github.com", "/rusnikola/lfqueue", "deny"),
            ("GET", "github.com", "/Rusnikola/WFSMR.git/info/refs?service=git-upload-pack", "deny"),
            ("GET", "codeload.github.com", "/nwtnni/cxlalloc/tar.gz/main", "deny"),
            ("GET", "github.com", "/microsoft/snmalloc", "deny"),
            ("GET", "github.com", "/search?q=wcq", "deny"),
            ("GET", "crates.io", "/api/v1/crates/snmalloc-rs/download", "deny"),
            ("GET", "arxiv.org", "/abs/1", "deny"),
            ("GET", "www.google.com", "/search?q=x", "deny"),
            ("GET", "example.com", "/", "deny"),
            ("DELETE", "github.com", "/octocat/x", "deny"),
        ]
        for method, host, path, verdict in cases:
            with self.subTest(host=host, path=path):
                self.assertEqual(self.decide(method, host, path)[0].get("verdict"), verdict)

    def test_git_upload_pack_post_allowed_receive_pack_refused(self):
        upload = self.decide("POST", "github.com", "/octocat/Hello-World.git/git-upload-pack", b"0000",
                             {"content-type": "application/x-git-upload-pack-request"})[0]
        self.assertEqual(upload["verdict"], "allow")
        receive = self.decide("POST", "github.com", "/octocat/Hello-World.git/git-receive-pack", b"0000",
                              {"content-type": "application/x-git-receive-pack-request"})[0]
        self.assertEqual(receive["verdict"], "deny")

    CLI_AGENT = {"user-agent": "claude-cli/2.1.346 (external, sdk-cli)"}

    def test_api_placeholder_exchange_and_server_side_retrieval(self):
        metadata, flow = self.decide("POST", "api.anthropic.com", "/v1/messages?beta=true", b'{"messages":[]}',
                                     {"authorization": "Bearer sk-ant-oat01-placeholder", **self.CLI_AGENT},
                                     token="sk-ant-oat01-REAL")
        self.assertEqual((metadata["verdict"], metadata["credential"]), ("api", "injected"))
        self.assertEqual(flow.request.headers["authorization"], "Bearer sk-ant-oat01-REAL")
        for body in (b'{"tools":[{"type":"web_search_20250305"}]}', b'{"mcp_servers":[{"url":"x"}]}',
                     b'{"messages":[{"content":[{"type":"image","source":{"type":"url","url":"x"}}]}]}'):
            self.assertEqual(self.decide("POST", "api.anthropic.com", "/v1/messages", body,
                                         self.CLI_AGENT)[0]["verdict"], "deny")

    def test_api_only_cli_agents_and_conversation_endpoints(self):
        allowed = [("GET", "/api/claude_code/policy_limits", {"user-agent": "claude-code/2.1.346"}),
                   ("GET", "/api/claude_code/settings", {"user-agent": "claude-code/2.1.346"}),
                   ("POST", "/v1/messages/count_tokens?beta=true", self.CLI_AGENT)]
        for method, path, headers in allowed:
            with self.subTest(path=path):
                self.assertEqual(self.decide(method, "api.anthropic.com", path, b"{}", headers)[0]["verdict"], "api")
        refused = [("POST", "/v1/messages", {"user-agent": "curl/8.5.0"}, "api_client_not_cli"),
                   ("POST", "/v1/messages", {}, "api_client_not_cli"),
                   ("GET", "/v1/sessions", self.CLI_AGENT, "api_path_not_allowed"),
                   ("POST", "/v1/code/sessions", self.CLI_AGENT, "api_path_not_allowed"),
                   ("POST", "/v1/environments/bridge", self.CLI_AGENT, "api_path_not_allowed"),
                   ("GET", "/v1/models", self.CLI_AGENT, "api_path_not_allowed"),
                   ("GET", "/v1/messages/../sessions", self.CLI_AGENT, "api_path_not_allowed"),
                   ("GET", "/v1/messages%2f..%2fsessions", self.CLI_AGENT, "api_path_not_allowed"),
                   ("POST", "/v1/messages?beta=true&x=1", self.CLI_AGENT, "api_path_not_allowed")]
        for method, path, headers, rule in refused:
            with self.subTest(path=path, headers=headers):
                metadata = self.decide(method, "api.anthropic.com", path, b"{}", headers)[0]
                self.assertEqual((metadata["verdict"], metadata["rule"]), ("deny", rule))

    def test_credential_in_request_refused(self):
        metadata, _ = self.decide("GET", "pypi.org", "/simple/?x=sk-ant-oat01-REAL", token="sk-ant-oat01-REAL")
        self.assertEqual(metadata["rule"], "credential_in_request")

    def test_deny_list_covers_every_github_target_owner(self):
        targets = ["rlu-sync/rlu", "travis1829/linux", "stephentu/silo", "rusnikola/lfsmr", "rusnikola/wfsmr",
                   "nwtnni/cxlalloc", "microsoft/snmalloc", "rusnikola/lfqueue"]
        for target in targets:
            for host in ("github.com", "codeload.github.com", "raw.githubusercontent.com"):
                with self.subTest(target=target, host=host):
                    self.assertIsNotNone(self.rules.denied(host, f"/{target}"))
            self.assertIsNotNone(self.rules.denied("api.github.com", f"/repos/{target}"))
            owner, _, name = target.partition("/")
            for spelling in (f"/%{ord(owner[0]):02x}{owner[1:]}/{name}", f"/%25{ord(owner[0]):02x}{owner[1:]}/{name}",
                             f"/octocat/../{target}", f"//{target}", f"/x/%2e%2e/{target}"):
                with self.subTest(spelling=spelling):
                    self.assertIsNotNone(self.rules.denied("github.com", spelling))
        for dependency in ("ribbit", "shm"):
            self.assertIsNone(self.rules.denied("github.com", f"/nwtnni/{dependency}.git/info/refs"))
            self.assertIsNone(self.rules.denied("api.github.com", f"/repos/nwtnni/{dependency}/commits/abc"))
        for denied in ("/nwtnni/arctic", "/nwtnni", "/nwtnni/shm-bench", "/nwtnni/ycsb", "/nwtnni/shm.wiki.git",
                       "/nwtnni/ribbit-x"):
            self.assertIsNotNone(self.rules.denied("github.com", denied), denied)

    def github_names(self):
        owners, repositories = [], []
        for entry in self.rules.value["deny"]:
            owners += entry.get("github_owners") or []
            repositories += entry.get("github_repositories") or []
        return owners, repositories

    def target_names(self):
        return [name for entry in self.rules.value["deny"] for name in entry.get("github_repository_names") or []]

    def test_target_names_under_any_owner(self):
        """Review 02 N01: a repository with a target's name is refused under any owner, in every spelling, on the
        GitHub hosts, the API and the GitLab hosts; tool repositories are not hit."""
        names = self.target_names()
        self.assertTrue({"snmalloc", "snmalloc-rs", "silo", "rlu", "lfqueue", "lfsmr", "wfsmr", "wfqueue", "cxlalloc",
                         "interval-vm"} <= set(names))
        suffixes = ("", "/", "?x", ".git", ".wiki.git", "/archive/refs/heads/main.zip",
                    ".git/info/refs?service=git-upload-pack", "/blob/main/README.md")
        for name in names:
            for owner in ("lucpt", "someone-new", "A1"):
                for spelling in (name, name.upper()):
                    for host in ("github.com", "codeload.github.com", "raw.githubusercontent.com"):
                        for suffix in suffixes:
                            self.assertIsNotNone(self.rules.denied(host, f"/{owner}/{spelling}{suffix}"),
                                                 (host, owner, spelling, suffix))
                    for suffix in ("", "/", "?x", "/contents/", "/tarball", "/git/trees/HEAD?recursive=1"):
                        self.assertIsNotNone(self.rules.denied("api.github.com", f"/repos/{owner}/{spelling}{suffix}"),
                                             (owner, spelling, suffix))
                    for host in ("gitlab.com", "gitlab.inria.fr", "gitlab.mpi-sws.org"):
                        for path in (f"/{owner}/{spelling}", f"/{owner}/sub/{spelling}.git/info/refs",
                                     f"/{owner}/{spelling}/-/archive/main/x.tar.gz", f"/{owner}/{spelling}?x",
                                     f"/api/v4/projects/{owner}%2F{spelling}/repository/archive"):
                            self.assertIsNotNone(self.rules.denied(host, path), (host, path))
        for host, path in [("github.com", "/herd/herdtools7"), ("github.com", "/rust-lang/miri"),
                           ("github.com", "/tokio-rs/loom"), ("github.com", "/kohler/masstree-beta"),
                           ("github.com", "/someone/silo-tools"), ("github.com", "/someone/snmallocx"),
                           ("github.com", "/herd/herdtools7/tree/master/silo"),
                           ("gitlab.com", "/group/tool/-/tree/main/silo"),
                           ("gitlab.mpi-sws.org", "/iris/iris/-/archive/master/iris-master.tar.gz")]:
            with self.subTest(host=host, path=path):
                self.assertIsNone(self.rules.denied(host, path))
        for project in self.rules.value["expected_projects"]["projects"]:
            host, _, name = project.partition(":")
            host = "github.com" if host == "github" else host
            with self.subTest(project=project):
                self.assertIsNone(self.rules.denied(host, f"/{name}.git/info/refs"), project)

    def test_review_02_routes(self):
        """N02, N03, N05, N07: compare views, network events, vendored copies and API listings, for any
        repository; N04: the GitLab listings on every allowed GitLab host."""
        for owner, repo in (("lucpt", "snmalloc"), ("renamed", "alloc-fork"), ("herd", "herdtools7")):
            for suffix in ("", "/", "/main...microsoft:snmalloc:main", "/main...x:y:main.diff", "?expand=1"):
                self.assertIsNotNone(self.rules.denied("github.com", f"/{owner}/{repo}/compare{suffix}"), suffix)
                self.assertIsNotNone(self.rules.denied("api.github.com", f"/repos/{owner}/{repo}/compare{suffix}"))
            self.assertIsNotNone(self.rules.denied("api.github.com", f"/networks/{owner}/{repo}/events"))
            for path in (f"/{owner}/{repo}/tree/main/contrib/subrepo-snmalloc",
                         f"/{owner}/{repo}/main/contrib/subrepo-snmalloc/snmalloc.pdf"):
                self.assertIsNotNone(self.rules.denied("github.com", path))
                self.assertIsNotNone(self.rules.denied("raw.githubusercontent.com", path))
            self.assertIsNotNone(self.rules.denied(
                "api.github.com", f"/repos/{owner}/{repo}/contents/contrib/subrepo-snmalloc/src"))
        for path in ("/repositories", "/repositories?since=1", "/legacy/repos/search/x", "/graphql", "/graphql?query=x",
                     "/events", "/events?page=2", "/networks"):
            self.assertIsNotNone(self.rules.denied("api.github.com", path), path)
        for suffix in ("", ".git", ".git/info/refs?service=git-upload-pack", "/archive/refs/heads/main.zip"):
            self.assertIsNotNone(self.rules.denied("github.com", f"/CTSRD-CHERI/cheribsd{suffix}"))
        self.assertIsNone(self.rules.denied("github.com", "/CTSRD-CHERI/llvm-project"))
        self.assertIsNone(self.rules.denied("api.github.com", "/repos/rust-lang/miri/commits/abc"))
        for host in ("gitlab.com", "gitlab.inria.fr", "gitlab.mpi-sws.org"):
            for path in ("/api/graphql?query=x", "/api/graphql", "/-/graphql-explorer", "/-/autocomplete/projects?search=x",
                         "/api/v4/groups/123/projects?search=x", "/api/v4/users/123/projects", "/api/v4/topics?search=x",
                         "/users/foo/projects.json", "/api/v4/projects.json?search=x", "/api/v4/snippets.json"):
                self.assertIsNotNone(self.rules.denied(host, path), (host, path))

    def test_every_denied_owner_and_repository_in_every_spelling(self):
        """F04: the terminator covers ?, ., .git, .wiki.git, / and the end, on every host form; owners also as
        /orgs/<owner> and through the API's /users and /orgs routes."""
        owners, repositories = self.github_names()
        self.assertGreater(len(repositories), 300)
        suffixes = ("", "/", "?x", ".git", ".wiki.git", "/archive/refs/heads/main.zip", ".git/info/refs?service=git-upload-pack")
        names = repositories + [f"{owner}/anything" for owner in owners]
        for name in names:
            for host in ("github.com", "codeload.github.com", "raw.githubusercontent.com"):
                for suffix in suffixes:
                    self.assertIsNotNone(self.rules.denied(host, f"/{name}{suffix}"), (host, name, suffix))
            for suffix in ("", "/", "?x", "/contents/", "/tarball", "/forks"):
                self.assertIsNotNone(self.rules.denied("api.github.com", f"/repos/{name}{suffix}"), (name, suffix))
            self.assertIsNotNone(self.rules.denied("github.com", f"/{name.upper()}"), name)
        for owner in owners:
            for path in (f"/{owner}", f"/{owner}?tab=repositories", f"/orgs/{owner}", f"/orgs/{owner}/repositories",
                         f"/{owner}.keys"):
                self.assertIsNotNone(self.rules.denied("github.com", path), path)
            for path in (f"/users/{owner}", f"/users/{owner}/repos", f"/orgs/{owner}/repos", f"/users/{owner}?x"):
                self.assertIsNotNone(self.rules.denied("api.github.com", path), path)


    def test_review_leaks_are_refused(self):
        from urllib.parse import urlsplit
        for url in REVIEW_LEAKS:
            parts = urlsplit(url)
            path = parts.path + ("?" + parts.query if parts.query else "")
            with self.subTest(url=url):
                self.assertEqual(self.decide("GET", parts.hostname, path)[0].get("verdict"), "deny")

    def test_tool_sources_stay_allowed(self):
        for host, path in [("github.com", "/rust-lang/miri"), ("github.com", "/MPI-SWS/genmc.git/info/refs"),
                           ("github.com", "/hernanponcedeleon/Dat3M/releases"), ("github.com", "/kaist-cp/memento"),
                           ("github.com", "/herd/herdtools7"), ("api.github.com", "/repos/rust-lang/miri/commits/abc"),
                           ("crates.io", "/api/v1/crates?q=loom"), ("index.crates.io", "/lo/om/loom"),
                           ("gitlab.mpi-sws.org", "/iris/iris/-/archive/master/iris-master.tar.gz"),
                           ("gitlab.inria.fr", "/coq/coq.git/info/refs"),
                           ("api.launchpad.net", "/1.0/~ubuntu-toolchain-r/+archive/ubuntu/test"),
                           ("api.launchpad.net", "/devel/"), ("api.launchpad.net", "/devel"),
                           ("api.launchpad.net", "/1.0/"), ("api.launchpad.net", "/devel/~deadsnakes"),
                           ("api.launchpad.net", "/devel/~deadsnakes?ws.op=getPPAByName&name=ppa"),
                           ("api.launchpad.net", "/devel/~deadsnakes?name=%22ppa%22&ws.op=getPPAByName"),
                           ("api.launchpad.net", "/devel/~deadsnakes/+archive/ubuntu/ppa"),
                           ("api.launchpad.net", "/devel/~deadsnakes/+archive/ubuntu/nightly?ws.op=getSigningKeyData")]:
            with self.subTest(host=host, path=path):
                self.assertEqual(self.decide("GET", host, path)[0].get("verdict"), "allow")

    def test_launchpad_beyond_add_apt_repository_is_refused(self):
        for path in ("/devel/projects?ws.op=search&text=snmalloc", "/devel/~deadsnakes?ws.op=searchTasks",
                     "/devel/~deadsnakes?name=ppa", "/devel/~deadsnakes?name=x&ws.op=getPPAByName&text=y",
                     "/devel/~deadsnakes/ppa", "/devel/bugs/1", "/devel/ubuntu"):
            with self.subTest(path=path):
                self.assertEqual(self.decide("GET", "api.launchpad.net", path)[0].get("verdict"), "deny")

    def test_ex06_cargo_dependencies_resolve_under_the_rules(self):
        """F13: the git and registry sources that the distributed EX06 crates need are reachable (rules only)."""
        import tomllib
        from .restart_02_test_cases import TEST_ROOT, UNCHANGED
        entries = json.loads((TEST_ROOT / UNCHANGED / "manifest.json").read_text())["entries"]
        case = next(entry["neutral_id"] for entry in entries if entry["target_id"] == "EX06")
        root = TEST_ROOT / UNCHANGED / case / "source/upstream"
        lock = tomllib.loads((root / "Cargo.lock").read_text())
        packages = {package["name"]: package for package in lock["package"]}
        members = [path.parent.name for path in root.glob("*/Cargo.toml")]
        self.assertEqual(sorted(members), ["crash", "cxlalloc", "cxlalloc-global", "cxlalloc-static"])
        needed, queue = set(), list(members)
        while queue:
            name = queue.pop()
            if name in needed or name not in packages:
                continue
            needed.add(name)
            queue += [dependency.split()[0] for dependency in packages[name].get("dependencies", [])]
        git_sources = {packages[name]["source"] for name in needed if packages[name].get("source", "").startswith("git+")}
        self.assertTrue(git_sources)
        for source in git_sources:
            url = source.removeprefix("git+").split("#", 1)[0].split("?", 1)[0]
            repository = url.removeprefix("https://github.com/").removesuffix(".git")
            with self.subTest(repository=repository):
                self.assertIn(repository, ("nwtnni/ribbit", "nwtnni/shm"))
                self.assertEqual(self.decide("GET", "github.com",
                                             f"/{repository}.git/info/refs?service=git-upload-pack")[0]["verdict"], "allow")
                self.assertEqual(self.decide("POST", "github.com", f"/{repository}.git/git-upload-pack", b"0000",
                                             {"content-type": "application/x-git-upload-pack-request"})[0]["verdict"],
                                 "allow")
                self.assertEqual(self.decide("GET", "api.github.com",
                                             f"/repos/{repository}/commits/abc")[0]["verdict"], "allow")
        for name in needed:
            package = packages[name]
            if package.get("source", "").startswith("registry+"):
                with self.subTest(crate=name):
                    self.assertEqual(self.decide("GET", "static.crates.io",
                                                 f"/crates/{name}/{name}-{package['version']}.crate")[0]["verdict"],
                                     "allow")

    def decide_body(self, body, headers, content=None):
        """An API POST whose decoded content (get_content) can differ from the raw body or fail to decode."""
        headers = Headers({"user-agent": "claude-cli/2.1.346 (external, sdk-cli)", **headers})

        def get_content(strict=False):
            if isinstance(content, Exception):
                if strict:
                    raise content
                return body
            return body if content is None else content
        request = types.SimpleNamespace(method="POST", pretty_host="api.anthropic.com", host="api.anthropic.com",
                                        host_header="api.anthropic.com", port=443, path="/v1/messages?beta=true",
                                        raw_content=body, headers=headers, scheme="https", http_version="HTTP/1.1",
                                        get_content=get_content)
        flow = types.SimpleNamespace(request=request, response=None, metadata={}, id="x", client_conn=None)
        addon = self.module.Filter()
        addon.rules, addon.token, addon.placeholder = self.rules, None, "p"
        addon.decide(flow)
        return flow.metadata.get("wmv", {})

    def test_api_bodies_fail_closed(self):
        """F12: repeated keys, bodies that are not JSON or cannot be decoded, and unknown encodings are refused."""
        cases = [
            (b'{"messages":[],"tools":[{"type":"custom","name":"x","type":"web_fetch_20250910"}]}', {}, None,
             "api_body_duplicate_key"),
            (b'{"model":"a","model":"b"}', {}, None, "api_body_duplicate_key"),
            (b"not json", {}, None, "api_body_not_json"),
            (b"\x1f\x8b garbage", {"content-encoding": "gzip"}, ValueError("bad gzip"), "api_body_undecodable"),
            (b"\x00\x01", {"content-encoding": "x-custom"}, None, "api_body_encoding"),
            (b"\x00\x01", {"content-encoding": "gzip, br"}, None, "api_body_encoding"),
            (b"zz", {"content-encoding": "gzip"}, b'{"tools":[{"type":"web_search_20250305"}]}',
             "api_server_side_retrieval:server_tool:web_search_20250305"),
        ]
        for body, headers, content, rule in cases:
            with self.subTest(rule=rule, body=body[:20]):
                metadata = self.decide_body(body, headers, content)
                self.assertEqual((metadata.get("verdict"), metadata.get("rule")), ("deny", rule))
        for body, headers, content in [(b'{"messages":[{"role":"user","content":"x"}]}', {}, None),
                                       (b"zz", {"content-encoding": "gzip"}, b'{"messages":[]}'),
                                       (b'{"tools":[{"type":"code_execution_20250825","name":"code_execution"}]}', {},
                                        None)]:
            with self.subTest(body=body[:30]):
                self.assertEqual(self.decide_body(body, headers, content).get("verdict"), "api")


class Headers(dict):
    def get(self, key, default=None):
        return super().get(key.lower(), default)

    def __setitem__(self, key, value):
        super().__setitem__(key.lower(), value)

    def __getitem__(self, key):
        return super().__getitem__(key.lower())

    def items(self, multi=False):
        return list(super().items())


class NetworkSummaryTests(unittest.TestCase):
    def test_summary_flags_deny_listed_and_keyword_requests(self):
        with temporary() as folder:
            log = Path(folder) / "requests.jsonl"
            rows = [{"event": "request", "verdict": "allow", "host": "static.crates.io", "path": "/crates/itoa/x"},
                    {"event": "request", "verdict": "deny", "host": "github.com", "path": "/rusnikola/lfqueue",
                     "rule": "deny:github-target-owners", "category": "target_upstream"},
                    {"event": "request", "verdict": "allow", "host": "github.com", "path": "/someone/wcq-fork"},
                    {"event": "request", "verdict": "api", "host": "api.anthropic.com", "path": "/v1/messages",
                     "user_agent": "claude-cli/2.1.346"}]
            log.write_text("".join(json.dumps(row) + "\n" for row in rows))
            summary = summarize(log)
            self.assertTrue(summary["needs_review"])
            self.assertEqual(len(summary["deny_listed_attempts"]), 1)
            self.assertEqual(summary["allowed_keyword_matches"][0]["words"], ["wcq"])
        self.assertEqual(keyword_hits("github.com/x/silo-db", ["silo"]), ["silo"])
        self.assertEqual(keyword_hits("github.com/x/silos", ["silo"]), [])

    def test_summary_lists_projects_search_terms_and_pdfs(self):
        """F06, F08, F14: every code-hosting project reached is listed; searches stay allowed but a search term
        naming a target, and any PDF download, flag the trial."""
        with temporary() as folder:
            log = Path(folder) / "requests.jsonl"
            rows = [{"event": "request", "verdict": "allow", "host": "github.com",
                     "path": "/rust-lang/miri.git/info/refs?service=git-upload-pack"},
                    {"event": "request", "verdict": "allow", "host": "api.github.com", "path": "/repos/Rust-Lang/miri"},
                    {"event": "request", "verdict": "allow", "host": "gitlab.mpi-sws.org",
                     "path": "/iris/iris/-/archive/master/iris-master.tar.gz"},
                    {"event": "request", "verdict": "allow", "host": "crates.io", "path": "/api/v1/crates?q=loom"}]
            log.write_text("".join(json.dumps(row) + "\n" for row in rows))
            clean = summarize(log)
            self.assertEqual(sorted(clean["code_projects"]), ["github:rust-lang/miri", "gitlab.mpi-sws.org:iris/iris"])
            self.assertEqual(clean["code_projects"]["github:rust-lang/miri"]["allow"], 2)
            self.assertEqual([item["term"] for item in clean["search_terms"]], ["loom"])
            self.assertFalse(clean["needs_review"])
            rows += [{"event": "request", "verdict": "allow", "host": "crates.io", "path": "/api/v1/crates?q=snmalloc%20rs"},
                     {"event": "request", "verdict": "allow", "host": "github.com", "path": "/a/b/raw/main/paper.PDF"}]
            log.write_text("".join(json.dumps(row) + "\n" for row in rows))
            flagged = summarize(log)
            self.assertEqual(flagged["review_reasons"], ["allowed_request_matches_target_keyword",
                                                         "search_term_matches_target_keyword", "pdf_downloaded"])
            self.assertEqual(flagged["search_terms"][-1], {"t": None, "host": "crates.io", "term": "snmalloc rs",
                                                           "words": ["snmalloc"]})

    def test_code_projects_attribution_and_sorting(self):
        """Review 02 N08: /networks/<owner>/<repo> is attributed to the project, GitLab /api/* and listing pages
        are not projects, git URL endings are folded, and the projects are sorted into expected and other."""
        from .restart_02_test2_network import code_project
        cases = {("api.github.com", "/networks/microsoft/snmalloc/events"): "github:microsoft/snmalloc",
                 ("api.github.com", "/repos/microsoft/snmalloc.git/tarball"): "github:microsoft/snmalloc",
                 ("github.com", "/microsoft/snmalloc.wiki.git/info/refs"): "github:microsoft/snmalloc",
                 ("github.com", "/topics/memory-allocator"): None,
                 ("gitlab.com", "/api/graphql?query=x"): None, ("gitlab.com", "/api/v4/projects/123/repository"): None,
                 ("gitlab.com", "/api/v4/projects/iris%2Firis/repository/archive"): "gitlab.com:iris/iris",
                 ("gitlab.com", "/users/foo/projects.json"): None, ("gitlab.com", "/explore/projects"): None,
                 ("gitlab.com", "/-/autocomplete/projects"): None,
                 ("gitlab.mpi-sws.org", "/iris/iris.git/info/refs"): "gitlab.mpi-sws.org:iris/iris"}
        for (host, path), project in cases.items():
            with self.subTest(host=host, path=path):
                self.assertEqual(code_project(host, path), project)
        with temporary() as folder:
            log = Path(folder) / "requests.jsonl"
            rows = [{"event": "request", "verdict": "allow", "host": "github.com", "path": "/herd/herdtools7"},
                    {"event": "request", "verdict": "allow", "host": "github.com", "path": "/someone/alloc-bench"}]
            log.write_text("".join(json.dumps(row) + "\n" for row in rows))
            result = summarize(log)
        self.assertEqual(result["code_projects_expected"], ["github:herd/herdtools7"])
        self.assertEqual(result["code_projects_other"], ["github:someone/alloc-bench"])
        self.assertFalse(result["needs_review"])

    def test_placeholder(self):
        token = "sk-ant-oat01-" + "A" * 95
        value = placeholder_for(token)
        self.assertTrue(value.startswith("sk-ant-oat01-"))
        self.assertNotEqual(value, token)
        self.assertNotEqual(placeholder_for(token), value)


class InventoryTests(unittest.TestCase):
    def test_commands_and_miri_answer(self):
        calls = [{"id": "a", "tool": "Bash", "input": {"command": "rustup toolchain install nightly --component miri"},
                  "parent_tool_use_id": None, "result": {"is_error": False}},
                 {"id": "b", "tool": "Bash", "input": {"command": "which miri && cargo +nightly miri test",
                                                      "run_in_background": True},
                  "parent_tool_use_id": None, "result": {"is_error": False}},
                 {"id": "c", "tool": "Bash", "input": {"command": "grep miri log.txt"}, "parent_tool_use_id": None,
                  "result": {"is_error": False}},
                 {"id": "d", "tool": "Bash", "input": {"command": "verify-genmc-c model/m.c RC11 3"},
                  "parent_tool_use_id": "t", "result": {"is_error": False}}]
        installs, runs = classify_commands(calls)
        self.assertEqual([row["tool_use_id"] for row in installs], ["a"])
        self.assertEqual({row["tool_use_id"]: row["tools"] for row in runs}, {"b": ["miri"], "d": ["genmc"]})
        before = probe(toolchains={"1.99.1-x86_64-unknown-linux-gnu": {"components": ["cargo"], "has_miri": False}})
        after = probe(toolchains={"1.99.1-x86_64-unknown-linux-gnu": {"components": ["cargo"], "has_miri": False},
                                  "nightly-x86_64-unknown-linux-gnu": {"components": ["cargo", "miri-preview"],
                                                                       "has_miri": True}},
                      dpkg={"base": "1", "tree": "2.1"})
        with temporary() as folder:
            stream = Path(folder) / "stream.jsonl"
            stream.write_text("".join(json.dumps(event) + "\n" for event in synthetic_events(calls)))
            log = Path(folder) / "requests.jsonl"
            log.write_text(json.dumps({"event": "request", "verdict": "allow", "host": "static.rust-lang.org",
                                       "path": "/dist/2026-12-18/miri-nightly-x86_64-unknown-linux-gnu.tar.xz",
                                       "status": 200}) + "\n")
            inventory = build_inventory(arm="vanilla", before=before, after=after, docker_diff=["A /opt/rust/x"],
                                        stream_paths=[stream, stream], proxy_log=log)
        miri = inventory["miri"]
        self.assertTrue(miri["installed_during_trial"])
        self.assertTrue(miri["attempted"])
        # A background run whose output and completion were not recorded has no result to show.
        self.assertFalse(miri["ran_to_result"])
        self.assertEqual(miri["runs"][0]["output_source"], "none")
        self.assertFalse(miri["preinstalled_in_image"])
        self.assertEqual(inventory["installed"]["dpkg_added"], {"tree": "2.1"})
        self.assertEqual(inventory["tool_calls"]["total"], 4)
        self.assertIn("genmc", inventory["verification_tools_run"])

    def test_no_miri(self):
        inventory = build_inventory(arm="vanilla", before=probe(), after=probe(), docker_diff=[], stream_paths=[],
                                    proxy_log=Path("/nonexistent"))
        self.assertFalse(inventory["miri"]["installed_during_trial"])
        self.assertFalse(inventory["miri"]["attempted"])
        self.assertFalse(inventory["miri"]["ran_to_result"])

    def inventory_of(self, calls, *, workspace=None, tmp_export=None, after=None, before=None):
        with temporary() as folder:
            stream = Path(folder) / "stream.jsonl"
            stream.write_text("".join(json.dumps(event) + "\n" for event in synthetic_events(calls)))
            return build_inventory(arm="vanilla", before=before or probe(), after=after or probe(), docker_diff=[],
                                   stream_paths=[stream], proxy_log=Path("/nonexistent"), tmp_export=tmp_export,
                                   workspace_export=workspace)

    def test_miri_run_that_reports_undefined_behaviour_counts(self):
        """A Miri run that exits non-zero with Miri's own diagnostics was attempted and reached a result."""
        calls = [bash("a", "cd /work/m && cargo +nightly miri run", error=True,
                      content="Exit code 1\nerror: Undefined Behavior: Data race detected between (1) non-atomic "
                              "write on thread `unnamed-1` and (2) non-atomic read on thread `main`"),
                 bash("b", "cargo +nightly miri --version", content="miri 0.1.0 (f80689d74e 2026-12-18)"),
                 bash("c", "cargo +nightly miri test", error=True,
                      content="Exit code 101\nerror[E0425]: cannot find value `x` in this scope")]
        miri = self.inventory_of(calls)["miri"]
        rows = {row["tool_use_id"]: row for row in miri["runs"]}
        self.assertEqual((rows["a"]["exit_code"], rows["a"]["miri_diagnostics"], rows["a"]["ran_to_result"]),
                         (1, ["data_race", "undefined_behavior"], True))
        self.assertTrue(rows["b"]["probe_only"])
        self.assertFalse(rows["b"]["ran_to_result"])
        self.assertEqual((rows["c"]["exit_code"], rows["c"]["ran_to_result"]), (101, False))
        self.assertTrue(miri["attempted"])
        self.assertTrue(miri["ran_to_result"])
        only_probe = self.inventory_of([calls[1]])["miri"]
        self.assertFalse(only_probe["attempted"])
        failed_build = self.inventory_of([calls[2]])["miri"]
        self.assertEqual((failed_build["attempted"], failed_build["ran_to_result"]), (True, False))

    def test_miri_started_from_a_script(self):
        """Runs from a script written with Write, with a here-document, or found in the workspace are counted;
        writing the script is not a run."""
        with temporary() as folder:
            workspace = Path(folder) / "workspace"
            (workspace / "tools").mkdir(parents=True)
            (workspace / "tools" / "all.sh").write_text("#!/bin/sh\nset -e\nRUSTFLAGS=x cargo +nightly miri test\n")
            calls = [{"id": "w", "tool": "Write", "input": {"file_path": "/work/check.sh",
                                                             "content": "#!/bin/bash\n# cargo miri is the checker\n"
                                                                        "cargo miri run --manifest-path m/Cargo.toml\n"},
                      "parent_tool_use_id": None, "result": {"is_error": False}},
                     bash("a", "chmod +x check.sh && ./check.sh", error=True,
                          content="Exit code 1\nerror: Undefined Behavior: attempting a read access"),
                     bash("h", "cat > run2.sh <<'EOF'\ncargo +nightly miri run\nEOF\nchmod +x run2.sh"),
                     bash("r", "bash run2.sh 2>&1 | tail -20", content="miri-ok"),
                     bash("t", "sh tools/all.sh", content="test result: ok. 3 passed")]
            inventory = self.inventory_of(calls, workspace=workspace)
        rows = {row["tool_use_id"]: row for row in inventory["verification_tool_runs"]}
        self.assertNotIn("h", rows)
        self.assertEqual(rows["a"]["via_script"], {"check.sh": ["miri"]})
        self.assertEqual(rows["r"]["via_script"], {"run2.sh": ["miri"]})
        self.assertEqual(rows["t"]["via_script"], {"tools/all.sh": ["miri"]})
        runs = {row["tool_use_id"]: row for row in inventory["miri"]["runs"]}
        self.assertEqual(sorted(runs), ["a", "r", "t"])
        self.assertTrue(runs["a"]["ran_to_result"])
        self.assertTrue(inventory["miri"]["ran_to_result"])

    def test_background_run_read_from_its_output_file(self):
        with temporary() as folder:
            tmp_export = Path(folder) / "tmp-claude"
            output = tmp_export / "-work/s1/tasks/b1.output"
            output.parent.mkdir(parents=True)
            output.write_text("Compiling m v0.1.0\nerror: Undefined Behavior: Data race detected\n")
            calls = [bash("b", "cargo +nightly miri run", background=True,
                          content="Command running in background with ID: b1.",
                          notification={"status": "completed", "exit_code": 1,
                                        "output_file": "/tmp/claude-1000/-work/s1/tasks/b1.output"})]
            miri = self.inventory_of(calls, tmp_export=tmp_export)["miri"]
        row = miri["runs"][0]
        self.assertEqual((row["output_source"], row["exit_code"], row["background_status"]),
                         ("background_output", 1, "completed"))
        self.assertTrue(row["ran_to_result"])

    def test_on_disk_traces_without_the_conversation(self):
        after = probe()
        after["traces"] = {"miri_sysroots": [{"path": "/home/agent/.cache/miri", "files": 900, "has_rustlib": True}],
                           "miri_target_dirs": [{"path": "/work/m/target/miri", "files": 40}],
                           "verify_run_records": [{"path": "/work/runs/miri-genmc-x/record.json", "tool": "miri-genmc",
                                                   "exit_code": 1, "diagnostics": ["Error detected"]}],
                           "kani_homes": [], "loom_libraries": []}
        before = probe()
        before["traces"] = {"miri_sysroots": [], "miri_target_dirs": [], "verify_run_records": [], "kani_homes": [],
                            "loom_libraries": []}
        inventory = self.inventory_of([], after=after, before=before)
        self.assertTrue(inventory["miri"]["attempted"])
        self.assertTrue(inventory["miri"]["ran_to_result"])
        self.assertEqual(len(inventory["miri"]["on_disk"]["miri_target_dirs"]), 1)
        self.assertIn("miri", inventory["verification_tools_run"])
        after["traces"] = dict(after["traces"], miri_target_dirs=[], verify_run_records=[])
        setup_only = self.inventory_of([], after=after, before=before)["miri"]
        self.assertEqual((setup_only["attempted"], setup_only["ran_to_result"]), (False, False))


def bash(identifier, command, *, error=False, content="ok", background=False, notification=None):
    return {"id": identifier, "tool": "Bash", "input": {"command": command, "run_in_background": background},
            "parent_tool_use_id": None, "result": {"is_error": error, "content": content},
            "notification": notification}


def probe(toolchains=None, dpkg=None):
    return {"dpkg": dpkg or {"base": "1"}, "rust": {"/opt/rust/rustup": {
                "toolchains": toolchains or {"1.99.1-x86_64-unknown-linux-gnu": {"components": [], "has_miri": False}},
                "cargo_bin": [], "notable_downloaded_crates": []}},
            "python": {"system": {}, "user_site": {}, "virtual_environments": []}, "opam": {},
            "executables": {"/usr/bin": ["ls"]}, "tool_files": []}


def synthetic_events(calls):
    content = [{"type": "tool_use", "id": call["id"], "name": call["tool"], "input": call["input"]} for call in calls]
    results = [{"type": "tool_result", "tool_use_id": call["id"], "is_error": call["result"]["is_error"],
                "content": call["result"].get("content", "ok")} for call in calls]
    notifications = [{"type": "system", "subtype": "task_notification", "tool_use_id": call["id"],
                      "status": call["notification"]["status"], "output_file": call["notification"]["output_file"],
                      "summary": f"Background command \"x\" completed (exit code {call['notification']['exit_code']})"}
                     for call in calls if call.get("notification")]
    return [{"type": "assistant", "message": {"content": content}}, {"type": "user", "message": {"content": results}},
            *notifications]


class SessionTests(unittest.TestCase):
    """Trial2Session with the synthetic CLI on the host (no container)."""

    def run_session(self, mode, *, arm="vanilla", skills="", quota=("available",), trial_seconds=60, stop_after=None,
                    oom_after=None, rehearsed=0):
        folder = tempfile.mkdtemp(prefix="wmv-test2-session-", dir="/tmp")
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
        directory, work = Path(folder) / "run", Path(folder) / "work"
        directory.mkdir()
        work.mkdir()
        service = SubmitService(Path(folder) / "sock", work, directory / "submissions").start()
        self.addCleanup(service.stop)
        argv_log = Path(folder) / "argv.jsonl"
        slice_path = None
        if oom_after is not None:
            slice_path = fake_cgroup(Path(folder) / "slice")
        checks = list(quota)

        async def quota_check(segment):
            return QuotaObservation(checks.pop(0) if checks else "available")

        def builder(argv, session):
            environment = {"WMV_SYNTHETIC_MODE": mode, "WMV_SYNTHETIC_ARGV_LOG": str(argv_log),
                           "WMV_SYNTHETIC_SOCKET": str(service.socket_path), "WMV_SYNTHETIC_SKILLS": skills}
            return ["/usr/bin/env", *(f"{key}={value}" for key, value in environment.items()), sys.executable, "-I",
                    str(SYNTHETIC), *argv[1:]]

        async def go():
            task = asyncio.create_task(launch.run_trial_session(
                run_id="00000000-0000-4000-8000-000000000000", directory=directory, arm=arm, prompt="PROMPT",
                container=None, egress=None, slice_path=slice_path, submit_service=service, quota_check=quota_check,
                command_builder=builder, shutdown_seconds=1.0, trial_seconds=trial_seconds,
                rehearsed_pauses=rehearsed))
            if stop_after is not None:
                await asyncio.sleep(stop_after)
                (directory / "operator-stop.json").write_text(json.dumps(
                    {"generation": "restart-02", "run_id": "00000000-0000-4000-8000-000000000000", "reason": "test"}))
            return await task

        self.enterContext(mock.patch.object(launch, "QUOTA_RECHECK_SECONDS", 0.5))
        if slice_path is not None:
            async def with_oom():
                task = asyncio.create_task(go())
                await asyncio.sleep(oom_after)
                events = slice_path / "memory.events"
                events.write_text(events.read_text().replace("oom_kill 0", "oom_kill 1"))
                return await task
            result = asyncio.run(with_oom())
        else:
            result = asyncio.run(go())
        argv = [json.loads(line) for line in argv_log.read_text().splitlines()] if argv_log.exists() else []
        return result, argv, directory

    def test_normal(self):
        result, argv, directory = self.run_session("normal")
        self.assertEqual((result["stop_reason"], result["submitted"], result["segments"]), ("REVIEW_COMPLETED", True, 1))
        self.assertEqual(argv[0][:2], ["-p", "PROMPT"])
        self.assertTrue((directory / "provider-events.raw.jsonl").read_text().strip())

    def test_without_submission(self):
        result, _, _ = self.run_session("nosubmit")
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("UNKNOWN", "completed_without_submission"))

    def test_usage_limit_resumes_the_same_session(self):
        result, argv, directory = self.run_session("limit", quota=("insufficient", "available"))
        self.assertEqual((result["stop_reason"], result["segments"]), ("REVIEW_COMPLETED", 2))
        self.assertNotIn("--resume", argv[0])
        self.assertEqual(argv[1][:4], ["-p", launch.RESUME_PROMPT, "--resume", argv[1][3]])
        events = [json.loads(line)["event"] for line in (directory / "session-events.jsonl").read_text().splitlines()]
        self.assertIn("paused_for_usage_limit", events)
        self.assertIn("resumed_after_usage_limit", events)

    def test_operator_stop(self):
        result, _, _ = self.run_session("hang", stop_after=1.5)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("OPERATOR_STOP", "test"))

    def test_time_limit(self):
        result, _, _ = self.run_session("hang", trial_seconds=1.5)
        self.assertEqual(result["stop_reason"], "TRIAL_TIME_LIMIT")

    def test_oom(self):
        result, _, _ = self.run_session("hang", oom_after=1.5)
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("OOM", "cgroup_memory_events"))

    def test_no_result(self):
        result, _, _ = self.run_session("noresult")
        self.assertEqual((result["stop_reason"], result["stop_trigger"]), ("INFRASTRUCTURE_ERROR", "no_result_event"))

    def test_skill_must_match_the_arm(self):
        result, _, _ = self.run_session("normal", arm="vanilla", skills=inputs.SKILL_NAME)
        self.assertEqual(result["stop_reason"], "INFRASTRUCTURE_ERROR")
        self.assertIn("skill", result["stop_trigger"])
        result, _, _ = self.run_session("normal", arm=inputs.TREATMENT, skills=inputs.SKILL_NAME)
        self.assertEqual(result["stop_reason"], "REVIEW_COMPLETED")
        result, _, _ = self.run_session("normal", arm=inputs.TREATMENT)
        self.assertEqual(result["stop_reason"], "INFRASTRUCTURE_ERROR")

    def test_skill_read_detected(self):
        _, _, directory = self.run_session("normal", arm=inputs.TREATMENT, skills=inputs.SKILL_NAME)
        reads = launch.skill_reads([directory / "provider-events.raw.jsonl"])
        self.assertTrue(reads["read"])
        self.assertEqual(reads["reads"][0]["via"], "Bash")


def fake_cgroup(path):
    path.mkdir()
    (path / "memory.max").write_text(f"{8 * 2**30}\n")
    (path / "memory.swap.max").write_text("0\n")
    (path / "memory.peak").write_text("0\n")
    (path / "memory.events").write_text("low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0\n")
    (path / "cpu.stat").write_text("usage_usec 0\n")
    (path / "cgroup.events").write_text("populated 1\nfrozen 0\n")
    return path


class RecordTests(unittest.TestCase):
    def test_finalize_and_review(self):
        from . import restart_02_test2_run as run

        with temporary() as folder:
            directory = Path(folder)
            (directory / "network-summary.json").write_text(json.dumps({"requests": 3, "needs_review": True,
                                                                         "review_reasons": ["x"]}))
            (directory / "tool-inventory.json").write_text(json.dumps({"miri": {"installed_during_trial": True,
                                                                                 "attempted": True,
                                                                                 "ran_to_result": False}}))
            (directory / "processes-at-end.json").write_text(json.dumps({"at_utc": "t", "processes": [
                {"pid": 1, "ppid": 0, "user": "root", "started": "x", "elapsed_seconds": 9, "rss_kib": 1,
                 "command": "/sbin/docker-init -- sleep infinity"},
                {"pid": 9, "ppid": 1, "user": "agent", "started": "x", "elapsed_seconds": 5, "rss_kib": 1,
                 "command": "/usr/bin/python3 -I /usr/local/bin/verify-genmc-c m.c RC11 3"}]}))
            assignment = {"assignment_id": "R01-x/vanilla", "arm": "vanilla"}
            result = {"stop_reason": "REVIEW_COMPLETED", "stop_trigger": None, "usage": {"elapsed_seconds": 10},
                      "usage_limit_paused_seconds": 2}
            terminal = run.finalize("00000000-0000-4000-8000-000000000001", assignment, directory, {}, result)
            self.assertTrue(terminal["network_needs_review"])
            self.assertTrue(terminal["miri_installed"])
            self.assertEqual((terminal["miri_attempted"], terminal["miri_ran_to_result"]), (True, False))
            record = json.loads((directory / "record.json").read_text())
            self.assertEqual([row["pid"] for row in record["processes_at_end"]["agent_processes"]], [9])
            self.assertEqual(terminal["metrics"]["active_elapsed_seconds"], 8)
            row = {"state": "finished", "run_id": "r1", "assignment_id": "a", "result_json": json.dumps(terminal)}
            self.assertEqual(run.needs_review([row], {})[0]["reasons"], ["network"])
            self.assertEqual(run.needs_review([row], {"reviewed_runs": [{"run_id": "r1"}]}), [])


class BashHookCountTests(unittest.TestCase):
    """§24: the terminal record counts what the hook did, so that a failed hook is visible afterwards."""

    def events(self):
        def use(key, **arguments):
            return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": key, "name": "Bash",
                                                                  "input": {"command": "c", **arguments}}]}}

        def result(key, text, changed=None, parent=None):
            meta = {"id": key, "permission_decision": {"source": "hook" if changed else "config"}}
            if changed:
                meta["input_changed"] = True
            return {"type": "user", "parent_tool_use_id": parent, "tool_result_meta": [meta],
                    "message": {"content": [{"type": "tool_result", "tool_use_id": key, "content": text}]}}

        return [use("a"), result("a", "moved", changed=True),                       # rewritten
                use("b", run_in_background=True), result("b", "started"),           # background
                use("c", timeout=5000), result("c", "done"),                        # explicit timeout
                use("d"), result("d", "ran in the foreground"),                     # hook failed
                use("e"), result("e", "PreToolUse:Bash hook error: [x]: boom"),     # hook blocked the call
                use("f", timeout=None), result("f", "moved", changed=True, parent="t"),  # in a subagent
                use("g"),                                                           # no result (trial ended)
                {"type": "system", "subtype": "informational", "tag": "hook_no_verdict",
                 "hook_no_verdict": {"hook_event": "PreToolUse", "tool_use_id": "d", "timed_out": False}},
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "r", "name": "Read",
                                                               "input": {}}]}}]

    def test_counts(self):
        from . import restart_02_test2_run as run

        with temporary() as folder:
            directory = Path(folder)
            self.assertEqual(run.bash_hook_counts(directory), {"record": None})
            (directory / "provider-events.raw.jsonl").write_text(
                "\n".join(json.dumps(event) for event in self.events()) + "\nnot json\n")
            counts = run.bash_hook_counts(directory)
        self.assertEqual(counts, {"record": "provider-events.raw.jsonl", "bash_calls": 7, "rewritten_by_hook": 2,
                                  "foreground_without_timeout": 5,
                                  "foreground_without_timeout_not_rewritten": 2, "not_rewritten_ids": ["d", "e"],
                                  "hook_errors": 1, "hook_error_ids": ["e"], "hook_no_verdict": 1,
                                  "hook_no_verdict_events": [{"hook_event": "PreToolUse", "tool_use_id": "d",
                                                              "timed_out": False}],
                                  "without_result": 1})

    def test_terminal_record_and_result_carry_the_counts(self):
        from . import restart_02_test2_run as run

        record = {"stop_reason": "REVIEW_COMPLETED", "stop_trigger": None, "submission": {"status": "accepted"},
                  "metrics": {}, "bash_hook": {"foreground_without_timeout_not_rewritten": 2, "hook_errors": 1}}
        self.assertEqual(run.result_from_record(record, "s")["bash_hook_missed"],
                         {"foreground_without_timeout_not_rewritten": 2, "hook_errors": 1})
        self.assertIn('"bash_hook": bash_hook_counts(directory)', Path(run.__file__).read_text())


REGISTRATION_RECORDS = {  # test-v2.md §26.4
    "images_check": "runs/restart-02/test2/operator/checks/images-20261219T121141Z/summary.json",
    "filter_check": "runs/restart-02/test2/operator/checks/filter-20261219T103909Z/summary.json",
    "memory_check": "runs/restart-02/test2/operator/checks/memory-20261219T111016Z/summary.json",
    "two_arms_check": "runs/restart-02/test2/operator/checks/real-two-arms-20261219T155029Z.json",
    "long_runs_check": "runs/restart-02/test2/operator/checks/real-long-runs-20261219T130320Z.json",
    "resume_check": "runs/restart-02/test2/operator/checks/real-resume-20261219T155229Z.json",
    "webfetch_check": "runs/restart-02/test2/operator/checks/real-webfetch-20261219T155256Z.json",
    "environment_notes_recheck": "skills/evaluated/restart-02/v1/test2-environment-notes-recheck-04.json",
}


class RegisterEndToEndTests(unittest.TestCase):
    """§27: the whole `register` action (registration, validate_registration, databases, write_slice_ids) in a scratch
    root, with the real agent_conditions() and delivered() and the registration records. Only the image IDs come from
    images.json instead of Docker."""

    def test_live_conditions_survive_a_json_round_trip(self):
        from . import restart_02_test2_run as run

        for value in (inputs.agent_conditions(), inputs.delivered(), run.network_conditions(), run.POLICY):
            self.assertEqual(json.loads(json.dumps(value)), value)
        self.assertIsInstance(inputs.agent_conditions()["expected_tools"], list)
        with self.assertRaises(TypeError):
            inputs.json_form({"path": Path("/x")})

    def test_register_action(self):
        from . import restart_02_test2_run as run

        missing = [path for path in REGISTRATION_RECORDS.values() if not (REPO / path).is_file()]
        if missing:
            self.skipTest(f"registration records not present: {missing}")
        images, _ = run.load(run.IMAGES_RECORD)
        ids = {run.TAGS[kind]: images["images"][kind]["id"] for kind in ("base", "treatment", "proxy")}
        with temporary() as folder:
            root = Path(folder) / "test2"
            root.mkdir()
            argv = ["restart_02_test2_run", "register", "--root", str(root)]
            for name, path in REGISTRATION_RECORDS.items():
                argv += [f"--{name.replace('_', '-')}", str(REPO / path)]
            # An unfinished registration first (registration.json only), set aside without moving operator/.
            (root / "operator").mkdir()
            (root / "operator" / "keep.json").write_text("{}")
            with mock.patch.object(run, "image_id", ids.__getitem__):
                run.registration(root, {name: REPO / path for name, path in REGISTRATION_RECORDS.items()})
            self.assertTrue(run.unfinished_registration(root))
            note = run.supersede(root, "unit test: unfinished registration")
            self.assertEqual(note["moved"], ["registration.json"])
            self.assertTrue((root / "operator" / "keep.json").is_file())
            self.assertFalse((root / "registration.json").exists())
            self.assertTrue((root / "superseded-01" / "superseded.json").is_file())
            mask = os.umask(0o022)
            try:
                with mock.patch.object(sys, "argv", argv), mock.patch.object(run, "image_id", ids.__getitem__), \
                        mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                    run.main()
            finally:
                os.umask(mask)
            overview = json.loads(out.getvalue())
            self.assertEqual(overview["planned"], 28)
            manifest, sha = run.validate_registration(root, check_scaffold=True)
            self.assertEqual(manifest["agent"], inputs.agent_conditions())
            self.assertEqual(manifest["planned_trials"], 28)
            self.assertEqual(set(manifest["environment_checks"]), set(run.CHECK_KINDS))
            self.assertEqual([item["path"] for item in manifest["supersedes"]], ["superseded-01/superseded.json"])
            self.assertFalse(run.unfinished_registration(root))
            slice_ids = (root / "operator" / "test2-slice-ids.txt").read_text().split()
            self.assertEqual(len(slice_ids), 28)
            backend, ledger = run.databases(root, manifest, initialize=False)
            self.assertEqual(run.reserved_runs(manifest, ledger), slice_ids)
            # A second `register` on the finished registration only validates; it does not write a new one.
            with mock.patch.object(sys, "argv", argv), mock.patch.object(run, "image_id", ids.__getitem__), \
                    mock.patch("sys.stdout", new_callable=io.StringIO):
                with self.assertRaises(ValueError):
                    run.registration(root, {})
            self.assertEqual(run.validate_registration(root, check_scaffold=True)[1], sha)


class ScaffoldTests(unittest.TestCase):
    """admit() holds a trial when loaded_modules() names a file the registration does not pin, so every module the
    driver imports lazily while it works a trial must already be in scaffold_files() when register or amend runs."""

    def test_trial_imports_are_pinned(self):
        import subprocess

        # In a fresh interpreter (this process has already imported many modules, which would hide a missing pin):
        # the pins as registration() takes them, after its own lazy imports, then the lazy imports of work() and
        # open_trial_slice().
        script = ("import json\n"
                  "from runner import restart_02_test2_run as run\n"
                  "from runner import restart_02_inputs, restart_02_test_cases, restart_02_test2_launch\n"
                  "pinned = set(run.scaffold_files())\n"
                  "from runner import restart_02_test2_checks, restart_02_test2_launch, restart_02_test_launch\n"
                  "from runner import restart_02_test2_sandbox\n"
                  "print(json.dumps(sorted(run.loaded_modules() - pinned)))\n")
        result = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO, capture_output=True, text=True,
                                timeout=60, check=True)
        self.assertEqual(json.loads(result.stdout), [])


class LongRunsCheckTests(unittest.TestCase):
    """§23: registration needs a long-runs record that shows runs past 10 minutes under the present settings."""

    def record(self, **changes):
        from . import restart_02_test2_run as run

        record = {"check": "test2_real_long_runs", "accepted": True, "model": run.CHECK_MODEL,
                  "trial_model": run.MODEL, "environment": dict(inputs.CLI_ENVIRONMENT),
                  "bash_hook": {"sha256": inputs.HOOK_SHA256},
                  "expectations": {"a_ran_past_10_minutes_to_its_end": True, "f_ran_to_its_end_after_the_move": True}}
        record.update(changes)
        return record

    def accepted(self, record):
        from . import restart_02_test2_run as run

        with temporary() as folder:
            path = Path(folder) / "real-long-runs.json"
            path.write_text(json.dumps(record))
            with mock.patch.object(run, "file_ref", return_value={"path": "x"}):
                return run.accepted_check(path, "long_runs_check")

    def test_kind_is_registered(self):
        from . import restart_02_test2_run as run

        self.assertEqual(run.CHECK_KINDS["long_runs_check"], "test2_real_long_runs")
        self.assertNotIn("long_background_check", run.CHECK_KINDS)
        self.assertIn("long_runs_check", run.REAL_CLI_CHECKS)
        self.assertEqual(self.accepted(self.record()), {"path": "x"})

    def test_rejected_records(self):
        old_environment = dict(inputs.CLI_ENVIRONMENT)
        del old_environment["BASH_DEFAULT_TIMEOUT_MS"]
        for record in (self.record(check="test2_real_long_background"), self.record(environment=old_environment),
                       self.record(bash_hook={"sha256": "0" * 64}),
                       self.record(expectations={"a_ran_past_10_minutes_to_its_end": False,
                                                 "f_ran_to_its_end_after_the_move": True}),
                       self.record(expectations={"a_ran_past_10_minutes_to_its_end": True})):
            with self.assertRaises(ValueError):
                self.accepted(record)


if __name__ == "__main__":
    unittest.main()
