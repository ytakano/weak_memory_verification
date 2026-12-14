"""Build and check restart-02's test distributions, and stage one trial's inputs.

The unchanged distribution packages the eight test targets at their fixed commits with the contracts drafted
under environment/restart-02/test-contracts/. The weakened distribution copies six of them and applies the
independently reviewed one-site edits. Both variants of a target carry the same contract text; only the
title's neutral ID differs. Packaging reuses the training builder so that the two stages attest sources the
same way.

Usage:
  python3 -B -m runner.restart_02_test_cases unchanged
  python3 -B -m runner.restart_02_test_cases weakened
  python3 -B -m runner.restart_02_test_cases check
  python3 -B -m runner.restart_02_test_cases inspection
"""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from .p2_inputs import REPO
from .p3_inputs import digest, load
from .p4_run import publish
from .restart_01_inputs import check_case, checked_file, contained_file, copy_pinned, file_hash, file_ref
from .restart_02_launch import GENERATION
from .restart_02_test_inputs import ARMS, DOCUMENTED_ARMS, SKILL_PATH, STAGE, add_common_files, manifest
from .restart_02_weakened import apply


TEST_ROOT = REPO / "runs" / GENERATION / "test"
CONTRACTS = REPO / "environment/restart-02/test-contracts"
EDITS = TEST_ROOT / "weakened-edits.json"
EDITS_REVIEW = TEST_ROOT / "weakened-edits-review.json"
UNCHANGED, WEAKENED = "distribution", "distribution-weakened"
# Target -> (unchanged neutral ID, weakened neutral ID). The IDs are those of the restart-01 case ledger.
CASES = {
    "OS03": ("R01-cd46f75e18b6", "R01-d8d4cd90e8b0"), "OS05": ("R01-7b9241297fac", None),
    "OS06": ("R01-8085ec0a2929", "R01-ff4461421acc"), "EX03": ("R01-38023f368619", "R01-3a179ed6ed5d"),
    "EX04": ("R01-0dca900c77a5", "R01-8be1278ea50c"), "EX06": ("R01-5e689dd08098", None),
    "snmalloc": ("R01-ff0358919d7f", "R01-f50365ecee06"), "wCQ": ("R01-4dba891c965e", "R01-45adeff04b28"),
}
P0 = Path("/tmp/wmv-p0-spec.ClWyYnVu")
# Fixed-commit checkouts. OS05 is a blob-less clone of the Linux tree; its listed files are fetched on demand.
CHECKOUTS = {"OS03": P0 / "T05", "OS05": Path("/tmp/wmv-restart-02-test-sources/OS05"), "OS06": P0 / "T08",
             "EX03": P0 / "T12", "EX04": P0 / "T13", "EX06": P0 / "T15", "snmalloc": P0 / "T16",
             "wCQ": P0 / "T17"}
# A contract must read the same for either variant and must not point at the evaluation.
FORBIDDEN = ("弱化", "変更なし版", "参照判定", "反例", "抽出モデル", "model.json", "model.py", "採点", "スキル",
             "SKILL", "weakened", "unchanged", "restart-0", "R01-")
SECTIONS = ("## 性質と対象操作", "## 初期状態と有限境界", "## 参照モデルと外部契約")
ACCEPTING = ("accept", "accept_with_notes")
# A weakened case kept against its reviewer's verdict, with the decision that keeps it.
REVIEW_OVERRIDES = {"OS03": "Included by the user's decision of 2026-12-14 (protocol/restart-02/test.md, section 1)"}
INSPECTION_BRIEFS = {"author_brief": REPO / "adjudication" / GENERATION / "test-contract-brief.md",
                     "inspection_brief": REPO / "adjudication" / GENERATION / "test-contract-inspection-brief.md"}


