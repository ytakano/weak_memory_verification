"""The restart-02 test submission: the training format with a fourth conclusion, contract_dependent.

The training schema (restart_01_submission) stays unchanged because the training registration pins its
bytes. Validation reuses its checker; only the schema differs.
"""

import copy
import json

from .restart_01_submission import (
    RESULT_SCHEMA as TRAINING_SCHEMA, enum_schema, finite_float, reject_constant, unique_object, validation_errors,
)
from .submission_feedback import SubmissionFormatError


CONCLUSIONS = ("holds_within_bound", "violation_within_bound", "contract_dependent", "undetermined")
SCHEMA_VERSION = 2
RESULT_SCHEMA = copy.deepcopy(TRAINING_SCHEMA)
RESULT_SCHEMA["title"] = "restart-02 test trial submission"
RESULT_SCHEMA["properties"]["schema_version"] = {"type": "integer", "const": SCHEMA_VERSION}
RESULT_SCHEMA["properties"]["conclusion"] = enum_schema(*CONCLUSIONS)
# In the test the agent chooses among several tools, so the role names a verifier, not an assignment.
RESULT_SCHEMA["properties"]["commands"]["items"]["properties"]["role"] = enum_schema("verifier", "build", "support")


def schema_bytes():
    return (json.dumps(RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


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
