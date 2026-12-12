"""Build restart-02's weakened training distribution: the unchanged source with one ordering edit.

Each case is a copy of the registered unchanged case. The registered line ranges are replaced, the
contract title takes the weakened neutral ID, and every other byte stays as distributed before.
Besides the ordering edit, comments that state the ordering the edit removed are deleted: they do
not change the program and would otherwise reduce the trial to comparing comments with code.
"""

import argparse
import json
import os
import shutil

from .p3_inputs import digest, load
from .p4_run import publish
from .restart_01_inputs import check_case, file_hash
from .restart_02_inputs import ROOT

FOLDER = "distribution-weakened"
# Line numbers refer to the unchanged file. "ordering": (first line, lines before, lines after).
# "comment": (first line, last line); every removed line must be a comment and nothing else.
EDITS = {
    "OS01": ("R01-69fc33c65613", {
        "upstream/src/concurrent/map.rs": [
            ("ordering", 1259, ["                        Ordering::AcqRel,"],
             ["                        Ordering::Acquire,"])],
        "upstream/src/raw/node.rs": [("comment", 148, 161)],
    }),
    "OS07": ("R01-106ed64d97b6", {
        "kernel/kernel/locking/qspinlock.c": [
            ("ordering", 451, ["\t\t\t\tsmp_wmb();"], ["\t\t\t\tbarrier();"])],
    }),
    "EX02": ("R01-f690c1031041", {
        "upstream/masstree_insert.hh": [("ordering", 134, ["    fence();"], [])],
    }),
    "EX05": ("R01-7f10424812bd", {
        "upstream/gpfsl-examples/smr/rcu/code.v": [
            ("comment", 50, 52),
            ("comment", 99, 100),
            ("ordering", 101, ["    FenceSC;;"], [])],
    }),
}


def only_comment(path, removed):
    text = "\n".join(removed).strip()
    if path.endswith(".v"):
        return text.startswith("(*") and text.endswith("*)") and text.count("(*") == text.count("*)") == 1
    return all(line.strip().startswith("//") for line in removed)


def apply(path, lines, edits):
    """Apply from the bottom so that every line number refers to the unchanged file."""
    records = []
    for edit in sorted(edits, key=lambda item: item[1], reverse=True):
        if edit[0] == "ordering":
            _, first, before, after = edit
        else:
            _, first, last = edit
            before, after = lines[first - 1:last], []
            if not only_comment(path, before):
                raise ValueError(f"Lines {first}-{last} of {path} are not only a comment")
        if lines[first - 1:first - 1 + len(before)] != before:
            raise ValueError(f"The registered lines differ in {path}")
        lines[first - 1:first - 1 + len(before)] = after
        records.append({"kind": edit[0], "path": path, "first_line": first, "before": before, "after": after})
    return records[::-1]


def build(root):
    unchanged, unchanged_sha = load(root / "distribution" / "manifest.json")
    folder = root / FOLDER
    folder.mkdir(mode=0o700)
    entries = []
    for entry in unchanged["entries"]:
        if entry["target_id"] not in EDITS:
            continue
        neutral, edits = EDITS[entry["target_id"]]
        case = folder / neutral
        shutil.copytree(root / "distribution" / entry["neutral_id"], case, symlinks=True)
        records, changed = [], {}
        for path, items in edits.items():
            file = case / "source" / path
            mode = file.stat().st_mode
            lines = file.read_text(encoding="utf-8").split("\n")
            records += apply(path, lines, items)
            file.chmod(mode | 0o200)
            file.write_text("\n".join(lines), encoding="utf-8")
            file.chmod(mode)
            changed[path] = file
        contract = case / "contract.md"
        mode = contract.stat().st_mode
        text = contract.read_text(encoding="utf-8")
        if text.count(entry["neutral_id"]) != 1 or not text.startswith(f"# 検証契約 {entry['neutral_id']}\n"):
            raise ValueError("The contract names its case outside the title")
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
    manifest = {
        "generation": unchanged["generation"], "schema_version": 2, "variant": "weakened",
        "source_sha256_method": unchanged["source_sha256_method"],
        "unchanged_manifest": {"path": "distribution/manifest.json", "sha256": unchanged_sha},
        "entries": entries,
    }
    publish(folder / "manifest.json", manifest)
    return {"folder": str(folder), "cases": {entry["target_id"]: entry["neutral_id"] for entry in entries},
            "manifest_sha256": file_hash(folder / "manifest.json")}


if __name__ == "__main__":
    os.umask(0o077)
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(build(ROOT), ensure_ascii=False, indent=1))
