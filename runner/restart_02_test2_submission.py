"""Submissions of restart-02's second test (test2): schema v3, the submit service and the accepted record.

Schema v3 keeps the four conclusions and the training layout, with three changes for a shell workspace:
- every path is relative to /work (the workspace), and the broker's run records are gone;
- `tool` keeps its training form; its description no longer assumes an assigned tool (the frozen skill
  names this field, so it is not renamed);
- short descriptions say what the conclusions and paths mean, because the vanilla arm has no other document.

The agent runs `submit <file>` inside the trial container. The client sends the file's text over a unix
socket that the session process serves on the host (SubmitService). The service validates the text, copies
the files the submission references out of the workspace, and records everything in the run directory, which
is not mounted into the container: a record cannot be written or changed from inside the trial.
"""

import copy
from contextlib import suppress
import errno
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import socket
import stat
import threading
import time

from .codex_launch import utc_now
from .restart_01_submission import (
    CWD, PATH, TEXT, array_schema, enum_schema, finite_float, object_schema, reject_constant, unique_object,
    validation_errors,
)
from .submission_feedback import SubmissionFormatError


SCHEMA_VERSION = 3
CONCLUSIONS = ("holds_within_bound", "violation_within_bound", "contract_dependent", "undetermined")
MAX_TEXT_BYTES = 128 * 1024
MAX_FILE_BYTES = 64 * 2**20
MAX_TOTAL_BYTES = 256 * 2**20
MAX_FILES = 512
SOCKET_NAME = "submit.sock"
CONTAINER_SOCKET_DIRECTORY = "/run/submit"

WORK_PATH = dict(PATH, description="A file path relative to /work, for example source/queue.c or model/run.log.")
WORK_CWD = dict(CWD, description="The working directory relative to /work; \".\" is /work itself.")
RESULT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Verification task submission",
    **object_schema(
        schema_version={"type": "integer", "const": SCHEMA_VERSION},
        conclusion=dict(enum_schema(*CONCLUSIONS), description=(
            "holds_within_bound: the property holds for every execution within the contract's initial state, "
            "operations, reference memory model and bounds. violation_within_bound: a concrete execution within "
            "them breaks the property. contract_dependent: the contract leaves a point open, each reading of it "
            "settles one of the two answers above, and the readings give different answers. undetermined: none "
            "of the above could be established.")),
        summary=TEXT,
        property=TEXT,
        memory_model=TEXT,
        initial_state=TEXT,
        bounds={"type": "object", "description": "Reported finite bounds and their effective values."},
        assumptions=array_schema(TEXT),
        external_contracts=array_schema(TEXT),
        source_mapping=array_schema(object_schema(path=WORK_PATH, locator=TEXT, explanation=TEXT)),
        tool=dict(object_schema(
            applicability=enum_schema("applicable", "unsupported", "undetermined"),
            status=enum_schema("not_run", "failed", "incomplete", "completed"),
            rationale=TEXT,
        ), description="The verification tool or method that the conclusion relies on: whether it applies to the "
                       "contract, how far it ran, and what it contributed. Name it in the rationale."),
        commands=dict(array_schema(object_schema(
            argv=array_schema({"type": "string"}, nonempty=True),
            cwd=WORK_CWD,
            role=enum_schema("verifier", "build", "support"),
            exit_code={"type": ["integer", "null"]},
            outcome=TEXT,
            logs=array_schema(WORK_PATH),
        )), description="Commands that were run, with their saved output under /work."),
        evidence=array_schema(object_schema(
            kind=enum_schema("counterexample", "static_argument", "search_coverage", "tool_diagnostic", "observation"),
            summary=TEXT,
            artifacts=array_schema(WORK_PATH),
        )),
        artifacts=array_schema(object_schema(
            path=WORK_PATH,
            kind=enum_schema("model", "harness", "log", "proof", "trace", "other"),
        )),
        limitations=array_schema(TEXT),
    ),
}


