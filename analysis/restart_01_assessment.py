"""Verify restart-01 assessment inputs against the archived Git snapshot."""

import argparse
from datetime import UTC, datetime
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import subprocess

from runner.restart_01_submission import RESULT_SCHEMA, schema_bytes


ROOT = Path(__file__).resolve().parents[1]
FREEZE = "adjudication/restart-01/pre-evaluation-freeze.json"
RUBRIC = "adjudication/restart-01/training-rubric.md"
ASSESSMENT_RECEIPT = "adjudication/restart-01/training-assessment-preflight.json"
SNAPSHOT_FILES = {
    "protocol/restart-01/cases.md",
    "adjudication/restart-01/reference-review.md",
    "protocol/restart-01/targets.md",
    "protocol/restart-01/families-and-split.md",
    "protocol/restart-01/family-review.md",
    "protocol/restart-01/case-authoring-os.md",
    "protocol/restart-01/case-authoring-ex.md",
    "protocol/restart-01/source-review-os.md",
    "protocol/restart-01/source-review-ex.md",
}
SNAPSHOT_TREES = {
    "benchmark/public/restart-01",
    "benchmark/sealed/restart-01",
    "adjudication/restart-01/reference-cases",
    "adjudication/restart-01/wcq-recheck",
}


def git_bytes(root, *args):
    result = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args],
                            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
                            capture_output=True, check=False)
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"Git snapshot could not be checked. {message}")
    return result.stdout


def checked_path(root, relative):
    path = Path(relative)
    if path.is_absolute() or not path.parts or ".." in path.parts or path.as_posix() != relative:
        raise ValueError(f"Unsafe inventory path {relative!r}.")
    full = root / path
    if full.resolve() != full:
        raise ValueError(f"Indirect inventory path {relative!r}.")
    return full


def archived_ref(root, commit, path):
    payload = git_bytes(root, "cat-file", "blob", f"{commit}:{path}")
    return {"path": path, "sha256": sha256(payload).hexdigest()}


def archived_models(root, commit, case_directory):
    paths = git_bytes(root, "ls-tree", "-r", "--name-only", commit, "--", case_directory).decode("utf-8")
    models = [archived_ref(root, commit, path) for path in paths.splitlines()
              if Path(path).name in {"model.json", "model.md", "model.py"}]
    if not models:
        raise ValueError(f"No frozen reference model in {case_directory}.")
    return models


