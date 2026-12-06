"""Report submission format errors using the distributed result schema."""

import json

from .p3_inputs import RESULT_SCHEMA


class SubmissionFormatError(ValueError):
    """A diagnostic that can be returned to the submitting trial."""


def reject_constant(value):
    raise SubmissionFormatError(f"{value} is not a valid JSON number.")


def nonblank_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_submission(data, phase):
    schema = RESULT_SCHEMA[phase]
    try:
        fields = json.loads(data, parse_constant=reject_constant)
    except json.JSONDecodeError as error:
        raise SubmissionFormatError(
            f"Invalid JSON at line {error.lineno}, column {error.colno}. {error.msg}."
        ) from error
    except RecursionError as error:
        raise SubmissionFormatError("The JSON is nested too deeply.") from error
    if isinstance(fields, dict) and fields.keys() == {phase}:
        fields = fields[phase]
    if not isinstance(fields, dict):
        raise SubmissionFormatError(f"Expected a JSON object with the {phase} fields in result-schema.json.")

    checks = {
        "model_asset_id": (lambda value: value is None or nonblank_text(value), "a nonempty string or null"),
        "summary": (nonblank_text, "a nonempty string"),
        "property": (nonblank_text, "a nonempty string"),
        "bounds": (lambda value: isinstance(value, dict), "a JSON object"),
        "assumptions": (lambda value: isinstance(value, list), "a JSON array"),
        "evidence": (lambda value: isinstance(value, (str, list)), "a string or an array"),
        "limitations": (lambda value: isinstance(value, str), "a string"),
    }
    errors = []
    for key, description in schema.items():
        if key not in fields:
            errors.append(f"Missing required field `{key}`.")
        elif key in ("conclusion", "evidence_kind"):
            if fields[key] not in description.split(" | "):
                errors.append(f"Field `{key}` must be one of {description}.")
        else:
            check, expected = checks[key]
            if not check(fields[key]):
                errors.append(f"Field `{key}` must be {expected}.")
    if errors:
        raise SubmissionFormatError("\n".join(errors))
