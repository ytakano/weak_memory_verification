"""Validate the registered public inputs for P3-rerun-01 and stage one allocation."""

from collections import Counter
import json
from pathlib import Path
import re

from . import p3_inputs
from .p2_inputs import DIAGNOSTIC_TOOLS, METHODS, REPO


GENERATION = "P3-rerun-01"
REGISTRATION = REPO / "protocol/p3/rerun-01/preregistration.json"
ALLOWLIST = "runs/p3-rerun-01/operator/distribution/allowlist.json"
AMENDMENT = "protocol/p3/main-stopping-amendment-03.json"
SKILL_ROOT = Path("skills/evaluated/p3-rerun-01")
FIXED_REFERENCES = (
    "adjudication/p3/README.md",
    "analysis/pilot-design/evaluation-b.csv",
    "analysis/pilot-design/precision.cpp",
    "analysis/pilot-design/precision.csv",
    "analysis/pilot-design/sessions.csv",
    "plan.md",
    "protocol/p1-public-design/manifest.json",
    "protocol/p1-series/distribution.md",
    "protocol/p3/analysis-settings.json",
    AMENDMENT,
    "protocol/p3/preregistration.json",
    "protocol/p3/rerun-01.md",
    "protocol/pilot-design/proposal.md",
    "runner/p3_inputs.py",
)


