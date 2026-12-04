"""Validate the case and proof handoffs and emit an evaluation-side intake receipt."""

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LABELS = {"VIOLATION", "SATISFIES_IN_SCOPE"}
SC_LABELS = {"SC_VIOLATION", "SC_SATISFIES", "SC_UNRESOLVED"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def matches(path, expected):
    require(digest(path) == expected, f"Digest mismatch: {path}")


def oracle_fields(case_id, label, control):
    require(label in LABELS, f"{case_id}: missing resolved verdict")
    if label == "VIOLATION":
        require(control in SC_LABELS, f"{case_id}: missing SC control")
    else:
        require(control is None, f"{case_id}: unexpected SC control")


def proof_field(body, name):
    match = re.search(rf"^- `{re.escape(name)}`: `([^`]+)`$", body, re.M)
    return None if match is None else match[1]


def public_receipts():
    items = read_json("protocol/p1-public-design/manifest.json")["cases"]
    rows = {}
    for item in items:
        case_id = item["id"]
        require(case_id not in rows, f"Duplicate public case: {case_id}")
        snapshot = item["snapshot"]
        matches(snapshot, item["sha256"])
        proof = f"adjudication/public-proofs/{case_id}.md"
        body = (ROOT / proof).read_text(encoding="utf-8")
        require(body.splitlines()[0] == f"# {case_id}", f"Proof ID mismatch: {proof}")
        snapshot_row = re.search(r"^- `source_snapshot`:.*SHA-256 `([0-9a-f]{64})`$", body, re.M)
        require(snapshot_row and snapshot_row[1] == item["sha256"], f"Proof input mismatch: {proof}")
        require(proof_field(body, "review.accepted") == "true", f"Review incomplete: {proof}")
        oracle_fields(case_id, proof_field(body, "oracle.label"), proof_field(body, "oracle.sc_control.label"))
        rows[case_id] = {
            "scope": "finite_public_snapshot",
            "snapshot_sha256": item["sha256"],
            "adjudication_path": proof,
            "adjudication_sha256": digest(proof),
        }
    return rows


def x13_receipts():
    packet = read_json("adjudication/x13/verdicts.json")
    table = read_json("benchmark/sealed/design/eval-a/verification/handoff.json")
    for section in ("reference_model", "shared_contract", "evidence"):
        matches(packet[section]["path"], packet[section]["sha256"])
    rows = {row["id"]: row for row in table["cases"]}
    cases = packet["cases"]
    require(set(cases) == set(table["x13"]) and len(cases) == 4, "X13 allocation mismatch")
    base_id = table["x13"][0]
    base = rows[base_id]
    changed = set()
    for case_id in table["x13"]:
        row = rows[case_id]
        verdict = cases[case_id]
        directory = Path(verdict["input_directory"])
        matches(directory / "case.json", verdict["case_json_sha256"])
        matches(directory / "snapshot.c", verdict["snapshot_sha256"])
        require(row["snapshot_sha256"] == verdict["snapshot_sha256"], f"{case_id}: snapshot mismatch")
        require(row["property_id"] == packet["property_id"], f"{case_id}: property mismatch")
        oracle_fields(case_id, verdict["label"], verdict["sc_label"])
        if case_id != base_id:
            before = base["parameters"]
            after = row["parameters"]
            difference = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
            require(len(difference) == 1, f"{case_id}: expected a one-dimensional change")
            changed.update(difference)
    require(changed == {"CONSUMERS", "POP_LIMIT", "REUSE"}, "X13 dimensions do not vary independently")
    reused = {
        case_id: sorted(
            row["id"] for row in rows.values()
            if row["phase"] == "baseline" and row["snapshot_sha256"] == rows[case_id]["snapshot_sha256"]
        )
        for case_id in table["x13"]
    }
    return {
        "design_baseline": base_id,
        "scope": "finite_snapshot_and_stated_bounds",
        "case_ids": table["x13"],
        "published_preparation_snapshot_reuse": {case: ids for case, ids in reused.items() if ids},
        "adjudication_path": "adjudication/x13/verdicts.json",
        "adjudication_sha256": digest("adjudication/x13/verdicts.json"),
    }


def series_receipt():
    path = "protocol/p1-series/manifest.json"
    record = read_json(path)
    for leaf, expected in record["input_sha256"].items():
        matches(leaf, expected)
    series = record["series"]
    targets = record["targets"]
    members = {target: row["series_id"] for row in series for target in row["target_ids"]}
    require(sum(len(row["target_ids"]) for row in series) == len(members) == len(targets) == 17,
            "Series audit must assign each target once")
    assignments = {row["target_id"]: row["series_id"] for row in targets}
    require(assignments == members, "Target-to-series mapping mismatch")
    return {
        "scope": "series_and_candidate_metadata",
        "target_count": len(targets),
        "series_count": len(series),
        "checked_input_files": len(record["input_sha256"]),
        "manifest_path": path,
        "manifest_sha256": digest(path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, help="Compare a saved intake receipt without editing it")
    arguments = parser.parse_args()
    receipt = {
        "study_stage": "P1",
        "public_oracles": public_receipts(),
        "public_semantics_sha256": digest("adjudication/public-proofs/semantics.md"),
        "x13_oracles": x13_receipts(),
        "series_audit": series_receipt(),
    }
    output = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if arguments.compare is None:
        print(output, end="")
    else:
        require(arguments.compare.read_text(encoding="utf-8") == output, "Saved intake receipt differs")
        print(f"Validated {len(receipt['public_oracles'])} public and {len(receipt['x13_oracles']['case_ids'])} X13 cases")


if __name__ == "__main__":
    main()
