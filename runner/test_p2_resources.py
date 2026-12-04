"""Check that the shared resource path fails closed on bad trial setup."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import p2_resources


RUN_ID = "e6e46538-0b5e-4716-a87e-d41191e18d04"
MEMORY = 8 * 2**30


class SystemTrialScopeTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory(prefix="p2-test-slice."))
        self.root = Path(directory)
        self.slice = p2_resources.SystemTrialScope.unit_name(RUN_ID)
        self.group = self.root / self.slice
        self.group.mkdir()
        for name, value in {
            "memory.max": str(MEMORY), "memory.swap.max": "0", "memory.peak": "1024",
            "memory.events": "oom 0\noom_kill 0\n", "cpu.stat": "usage_usec 22\n",
            "cgroup.events": "populated 0\n",
        }.items():
            (self.group / name).write_text(value)
        self.enterContext(patch.object(p2_resources, "CGROUP_FS", self.root))
        self.own_group = self.enterContext(patch.object(
            p2_resources, "_own_group", return_value=self.root / "runner.scope",
        ))
        self.systemctl = self.enterContext(patch.object(
            p2_resources.subprocess, "run", return_value=SimpleNamespace(stdout=f"/{self.slice}\n"),
        ))

    def test_cli_and_verifier_are_only_accepted_as_separate_trial_children(self):
        trial = p2_resources.SystemTrialScope.trial(RUN_ID, MEMORY)
        command = trial.command("fixture-program", "argument")
        self.assertIn(f"--slice={self.slice}", command)
        self.assertIn(f"/{self.slice}/{trial.cli_unit}", command)
        self.assertEqual(command[-2:], ("fixture-program", "argument"))
        self.assertEqual(trial.docker_parent, self.slice)
        trial.check_verifier(self.group / "docker-fixture.scope")
        for path in (self.group, self.group / trial.cli_unit, self.root / "system.slice" / "docker.scope"):
            with self.subTest(path=path), self.assertRaises(RuntimeError):
                trial.check_verifier(path)
        self.assertEqual(trial.recover_after_exit()["peak_memory_bytes"], 1024)

    def test_missing_slice_mismatched_limit_and_populated_slice_fail_closed(self):
        self.systemctl.return_value.stdout = "/system.slice\n"
        with self.assertRaisesRegex(RuntimeError, "Start the dedicated"):
            p2_resources.SystemTrialScope.trial(RUN_ID, MEMORY)
        self.systemctl.return_value.stdout = f"/{self.slice}\n"
        with self.assertRaisesRegex(RuntimeError, "limits do not match"):
            p2_resources.SystemTrialScope.trial(RUN_ID, MEMORY // 2)
        self.own_group.return_value = self.group / "runner.scope"
        with self.assertRaisesRegex(RuntimeError, "remain outside"):
            p2_resources.SystemTrialScope.trial(RUN_ID, MEMORY)
        self.own_group.return_value = self.root / "runner.scope"
        (self.group / "cgroup.events").write_text("populated 1\n")
        with self.assertRaisesRegex(RuntimeError, "occupied"):
            p2_resources.SystemTrialScope.trial(RUN_ID, MEMORY)

    def test_permission_probe_uses_a_distinct_scope_in_the_fixture_slice(self):
        trial = p2_resources.SystemTrialScope.trial(RUN_ID, MEMORY)
        trial.probe()
        command = self.systemctl.call_args.args[0]
        self.assertIn(f"--slice={self.slice}", command)
        self.assertNotIn(f"--unit={trial.cli_unit}", command)
        self.assertEqual(command[-1], "/usr/bin/true")