def allowlist_for(public, public_sha):
    return {
        "schema_version": 1,
        "generation": GENERATION,
        "public_inputs_sha256": public_sha,
        "case_files": public["stages"],
        "common_references": public["fixed_references"],
        "calibration_files": public["calibration_files"],
        "methods": {
            method: {
                "references": p3_inputs.METHOD_REFERENCES.get(method, []),
                "verifier_operations": list(DIAGNOSTIC_TOOLS.get(method, ())),
            }
            for method in METHODS
        },
        "destinations": {
            "current_snapshot": "case.md",
            "different_baseline_in_analysis": "baseline.md",
            "fixed_references_and_calibration": "preserve repository-relative path",
            "derived_pdf_text": [
                {"source": entry["path"], "source_sha256": entry["sha256"],
                 "path": f"{entry['path']}.txt", "conversion": ["pdftotext", "-layout", "-", "-"]}
                for entry in public["fixed_references"] if entry["path"].endswith(".pdf")
            ],
            "result_schema": {
                "path": "result-schema.json",
                "sha256": p3_inputs.digest((
                    json.dumps(p3_inputs.RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n"
                ).encode()),
            },
            "preparation_assets": "preparation/<approved asset basename>",
            "skill": "skill/SKILL.md",
        },
        "preparation": {
            "phases": ["analysis"],
            "matching_fields": ["generation", "stage", "method", "skill_condition", "component", "replicate"],
            "parent_key": "preparation_assignment_id",
            "requires": ["terminal parent run", "independent reuse approval", "matching file digest"],
            "missing": "retain the allocated analysis with no missing assets staged and record the parent and reason",
        },
        "skill": {
            "S0": {"distribute": False},
            "S1": {"distribute": True, "skill_root": SKILL_ROOT.as_posix(),
                   "source_layout": "<release version>/<assigned method>/SKILL.md",
                   "requires": ["approved version for the assigned method", "matching file and reference digests"],
                   "first_operation": "read_skill", "retain_condition_on_read_failure": True},
        },
    }


def _load_pinned(entry, expected_path):
    if entry["path"] != expected_path:
        raise ValueError(f"unexpected registered path for {expected_path}")
    data = p3_inputs.pinned_bytes(entry, Path(expected_path).parent)
    return json.loads(data)


def load_registered(stage, registration_path=REGISTRATION):
    """Return the registration, public inputs, unchanged allocation, and binding digests."""
    split, skill = p3_inputs.STAGES[stage]
    registration, registration_sha = p3_inputs.load(Path(registration_path))
    if (registration["schema_version"], registration["protocol_version"], registration["generation"]) != (
            1, "1.7", GENERATION):
        raise ValueError("invalid P3 rerun registration identity")

    fixed = registration["fixed"]
    if set(fixed) != set(FIXED_REFERENCES):
        raise ValueError("unexpected registered protocol references")
    for path, checksum in fixed.items():
        p3_inputs.pinned_bytes({"path": path, "sha256": checksum}, Path(path).parent)

    public_entry = registration["public_inputs"]
    public = _load_pinned(public_entry, "protocol/p3/public-inputs.json")
    allowlist_entry = registration["allowlist"]
    allowlist = _load_pinned(allowlist_entry, ALLOWLIST)
    if allowlist != allowlist_for(public, public_entry["sha256"]):
        raise ValueError("registered allowlist differs from public staging rules")

    original_path = "protocol/p3/preregistration.json"
    original = _load_pinned({"path": original_path, "sha256": fixed[original_path]}, original_path)
    allocation = registration["allocation"][stage]
    assignment_entry = allocation["manifest"]
    if (assignment_entry != original["allocation"][stage]["manifest"]
            or public_entry["sha256"] != original["fixed"][public_entry["path"]]):
        raise ValueError("registered distribution or assignment digest differs from the original allocation")
    pilot = _load_pinned(assignment_entry, f"protocol/p3/{stage}-assignments.json")
    if (pilot != p3_inputs.allocation(public, public_entry["sha256"], stage)
            or allocation["split"] != split or allocation["skill_condition"] != skill
            or Counter(row["phase"] for row in pilot["assignments"]) != allocation["phase_counts"]):
        raise ValueError("registered assignment IDs, order, or phase counts differ")

    amendment = _load_pinned({"path": AMENDMENT, "sha256": fixed[AMENDMENT]}, AMENDMENT)
    settings = registration["effective_settings"]
    if (settings["phases"] != {phase: amendment["phases"][phase] for phase in ("preparation", "analysis")}
            or settings["schedule"]["concurrency"] != amendment["schedule"]["concurrency"]
            or settings["schedule"]["quota_minimum_remaining_percent"]
            != pilot["quota_minimum_remaining_percent"]):
        raise ValueError("registered effective limits differ from stopping amendment 03 or the allocation")
    return registration, public, pilot, {
        "preregistration_sha256": registration_sha,
        "public_inputs_sha256": public_entry["sha256"],
        "assignment_sha256": assignment_entry["sha256"],
        "allowlist_sha256": allowlist_entry["sha256"],
    }


def stage(public, assignment, destination, skill_manifest, asset_files):
    """Stage one registered allocation with approved preparation bytes and skill metadata."""
    _, registered_public, pilot, pins = load_registered(assignment["stage"])
    if public != registered_public or assignment not in pilot["assignments"]:
        raise ValueError("public inputs or assignment differ from the registered allocation")
    if assignment["phase"] != "analysis" and asset_files:
        raise ValueError("preparation assets may only be distributed to an analysis allocation")
    for name, data in asset_files.items():
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
                or name in (".", "..") or not isinstance(data, bytes)):
            raise ValueError("invalid preparation asset basename or bytes")
    if assignment["skill_condition"] == "S0":
        if skill_manifest is not None:
            raise ValueError("S0 excludes the skill manifest")
    else:
        if skill_manifest is None:
            raise ValueError("S1 requires an approved skill manifest")
        method = assignment["method"]
        version = skill_manifest.get("version")
        if (skill_manifest.get("generation") != GENERATION or not isinstance(version, str)
                or not re.fullmatch(r"v[1-9][0-9]*", version)):
            raise ValueError("S1 skill manifest must identify a release from P3-rerun-01")
        entry = skill_manifest["methods"][method]
        path = SKILL_ROOT / version / method / "SKILL.md"
        if entry["path"] != path.as_posix() or entry["version"] != version:
            raise ValueError("S1 skill path and version must match the assigned method and release")
        references = public["fixed_references"] + p3_inputs.METHOD_REFERENCES.get(method, [])
        if any(reference not in references for reference in entry.get("references", [])):
            raise ValueError("S1 skill references must match the assigned method's fixed materials")
        p3_inputs.pinned_bytes(entry, SKILL_ROOT)

    distribution = p3_inputs.stage(public, assignment, destination, skill_manifest, asset_files)
    return {**distribution, "generation": GENERATION, "assignment_id": assignment["assignment_id"], **pins}
