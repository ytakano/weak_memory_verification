from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from runner.p2_inputs import MANIFEST, METHODS, build_prompt, stage_inputs


class DistributionTests(unittest.TestCase):
    def test_stages_identical_common_files_and_adds_only_the_skill(self):
        with tempfile.TemporaryDirectory(prefix="p2-distribution-") as scratch:
            for method in METHODS:
                with self.subTest(method=method):
                    metadata = {}
                    for condition in ("S0", "S1"):
                        dest = Path(scratch) / f"{method}-{condition}"
                        record = stage_inputs(dest, method, condition)
                        self.assertEqual(record["study_stage"], "P2")
                        files = {entry["path"]: entry["sha256"] for entry in record["files"]}
                        self.assertEqual(files, {
                            file.relative_to(dest).as_posix(): sha256(file.read_bytes()).hexdigest()
                            for file in dest.rglob("*") if file.is_file()
                        })
                        self.assertFalse(any(file.is_symlink() for file in dest.rglob("*")))
                        metadata[condition] = files
                    self.assertNotIn("skill/SKILL.md", metadata["S0"])
                    self.assertEqual(metadata["S1"].pop("skill/SKILL.md"),
                                     "3af2cfb6655a2e73b6e6e8ece46dbc9f630578e41dc0217f9f219c754c3e7b9f")
                    self.assertEqual(metadata["S0"], metadata["S1"])
                    self.assertIn("case.md", metadata["S0"])

    def test_invalid_digest_does_not_publish_a_partial_distribution(self):
        with tempfile.TemporaryDirectory(prefix="p2-distribution-") as scratch:
            root = Path(scratch)
            manifest = json.loads(MANIFEST.read_bytes())
            manifest["files"][1]["sha256"] = "0" * 64
            changed = root / "manifest.json"
            changed.write_text(json.dumps(manifest), encoding="utf-8")
            with patch("runner.p2_inputs.MANIFEST", changed):
                with self.assertRaisesRegex(ValueError, "Frozen P2 input changed"):
                    stage_inputs(root / "inputs", "A2", "S1")
            self.assertFalse((root / "inputs").exists())

    def test_skill_instruction_requires_explicit_read_only_in_s1(self):
        self.assertNotIn("read_skill", build_prompt("A0", "S0", "analysis"))
        self.assertIn("最初に `read_skill`", build_prompt("A0", "S1", "analysis"))


if __name__ == "__main__":
    unittest.main()
