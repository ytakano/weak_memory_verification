"""Check the restart-02 test distributions, launch order, trial driver and amendments without a model.

Run: python3 -B -m unittest runner.test_restart_02_test_run
"""

from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from . import restart_02_test_amend as amendment
from . import restart_02_test_cases as cases
from . import restart_02_test_launch as launch
from . import restart_02_test_run as run
from .p3_inputs import load
from .recovery import QuotaObservation, connect, reconcile
from .restart_02_test_fixture import SUBMISSION, SyntheticTestBroker, synthetic_builder
from .restart_02_test_inputs import ARMS, SKILL_PATH, schema_digest
from .test_restart_02_launch import Cgroup


CONTRACT = """## 性質と対象操作

書込みの後の読取りが 1 を返すことを検証する。

## 初期状態と有限境界

参加者 1、書込みと読取りは各 1 回。

## 参照モデルと外部契約

C11 atomics を参照する。
"""
SOURCE = "int shared;\nvoid publish(void) {\n    // the store below is ordered\n    store_ordered(&shared);\n}\n"


class Slice(Cgroup):
    """The fake trial slice with what the driver reads besides the session."""

    def __init__(self, marker):
        super().__init__(marker)
        self.path = Path(marker) / "cgroup"
        self.removed = False

    def remove(self):
        self.removed = True


class OrderTest(unittest.TestCase):
    def test_both_arms_of_a_case_run_back_to_back_and_each_arm_leads_half(self):
        order = run.trial_order()
        self.assertEqual(order, run.trial_order())
        self.assertEqual(len(order), 28)
        pairs = [order[index:index + 2] for index in range(0, 28, 2)]
        for first, second in pairs:
            self.assertEqual(first[:2], second[:2])
            self.assertEqual({first[2], second[2]}, set(ARMS))
        self.assertEqual(len({first[:2] for first, _ in pairs}), 14)
        self.assertEqual(Counter(first[2] for first, _ in pairs), {ARMS[0]: 7, ARMS[1]: 7})
        self.assertEqual(Counter(variant for _, variant, _ in order), {"unchanged": 16, "weakened": 12})


class ScaffoldTest(unittest.TestCase):
    def test_every_module_a_trial_can_load_is_among_the_files_the_registration_pins(self):
        pinned = set(run.scaffold_files())
        sources = "".join(path.read_text() for path in Path(run.__file__).parent.glob("*.py")
                          if not path.name.startswith("test_"))
        # Verifier modules are imported by name only when a verifier runs, long after registration.
        lazy = set(re.findall(r'broker_class\("(\w+)"', sources))
        self.assertTrue({"p3_verifiers", "p4_verifiers", "smoke"} <= lazy)
        self.assertEqual({name for name in lazy if f"environment/p2-isolation/{name}.py" not in pinned}, set())
        for name in ("runner/restart_02_test_amend.py", "runner/restart_02_test_launch.py",
                     "runner/claude_mcp_relay.py", "environment/p2-isolation/verifiers.py"):
            self.assertIn(name, pinned)
        self.assertEqual({name for name in pinned if not (run.REPO / name).is_file()}, set())
        # After the real brokers were built and a verifier module was imported, nothing is left unpinned.
        run.delivered()
        for module in lazy:
            run.p3_run.broker_class(module, "__name__")
        self.assertEqual(run.loaded_modules() - set(run.scaffold_files()), set())
        self.assertFalse(any(Path(name).name.startswith("test_") for name in run.loaded_modules()))


