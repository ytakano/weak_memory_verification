"""One submission format for restart-01 diagnostics, recovery, and review."""

import json
import math
import re

from .submission_feedback import SubmissionFormatError


def object_schema(**properties):
    return {
        "type": "object",
        "required": list(properties),
        "additionalProperties": False,
        "properties": properties,
    }


def array_schema(items, *, nonempty=False):
    schema = {"type": "array", "items": items}
    if nonempty:
        schema["minItems"] = 1
    return schema


def enum_schema(*values):
    return {"type": "string", "enum": list(values)}


TEXT = {"type": "string", "pattern": r"\S"}
PATH_COMPONENT = r"(?!\.{1,2}(?:/|$))[^/\\\x00-\x1f\x7f]+"
PATH_PATTERN = rf"{PATH_COMPONENT}(?:/{PATH_COMPONENT})*"
PATH = {"type": "string", "pattern": rf"^{PATH_PATTERN}(?![\s\S])"}
CWD = {"type": "string", "pattern": rf"^(?:\.|{PATH_PATTERN})(?![\s\S])"}
RESULT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "restart-01 trial submission",
    **object_schema(
        schema_version={"type": "integer", "const": 1},
        conclusion=enum_schema("holds_within_bound", "violation_within_bound", "undetermined"),
        summary=TEXT,
        property=TEXT,
        memory_model=TEXT,
        initial_state=TEXT,
        bounds={"type": "object", "description": "Reported finite bounds and their effective values."},
        assumptions=array_schema(TEXT),
        external_contracts=array_schema(TEXT),
        source_mapping=array_schema(object_schema(path=PATH, locator=TEXT, explanation=TEXT)),
        tool=object_schema(
            applicability=enum_schema("applicable", "unsupported", "undetermined"),
            status=enum_schema("not_run", "failed", "incomplete", "completed"),
            rationale=TEXT,
        ),
        commands=array_schema(object_schema(
            argv=array_schema({"type": "string"}, nonempty=True),
            cwd=CWD,
            role=enum_schema("assigned_tool", "build", "support"),
            exit_code={"type": ["integer", "null"]},
            outcome=TEXT,
            logs=array_schema(PATH),
        )),
        evidence=array_schema(object_schema(
            kind=enum_schema("counterexample", "static_argument", "search_coverage", "tool_diagnostic", "observation"),
            summary=TEXT,
            artifacts=array_schema(PATH),
        )),
        artifacts=array_schema(object_schema(
            path=PATH,
            kind=enum_schema("model", "harness", "log", "proof", "trace", "other"),
        )),
        limitations=array_schema(TEXT),
    ),
}


def schema_bytes():
    return (json.dumps(RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def reject_constant(value):
    raise SubmissionFormatError(f"{value} is not a valid JSON number.")


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise SubmissionFormatError("JSON numbers must be finite.")
    return number


def unique_object(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise SubmissionFormatError(f"Duplicate field {key!r}.")
        fields[key] = value
    return fields


JSON_TYPE = {"object": dict, "array": list, "string": str, "integer": int, "null": type(None)}


def validation_errors(value, schema, location):
    declared_types = schema["type"]
    types = [declared_types] if isinstance(declared_types, str) else declared_types
    if not any(type(value) is JSON_TYPE[kind] for kind in types):
        yield f"{location} must be {' or '.join(types)}."
        return

    if "const" in schema and value != schema["const"]:
        yield f"{location} must be {schema['const']!r}."
    if "enum" in schema and value not in schema["enum"]:
        yield f"{location} must be one of {', '.join(schema['enum'])}."
    if "pattern" in schema and not re.search(schema["pattern"], value):
        expectation = "nonblank text" if schema == TEXT else "a canonical trial-relative path"
        yield f"{location} must be {expectation}."
    minimum_items = schema.get("minItems")
    if minimum_items is not None and len(value) < minimum_items:
        yield f"{location} must contain at least {minimum_items} item."

    if "properties" in schema:
        properties = schema["properties"]
        for key in schema["required"]:
            if key not in value:
                yield f"{location}.{key} is required."
            else:
                yield from validation_errors(value[key], properties[key], f"{location}.{key}")
        for key in sorted(value.keys() - properties.keys()):
            yield f"{location} contains an unexpected field {key!r}."
    if "items" in schema:
        for index, item in enumerate(value):
            yield from validation_errors(item, schema["items"], f"{location}[{index}]")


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
        raise SubmissionFormatError(
            f"Invalid JSON at line {error.lineno}, column {error.colno}. {error.msg}."
        ) from error
    except UnicodeError as error:
        raise SubmissionFormatError("The submission must contain valid UTF-8 text.") from error
    except RecursionError as error:
        raise SubmissionFormatError("The JSON is nested too deeply.") from error
    except ValueError as error:
        raise SubmissionFormatError("A JSON value could not be decoded.") from error

    errors = list(validation_errors(fields, RESULT_SCHEMA, "$"))
    if errors:
        raise SubmissionFormatError("\n".join(errors))
    return fields


def referenced_artifact_paths(payload):
    """Return the distinct artifact, tool log, and evidence paths in a validated submission."""
    paths = [item["path"] for item in payload["artifacts"]]
    for command in payload["commands"]:
        paths.extend(command["logs"])
    for evidence in payload["evidence"]:
        paths.extend(evidence["artifacts"])
    return tuple(dict.fromkeys(paths))