def training_builder():
    """environment/restart-01/prepare_distribution.py, which is a script outside the package."""
    folder = REPO / "environment/restart-01"
    sys.path.insert(0, str(folder))
    try:
        spec = importlib.util.spec_from_file_location("wmv_prepare_distribution", folder / "prepare_distribution.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(folder))
    return module


def contract_body(target):
    text = (CONTRACTS / f"{target}.md").read_text(encoding="utf-8").strip()
    headings = tuple(line for line in text.split("\n") if line.startswith("#"))
    if headings != SECTIONS:
        raise ValueError(f"The {target} contract does not have exactly the three sections: {headings}")
    found = [word for word in FORBIDDEN if word in text]
    if found:
        raise ValueError(f"The {target} contract uses evaluation-side words: {found}")
    return text


def specification(target):
    spec, sha = load(CONTRACTS / f"{target}.json")
    unchanged, weakened = CASES[target]
    if spec["target_id"] != target or spec["cases"] != {"unchanged": unchanged, "weakened": weakened}:
        raise ValueError(f"The {target} specification names other cases")
    return spec, sha


def fetch_listed_blobs(root, commit, paths):
    """A blob-less clone holds trees only; bring in the listed files before the offline packaging."""
    for path in paths:
        subprocess.run(["git", "-C", str(root), "cat-file", "-e", f"{commit}:{path}"], check=True,
                       capture_output=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def build_unchanged(root, checkouts=CHECKOUTS):
    base = training_builder()
    targets, roots, specifications = [], {}, {}
    base.CONTRACTS = {}
    for target, (neutral, _) in CASES.items():
        spec, sha = specification(target)
        base.CONTRACTS[target] = contract_body(target)
        components = []
        for item in spec["components"]:
            key = target if len(spec["components"]) == 1 else f"{target}-{item['name']}"
            source = Path(checkouts[target])
            if (source / ".git").is_dir() and subprocess.run(
                    ["git", "-C", str(source), "config", "--get", "remote.origin.partialclonefilter"],
                    capture_output=True).returncode == 0:
                fetch_listed_blobs(source, item["commit"], item["paths"])
            components.append(base.Component(key, item["name"], item["repository"], item["commit"], source,
                                             tuple(item["paths"]), dict(item["anchor_sha256"]),
                                             tuple(item.get("exclude", ()))))
            roots[key] = source
        targets.append(base.Target(target, neutral, spec["configuration"], tuple(components)))
        # Named relative to the contracts folder (environment/restart-02/test-contracts).
        specifications[target] = {"path": f"{target}.json", "sha256": sha,
                                  "contract": file_ref(CONTRACTS / f"{target}.md", CONTRACTS)}
    output = root / UNCHANGED
    output.mkdir(mode=0o700, parents=True)
    with tempfile.TemporaryDirectory(prefix=".stage-", dir=output) as staging:
        entries = [base.prepare_target(target, roots, output, Path(staging)) for target in targets]
    blocked = {entry["target_id"]: entry["blockers"] for entry in entries if entry["blockers"]}
    if blocked:
        raise ValueError(f"Blocked test sources: {blocked}")
    for entry in entries:
        entry["specification"] = specifications[entry["target_id"]]
        check_case(output, entry)
    publish(output / "manifest.json", {
        "generation": GENERATION, "stage": STAGE, "schema_version": 1, "variant": "unchanged",
        "source_sha256_method": "SHA-256 of UTF-8 canonical JSON files list sorted by path, with sorted keys "
                                "and separators ',' and ':'",
        "entries": entries,
    })
    return summary(output)


def contract_text(neutral, target):
    """The delivered contract: the title with the neutral ID, then the draft."""
    return f"# 検証契約 {neutral}\n\n{contract_body(target)}\n"


def edited(original, path, items):
    """One file with the reviewed edits applied; line ends and every other byte stay as they were."""
    lines = original.decode("utf-8").split("\n")
    records = apply(path, lines, [tuple(item) for item in items])
    return "\n".join(lines).encode("utf-8"), records


def reviewed_proposal():
    proposal, proposal_sha = load(EDITS)
    review, review_sha = load(EDITS_REVIEW)
    if review["proposal_sha256"] != proposal_sha:
        raise ValueError("The independent review covers a different edit proposal")
    verdicts = {target: review["cases"][target]["verdict"] for target, ids in CASES.items() if ids[1]}
    unresolved = sorted(target for target, verdict in verdicts.items()
                        if verdict not in ACCEPTING and target not in REVIEW_OVERRIDES)
    if unresolved:
        raise ValueError(f"The review does not accept the edits of {unresolved}")
    return proposal, proposal_sha, review_sha, verdicts


def build_weakened(root):
    unchanged, unchanged_sha = load(root / UNCHANGED / "manifest.json")
    proposal, proposal_sha, review_sha, _ = reviewed_proposal()
    folder = root / WEAKENED
    folder.mkdir(mode=0o700)
    entries = []
    for entry in unchanged["entries"]:
        target = entry["target_id"]
        neutral = CASES[target][1]
        if neutral is None:
            continue
        case_edits = proposal["cases"][target]
        if (case_edits["unchanged_case"], case_edits["weakened_case"]) != CASES[target]:
            raise ValueError(f"The edit proposal names other cases for {target}")
        if len(entry["components"]) != 1 or entry["components"][0]["commit"] != case_edits["commit"]:
            raise ValueError(f"The edit proposal and the distribution differ in commit for {target}")
        prefix = entry["components"][0]["name"]
        rows = {row["path"]: row for row in entry["files"]}
        case = folder / neutral
        shutil.copytree(root / UNCHANGED / entry["neutral_id"], case, symlinks=True)
        records, changed = [], {}
        for upstream_path, items in case_edits["edits"].items():
            path = f"{prefix}/{upstream_path}"
            if rows[path]["sha256"] != case_edits["file_sha256_before"][upstream_path]:
                raise ValueError(f"The distributed {path} is not the file the edit was reviewed on")
            file = case / "source" / path
            mode = file.stat().st_mode
            content, applied = edited(file.read_bytes(), path, items)
            records += applied
            file.chmod(mode | 0o200)
            file.write_bytes(content)
            file.chmod(mode)
            changed[path] = file
        contract = case / "contract.md"
        mode = contract.stat().st_mode
        text = contract.read_text(encoding="utf-8")
        if text.count(entry["neutral_id"]) != 1 or not text.startswith(f"# 検証契約 {entry['neutral_id']}\n"):
            raise ValueError("The contract names its case outside the title")
        contract.chmod(mode | 0o200)
        contract.write_text(text.replace(entry["neutral_id"], neutral), encoding="utf-8")
        contract.chmod(mode)
        files = []
        for row in entry["files"]:
            if row["path"] in changed:
                file = changed[row["path"]]
                row = {"bytes": file.stat().st_size, "executable": row["executable"], "git_blob": None,
                       "path": row["path"], "sha256": file_hash(file), "unchanged_sha256": row["sha256"]}
            files.append(row)
        weakened = entry | {
            "neutral_id": neutral, "variant": "weakened", "files": files,
            "source_path": f"{neutral}/source", "contract_path": f"{neutral}/contract.md",
            "contract_sha256": file_hash(contract),
            "source_sha256": digest(json.dumps(files, ensure_ascii=False, sort_keys=True,
                                               separators=(",", ":")).encode()),
            "derived_from": {"neutral_id": entry["neutral_id"], "source_sha256": entry["source_sha256"],
                             "contract_sha256": entry["contract_sha256"]},
            "edits": records,
        }
        check_case(folder, weakened)
        entries.append(weakened)
    publish(folder / "manifest.json", {
        "generation": GENERATION, "stage": STAGE, "schema_version": 2, "variant": "weakened",
        "source_sha256_method": unchanged["source_sha256_method"],
        "unchanged_manifest": {"path": f"{UNCHANGED}/manifest.json", "sha256": unchanged_sha},
        "edit_proposal": {"path": EDITS.relative_to(root).as_posix(), "sha256": proposal_sha},
        "edit_review": {"path": EDITS_REVIEW.relative_to(root).as_posix(), "sha256": review_sha},
        "entries": entries,
    })
    return summary(folder)


def summary(folder):
    entries = load(folder / "manifest.json")[0]["entries"]
    return {"folder": str(folder), "manifest_sha256": file_hash(folder / "manifest.json"),
            "cases": {entry["target_id"]: [entry["neutral_id"], len(entry["files"])] for entry in entries}}


def distributions(root):
    """Both manifests, with every file, mode, contract and case list verified."""
    unchanged, unchanged_sha = load(root / UNCHANGED / "manifest.json")
    weakened, weakened_sha = load(root / WEAKENED / "manifest.json")
    if ({entry["target_id"]: entry["neutral_id"] for entry in unchanged["entries"]}
            != {target: ids[0] for target, ids in CASES.items()}
            or {entry["target_id"]: entry["neutral_id"] for entry in weakened["entries"]}
            != {target: ids[1] for target, ids in CASES.items() if ids[1]}
            or weakened["unchanged_manifest"]["sha256"] != unchanged_sha):
        raise ValueError("The test distributions do not hold the registered fourteen cases")
    for folder, data, variant in ((UNCHANGED, unchanged, "unchanged"), (WEAKENED, weakened, "weakened")):
        if data["generation"] != GENERATION or data["stage"] != STAGE:
            raise ValueError(f"{folder} belongs to another generation or stage")
        for entry in data["entries"]:
            if entry["variant"] != variant or entry["status"] != "ready":
                raise ValueError(f"{folder} is not ready for {entry['target_id']}")
            check_case(root / folder, entry)
    return {UNCHANGED: (unchanged, unchanged_sha), WEAKENED: (weakened, weakened_sha)}


def check(root):
    """Verify the pair structure: only the reviewed edits, the same contract, and no second copy of an edited file."""
    both = distributions(root)
    proposal, proposal_sha, review_sha, verdicts = reviewed_proposal()
    weakened_manifest = both[WEAKENED][0]
    current_edits = (weakened_manifest["edit_proposal"]["sha256"] == proposal_sha
                     and weakened_manifest["edit_review"]["sha256"] == review_sha)
    unchanged = {entry["target_id"]: entry for entry in both[UNCHANGED][0]["entries"]}
    rows = []
    for target, (neutral, weak_id) in CASES.items():
        entry = unchanged[target]
        contract = (root / UNCHANGED / neutral / "contract.md").read_text(encoding="utf-8")
        row = {"target_id": target, "unchanged": neutral, "weakened": weak_id, "files": len(entry["files"]),
               "bytes": sum(item["bytes"] for item in entry["files"]),
               "contract_matches_draft": contract == contract_text(neutral, target),
               "symlinks": sum(path.is_symlink() for folder, case in ((UNCHANGED, neutral), (WEAKENED, weak_id))
                               if case for path in (root / folder / case).rglob("*"))}
        if weak_id:
            weak = next(item for item in weakened_manifest["entries"] if item["target_id"] == target)
            before = {item["path"]: item["sha256"] for item in entry["files"]}
            after = {item["path"]: item["sha256"] for item in weak["files"]}
            differing = sorted(path for path in before if before[path] != after.get(path))
            prefix = entry["components"][0]["name"]
            proposed = {f"{prefix}/{path}": items for path, items in proposal["cases"][target]["edits"].items()}
            # Apply the reviewed proposal again to the unchanged bytes; the weakened file must be exactly that.
            reapplied = all(
                edited((root / UNCHANGED / neutral / "source" / path).read_bytes(), path, items)[0]
                == (root / WEAKENED / weak_id / "source" / path).read_bytes() for path, items in proposed.items())
            row.update(
                same_paths=sorted(before) == sorted(after), edited_files=differing,
                edits=[[item["kind"], item["path"], item["first_line"]] for item in weak["edits"]],
                edited_files_match_edits=differing == sorted(proposed),
                edited_files_are_reapplied_proposal=reapplied,
                contract_differs_only_in_title=(root / WEAKENED / weak_id / "contract.md").read_text(
                    encoding="utf-8") == contract_text(weak_id, target),
                review_verdict=verdicts[target], review_override=REVIEW_OVERRIDES.get(target),
                # A second regular copy of the unchanged file would show the original ordering.
                other_copies_of_edited_files=sorted(
                    path for path in before if path not in differing
                    and before[path] in {before[item] for item in differing}))
        rows.append(row)
    accepted = current_edits and all(row["contract_matches_draft"] and row["symlinks"] == 0 and (
        row["weakened"] is None or (row["same_paths"] and row["edited_files_match_edits"]
                                    and row["edited_files_are_reapplied_proposal"]
                                    and row["contract_differs_only_in_title"]
                                    and not row["other_copies_of_edited_files"])) for row in rows)
    return {"generation": GENERATION, "stage": STAGE, "check": "test_distribution",
            "unchanged_manifest_sha256": both[UNCHANGED][1], "weakened_manifest_sha256": both[WEAKENED][1],
            "edit_proposal_sha256": proposal_sha, "edit_review_sha256": review_sha,
            "weakened_built_from_present_edits": current_edits, "cases": rows, "accepted": accepted}


def inspection_chain(root):
    """Tie each distributed contract to the independent inspection that accepted exactly that text.

    A record under contract-inspection/ names the draft it read by SHA-256. When the draft was revised
    afterwards, the record's `reconfirmation` names the revised draft. The accepted draft must be the one
    the distribution was built from.
    """
    both = distributions(root)
    weakened = {entry["target_id"]: entry for entry in both[WEAKENED][0]["entries"]}
    rows = []
    for entry in both[UNCHANGED][0]["entries"]:
        target = entry["target_id"]
        path = root / "contract-inspection" / f"{target}.json"
        record, _ = load(path)
        final = record.get("reconfirmation") or {
            "contract_sha256": record["contract"]["sha256"], "verdict": record["verdict"],
            "remaining_required_changes": record["required_changes"],
            "transfer": {key: value["holds"] for key, value in record["transfer"].items()}}
        row = {
            "target_id": target, "record": file_ref(path, root),
            "first_inspected_contract_sha256": record["contract"]["sha256"], "first_verdict": record["verdict"],
            "required_changes_at_first_inspection": len(record["required_changes"]),
            "reconfirmed": "reconfirmation" in record, "accepted_contract_draft_sha256": final["contract_sha256"],
            "verdict": final["verdict"], "remaining_required_changes": len(final["remaining_required_changes"]),
            "transfer": final["transfer"], "specification_sha256": record["specification"]["sha256"],
            "contract_sha256": entry["contract_sha256"],
            "weakened_contract_sha256": weakened[target]["contract_sha256"] if target in weakened else None,
        }
        row["accepted"] = (
            record["target_id"] == target and row["verdict"] in ACCEPTING
            and not final["remaining_required_changes"]
            and row["accepted_contract_draft_sha256"] == entry["specification"]["contract"]["sha256"]
            and row["specification_sha256"] == entry["specification"]["sha256"])
        rows.append(row)
    return {"generation": GENERATION, "stage": STAGE, "check": "test_contract_inspection",
            **{name: file_ref(path, REPO) for name, path in INSPECTION_BRIEFS.items()},
            "unchanged_manifest_sha256": both[UNCHANGED][1], "cases": rows,
            "accepted": len(rows) == len(CASES) and all(row["accepted"] for row in rows)}


def common_files(registered, arm):
    """What an arm receives besides its case, by delivered path, as the registration froze it."""
    files = {"submission-schema.json": registered["submission_schema_sha256"]}
    if arm in DOCUMENTED_ARMS:
        files |= {reference["destination"]: reference["sha256"] for reference in registered["documentation"]}
    if arm == "skill":
        files[SKILL_PATH] = registered["skill"]["sha256"]
    return files


def stage_trial(root, assignment, destination, registered=None):
    """Copy one trial's case and what its arm receives, each file checked against the registered hashes."""
    if assignment["arm"] not in ARMS or assignment["distribution"] not in (UNCHANGED, WEAKENED):
        raise ValueError("The assignment names an unknown arm or distribution")
    folder = root / assignment["distribution"]
    entries = load(folder / "manifest.json")[0]["entries"]
    entry = next(entry for entry in entries if entry["target_id"] == assignment["target_id"])
    if entry["neutral_id"] != assignment["case_id"] or entry["variant"] != assignment["variant"]:
        raise ValueError("The trial's case is not the registered case of its distribution")
    check_case(folder, entry)
    if any(assignment[key] != entry[key] for key in ("source_sha256", "contract_sha256")):
        raise ValueError("The trial does not match the registered source and contract")
    destination.mkdir(mode=0o700)
    case = folder / assignment["case_id"]
    copy_pinned(contained_file(case, "contract.md"), destination, "contract.md", entry["contract_sha256"])
    for ref in entry["files"]:
        copy_pinned(checked_file(case / "source", ref), destination, f"source/{ref['path']}", ref["sha256"],
                    executable=ref["executable"])
    add_common_files(destination, assignment["arm"])
    staged = manifest(destination)
    if registered is not None:
        expected = common_files(registered, assignment["arm"]) | {"contract.md": entry["contract_sha256"]} | {
            f"source/{ref['path']}": ref["sha256"] for ref in entry["files"]}
        if {item["path"]: item["sha256"] for item in staged["files"]} != expected:
            raise ValueError("The staged files differ from the registered case, documents, skill or schema")
    return staged | {"case_id": assignment["case_id"], "arm": assignment["arm"],
                                    "source_sha256": entry["source_sha256"],
                                    "contract_sha256": entry["contract_sha256"]}


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("unchanged", "weakened", "check", "inspection"))
    parser.add_argument("--root", type=Path, default=TEST_ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == "unchanged":
        result = build_unchanged(root)
    elif args.action == "weakened":
        result = build_weakened(root)
    else:
        name, result = (("distribution-check.json", check(root)) if args.action == "check"
                        else ("contract-inspection.json", inspection_chain(root)))
        if not (root / "registration.json").exists():
            (root / name).unlink(missing_ok=True)
        publish(root / name, result)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if result.get("accepted") is False:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