class SkillRecheckTest(unittest.TestCase):
    """Environment notes revised after the skill's acceptance need an independent recheck of the present files."""

    def setUp(self):
        temporary = TemporaryDirectory(prefix="wmv-restart-02-test-recheck-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.docs = self.root / "docs"
        self.docs.mkdir()
        (self.docs / "environment.md").write_text("notes at acceptance")
        (self.docs / "usage.md").write_text("usage")
        self.acceptance = self.root / "skill/accepted_for_test.json"
        self.acceptance.parent.mkdir()
        self.acceptance.write_text(json.dumps({"common_docs": [
            {"path": f"docs/{name}", "sha256": run.file_hash(self.docs / name)}
            for name in ("environment.md", "usage.md")]}))
        for name, value in (("REPO", self.root), ("COMMON_DOCS", self.docs), ("SKILL_ACCEPTANCE", self.acceptance)):
            patcher = mock.patch.object(run, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.skill = {"path": "skill/SKILL.md", "sha256": "s" * 64}

    def record(self, **changes):
        value = {"generation": "restart-02", "check": "skill_against_revised_environment_notes",
                 "skill": {"sha256": self.skill["sha256"]}, "verdict": "consistent_with_notes",
                 "environment_notes": {"sha256": run.file_hash(self.docs / "environment.md")}} | changes
        (self.acceptance.parent / "environment-notes-recheck-01.json").write_text(json.dumps(value))

    def test_unchanged_notes_need_no_recheck_and_changed_notes_need_one_that_covers_them(self):
        self.assertIsNone(run.environment_notes_recheck(self.skill))
        (self.docs / "environment.md").write_text("notes revised")
        with self.assertRaisesRegex(ValueError, "were not rechecked"):
            run.environment_notes_recheck(self.skill)
        self.record()
        self.assertEqual(run.environment_notes_recheck(self.skill)["path"], "skill/environment-notes-recheck-01.json")
        for changes in ({"verdict": "inconsistent"}, {"skill": {"sha256": "t" * 64}}, {"generation": "other"},
                        {"check": "other"}, {"environment_notes": {"sha256": "0" * 64}}):
            self.record(**changes)
            with self.assertRaisesRegex(ValueError, "does not cover the present files"):
                run.environment_notes_recheck(self.skill)
        self.record()
        (self.docs / "usage.md").write_text("usage revised")
        with self.assertRaisesRegex(ValueError, "Common documents changed"):
            run.environment_notes_recheck(self.skill)


class DistributionTest(unittest.TestCase):
    """Two synthetic targets in a real git repository: one with a weakened variant, one without."""

    def setUp(self):
        temporary = TemporaryDirectory(prefix="wmv-restart-02-test-cases-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root, self.contracts, upstream = self.base / "test", self.base / "contracts", self.base / "upstream"
        self.root.mkdir()
        self.contracts.mkdir()
        (upstream / "lib").mkdir(parents=True)
        (upstream / "lib/queue.c").write_text(SOURCE)
        (upstream / "lib/queue.h").write_text("void publish(void);\n")
        (upstream / "bench.c").write_text("int main(void) { return 0; }\n")
        (upstream / "lib/link.c").symlink_to("queue.c")
        git = ["git", "-C", str(upstream), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "fixture"], check=True)
        self.commit = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True,
                                     text=True).stdout.strip()
        self.targets = {"TA": ("R01-aaaaaaaaaaaa", "R01-bbbbbbbbbbbb"), "TB": ("R01-cccccccccccc", None)}
        before = hashlib.sha256(SOURCE.encode()).hexdigest()
        for target, (unchanged, weakened) in self.targets.items():
            (self.contracts / f"{target}.md").write_text(CONTRACT)
            (self.contracts / f"{target}.json").write_text(json.dumps({
                "schema_version": 1, "target_id": target, "cases": {"unchanged": unchanged, "weakened": weakened},
                "configuration": "fixture", "components": [{
                    "name": "upstream", "repository": "example/fixture", "commit": self.commit,
                    "paths": ["lib/"], "exclude": [], "anchor_sha256": {"lib/queue.c": before}}]}))
        self.edits = {"cases": {"TA": {
            "unchanged_case": "R01-aaaaaaaaaaaa", "weakened_case": "R01-bbbbbbbbbbbb", "commit": self.commit,
            "edits": {"lib/queue.c": [["comment", 3, 3],
                                      ["ordering", 4, ["    store_ordered(&shared);"],
                                       ["    store_relaxed(&shared);"]]]},
            "file_sha256_before": {"lib/queue.c": before}}}}
        (self.root / "weakened-edits.json").write_text(json.dumps(self.edits))
        proposal = hashlib.sha256((self.root / "weakened-edits.json").read_bytes()).hexdigest()
        self.write_review(proposal)
        for name, value in (("CASES", self.targets), ("CONTRACTS", self.contracts),
                            ("EDITS", self.root / "weakened-edits.json"),
                            ("EDITS_REVIEW", self.root / "weakened-edits-review.json")):
            patcher = mock.patch.object(cases, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.checkouts = {target: upstream for target in self.targets}

    def write_review(self, proposal, verdict="accept"):
        (self.root / "weakened-edits-review.json").write_text(json.dumps(
            {"proposal_sha256": proposal, "cases": {"TA": {"verdict": verdict}}}))

    def write_inspection(self, target, **changes):
        folder = self.root / "contract-inspection"
        folder.mkdir(exist_ok=True)
        sha = lambda name: hashlib.sha256((self.contracts / name).read_bytes()).hexdigest()
        (folder / f"{target}.json").write_text(json.dumps({
            "target_id": target, "contract": {"sha256": sha(f"{target}.md")},
            "specification": {"sha256": sha(f"{target}.json")}, "verdict": "accept", "required_changes": [],
            "transfer": {"unchanged": {"holds": "yes"}, "weakened": {"holds": "yes"}}} | changes))

    def build(self):
        cases.build_unchanged(self.root, self.checkouts)
        cases.build_weakened(self.root)
        return cases.check(self.root)

    def test_pair_differs_in_the_edit_and_the_title_only(self):
        result = self.build()
        self.assertTrue(result["accepted"], result)
        row = result["cases"][0]
        self.assertEqual(row["edited_files"], ["upstream/lib/queue.c"])
        self.assertEqual(row["symlinks"], 0)
        unchanged = self.root / "distribution/R01-aaaaaaaaaaaa"
        weakened = self.root / "distribution-weakened/R01-bbbbbbbbbbbb"
        # The symlink and the file outside the listed paths are not delivered.
        self.assertEqual(sorted(path.name for path in (unchanged / "source/upstream/lib").iterdir()),
                         ["queue.c", "queue.h"])
        self.assertEqual((weakened / "source/upstream/lib/queue.c").read_text(),
                         "int shared;\nvoid publish(void) {\n    store_relaxed(&shared);\n}\n")
        self.assertEqual((weakened / "contract.md").read_text(),
                         (unchanged / "contract.md").read_text().replace("R01-aaaaaaaaaaaa", "R01-bbbbbbbbbbbb"))
        self.assertTrue((unchanged / "contract.md").read_text().startswith("# 検証契約 R01-aaaaaaaaaaaa\n\n## 性質"))
        self.assertEqual(len(load(self.root / "distribution-weakened/manifest.json")[0]["entries"]), 1)

    def test_contract_with_evaluation_words_or_other_sections_is_refused(self):
        (self.contracts / "TA.md").write_text(CONTRACT.replace("検証する", "検証する（弱化版でも同じ）"))
        with self.assertRaisesRegex(ValueError, "evaluation-side words"):
            cases.build_unchanged(self.root, self.checkouts)
        (self.contracts / "TA.md").write_text(CONTRACT + "\n## 補足\n\n追加。\n")
        with self.assertRaisesRegex(ValueError, "three sections"):
            cases.build_unchanged(self.root, self.checkouts)

    def test_edit_reviewed_on_another_file_or_proposal_is_refused(self):
        cases.build_unchanged(self.root, self.checkouts)
        self.edits["cases"]["TA"]["file_sha256_before"]["lib/queue.c"] = "0" * 64
        (self.root / "weakened-edits.json").write_text(json.dumps(self.edits))
        with self.assertRaisesRegex(ValueError, "different edit proposal"):
            cases.build_weakened(self.root)
        proposal = hashlib.sha256((self.root / "weakened-edits.json").read_bytes()).hexdigest()
        self.write_review(proposal)
        with self.assertRaisesRegex(ValueError, "not the file the edit was reviewed on"):
            cases.build_weakened(self.root)
        self.write_review(proposal, verdict="reject")
        with self.assertRaisesRegex(ValueError, "does not accept the edits of \\['TA'\\]"):
            cases.build_weakened(self.root)

    def test_check_refuses_a_pair_that_differs_beyond_the_reviewed_edit(self):
        self.assertTrue(self.build()["accepted"])
        weakened = self.root / "distribution-weakened"
        manifest = json.loads((weakened / "manifest.json").read_text())
        entry = manifest["entries"][0]

        def republish(path, content):
            """A second difference that the weakened manifest itself records consistently."""
            file = weakened / "R01-bbbbbbbbbbbb/source" / path
            file.chmod(0o600)
            file.write_bytes(content)
            row = next(item for item in entry["files"] if item["path"] == path)
            row.update(sha256=hashlib.sha256(content).hexdigest(), bytes=len(content), git_blob=None)
            entry["source_sha256"] = hashlib.sha256(json.dumps(
                entry["files"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            (weakened / "manifest.json").write_text(json.dumps(manifest))

        edited_file = (weakened / "R01-bbbbbbbbbbbb/source/upstream/lib/queue.c").read_bytes()
        republish("upstream/lib/queue.c", edited_file.replace(b"int shared;", b"long shared;"))
        row = cases.check(self.root)["cases"][0]
        self.assertEqual((row["edited_files_match_edits"], row["edited_files_are_reapplied_proposal"]),
                         (True, False))
        republish("upstream/lib/queue.c", edited_file)
        self.assertTrue(cases.check(self.root)["accepted"])
        republish("upstream/lib/queue.h", b"void publish(void); /* ordered */\n")
        result = cases.check(self.root)
        self.assertEqual((result["accepted"], result["cases"][0]["edited_files_match_edits"]), (False, False))

    def test_check_refuses_a_stale_edit_proposal_or_a_changed_contract_title(self):
        self.build()
        contract = self.root / "distribution/R01-cccccccccccc/contract.md"
        self.assertEqual(contract.read_text(), cases.contract_text("R01-cccccccccccc", "TB"))
        # A re-reviewed proposal after the build: the weakened distribution is no longer what was reviewed.
        self.edits["note"] = "revised"
        (self.root / "weakened-edits.json").write_text(json.dumps(self.edits))
        self.write_review(hashlib.sha256((self.root / "weakened-edits.json").read_bytes()).hexdigest())
        result = cases.check(self.root)
        self.assertEqual((result["accepted"], result["weakened_built_from_present_edits"]), (False, False))

    def test_inspection_must_have_accepted_the_draft_the_distribution_was_built_from(self):
        self.build()
        self.write_inspection("TA")
        self.write_inspection("TB")
        chain = cases.inspection_chain(self.root)
        self.assertTrue(chain["accepted"], chain)
        self.assertEqual(chain["cases"][0]["weakened_contract_sha256"], hashlib.sha256(
            (self.root / "distribution-weakened/R01-bbbbbbbbbbbb/contract.md").read_bytes()).hexdigest())
        # A revision made after the inspection counts only once the inspector has confirmed that text.
        self.write_inspection("TA", contract={"sha256": "0" * 64}, verdict="revise", required_changes=["x"])
        self.assertFalse(cases.inspection_chain(self.root)["accepted"])
        draft = hashlib.sha256((self.contracts / "TA.md").read_bytes()).hexdigest()
        confirmed = {"contract_sha256": draft, "verdict": "accept", "remaining_required_changes": [],
                     "transfer": {"unchanged": "yes", "weakened": "yes"}}
        self.write_inspection("TA", contract={"sha256": "0" * 64}, verdict="revise", required_changes=["x"],
                              reconfirmation=confirmed)
        self.assertTrue(cases.inspection_chain(self.root)["accepted"])
        self.write_inspection("TA", reconfirmation=confirmed | {"remaining_required_changes": ["y"]})
        self.assertFalse(cases.inspection_chain(self.root)["accepted"])
        self.write_inspection("TA", specification={"sha256": "0" * 64})
        self.assertFalse(cases.inspection_chain(self.root)["accepted"])

    def test_staging_delivers_the_case_and_only_the_arm_extras(self):
        self.build()
        entries = {entry["neutral_id"]: entry
                   for folder in ("distribution", "distribution-weakened")
                   for entry in load(self.root / folder / "manifest.json")[0]["entries"]}
        entry = entries["R01-bbbbbbbbbbbb"]
        assignment = {"target_id": "TA", "case_id": "R01-bbbbbbbbbbbb", "variant": "weakened",
                      "distribution": "distribution-weakened", "source_sha256": entry["source_sha256"],
                      "contract_sha256": entry["contract_sha256"]}
        plain = cases.stage_trial(self.root, assignment | {"arm": "no_skill_no_docs"}, self.base / "plain")
        self.assertEqual(sorted(item["path"] for item in plain["files"]),
                         ["contract.md", "source/upstream/lib/queue.c", "source/upstream/lib/queue.h",
                          "submission-schema.json"])
        skilled = cases.stage_trial(self.root, assignment | {"arm": "skill"}, self.base / "skilled")
        paths = {item["path"] for item in skilled["files"]}
        self.assertIn(SKILL_PATH, paths)
        self.assertIn("docs/environment.md", paths)
        self.assertEqual({path for path in paths if not path.startswith(("docs/", "skill/"))},
                         {item["path"] for item in plain["files"]})
        with self.assertRaisesRegex(ValueError, "registered source and contract"):
            cases.stage_trial(self.root, assignment | {"arm": "skill", "contract_sha256": "0" * 64},
                              self.base / "other")
        with self.assertRaisesRegex(ValueError, "registered case"):
            cases.stage_trial(self.root, assignment | {"arm": "skill", "variant": "unchanged"}, self.base / "third")
        # With the registration, every delivered file is held to its registered hash, per arm.
        by_path = {item["path"]: item["sha256"] for item in skilled["files"]}
        registered = {"submission_schema_sha256": by_path["submission-schema.json"],
                      "skill": {"sha256": by_path[SKILL_PATH]},
                      "documentation": [{"destination": path, "sha256": sha} for path, sha in by_path.items()
                                        if path.startswith("docs/")]}
        cases.stage_trial(self.root, assignment | {"arm": "skill"}, self.base / "pinned", registered)
        cases.stage_trial(self.root, assignment | {"arm": "no_skill_no_docs"}, self.base / "pinned-plain",
                          registered)
        with self.assertRaisesRegex(ValueError, "staged files differ"):
            cases.stage_trial(self.root, assignment | {"arm": "skill"}, self.base / "edited-skill",
                              registered | {"skill": {"sha256": "0" * 64}})
        with self.assertRaisesRegex(ValueError, "staged files differ"):
            cases.stage_trial(self.root, assignment | {"arm": "skill"}, self.base / "fewer-docs",
                              registered | {"documentation": registered["documentation"][1:]})


class DriverTest(unittest.TestCase):
    """The driver over the scripted CLI: admission, the terminal record, recovery and amendments."""

    def setUp(self):
        temporary = TemporaryDirectory(prefix="wmv-restart-02-test-driver-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "operator").mkdir()
        self.broker = SyntheticTestBroker(self.root)
        self.broker.preflight = lambda: {"alpha": {"a": "1" * 64}, "support": {"s": "2" * 64}}
        tools = launch.session_tools(self.broker)
        arm = {"operations": list(tools), "operation_schema_sha256": schema_digest(tools)}
        self.manifest = {
            "generation": "restart-02", "stage": "test", "planned_trials": 2,
            "tools": [{"tool_id": "alpha", "asset_pins": {"a": "1" * 64}}],
            "support_asset_pins": {"s": "2" * 64}, "arms": {name: arm for name in ARMS},
            "scaffold": [], "evaluation": {},
            "assignments": [{"assignment_id": f"R01-case/{name}", "stage": "test", "target_id": "TA",
                             "case_id": "R01-case", "variant": "unchanged", "arm": name,
                             "distribution": "distribution", "source_sha256": "s", "contract_sha256": "c",
                             "launch_rank": rank} for rank, name in enumerate(ARMS)],
        }
        (self.root / "registration.json").write_text(json.dumps(self.manifest))
        self.backend, self.ledger = run.databases(self.root, self.manifest, initialize=True)
        self.scenario = {"steps": [{"call": "list_inputs"},
                                   {"call": "verify_alpha", "arguments": {"name": "model.c"}},
                                   {"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]}
        self.slices = []
        session = launch.run_test_session

        async def scripted(**arguments):
            return await session(**arguments, command_builder=synthetic_builder(self.scenario), shutdown_seconds=3)

        def staged(root, assignment, destination, registered=None):
            destination.mkdir()
            return {"files": [], "case_id": assignment["case_id"], "arm": assignment["arm"]}

        def slice_for(run_id):
            self.slices.append(Slice(self.root / "scratch" / run_id))
            return self.slices[-1]

        for target, name, value in ((run, "stage_trial", staged), (run, "open_slice", slice_for),
                                    (run, "TestBroker", lambda *_, **__: self.broker),
                                    (launch, "run_test_session", scripted), (launch, "CLI_PATH", Path(__file__)),
                                    (launch, "CLI_SHA256", hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
                                    (run, "loaded_modules", set), (run, "SCAFFOLD", ()),
                                    (run, "validate_registration", lambda root, **_: (self.manifest, "sha")),
                                    (run, "account_preflight", lambda root: QuotaObservation("available")),
                                    (amendment, "EVALUATION_FILES", {})):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def advance(self):
        reconcile(self.ledger, self.backend, self.manifest, "test", QuotaObservation("available"),
                  new_start_limit=1)
        status = run.work(self.root, self.backend, self.ledger, self.manifest, "registration-sha")
        rows = reconcile(self.ledger, self.backend, self.manifest, "test", QuotaObservation("unknown"))
        return status, rows

    def test_superseding_sets_the_registration_and_its_trials_aside(self):
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        self.advance()
        with self.assertRaisesRegex(ValueError, "needs a reason"):
            run.supersede(self.root, " ")
        (self.root / "runs" / identifiers[1]).mkdir()  # A started trial without a terminal record.
        with self.assertRaisesRegex(ValueError, "without a terminal record"):
            run.supersede(self.root, "operations change")
        (self.root / "runs" / identifiers[1]).rmdir()
        note = run.supersede(self.root, "operations change")
        folder = self.root / "superseded-01"
        self.assertEqual([item["run_id"] for item in note["started_runs"]], identifiers[:1])
        self.assertEqual(note["started_runs"][0]["stop_reason"], "REVIEW_COMPLETED")
        self.assertTrue((folder / "runs" / identifiers[0] / "record.json").is_file())
        self.assertEqual(json.loads((folder / "registration.json").read_text()), self.manifest)
        for name in ("registration.json", "runs", "operator", "jobs.sqlite3"):
            self.assertFalse((self.root / name).exists(), name)
        self.assertEqual(run.superseded(self.root), [folder])
        self.assertEqual(json.loads((folder / "intent.json").read_text()),
                         json.loads((folder / "superseded.json").read_text()))
        # A new registration starts from an empty ledger with new run IDs.
        (self.root / "operator").mkdir()
        (self.root / "registration.json").write_text(json.dumps(self.manifest))
        _, ledger = run.databases(self.root, self.manifest, initialize=True)
        self.assertFalse(set(run.reserved_runs(self.manifest, ledger)) & set(identifiers))

    def test_a_supersede_that_was_cut_short_is_finished_by_calling_again(self):
        self.advance()
        moves, replace = [], run.os.replace

        def cut(source, target):
            if Path(source).name in run.MOVED:
                if len(moves) == 2:
                    raise OSError("cut")
                moves.append(Path(source).name)
            replace(source, target)

        with mock.patch.object(run.os, "replace", cut), self.assertRaisesRegex(OSError, "cut"):
            run.supersede(self.root, "operations change")
        folder = self.root / "superseded-01"
        self.assertEqual(moves, ["registration.json", "jobs.sqlite3"])
        self.assertTrue((self.root / "runs").is_dir() and not (folder / "superseded.json").exists())
        # Nothing else goes on meanwhile, and a command that created operator/ again does not block the rest.
        with self.assertRaisesRegex(ValueError, "was not completed"):
            run.superseded(self.root)
        note = run.supersede(self.root, None)
        self.assertEqual(note["reason"], "operations change")
        for name in run.MOVED:
            self.assertTrue((folder / name).exists() and not (self.root / name).exists(), name)
        self.assertEqual(run.superseded(self.root), [folder])
        # A folder made before the intent was written holds nothing and is started over.
        (self.root / "superseded-02").mkdir()
        (self.root / "operator").mkdir()
        (self.root / "registration.json").write_text(json.dumps(self.manifest))
        run.databases(self.root, self.manifest, initialize=True)
        self.assertEqual(run.supersede(self.root, "again")["folder"], str(self.root / "superseded-02"))

    def test_trials_run_in_registered_order_and_leave_a_terminal_record(self):
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        status, rows = self.advance()
        self.assertEqual((status.state, status.result["stop_reason"], status.result["conclusion"]),
                         ("finished", "REVIEW_COMPLETED", "contract_dependent"))
        directory = self.root / "runs" / identifiers[0]
        record = json.loads((directory / "record.json").read_text())
        self.assertEqual((record["assignment"]["arm"], record["stage"], record["registration_sha256"]),
                         (ARMS[0], "test", "registration-sha"))
        self.assertEqual((record["session"]["arm"], record["session"]["segments"]), (ARMS[0], 1))
        self.assertEqual(record["submission"]["status"], "received")
        self.assertEqual(record["metrics"]["usage_limit_paused_seconds"], 0)
        self.assertIsNotNone(record["metrics"]["active_elapsed_seconds"])
        self.assertTrue((directory / "prompt.txt").read_text().startswith("Verification trial R01-case.\n"))
        self.assertTrue(self.slices[0].removed)
        self.assertFalse((self.root / "runs" / identifiers[1]).exists())
        summary = run.overview(rows, self.manifest)
        self.assertEqual((summary["terminal"], summary["stop_reasons"]), (1, {"REVIEW_COMPLETED": 1}))
        status, rows = self.advance()
        self.assertEqual(json.loads((self.root / "runs" / identifiers[1] / "record.json").read_text())
                         ["assignment"]["arm"], ARMS[1])
        self.assertEqual(run.overview(rows, self.manifest)["terminal"], 2)
        with self.assertRaisesRegex(RuntimeError, "is an outcome as it stands"):
            amendment.amend(self.root, reason="test", evidence=[], replaced_assignment=f"R01-case/{ARMS[0]}")

    def drive(self):
        return run.advance(self.root, self.backend, self.ledger, self.manifest, "sha")

    def reload(self):
        self.manifest, _ = load(self.root / "registration.json")
        self.backend, self.ledger = run.databases(self.root, self.manifest, initialize=False)

    def test_turn_that_ends_without_a_submission_is_an_outcome_and_the_run_goes_on(self):
        self.scenario = {"steps": [{"call": "list_inputs"}]}
        state, rows = self.drive()
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        record = json.loads((self.root / "runs" / identifiers[0] / "record.json").read_text())
        self.assertEqual((state, record["stop_reason"], record["stop_trigger"], record["submission"]["status"]),
                         ("finished", "UNKNOWN", "completed_without_submission", "not_submitted"))
        self.assertEqual(run.overview(rows, self.manifest)["needs_review"], [])
        with self.assertRaisesRegex(RuntimeError, "is an outcome as it stands"):
            amendment.amend(self.root, reason="test", evidence=[], replaced_assignment=f"R01-case/{ARMS[0]}")
        self.scenario = {"steps": [{"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]}
        self.assertEqual(self.drive()[0], "finished")
        self.assertEqual(self.drive()[0], "complete")

    def test_stopped_trial_holds_every_later_launch_until_an_amendment_decides_it(self):
        self.scenario = {"steps": [{"call": "list_inputs"}, {"exit": 3}]}
        state, rows = self.drive()
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        self.assertEqual((state, [item["run_id"] for item in run.overview(rows, self.manifest)["needs_review"]]),
                         ("trial_needs_review", [identifiers[0]]))
        # Neither a second run nor a reconciliation in between lets the other arm start.
        run.recover(self.root, self.backend, self.ledger)
        self.assertEqual(self.drive()[0], "trial_needs_review")
        self.assertEqual(self.drive()[0], "trial_needs_review")
        self.assertFalse((self.root / "runs" / identifiers[1]).exists())
        with self.assertRaisesRegex(RuntimeError, "One amendment records one decision"):
            amendment.amend(self.root, reason="x", evidence=[], acknowledged_run=identifiers[0],
                            replaced_assignment=f"R01-case/{ARMS[0]}")
        outcome = amendment.amend(self.root, reason="reviewed: not a defect", evidence=[],
                                  acknowledged_run=identifiers[0])
        self.assertEqual(outcome["kept_as_outcome"]["stop_reason"], "INFRASTRUCTURE_ERROR")
        self.reload()
        self.assertEqual(self.manifest["reviewed_runs"][0]["decision"], "kept_as_outcome")
        with self.assertRaisesRegex(RuntimeError, "already decided"):
            amendment.amend(self.root, reason="again", evidence=[], replaced_assignment=f"R01-case/{ARMS[0]}")
        self.scenario = {"steps": [{"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]}
        state, rows = self.drive()
        self.assertEqual((state, run.overview(rows, self.manifest)["terminal"]), ("finished", 2))
        self.assertEqual(self.drive()[0], "complete")

    def test_changed_registered_file_or_closed_quota_holds_before_the_launch(self):
        with mock.patch.object(run, "account_preflight", lambda root: QuotaObservation("insufficient")):
            self.assertEqual(self.drive()[0], "provider_quota_insufficient")

        def changed(root, **_):
            raise ValueError("Pinned file changed: runner/x.py")

        with mock.patch.object(run, "validate_registration", changed):
            with self.assertRaisesRegex(run.PreTurnHold, "registered file differs.*runner/x.py"):
                self.drive()
        with mock.patch.object(run, "loaded_modules", lambda: {"runner/unpinned.py"}):
            with self.assertRaisesRegex(run.PreTurnHold, "does not pin: \\['runner/unpinned.py'\\]"):
                self.drive()
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        self.assertFalse((self.root / "runs" / identifiers[0]).exists())
        self.assertEqual(self.drive()[0], "finished")

    def test_changed_pins_or_operations_hold_the_trial_before_its_turn(self):
        self.broker.preflight = lambda: {"alpha": {"a": "9" * 64}, "support": {"s": "2" * 64}}
        reconcile(self.ledger, self.backend, self.manifest, "test", QuotaObservation("available"),
                  new_start_limit=1)
        with self.assertRaisesRegex(run.PreTurnHold, "Pinned tool files differ.*alpha"):
            run.work(self.root, self.backend, self.ledger, self.manifest, "sha")
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        self.assertFalse((self.root / "runs" / identifiers[0]).exists())
        self.assertEqual(self.backend.lookup(identifiers[0]).state, "accepted")
        self.broker.preflight = lambda: {"alpha": {"a": "1" * 64}, "support": {"s": "2" * 64}}
        self.manifest["arms"][ARMS[0]] = dict(self.manifest["arms"][ARMS[0]], operation_schema_sha256="0" * 64)
        with self.assertRaisesRegex(run.PreTurnHold, "permitted operations differ"):
            run.work(self.root, self.backend, self.ledger, self.manifest, "sha")

    def test_infrastructure_stop_can_be_voided_and_rerun_next(self):
        self.scenario = {"steps": [{"call": "list_inputs"}, {"exit": 3}]}
        status, _ = self.advance()
        self.assertEqual(status.result["stop_reason"], "INFRASTRUCTURE_ERROR")
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        outcome = amendment.amend(self.root, reason="runner defect", evidence=[],
                                  replaced_assignment=f"R01-case/{ARMS[0]}")
        replacement = f"R01-case/{ARMS[0]}/replacement-01"
        self.assertEqual(outcome["replacement_assignment_id"], replacement)
        self.manifest, _ = load(self.root / "registration.json")
        with self.assertRaisesRegex(RuntimeError, "already decided"):
            amendment.amend(self.root, reason="twice", evidence=[], replaced_assignment=f"R01-case/{ARMS[0]}")
        self.assertEqual([item["assignment_id"] for item in self.manifest["assignments"]],
                         [f"R01-case/{ARMS[0]}", replacement, f"R01-case/{ARMS[1]}"])
        self.assertEqual(self.manifest["void_runs"][0]["run_id"], identifiers[0])
        self.assertTrue((self.root / "operator/registration-before-amendment-01.json").is_file())
        # The ledger follows the amended registration, and the replacement is the next trial.
        self.backend, self.ledger = run.databases(self.root, self.manifest, initialize=False)
        self.scenario = {"steps": [{"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]}
        status, rows = self.advance()
        new = run.reserved_runs(self.manifest, self.ledger)[1]
        self.assertEqual(new, outcome["replacement_run_id"])
        self.assertEqual((self.root / "operator/test-slice-ids.txt").read_text().split(),
                         run.reserved_runs(self.manifest, self.ledger))
        record = json.loads((self.root / "runs" / new / "record.json").read_text())
        self.assertEqual((record["assignment"]["assignment_id"], record["assignment"]["replaces_run_id"],
                          record["stop_reason"]), (replacement, identifiers[0], "REVIEW_COMPLETED"))
        summary = run.overview(rows, self.manifest)
        self.assertEqual((summary["void_runs"], summary["terminal"], summary["needs_review"]),
                         ([identifiers[0]], 1, []))

    def test_withdrawn_arm_is_not_launched_and_the_other_arm_completes_the_test(self):
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        with self.assertRaisesRegex(RuntimeError, "no arm 'other'"):
            amendment.amend(self.root, reason="x", evidence=[], withdrawn_arm="other")
        with self.assertRaisesRegex(RuntimeError, "One amendment records one decision"):
            amendment.amend(self.root, reason="x", evidence=[], withdrawn_arm=ARMS[1], acknowledged_run="r")
        outcome = amendment.amend(self.root, reason="the arm is redesigned", evidence=[], withdrawn_arm=ARMS[1])
        self.assertEqual(outcome["withdrawn_arm"], {
            "arm": ARMS[1], "stopped_not_rerun": [], "ended_before": [],
            "not_started": [{"assignment_id": f"R01-case/{ARMS[1]}", "run_id": identifiers[1]}]})
        self.reload()
        self.assertEqual([item["assignment_id"] for item in self.manifest["assignments"]], [f"R01-case/{ARMS[0]}"])
        self.assertEqual([(item["arm"], item["run_id"], item["amendment"])
                          for item in self.manifest["withdrawn_assignments"]], [(ARMS[1], identifiers[1], 1)])
        self.assertEqual(self.manifest["planned_trials"], 2)
        with self.assertRaisesRegex(RuntimeError, "no trial left to withdraw"):
            amendment.amend(self.root, reason="again", evidence=[], withdrawn_arm=ARMS[1])
        state, rows = self.drive()
        self.assertEqual((state, [row["run_id"] for row in rows]), ("finished", identifiers[:1]))
        state, rows = self.drive()
        summary = run.overview(rows, self.manifest)
        self.assertEqual((state, summary["terminal"], summary["withdrawn"], len(summary["runs"])),
                         ("complete", 1, [f"R01-case/{ARMS[1]}"], 1))
        self.assertFalse((self.root / "runs" / identifiers[1]).exists())
        self.assertIsNone(self.backend.lookup(identifiers[1]))
        self.assertEqual({row["run_id"]: row["state"] for row in self.ledger.stage_records("test")},
                         {identifiers[0]: "finished", identifiers[1]: "withdrawn"})

    def test_withdrawing_an_arm_voids_its_operator_stopped_trial_and_refuses_an_undecided_or_accepted_one(self):
        reconcile(self.ledger, self.backend, self.manifest, "test", QuotaObservation("available"),
                  new_start_limit=1)
        with self.assertRaisesRegex(RuntimeError, "accepted or is running"):
            amendment.amend(self.root, reason="x", evidence=[], withdrawn_arm=ARMS[0])
        self.scenario = {"steps": [{"call": "list_inputs"}, {"exit": 3}]}
        self.assertEqual(self.drive()[0], "trial_needs_review")
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        with self.assertRaisesRegex(RuntimeError, "ended with INFRASTRUCTURE_ERROR; decide it first"):
            amendment.amend(self.root, reason="x", evidence=[], withdrawn_arm=ARMS[0])
        before = (self.root / "registration.json").read_bytes()
        # The same trial as the operator's stop records it.
        with closing(connect(self.root / "runs/ledger.sqlite3")) as db, db:
            result = json.loads(db.execute("SELECT result_json FROM runs WHERE run_id = ?",
                                           (identifiers[0],)).fetchone()[0])
            db.execute("UPDATE runs SET result_json = ? WHERE run_id = ?", (json.dumps(
                result | {"stop_reason": "OPERATOR_STOP", "stop_trigger": "arm withdrawn"}), identifiers[0]))
        outcome = amendment.amend(self.root, reason="the arm is redesigned", evidence=[], withdrawn_arm=ARMS[0])
        stopped = {"run_id": identifiers[0], "assignment_id": f"R01-case/{ARMS[0]}", "stop_reason": "OPERATOR_STOP",
                   "stop_trigger": "arm withdrawn", "amendment": 1, "decision": "withdrawn_not_rerun"}
        self.assertEqual(outcome["withdrawn_arm"], {"arm": ARMS[0], "stopped_not_rerun": [stopped],
                                                    "ended_before": [], "not_started": []})
        self.assertEqual(json.loads((self.root / "operator/registration-before-amendment-01.json").read_text()),
                         json.loads(before))
        self.reload()
        self.assertEqual((self.manifest["void_runs"], self.manifest["withdrawn_assignments"],
                          len(self.manifest["assignments"])), ([stopped], [], 2))
        with self.assertRaisesRegex(RuntimeError, "already decided"):
            amendment.amend(self.root, reason="rerun", evidence=[], replaced_assignment=f"R01-case/{ARMS[0]}")
        # The stopped trial no longer holds the launch, is not run again, and the other arm goes on.
        self.scenario = {"steps": [{"call": "submit", "arguments": {"text": json.dumps(SUBMISSION)}}]}
        state, rows = self.drive()
        summary = run.overview(rows, self.manifest)
        self.assertEqual((state, summary["terminal"], summary["void_runs"], summary["needs_review"]),
                         ("finished", 1, [identifiers[0]], []))
        self.assertEqual(self.drive()[0], "complete")
        # Its trial that ended as an outcome stays where it is when the other arm is withdrawn afterwards.
        with self.assertRaisesRegex(RuntimeError, "no trial left to withdraw"):
            amendment.amend(self.root, reason="late", evidence=[], withdrawn_arm=ARMS[1])

    def test_amendment_takes_over_changed_files_only_when_asked_and_can_be_rebound(self):
        pinned = self.root / "pinned.py"
        pinned.write_text("a = 1\n")
        with mock.patch.object(amendment, "REPO", self.root), \
                mock.patch.object(amendment, "scaffold_files", lambda: ["pinned.py"]):
            # A file the registration does not pin is taken in only on request.
            self.assertEqual(amendment.amend(self.root, reason="other", evidence=[])["changed_scaffold"], [])
            first = amendment.amend(self.root, reason="pin", evidence=[], refresh_files=True)
            self.assertEqual(first["changed_scaffold"], ["pinned.py"])
            pinned.write_text("a = 2\n")
            with self.assertRaisesRegex(RuntimeError, "--refresh-files.*pinned.py"):
                amendment.amend(self.root, reason="other", evidence=[])
            before = (self.root / "registration.json").read_bytes()
            amendment.amend(self.root, reason="repair", evidence=[], refresh_files=True)
        # An amendment cut off after the registration was replaced and before the ledger followed.
        with closing(connect(self.root / "runs/ledger.sqlite3")) as db, db:
            db.execute("UPDATE binding SET manifest_sha256 = ?",
                       (amendment.canonical_sha(json.loads(before)),))
        with self.assertRaisesRegex(ValueError, "bound to a different frozen manifest"):
            self.reload()
        self.assertEqual(amendment.rebind(self.root), {"rebound": True})
        self.assertEqual(amendment.rebind(self.root), {"rebound": False})
        self.reload()

    def test_interrupted_worker_is_finished_without_a_new_launch(self):
        reconcile(self.ledger, self.backend, self.manifest, "test", QuotaObservation("available"),
                  new_start_limit=1)
        identifiers = run.reserved_runs(self.manifest, self.ledger)
        directory = self.root / "runs" / identifiers[0]

        def die(run_id, assignment, target):
            (target / "run-checkpoint.json").write_text(json.dumps({"run_id": run_id, "assignment": assignment}))
            (target / "turn-request.json").write_text("{}")
            (target / "session-events.jsonl").write_text("")
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.backend.work_next(die)
        self.assertEqual(self.backend.lookup(identifiers[0]).state, "running")
        state, rows = self.drive()
        self.assertEqual((state, run.overview(rows, self.manifest)["needs_review"]), ("trial_needs_review", [{
            "run_id": identifiers[0], "assignment_id": f"R01-case/{ARMS[0]}",
            "stop_reason": "INFRASTRUCTURE_ERROR", "stop_trigger": "worker_interrupted_after_turn_request"}]))
        self.assertFalse((self.root / "runs" / identifiers[1]).exists())
        record = json.loads((directory / "record.json").read_text())
        self.assertEqual((record["stop_trigger"], record["submission"]["status"]),
                         ("worker_interrupted_after_turn_request", "not_submitted"))
        self.assertEqual(self.backend.lookup(identifiers[0]).state, "finished")


if __name__ == "__main__":
    unittest.main()
