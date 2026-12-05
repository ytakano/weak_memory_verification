"""Generate P3 pilot assignments and stage their public, hash-pinned inputs."""

from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess

from .p2_inputs import METHODS, REPO


PUBLIC_INPUTS = REPO / "protocol/p3/public-inputs.json"
STAGES = {"P3a": ("train", "S0"), "P3c": ("development", "S1")}
PILOT_ORDER_SEED = 2026120501
METHOD_REFERENCES = {
    "A1": [
        {"path": "references/preflight/loom/README.md",
         "sha256": "1c0d0db3f1332c7a9591928d618b5ab35a7196f641c6da966b78753377e64a74"},
        {"path": "references/preflight/loom/model.rs.txt",
         "sha256": "035840da0ada949d4457032a8437eb1e1d21616e88e81ceee0b36d47e6961593"},
    ],
    "A2": [
        {"path": "references/preflight/miri/genmc.md",
         "sha256": "d43ee12fe97f56fa7c2fefc197676cb35eb28324a996527641622006ff1eacae"},
        {"path": "references/preflight/genmc/README.md",
         "sha256": "d3a78be97279cd9c69025288168a762ccbcb99a3adedccfb3088143a886bbbd7"},
    ],
    "A3": [
        {"path": "references/preflight/dartagnan/README.md",
         "sha256": "6f4dd7d61ea4c9a6f23a1db46911e1cd7b14a1d5fa265f2cd67782d9c0b881d6"},
    ],
}
RESULT_SCHEMA = {
    "preparation": {"summary": "string", "model_asset_id": "string or null"},
    "analysis": {
        "conclusion": "VIOLATION_FOUND | NO_VIOLATION_IN_STATED_SCOPE | NO_FINDING_AFTER_REVIEW | UNKNOWN",
        "evidence_kind": "static | verifier | combined | none",
        "property": "string", "bounds": "object", "assumptions": "array",
        "evidence": "string or finite event sequence",
        "limitations": "string", "model_asset_id": "string or null",
    },
}


def digest(data):
    return sha256(data).hexdigest()


def load(path):
    data = path.read_bytes()
    return json.loads(data), digest(data)


def allocation(public, public_sha256, stage):
    split, skill = STAGES[stage]
    stage_inputs = public["stages"][stage]
    if (stage_inputs["split"], stage_inputs["skill_condition"]) != (split, skill):
        raise ValueError("public stage has incorrect split or skill condition")
    components = stage_inputs["components"]
    if len(components) != 3 or len({entry["component"] for entry in components}) != 3:
        raise ValueError("each pilot requires three distinct public components")
    preparation, analysis = [], []
    for entry in components:
        component = entry["component"]
        case_ids = [case["case_id"] for case in entry["cases"]]
        baseline = entry["baseline_case_id"]
        if len(case_ids) != 2 or len(set(case_ids)) != 2 or baseline not in case_ids:
            raise ValueError("invalid shared case pair or baseline")
        for method in METHODS:
            for replicate in (1, 2):
                prefix = f"{stage}-{component}-{method}-{replicate}"
                shared = {
                    "stage": stage, "method": method, "skill_condition": skill,
                    "component": component, "replicate": replicate,
                }
                parent = f"{prefix}-prep"
                preparation.append({
                    **shared, "assignment_id": parent, "case_id": baseline,
                    "phase": "preparation", "preparation_assignment_id": None,
                })
                analysis.extend({
                    **shared, "assignment_id": f"{prefix}-{case_id}", "case_id": case_id,
                    "phase": "analysis", "preparation_assignment_id": parent,
                } for case_id in case_ids)
    rng = random.Random(PILOT_ORDER_SEED + list(STAGES).index(stage))
    rng.shuffle(preparation)
    rng.shuffle(analysis)
    return {
        "schema_version": 1, "protocol_version": "1.7", "study_stage": stage,
        "public_inputs_sha256": public_sha256, "seed": PILOT_ORDER_SEED,
        "quota_minimum_remaining_percent": 20, "assignments": preparation + analysis,
    }


def pinned_bytes(entry, prefix):
    relative = Path(entry["path"])
    path = REPO / relative
    if (relative.is_absolute() or ".." in relative.parts or not relative.is_relative_to(prefix)
            or path.resolve(strict=True) != path or not path.is_file()):
        raise ValueError(f"invalid public input path: {relative}")
    data = path.read_bytes()
    if digest(data) != entry["sha256"]:
        raise ValueError(f"public input SHA-256 mismatch: {relative}")
    return data