def schema_bytes():
    return (json.dumps(RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def schema_sha256():
    return hashlib.sha256(schema_bytes()).hexdigest()


def validate_submission(data):
    """Return the decoded submission or raise a schema-only diagnostic."""
    try:
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        fields = json.loads(data, parse_constant=reject_constant, parse_float=finite_float,
                            object_pairs_hook=unique_object)
        json.dumps(fields, ensure_ascii=False).encode("utf-8")
    except SubmissionFormatError:
        raise
    except json.JSONDecodeError as error:
        raise SubmissionFormatError(f"Invalid JSON at line {error.lineno}, column {error.colno}. {error.msg}.") from error
    except UnicodeError as error:
        raise SubmissionFormatError("The submission must contain valid UTF-8 text.") from error
    except RecursionError as error:
        raise SubmissionFormatError("The JSON is nested too deeply.") from error
    except ValueError as error:
        raise SubmissionFormatError("A JSON value could not be decoded.") from error
    errors = list(validation_errors(fields, RESULT_SCHEMA, "$"))
    if errors:
        raise SubmissionFormatError("\n".join(errors).replace("a canonical trial-relative path",
                                                               "a relative path under /work"))
    return fields


def referenced_paths(payload):
    """The distinct workspace files a validated submission points at."""
    paths = [item["path"] for item in payload["artifacts"]]
    paths += [item["path"] for item in payload["source_mapping"]]
    for command in payload["commands"]:
        paths.extend(command["logs"])
    for evidence in payload["evidence"]:
        paths.extend(evidence["artifacts"])
    return tuple(dict.fromkeys(paths))


def read_contained(root, relative, limit):
    """Read a regular file under root without following any link; returns (bytes, None) or (None, reason)."""
    parts = PurePosixPath(relative).parts
    if not parts or any(part in ("", ".", "..") for part in parts) or PurePosixPath(relative).is_absolute():
        return None, "invalid_path"
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in parts[:-1]:
            try:
                child = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            except OSError as error:
                return None, "missing" if error.errno == errno.ENOENT else (
                    "link_or_not_directory" if error.errno in (errno.ELOOP, errno.ENOTDIR) else "unreadable")
            os.close(directory)
            directory = child
        try:
            descriptor = os.open(parts[-1], flags | os.O_NONBLOCK, dir_fd=directory)
        except OSError as error:
            return None, "missing" if error.errno == errno.ENOENT else (
                "link" if error.errno == errno.ELOOP else "unreadable")
        with os.fdopen(descriptor, "rb") as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode):
                return None, "not_regular_file"
            if info.st_size > limit:
                return None, "too_large"
            data = source.read(limit + 1)
            if len(data) > limit:
                return None, "too_large"
            return data, None
    finally:
        os.close(directory)


class SubmitService:
    """The host end of `submit`: one connection is one submission attempt.

    records: the run directory's submissions/ folder; submissions.jsonl lists every attempt, each accepted
    submission keeps its text (submission-NNNN.json) and the referenced files as they were then
    (submission-NNNN-files/). The latest accepted attempt is the trial's submission."""

    def __init__(self, socket_directory, workspace, records, *, on_event=None):
        self.socket_directory = Path(socket_directory)
        self.workspace = Path(workspace)
        self.records = Path(records)
        self.on_event = on_event or (lambda kind, **fields: None)
        self.sequence = 0
        self.accepted = 0
        self.lock = threading.Lock()
        self.server = None
        self.thread = None
        self.closing = False

    @property
    def socket_path(self):
        return self.socket_directory / SOCKET_NAME

    def start(self):
        self.records.mkdir(parents=True, exist_ok=True)
        (self.records / "submissions.jsonl").touch(exist_ok=True)
        self.socket_directory.mkdir(parents=True, exist_ok=True)
        self.socket_directory.chmod(0o755)
        with suppress(FileNotFoundError):
            self.socket_path.unlink()
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(str(self.socket_path))
        self.socket_path.chmod(0o666)
        self.server.listen(8)
        self.server.settimeout(0.5)
        self.thread = threading.Thread(target=self.serve, name="submit-service", daemon=True)
        self.thread.start()
        return self

    def stop(self):
        self.closing = True
        if self.thread is not None:
            self.thread.join(timeout=10)
        if self.server is not None:
            self.server.close()
        with suppress(FileNotFoundError):
            self.socket_path.unlink()

    def serve(self):
        while not self.closing:
            try:
                connection, _ = self.server.accept()
            except TimeoutError:
                continue
            except OSError:
                if self.closing:
                    return
                time.sleep(0.1)
                continue
            threading.Thread(target=self.handle, args=(connection,), daemon=True).start()

    def handle(self, connection):
        with connection:
            connection.settimeout(60)
            peer = None
            with suppress(OSError):
                raw = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
                pid, uid, gid = (int.from_bytes(raw[i:i + 4], "little") for i in (0, 4, 8))
                peer = {"pid": pid, "uid": uid, "gid": gid}
            data = b""
            try:
                while len(data) <= 8 * MAX_TEXT_BYTES + 1024:
                    chunk = connection.recv(65536)
                    if not chunk:
                        break
                    data += chunk
                request = json.loads(data.decode("utf-8")) if len(data) <= 8 * MAX_TEXT_BYTES + 1024 else None
                text = request.get("text") if isinstance(request, dict) else None
                if not isinstance(text, str):
                    reply = {"status": "rejected", "message": "The submit service received no submission text."}
                else:
                    reply = self.submit(text, peer)
            except (OSError, ValueError, UnicodeError):
                reply = {"status": "rejected", "message": "The submit service could not read the request."}
            with suppress(OSError):
                connection.sendall(json.dumps(reply).encode() + b"\n")

    def submit(self, text, peer=None):
        with self.lock:
            self.sequence += 1
            attempt = {"attempt": self.sequence, "received_at_utc": utc_now(), "peer": peer,
                       "text_sha256": hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest(),
                       "text_bytes": len(text.encode("utf-8", "surrogatepass"))}
            try:
                if attempt["text_bytes"] > MAX_TEXT_BYTES:
                    raise SubmissionFormatError(f"Submit at most {MAX_TEXT_BYTES} bytes of UTF-8 JSON.")
                payload = validate_submission(text)
            except SubmissionFormatError as error:
                attempt.update(status="rejected", format_error=str(error)[:4000])
                self.append(attempt)
                self.on_event("submission_rejected", attempt=self.sequence)
                return {"status": "rejected", "accepted": False, "message": "Submission rejected; the current submission stays in "
                                                         "place.\n" + str(error)}
            self.accepted += 1
            stem = f"submission-{self.accepted:04d}"
            (self.records / f"{stem}.json").write_text(text, encoding="utf-8")
            files, total, problems = {}, 0, []
            target = self.records / f"{stem}-files"
            for relative in referenced_paths(payload)[:MAX_FILES]:
                data, reason = read_contained(self.workspace, relative, min(MAX_FILE_BYTES, MAX_TOTAL_BYTES - total))
                if data is None:
                    files[relative] = {"status": reason}
                    problems.append(f"{relative} ({reason.replace('_', ' ')})")
                    continue
                total += len(data)
                destination = target / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
                files[relative] = {"status": "saved", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
            if len(referenced_paths(payload)) > MAX_FILES:
                problems.append(f"only the first {MAX_FILES} referenced files were saved")
            attempt.update(status="accepted", accepted=self.accepted, record=f"{stem}.json", conclusion=payload["conclusion"],
                           files=files)
            self.append(attempt)
            self.on_event("submission_accepted", attempt=self.sequence, accepted=self.accepted,
                          conclusion=payload["conclusion"])
            message = (f"Submission accepted (number {self.accepted}); it replaces any earlier submission. "
                       f"Conclusion: {payload['conclusion']}. Referenced files saved: "
                       f"{sum(1 for item in files.values() if item['status'] == 'saved')}.")
            if problems:
                message += "\nNot saved: " + "; ".join(problems) + "."
            return {"status": "accepted", "accepted": True, "message": message}

    def append(self, attempt):
        with (self.records / "submissions.jsonl").open("a", encoding="utf-8") as journal:
            journal.write(json.dumps(attempt, ensure_ascii=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())


def attempts(records):
    path = Path(records) / "submissions.jsonl"
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        with suppress(ValueError):
            rows.append(json.loads(line))
    return rows


def accepted_submission(run_directory, workspace_export=None):
    """The trial's submission: the latest accepted attempt, validated again from its saved copy.

    workspace_export, when given, is the workspace as exported at the end; each referenced file is then also
    compared with its state at the end of the trial."""
    records = Path(run_directory) / "submissions"
    rows = attempts(records)
    accepted = [row for row in rows if row.get("status") == "accepted"]
    summary = {"attempts": len(rows), "accepted_attempts": len(accepted),
               "rejected_attempts": sum(1 for row in rows if row.get("status") == "rejected")}
    if not accepted:
        return summary | {"status": "not_submitted"}
    last = accepted[-1]
    try:
        payload = validate_submission((records / last["record"]).read_bytes())
    except (OSError, SubmissionFormatError) as error:
        return summary | {"status": "damaged", "record": last.get("record"), "error": str(error)[:300]}
    files = []
    for relative, item in sorted(last["files"].items()):
        row = {"path": relative, **item}
        if item.get("status") == "saved":
            copy_path = records / f"{Path(last['record']).stem}-files" / relative
            row["saved_copy_intact"] = (copy_path.is_file() and not copy_path.is_symlink() and
                                        hashlib.sha256(copy_path.read_bytes()).hexdigest() == item["sha256"])
            if workspace_export is not None:
                data, reason = read_contained(workspace_export, relative, MAX_FILE_BYTES)
                row["at_end"] = reason or ("unchanged" if hashlib.sha256(data).hexdigest() == item["sha256"]
                                           else "changed_after_submission")
        files.append(row)
    return summary | {"status": "received", "record": f"submissions/{last['record']}", "accepted_number": last["accepted"],
                      "received_at_utc": last["received_at_utc"], "conclusion": payload["conclusion"],
                      "tool": payload["tool"], "referenced_files": files}


__all__ = ["CONCLUSIONS", "CONTAINER_SOCKET_DIRECTORY", "RESULT_SCHEMA", "SCHEMA_VERSION", "SubmitService",
           "accepted_submission", "attempts", "read_contained", "referenced_paths", "schema_bytes", "schema_sha256",
           "validate_submission"]
