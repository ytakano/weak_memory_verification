from hashlib import sha256
import errno
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from trial import Denied, InputBroker, SKILL_PATH


def manifest(entries):
    return {"files": [
        {"path": path, "bytes": len(data), "sha256": sha256(data).hexdigest()}
        for path, data in entries.items()
    ]}


class BrokerTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory(prefix="p2-isolation-unit.", dir="/tmp"))
        self.stage = Path(root) / "input"
        self.stage.mkdir()
        self.other = Path(root) / "synthetic-canary.txt"
        self.other.write_bytes(b"P2 synthetic canary.\n")

    def test_broker_captures_only_verified_public_content(self):
        public = b"public case\n"
        (self.stage / "case.md").write_bytes(public)
        broker = InputBroker(self.stage, manifest({"case.md": public}))
        (self.stage / "case.md").write_bytes(b"replacement")
        self.assertEqual(broker.invoke("read_input", {"name": "case.md"}), "public case\n")
        self.assertNotIn("read_skill", broker.operations)
        for operation, args in (
            ("read_skill", {}), ("shell", {"command": "true"}),
            ("read_input", {"name": self.other.name}),
            ("read_input", {"name": f"../{self.other.name}"}),
            ("read_input", {"name": str(self.other)}),
        ):
            with self.subTest(operation=operation, args=args), self.assertRaises(Denied):
                broker.invoke(operation, args)

    def test_broker_rejects_in_manifest_file_and_directory_symlinks(self):
        (self.stage / "case.md").symlink_to(self.other)
        (self.stage / "alias").symlink_to(self.other.parent, target_is_directory=True)
        for path in ("case.md", f"alias/{self.other.name}"):
            with self.subTest(path=path), self.assertRaises(OSError) as failure:
                InputBroker(self.stage, manifest({path: self.other.read_bytes()}))
            self.assertIn(failure.exception.errno, {errno.ELOOP, errno.ENOTDIR})

    def test_broker_checks_digest_at_construction(self):
        (self.stage / "case.md").write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "did not match its manifest"):
            InputBroker(self.stage, manifest({"case.md": b"initial"}))

    def test_skill_has_separate_operation_and_tagged_estimate(self):
        path = self.stage / SKILL_PATH
        path.parent.mkdir()
        data = b"P2-S1 fixture\n"
        path.write_bytes(data)
        broker = InputBroker(self.stage, manifest({SKILL_PATH: data}))
        with self.assertRaises(Denied):
            broker.invoke("read_input", {"name": SKILL_PATH})
        skill = broker.invoke("read_skill", {})
        self.assertEqual(skill["expected_sha256"], skill["sha256"])
        self.assertTrue(skill["read_at"].endswith("+00:00"))
        self.assertIsNone(skill["token_count"])
        self.assertEqual(skill["estimated_token_count"], (len(data) + 3) // 4)


if __name__ == "__main__":
    unittest.main()