def case_for(public, assignment):
    return next(
        case for component in public["stages"][assignment["stage"]]["components"]
        if component["component"] == assignment["component"]
        for case in component["cases"] if case["case_id"] == assignment["case_id"]
    )


def stage(public, assignment, destination, skill_manifest, asset_files):
    destination.mkdir()
    files = {}

    def put(path, data, **source):
        if path in files:
            if files[path]["sha256"] != digest(data):
                raise ValueError(f"conflicting distributed input: {path}")
            return
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o444)
        files[path] = {"path": path, "bytes": len(data), "sha256": digest(data), **source}

    def put_public(entry, prefix, destination_path=None):
        data = pinned_bytes(entry, prefix)
        name = destination_path or entry["path"]
        put(name, data)
        if name.endswith(".pdf"):
            # The broker serves UTF-8 text. Keep source bytes and identify the text view.
            converted = subprocess.run(
                ["pdftotext", "-layout", "-", "-"], input=data, check=True,
                capture_output=True, timeout=30,
            ).stdout
            put(f"{name}.txt", converted, derived_from_sha256=entry["sha256"])

    case = case_for(public, assignment)
    put_public(case, "benchmark/public/train-development", "case.md")
    component = next(entry for entry in public["stages"][assignment["stage"]]["components"]
                     if entry["component"] == assignment["component"])
    baseline = next(entry for entry in component["cases"] if entry["case_id"] == component["baseline_case_id"])
    if assignment["phase"] == "analysis" and baseline != case:
        put_public(baseline, "benchmark/public/train-development", "baseline.md")
    references = public["fixed_references"] + METHOD_REFERENCES.get(assignment["method"], [])
    for entry in references:
        put_public(entry, "references/preflight")
    for entry in public["calibration_files"]:
        put_public(entry, "benchmark/public/memory-model")
    put("result-schema.json", (json.dumps(RESULT_SCHEMA, ensure_ascii=False, indent=2) + "\n").encode())
    for name, contents in asset_files.items():
        put(f"preparation/{name}", contents)
    skill = None
    if assignment["skill_condition"] == "S1":
        entry = skill_manifest["methods"][assignment["method"]]
        if Path(entry["path"]).name != "SKILL.md" or not entry["version"]:
            raise ValueError("invalid evaluated skill entry")
        put_public(entry, "skills/evaluated", "skill/SKILL.md")
        refs = entry.get("references", [])
        common = {reference["path"]: reference["sha256"] for reference in references}
        for ref in refs:
            if common.get(ref["path"]) != ref["sha256"]:
                raise ValueError("evaluated skill references must match fixed distributed materials")
        skill = {
            "version": entry["version"], "content_sha256": entry["sha256"],
            "reference_hashes": {ref["path"]: ref["sha256"] for ref in refs},
            "development_evidence_manifest": skill_manifest.get("development_evidence_manifest"),
        }
    return {"files": list(files.values()), "skill": skill, "case_id": case["case_id"],
            "baseline_sha256": baseline["sha256"]}


def prompt(assignment):
    phase, method, skill = (assignment[key] for key in ("phase", "method", "skill_condition"))
    if phase == "preparation":
        task = "公開契約と基準ケースから、同じ構成要素の複数ケースに適用できる準備資産を作成してください。"
    else:
        task = ("case.md の指定propertyを有限境界内で検査し、結論・根拠・仮定・検査の限界を報告してください。"
                "準備資産が配布されていれば内容とケースへの対応を確認してから利用してください。")
    operation_help = {
        "A0": "仕様とコードの読解、検索、静的推論を使ってください。",
        "A1": "Loomモデルには `pub fn check(bound: usize)` を定義してください。",
        "A2": "Rustモデルから上限を読むには `option_env!(\"WMV_BOUND\")`、Cでは `WMV_BOUND` を使ってください。",
        "A3": "Cモデルでは `WMV_BOUND` を使い、変換と探索の実効境界を確認してください。",
    }
    adapter = ""
    if method != "A0":
        adapter = (" 呼び出しには source（有限モデル）、mapping（公開snapshotとの対応と仮定）、"
                   "bound（契約に対応する正の十進整数）を渡してください。"
                   "採用するモデルがあれば、得られた model_asset_id を提出物に記録してください。")
    start = "最初の操作で `read_skill` を呼び、返された資料を読んでください。\n" if skill == "S1" else ""
    return (f"{start}`read_input` で `case.md` と `result-schema.json` を読み、必要な公開資料を参照してください。\n"
            f"{task}\n{operation_help[method]}{adapter}\n"
            f"result-schema.json の {phase} に従うJSONを `submit` で提出してください。")
