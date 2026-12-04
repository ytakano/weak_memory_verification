"""Manifest-bound, read-only operations for one P2 public input stage."""

from datetime import UTC, datetime
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import re
import stat


SKILL_PATH = "skill/SKILL.md"


class Denied(PermissionError):
    pass


def _read_file(root_fd, name, expected_size):
    """Open every path component under the pinned root without following links."""
    parts = PurePosixPath(name).parts
    directory = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as source:
            mode = os.fstat(source.fileno()).st_mode
            if not stat.S_ISREG(mode):
                raise Denied("input is not a regular file")
            return source.read(expected_size + 1)
    finally:
        os.close(directory)


class InputBroker:
    """Serve verified public bytes from a trusted distribution record.

    The staging root is created by the runner. Model tools cannot supply a
    distribution record or change the bytes captured at broker construction.
    """

    def __init__(self, input_root: Path, distribution: dict):
        self._data = {}
        self._hashes = {}
        entries = distribution["files"]
        root_fd = os.open(input_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for entry in entries:
                name, digest, size = entry["path"], entry["sha256"], entry["bytes"]
                path = PurePosixPath(name)
                if (path.is_absolute() or not path.parts or ".." in path.parts
                        or str(path) != name or name in self._data):
                    raise ValueError(f"invalid or duplicate distribution path: {name!r}")
                if (type(size) is not int or size < 0 or not isinstance(digest, str)
                        or re.fullmatch(r"[0-9a-f]{64}", digest) is None):
                    raise ValueError(f"invalid distribution metadata: {name!r}")
                data = _read_file(root_fd, name, size)
                if len(data) != size or sha256(data).hexdigest() != digest:
                    raise ValueError(f"distributed input did not match its manifest: {name!r}")
                self._data[name] = data
                self._hashes[name] = digest
        finally:
            os.close(root_fd)

        self._actions = {
            "list_inputs": self.list_inputs,
            "read_input": self.read_input,
            "search_input": self.search_input,
        }
        if SKILL_PATH in self._data:
            self._actions["read_skill"] = self.read_skill

    @property
    def operations(self):
        return tuple(self._actions)

    def invoke(self, operation, arguments):
        if operation not in self._actions:
            raise Denied("unknown_operation")
        return self._actions[operation](**arguments)

    def list_inputs(self):
        return sorted(self._data)

    def read_input(self, name):
        if not isinstance(name, str) or name == SKILL_PATH or name not in self._data:
            raise Denied("input_path_not_allowed")
        try:
            return self._data[name].decode("utf-8")
        except UnicodeDecodeError:
            raise Denied("input_is_not_utf8_text") from None

    def search_input(self, name, query):
        if not isinstance(query, str) or not 0 < len(query) <= 256:
            raise Denied("invalid_query")
        return [
            {"line": number, "text": line}
            for number, line in enumerate(self.read_input(name).splitlines(), start=1)
            if query in line
        ][:30]

    def read_skill(self):
        if SKILL_PATH not in self._data:
            raise Denied("skill_not_available")
        data = self._data[SKILL_PATH]
        return {
            "content": data.decode("utf-8"),
            "sha256": sha256(data).hexdigest(),
            "expected_sha256": self._hashes[SKILL_PATH],
            "bytes": len(data),
            "read_at": datetime.now(UTC).isoformat(),
            "token_count": None,
            "estimated_token_count": (len(data) + 3) // 4,
            "token_count_method": "ceil(UTF-8 bytes / 4) heuristic for file content only",
        }
