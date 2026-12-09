"""Bind the restart-01 skill release to independently graded training."""

import argparse
import json
from pathlib import Path

from analysis.restart_01_assessment import load_training_grade
from analysis.restart_01_report import GRADES, report
from runner.p2_inputs import REPO
from runner.p3_inputs import load
from runner.p4_run import publish
from runner.restart_01_addition import ADDITION, WAVE, validate_addition
from runner.restart_01_inputs import EVALUATOR, GENERATION, ROOT, file_ref, validate_registration


SKILL = REPO / "skills/evaluated/restart-01/v1/weak-memory-method-selection"
OBSERVATIONS = EVALUATOR / "training-observations.json"
METADATA_ONLY_STOPS = {"PROVIDER_SAFETY_CHECK", "SAFETY_CHECK", "OPERATOR_SAFETY_HOLD", "VERIFIER_PERMISSION_ERROR"}


def observations_for_wave(rows, manifest):
    items, grades = [], []
    for row in rows:
        if row["state"] == "safety_hold":
            continue
        run_id = row["run_id"]
        grade_path = (GRADES / f"{run_id}.json").relative_to(REPO).as_posix()
        grade = load_training_grade(REPO, grade_path, expected_record_sha256=row["terminal"]["sha256"],
                                    expected_rubric_sha256=manifest["rubric"]["sha256"],
                                    expected_assessment_preflight_sha256=manifest["assessment_preflight"]["sha256"])
        assessment = grade["assessment"]
        binding = {key: grade[key] for key in ("grade", "run_record")}
        grades.append(binding)
        if row["classified_stop_reason"] in METADATA_ONLY_STOPS:
            continue
        for number, evidence in enumerate(assessment["evidence"], start=1):
            if evidence["accepted"]:
                items.append({
                    **binding, "observation_id": f"{run_id}/{number}", "assignment": row["assignment"],
                    "coverage": assessment["coverage"], "open_issues": assessment["open_issues"],
                    "independent_conclusion": assessment["independent_conclusion"],
                    "tool_observation": assessment["tool_observation"], "evidence": evidence,
                })
    return items, grades


def observations():
    verified = report(require_all=True)
    first, _ = validate_registration(ROOT, check_scaffold=False)
    addition, _ = validate_addition(ADDITION, check_scaffold=False)
    items, grades = [], []
    for wave, manifest in (("first", first), (WAVE, addition)):
        wave_items, wave_grades = observations_for_wave(
            (row for row in verified["trials"] if row["wave"] == wave), manifest
        )
        items.extend(wave_items)
        grades.extend(wave_grades)
    if not items:
        raise ValueError("The graded training records contain no accepted observations")
    registrations = verified["registrations"]
    value = {"generation": GENERATION, "registration_sha256": registrations["first"],
             "registrations": [{"wave": wave, "sha256": sha} for wave, sha in registrations.items()],
             "hold_disposition": verified["hold_disposition"], "grades": grades, "observations": items}
    publish(OBSERVATIONS, value)
    return value


def evidence_file(reference):
    path = REPO / reference["path"]
    if not path.is_relative_to(EVALUATOR) or path.resolve() != path or not path.is_file():
        raise ValueError("The skill review artifact must be a direct evaluator-side file")
    if file_ref(path, REPO)["sha256"] != reference["sha256"]:
        raise ValueError(f"The review evidence SHA-256 differs: {path}")
    return path


def candidate_package():
    body = SKILL / "SKILL.md"
    if body.resolve() != body or not body.is_file():
        raise ValueError("The generic SKILL.md has not been authored at its registered path")
    files = [body]
    references = SKILL / "references"
    if references.is_symlink():
        raise ValueError("A skill release may not reference a symlink directory")
    for path in sorted(references.rglob("*")) if references.is_dir() else ():
        if path.is_symlink():
            raise ValueError(f"Skill package contains a symlink: {path}")
        if path.is_file():
            files.append(path)
    return [file_ref(path, REPO) for path in files]


def release(review_path):
    recorded = observations()
    review_path = review_path.absolute()
    review_ref = file_ref(review_path, REPO)
    evidence_file(review_ref)
    review, _ = load(review_path)
    package = candidate_package()
    observation_ref = file_ref(OBSERVATIONS, REPO)
    if (review["generation"] != GENERATION or review["accepted"] is not True
            or review["candidate"] != package or review["observations_sha256"] != observation_ref["sha256"]
            or review["all_procedures_covered"] is not True):
        raise ValueError("The independent review does not accept these exact skill and observation bytes")
    if (not review["author_session"].strip() or not review["reviewer_session"].strip()
            or review["author_session"] == review["reviewer_session"]):
        raise ValueError("The author and independent reviewer must be identifiable separate sessions")
    observed_ids = {entry["observation_id"] for entry in recorded["observations"]}
    body = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    if not review["steps"] or any(not step["quote"].strip() or step["quote"] not in body
                                 or not step["judgment"].strip()
                                 or not step["observation_ids"]
                                 or not set(step["observation_ids"]) <= observed_ids for step in review["steps"]):
        raise ValueError("Each accepted skill step needs a review judgment and accepted observations")
    forward, _ = load(evidence_file(review["forward_test"]))
    if (forward["generation"] != GENERATION or forward["scope"] != "public_synthetic"
            or forward["accepted"] is not True or forward["candidate"] != package
            or forward["observations_sha256"] != observation_ref["sha256"]
            or forward["reviewer_session"] != review["reviewer_session"]
            or not forward["checks"] or any(check["accepted"] is not True or not check["evidence"]
                                            for check in forward["checks"])):
        raise ValueError("The synthetic forward test does not accept this exact candidate")
    for check in forward["checks"]:
        for evidence in check["evidence"]:
            evidence_file(evidence)
    accepted = {"generation": GENERATION, "accepted": True, "package": package,
                "review": review_ref, "observations": observation_ref, "forward_test": review["forward_test"]}
    publish(EVALUATOR / "training-skill-acceptance.json", accepted)
    return accepted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, help="Accept the candidate pinned by this independent review")
    args = parser.parse_args()
    try:
        result = release(args.review) if args.review else observations()
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
