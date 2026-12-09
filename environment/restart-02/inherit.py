#!/usr/bin/env python3
"""R0/R1: check the records restart-02 inherits and stage its training distribution.

Run from the repository root: python3 -B environment/restart-02/inherit.py [--check]
"""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from analysis.restart_01_assessment import create_preflight_receipt  # noqa: E402
from runner import restart_01_inputs as r01  # noqa: E402

GENERATION = "restart-02"
OUT = ROOT / "runs" / GENERATION
OLD_MANIFEST = "runs/restart-01/distribution/manifest.json"
# Evaluator-side records that are not part of the frozen commit but that restart-02 reuses.
EVALUATOR_FILES = (
    "adjudication/restart-01/pre-evaluation-freeze.json",
    "adjudication/restart-01/training-rubric.md",
    "adjudication/restart-01/training-assessment-preflight.json",
)
AGENT_WORDS = ("codex", "openai", "chatgpt", "gpt-", "app server", "claude", "anthropic")


def ref(path):
    return r01.file_ref(ROOT / path, ROOT)


def inheritance():
    fixed = r01.baseline_receipt()
    receipt = create_preflight_receipt(ROOT, expected_freeze_sha256=r01.BASELINE_SHA256,
                                       training_distribution=OLD_MANIFEST)
    accepted = json.loads((ROOT / EVALUATOR_FILES[2]).read_bytes())
    for key in ("reference_freeze", "rubric", "submission_schema", "distribution"):
        if receipt[key] != accepted[key]:
            raise ValueError(f"The accepted assessment receipt no longer matches: {key}")
    commit = fixed["snapshot_commit"]
    freeze = json.loads((ROOT / EVALUATOR_FILES[0]).read_bytes())
    # The frozen blobs are authoritative; report working-tree files that have moved since.
    drift = sorted(path for path, sha in freeze["snapshot_files_sha256"].items()
                   if r01.file_hash(ROOT / path) != sha)
    trees = subprocess.run(["git", "status", "--porcelain", "--", *freeze["snapshot_git_trees"]],
                           cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()
    return {
        "generation": GENERATION, "stage": "R0", "inherited_from": "restart-01", "schema_version": 1,
        "snapshot_commit": commit, "split": {"training": fixed["training"], "test": fixed["test"]},
        "coverage": freeze["coverage"],
        "frozen_files_sha256": freeze["snapshot_files_sha256"],
        "frozen_git_trees": freeze["snapshot_git_trees"],
        "evaluator_files": [ref(path) for path in EVALUATOR_FILES],
        "submission_schema_sha256": receipt["submission_schema"]["sha256"],
        "source_to_reference": [{"target_id": row["target_id"], "status": row["status"]}
                                for row in accepted["source_to_reference"]["cases"]],
        "working_tree_differs_from_snapshot": {"files": drift, "tree_status": trees},
    }


def distribution(check):
    old, old_sha = r01.distribution_manifest(r01.ROOT)  # verifies every file, mode and contract
    source, target = r01.ROOT / "distribution", OUT / "distribution"
    manifest = old | {"generation": GENERATION,
                      "inherited_manifest": {"path": OLD_MANIFEST, "sha256": old_sha}}
    if not check:
        target.mkdir(parents=True)
        for entry in old["entries"]:
            shutil.copytree(source / entry["neutral_id"], target / entry["neutral_id"], symlinks=True)
        (target / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    staged = json.loads((target / "manifest.json").read_bytes())
    if staged != manifest:
        raise ValueError("The restart-02 manifest differs from the inherited entries")
    hits = []
    for entry in staged["entries"]:
        r01.check_case(target, entry)
        text = (target / entry["contract_path"]).read_text().lower()
        hits += [f"{entry['neutral_id']}: {word}" for word in AGENT_WORDS if word in text]
    return {
        "generation": GENERATION, "stage": "R1", "schema_version": 1,
        "manifest": r01.file_ref(target / "manifest.json", ROOT),
        "inherited_manifest": {"path": OLD_MANIFEST, "sha256": old_sha},
        "source_files": sum(len(entry["files"]) for entry in staged["entries"]),
        "contracts": len(staged["entries"]),
        "cases": [{key: entry[key] for key in ("target_id", "neutral_id", "variant", "configuration",
                                               "source_sha256", "contract_sha256")}
                  | {"source_file_count": len(entry["files"])} for entry in staged["entries"]],
        "agent_specific_terms_in_contracts": hits,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify existing records without writing")
    check = parser.parse_args().check
    records = {"inheritance.json": inheritance(), "distribution-check.json": distribution(check)}
    for name, record in records.items():
        text = json.dumps(record, ensure_ascii=False, indent=1) + "\n"
        path = OUT / name
        if check:
            if path.read_text() != text:
                raise ValueError(f"{name} no longer matches the repository")
        else:
            path.write_text(text)
        print(name, "ok")


if __name__ == "__main__":
    main()