def delivered_source_rows(source, records):
    entries = list(source.rglob("*"))
    if any(item.is_symlink() for item in entries):
        raise ValueError(f"Indirect source path in {source.name}.")
    regular = sorted(item.relative_to(source).as_posix() for item in entries if item.is_file())
    if not regular or [row["path"] for row in records] != regular:
        raise ValueError(f"Delivered source inventory differs for {source.parent.name}.")
    for row in records:
        item = checked_path(source, row["path"])
        data = item.read_bytes()
        git_blob = sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
        if (row["sha256"] != sha256(data).hexdigest() or row["bytes"] != len(data)
                or row["git_blob"] != git_blob or row["executable"] != bool(item.stat().st_mode & 0o111)):
            raise ValueError(f"Delivered source file metadata differs for {source.parent.name}/{row['path']}.")
    canonical = json.dumps(records, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


def verify_training_distribution(root, commit, targets, manifest_path):
    """Bind the exact seven source packages to their archived training references."""
    manifest_path = checked_path(root, manifest_path)
    raw = manifest_path.read_bytes()
    distribution = json.loads(raw)
    entries = distribution["entries"]
    if (distribution["generation"] != "restart-01" or distribution["reference_commit"] != commit
            or [entry["target_id"] for entry in entries] != targets):
        raise ValueError("Distribution does not bind the complete frozen training split and commit.")
    cases = git_bytes(root, "cat-file", "blob", f"{commit}:protocol/restart-01/cases.md").decode("utf-8")
    source_review = {
        group: git_bytes(root, "cat-file", "blob", f"{commit}:protocol/restart-01/source-review-{group}.md").decode("utf-8")
        for group in ("os", "ex")
    }
    checked = []
    folder = manifest_path.parent
    for entry in entries:
        target = entry["target_id"]
        label = [line for line in cases.splitlines() if line.startswith(f"| {target} |") and "/commit/" in line]
        if len(label) != 1:
            raise ValueError(f"Expected exactly one archived case record for {target}.")
        archived_case_id = re.search(r"R01-[0-9a-f]{12}\b", label[0]).group()
        commits = re.findall(r"/commit/([0-9a-f]{40})\)", label[0])
        components = entry["components"]
        if (entry["status"] != "ready" or entry["variant"] != "unchanged" or entry["neutral_id"] != archived_case_id
                or entry["source_path"] != f"{archived_case_id}/source"
                or entry["contract_path"] != f"{archived_case_id}/contract.md"
                or [component["commit"] for component in components] != commits or not commits):
            raise ValueError(f"Wrong immutable training case or source lineage for {target}.")

        source = checked_path(folder, entry["source_path"])
        source_digest = delivered_source_rows(source, entry["files"])
        contract_digest = sha256(checked_path(folder, entry["contract_path"]).read_bytes()).hexdigest()
        if source_digest != entry["source_sha256"] or contract_digest != entry["contract_sha256"]:
            raise ValueError(f"Delivered source or contract digest differs for {target}.")

        archived_anchors = 0
        for component in components:
            comparison = source_review[target[:2].lower()].splitlines()
            component_anchors = 0
            for path, digest in component["review_anchor_sha256"].items():
                file = checked_path(source, f"{component['name']}/{path}")
                if sha256(file.read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Source-review anchor differs for {target}/{path}.")
                if any(f"`{path}`" in line and f"`{digest}`" in line for line in comparison):
                    component_anchors += 1
            if not component_anchors:
                raise ValueError(f"No archived source-review anchor was confirmed for {target}/{component['name']}.")
            archived_anchors += component_anchors

        case_directory = f"benchmark/public/restart-01/{archived_case_id}"
        checked.append({
            "target_id": target, "case_id": archived_case_id, "source_commits": commits,
            "configuration": entry["configuration"], "source_sha256": source_digest, "contract_sha256": contract_digest,
            "checked_source_file_count": len(entry["files"]), "archived_source_anchor_count": archived_anchors,
            "archived_contract": archived_ref(root, commit, f"{case_directory}/contract.md"),
            "archived_models": archived_models(root, commit, case_directory),
            "archived_evidence": archived_ref(root, commit,
                f"adjudication/restart-01/reference-cases/{archived_case_id}/evidence.md"),
        })
    return {"path": manifest_path.relative_to(root).as_posix(), "sha256": sha256(raw).hexdigest(), "cases": checked}


def create_preflight_receipt(root=ROOT, *, expected_freeze_sha256=None, training_distribution=None):
    """Bind the archive and current rubric/schema without reading trial records."""
    root = Path(root).resolve(strict=True)
    freeze_bytes = (root / FREEZE).read_bytes()
    freeze_digest = sha256(freeze_bytes).hexdigest()
    if expected_freeze_sha256 is not None and freeze_digest != expected_freeze_sha256:
        raise ValueError("Reference freeze receipt SHA-256 differs from the registered digest.")
    manifest = json.loads(freeze_bytes)
    if (manifest["generation"], manifest["stage"], manifest["status"]) != ("restart-01", "pre_evaluation", "frozen"):
        raise ValueError("Invalid restart-01 reference freeze identity.")
    commit = manifest["snapshot_commit"]
    if not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None:
        raise ValueError("The reference freeze must identify a full Git commit.")
    if git_bytes(root, "rev-parse", "--verify", f"{commit}^{{commit}}").decode("ascii").strip() != commit:
        raise ValueError("Reference freeze commit differs from the archived commit object.")

    files = manifest["snapshot_files_sha256"]
    trees = manifest["snapshot_git_trees"]
    if set(files) != SNAPSHOT_FILES or set(trees) != SNAPSHOT_TREES:
        raise ValueError("The reference freeze must cover the complete file and tree inventories.")
    for path, expected in files.items():
        data = git_bytes(root, "cat-file", "blob", f"{commit}:{path}")
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Archived file SHA-256 mismatch for {path}.")
    for path, expected in trees.items():
        item = git_bytes(root, "rev-parse", "--verify", f"{commit}:{path}").decode("ascii").strip()
        if item != expected or git_bytes(root, "cat-file", "-t", item) != b"tree\n":
            raise ValueError(f"Archived Git tree mismatch for {path}.")

    receipt = {
        "schema_version": 1,
        "generation": "restart-01",
        "receipt_kind": "reference_freeze_and_assessment_inputs",
        "reference_freeze": {"path": FREEZE, "sha256": freeze_digest, "snapshot_commit": commit,
                             "checked_file_count": len(files), "checked_tree_count": len(trees)},
        "rubric": {"path": RUBRIC, "sha256": sha256((root / RUBRIC).read_bytes()).hexdigest()},
        "submission_schema": {"trial_path": "submission-schema.json", "sha256": sha256(schema_bytes()).hexdigest()},
    }
    if training_distribution is not None:
        receipt["distribution"] = verify_training_distribution(
            root, commit, manifest["targets_by_split"]["training"], training_distribution,
        )
    return receipt


CONCLUSIONS = frozenset(RESULT_SCHEMA["properties"]["conclusion"]["enum"])
SUBMISSION_STATES = {"valid", "invalid", "missing", "unverified"}
SOURCE_MAPPING_STATES = {"matched", "partial", "unverified"}
COVERAGE_STATES = {"full_contract", "partial", "unestablished"}
REFERENCE_STATES = {"agrees", "disagrees", "pending", "unavailable"}
TERMINAL_SUBMISSION_STATES = {
    "received": "valid", "invalid": "invalid", "not_submitted": "missing",
    "retracted": "missing", "damaged": "unverified",
}
METRIC_FIELDS = {
    "peak_memory_bytes", "trial_cpu_seconds", "elapsed_seconds", "observed_input_tokens",
    "observed_output_tokens", "provider_total_tokens", "effective_memory_limit_bytes",
    "sample_coverage", "elapsed_coverage", "provider_total_missing_reason",
}
TOOL_FIELDS = RESULT_SCHEMA["properties"]["tool"]["properties"]
TOOL_APPLICABILITY = set(TOOL_FIELDS["applicability"]["enum"])
TOOL_STATUS = {*TOOL_FIELDS["status"]["enum"], "unverified"}
TOOL_CONTRIBUTION = {"supporting", "diagnostic_only", "none", "unverified"}


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def read_pinned_ref(root, reference):
    data = checked_path(root, reference["path"]).read_bytes()
    if sha256(data).hexdigest() != reference["sha256"]:
        raise ValueError(f"Assessment file SHA-256 differs for {reference['path']}.")
    return data


def evidence_inventory(root, directory, assignment, originals, delivery, expected_assessment_preflight_sha256):
    """Allow exact pinned files from the run or the registered training input."""
    permitted = {(directory / name).as_posix(): digest for name, digest in originals.items()}
    case_id = assignment["case_id"]
    if delivery["case_id"] != case_id or any(
        delivery[key] != assignment[key] for key in ("source_sha256", "contract_sha256")
    ):
        raise ValueError("The input receipt does not name this assignment's source and contract.")
    distribution = directory.parent.parent / "distribution" / case_id
    for item in delivery["files"]:
        name = item["path"]
        if name == "contract.md" or name.startswith("source/"):
            permitted[(distribution / name).as_posix()] = item["sha256"]
        elif name.startswith("docs/"):
            permitted[f"references/preflight/{name.removeprefix('docs/')}"] = item["sha256"]

    correspondence = None
    if expected_assessment_preflight_sha256 is not None:
        receipt = json.loads(read_pinned_ref(root, {"path": ASSESSMENT_RECEIPT,
                                                   "sha256": expected_assessment_preflight_sha256}))
        cases = [case for case in receipt["distribution"]["cases"] if case["case_id"] == case_id]
        if len(cases) != 1 or any(cases[0][key] != assignment[key] for key in ("source_sha256", "contract_sha256")):
            raise ValueError("The registered assessment receipt does not match this training input.")
        case = cases[0]
        baseline = f"benchmark/public/restart-01/{case_id}"
        frozen_paths = {f"{baseline}/{name}" for name in ("contract.md", "model.py", "model.json", "model.md")}
        frozen_paths.add(f"adjudication/restart-01/reference-cases/{case_id}/evidence.md")
        for item in (case["archived_contract"], case["archived_evidence"], *case["archived_models"]):
            if item["path"] not in frozen_paths:
                raise ValueError("An archived evidence path is outside this training baseline.")
            permitted[item["path"]] = item["sha256"]
        correspondences = [row for row in receipt["source_to_reference"]["cases"] if row["target_id"] == case["target_id"]]
        if len(correspondences) != 1:
            raise ValueError("Expected exactly one registered training correspondence.")
        correspondence = correspondences[0]["status"]
    return permitted, correspondence


def check_evidence_refs(root, references, permitted):
    for reference in references:
        if permitted.get(reference["path"]) != reference["sha256"]:
            raise ValueError(f"Evidence is outside the pinned training inputs or run originals: {reference['path']}.")
        read_pinned_ref(root, reference)


def load_training_grade(root, grade_path, *, expected_record_sha256, expected_rubric_sha256,
                        expected_assessment_preflight_sha256=None):
    """Verify an existing evaluator grade against its registered run record."""
    root = Path(root).resolve(strict=True)
    path = checked_path(root, grade_path)
    if not path.is_relative_to(root / "adjudication/restart-01"):
        raise ValueError("The grade is outside the restart-01 evaluator directory.")
    data = path.read_bytes()
    assessment = json.loads(data)
    if (type(assessment["schema_version"]) is not int or assessment["schema_version"] != 1
            or assessment["generation"] != "restart-01"):
        raise ValueError("Invalid restart-01 grade identity.")
    record_ref = assessment["run_record"]
    if record_ref["sha256"] != expected_record_sha256:
        raise ValueError("Grade does not bind the registered terminal record.")
    record = json.loads(read_pinned_ref(root, record_ref))
    assignment = record["assignment"]
    if (record["generation"] != "restart-01" or assessment["run_id"] != record["run_id"]
            or assessment["assignment_id"] != assignment["assignment_id"] or assessment["case_id"] != assignment["case_id"]):
        raise ValueError("Grade identity differs from its terminal record.")

    rubric = assessment["rubric"]
    if rubric["path"] != RUBRIC or rubric["sha256"] != expected_rubric_sha256:
        raise ValueError("The grade does not bind the registered restart-01 rubric.")
    read_pinned_ref(root, rubric)
    if (assessment["resources"] != record_ref or assessment["termination"] != record_ref
            or not METRIC_FIELDS <= record["metrics"].keys() or not nonblank(record["stop_reason"])):
        raise ValueError("Resources and termination must reference the normalized terminal record.")
    originals = {item["path"]: item["sha256"] for item in record["files"]}
    directory = Path(record_ref["path"]).parent
    distribution_ref = assessment["distribution_manifest"]
    if (distribution_ref["path"] != (directory / "inputs.json").as_posix()
            or distribution_ref["sha256"] != originals.get("inputs.json")):
        raise ValueError("Grade input receipt does not match the terminal originals.")
    delivery = json.loads(read_pinned_ref(root, distribution_ref))
    permitted, correspondence = evidence_inventory(root, directory, assignment, originals, delivery,
                                                  expected_assessment_preflight_sha256)
    submission_ref = assessment["final_submission"]
    if submission_ref is not None:
        final_asset = record["submission"].get("asset")
        if (not final_asset or submission_ref["path"] != (directory / "assets" / final_asset["path"]).as_posix()
                or submission_ref["sha256"] != final_asset["sha256"]):
            raise ValueError("Graded submission differs from the recorded final asset.")
        read_pinned_ref(root, submission_ref)

    if not nonblank(assessment["judge"]) or datetime.fromisoformat(assessment["graded_at"]).utcoffset() != UTC.utcoffset(None):
        raise ValueError("A grade requires a judge and a UTC timestamp.")
    status = assessment["submission_status"]
    submitted = assessment["submitted_conclusion"]
    conclusion = assessment["independent_conclusion"]
    mapping = assessment["source_mapping"]
    coverage = assessment["coverage"]
    comparison = assessment["reference_comparison"]
    if (status not in SUBMISSION_STATES or mapping not in SOURCE_MAPPING_STATES or coverage not in COVERAGE_STATES
            or conclusion not in CONCLUSIONS or (submitted is not None and submitted not in CONCLUSIONS)
            or comparison["status"] not in REFERENCE_STATES or not nonblank(comparison["reason"])):
        raise ValueError("Invalid grade status, coverage, or reference comparison.")
    terminal_submission = record["submission"]
    terminal_status = TERMINAL_SUBMISSION_STATES.get(terminal_submission["status"])
    if terminal_status is None or (status != terminal_status and not (
        status == "unverified" and terminal_status in {"valid", "invalid"} and submission_ref is None
    )):
        raise ValueError("Graded submission status differs from the terminal submission state.")
    if ((status in {"valid", "invalid"}) != (submission_ref is not None)
            or submitted != (terminal_submission["conclusion"] if status == "valid" else None)):
        raise ValueError("Graded submission receipt or conclusion differs from the terminal original.")
    if comparison["status"] in {"agrees", "disagrees"} and correspondence != "matched":
        raise ValueError("Reference comparison requires a matched training correspondence.")
    if not isinstance(assessment["open_issues"], list) or not all(map(nonblank, assessment["open_issues"])):
        raise ValueError("Grade open issues must be a list of nonblank descriptions.")

    tool = assessment["tool_observation"]
    if (not isinstance(tool, dict) or tool["applicability"] not in TOOL_APPLICABILITY
            or tool["status"] not in TOOL_STATUS or tool["contribution"] not in TOOL_CONTRIBUTION
            or not nonblank(tool["reason"]) or not isinstance(tool["files"], list)):
        raise ValueError("Tool observation requires applicability, execution state, contribution, reason, and files.")
    check_evidence_refs(root, tool["files"], permitted)

    evidence = assessment["evidence"]
    if not isinstance(evidence, list):
        raise ValueError("Grade evidence must be a list.")
    for item in evidence:
        if (type(item["accepted"]) is not bool or not nonblank(item["kind"]) or not nonblank(item["reason"])
                or not isinstance(item["files"], list) or not item["files"]):
            raise ValueError("Grade evidence needs an explicit decision, reason, and pinned files.")
        check_evidence_refs(root, item["files"], permitted)
    if conclusion != "undetermined" and (mapping != "matched" or not any(item["accepted"] for item in evidence)):
        raise ValueError("A definitive independent conclusion needs matching source and accepted evidence.")
    if conclusion == "holds_within_bound" and coverage != "full_contract":
        raise ValueError("A bounded safety conclusion requires coverage of the full contract.")
    return {"grade": {"path": grade_path, "sha256": sha256(data).hexdigest()},
            "run_record": record_ref, "assessment": assessment}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--expected-freeze-sha256")
    parser.add_argument("--training-distribution", help="Repository-relative path to the training distribution inventory")
    args = parser.parse_args()
    try:
        result = create_preflight_receipt(args.root, expected_freeze_sha256=args.expected_freeze_sha256,
                                          training_distribution=args.training_distribution)
    except (KeyError, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
