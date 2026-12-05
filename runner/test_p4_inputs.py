"""Checks for the frozen E0 distribution and the trial-visible input broker."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from . import p4_inputs
from .p3_run import broker_class


class P4InputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = p4_inputs.load_frozen()
        cls.rows = p4_inputs.validated_assignments(cls.frozen)
        cls.base_broker = broker_class("trial", "InputBroker")

    def test_all_frozen_assignments_have_rank_validated_delivery(self):
        self.assertEqual(len(self.rows), 160)
        self.assertEqual(self.rows[0]["assignment_id"], "A-E0-EA004-R03-A3-S0")
        self.assertEqual(self.rows[-1]["assignment_id"], "A-E0-EA003-R04-A0-S1")
        self.assertIs(self.frozen["execution_allowed"], False)
        self.assertEqual(self.frozen["distribution"], "evaluator_only")

    def test_skill_is_the_only_difference_between_paired_deliveries(self):
        s0 = next(row for row in self.rows if row["assignment_id"] == "A-E0-EA004-R03-A3-S0")
        s1 = next(row for row in self.rows if row["assignment_id"] == "A-E0-EA004-R03-A3-S1")
        with TemporaryDirectory() as directory:
            inputs = {}
            receipts = {}
            for row in (s0, s1):
                condition = row["skill_condition"]
                destination = Path(directory) / condition
                receipt = p4_inputs.stage(self.frozen, row, destination)
                inputs[condition] = p4_inputs.input_broker(self.base_broker, destination, receipt)
                receipts[condition] = receipt
                self.assertEqual(set(inputs[condition].list_inputs()), {
                    path.relative_to(destination).as_posix()
                    for path in destination.rglob("*") if path.is_file()
                })
                self.assertEqual(receipt["delivery_sha256"], row["delivery_sha256"])
                self.assertEqual(
                    json.loads(inputs[condition].read_input("inputs/baseline/EA004/case.json"))["id"],
                    "EA004",
                )
            skill_path = p4_inputs.SKILL_PATH
            self.assertEqual(
                set(inputs["S1"].list_inputs()) - set(inputs["S0"].list_inputs()), {skill_path},
            )
            self.assertIsNone(receipts["S0"]["skill"])
            self.assertNotIn("read_skill", inputs["S0"].operations)
            for name in (skill_path, "../S1/skill/SKILL.md", "inputs/baseline/EA001/contract.md"):
                with self.subTest(name=name), self.assertRaises(PermissionError):
                    inputs["S0"].read_input(name)
            with self.assertRaises(PermissionError):
                inputs["S1"].read_input(skill_path)
            skill = inputs["S1"].invoke("read_skill", {})
            self.assertEqual(skill["version"], "v2")
            self.assertEqual(skill["sha256"], receipts["S1"]["skill"]["content_sha256"])
            self.assertIsNone(skill["token_count"])
            self.assertTrue(p4_inputs.prompt(s1).startswith("最初の操作で `read_skill`"))
            self.assertNotIn("read_skill", p4_inputs.prompt(s0))

    @unittest.skipUnless(shutil.which("pdftotext"), "pdftotext is required for the PDF input view")
    def test_pdf_view_uses_the_distributed_path_without_adding_an_input(self):
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "trial"
            receipt = p4_inputs.stage(self.frozen, self.rows[0], destination)
            inputs = p4_inputs.input_broker(self.base_broker, destination, receipt)
            name = "references/preflight/rc11/paper.pdf"
            self.assertIn("Repairing", inputs.read_input(name))
            self.assertFalse((destination / (name + ".txt")).exists())
            with self.assertRaises(PermissionError):
                inputs.read_input(name + ".txt")

    def test_failed_staging_preserves_the_destination(self):
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "trial"
            row = self.rows[0]
            with self.assertRaises(ValueError):
                p4_inputs.stage(self.frozen, dict(row, skill_condition="S1"), destination)
            self.assertFalse(destination.exists())
            manifest = deepcopy(self.frozen)
            frozen_row = next(item for item in manifest["assignments"]
                              if item["assignment_id"] == row["assignment_id"])
            delivery = manifest["delivery_allowlists"][row["assignment_id"]]
            for key, value, message in (
                ("destination", "../case.json", "invalid E0 delivery path"),
                ("sha256", "0" * 64, "public input SHA-256 mismatch"),
            ):
                with self.subTest(key=key):
                    delivery["files"][0] = {**self.frozen["delivery_allowlists"][
                        row["assignment_id"]]["files"][0], key: value}
                    canonical = json.dumps(delivery, ensure_ascii=False, sort_keys=True,
                                           separators=(",", ":"), allow_nan=False).encode()
                    frozen_row["delivery_sha256"] = p4_inputs.digest(canonical)
                    with self.assertRaisesRegex(ValueError, message):
                        p4_inputs.stage(manifest, dict(frozen_row, phase="preparation"), destination)
                    self.assertFalse(destination.exists())
            destination.symlink_to("missing")
            with self.assertRaises(FileExistsError):
                p4_inputs.stage(self.frozen, row, destination)
            self.assertTrue(destination.is_symlink())


if __name__ == "__main__":
    unittest.main()
