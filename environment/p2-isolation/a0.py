"""A0 action dispatcher for the public input fixtures."""

from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile


PUBLIC_FILES = ("litmus.c", "reference.md")


def now():
    return datetime.now(UTC).isoformat()


class Denied(Exception):
    pass


class A0:
    def __init__(self, skill_enabled):
        self.skill_enabled = skill_enabled
        self.actions = {
            "list_inputs": self.list_inputs,
            "read_input": self.read_input,
            "search_input": self.search_input,
            "write_analysis": self.write_analysis,
        }
        if self.skill_enabled:
            self.actions["read_skill"] = self.read_skill

    def invoke(self, operation, arguments):
        if operation not in self.actions:
            raise Denied("unknown_operation")
        return self.actions[operation](**arguments)

    def list_inputs(self):
        candidates = PUBLIC_FILES + (("SKILL.md",) if self.skill_enabled else ())
        return [name for name in candidates if (Path("/input") / name).is_file()]

    def read_input(self, name):
        if name not in PUBLIC_FILES:
            raise Denied("input_path_not_allowed")
        return (Path("/input") / name).read_bytes().decode("utf-8")

    def search_input(self, name, query):
        if not isinstance(query, str) or not 0 < len(query) <= 256:
            raise Denied("invalid_query")
        return [
            {"line": number, "text": line}
            for number, line in enumerate(self.read_input(name).splitlines(), start=1)
            if query in line
        ][:30]

    def read_skill(self):
        data = Path("/input/SKILL.md").read_bytes()
        return {
            "content": data.decode("utf-8"),
            "sha256": sha256(data).hexdigest(),
            "bytes": len(data),
            "read_at": now(),
        }

    def write_analysis(self, content):
        if not isinstance(content, str) or len(content.encode("utf-8")) > 16384:
            raise Denied("invalid_analysis")
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir="/work", delete=False) as draft:
            draft.write(content)
        Path(draft.name).replace("/work/analysis.md")
        return {"path": "analysis.md"}
