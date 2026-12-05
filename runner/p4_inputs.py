"""Validate and stage the frozen inputs for one Evaluation A E0 trial."""

from itertools import product
import json
from pathlib import Path, PurePosixPath
import subprocess
from tempfile import TemporaryDirectory

from .p2_inputs import METHODS, REPO, SKILL_CONDITIONS
from .p3_inputs import METHOD_REFERENCES, PUBLIC_INPUTS, RESULT_SCHEMA, digest, pinned_bytes


FROZEN_PATH = REPO / "adjudication/p3/P3c-frozen-manifest.json"
FROZEN_SHA256 = "6e03914026efee954eb9b36b34e5ce89b61980b0266577af5d7a94fdf02c8064"
CASES = {"EA001": "T01", "EA002": "T02", "EA003": "T08", "EA004": "T11"}
SKILL_PATH = "skill/SKILL.md"
SCHEMA_PATH = "result-schema.json"
PHASE = "preparation"


def _pinned_json(reference):
    return json.loads(pinned_bytes(reference, Path()))


def load_frozen():
    """Read the evaluator-only source without granting execution to its rows."""
    data = FROZEN_PATH.read_bytes()
    if digest(data) != FROZEN_SHA256:
        raise ValueError("P3c frozen manifest SHA-256 changed")
    manifest = json.loads(data)
    decision = _pinned_json(manifest["decision"])
    if (manifest["execution_allowed"] is not False
            or manifest["distribution"] != "evaluator_only"
            or manifest["status"] != "frozen_after_P3c"
            or decision["status"] != "approved_for_freeze"
            or decision["id"] != manifest["freeze_id"]
            or decision["accepted_skill"] != manifest["skill"]["accepted"]
            or decision["main_stopping_amendment"] != manifest["main_stopping_amendment"]):
        raise ValueError("P3c decision and frozen manifest disagree")
    amendment = _pinned_json(manifest["main_stopping_amendment"])
    if (amendment["id"] != "P3-main-stopping-amendment-03"
            or amendment["phases"][PHASE] != manifest["runtime_limits_by_phase"][PHASE]
            or any(amendment["schedule"][key] != manifest["schedule"][key]
                   for key in ("concurrency", "minimum_remaining_percent"))):
        raise ValueError("P4 requires the frozen stopping amendment 03")
    return manifest


def _e0_rows(manifest):
    return [row for row in manifest["assignments"]
            if (row["evaluation"], row["stage"]) == ("A", "E0")]


def _common_references():
    public = json.loads(PUBLIC_INPUTS.read_bytes())
    return public["fixed_references"] + public["calibration_files"]


def _material(manifest, row, skill_manifest, common, cache):
    case, method, condition = (row[key] for key in ("case_id", "method", "skill_condition"))
    delivery = manifest["delivery_allowlists"][row["assignment_id"]]
    serialized = json.dumps(delivery, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), allow_nan=False).encode()
    identity_fields = ("assignment_id", "stage", "component", "case_id",
                       "change_id", "method", "skill_condition")
    if (digest(serialized) != row["delivery_sha256"]
            or any(delivery[key] != row[key] for key in identity_fields)
            or delivery["limits"] != manifest["runtime_limits_by_phase"][PHASE]
            or delivery["phase"] != PHASE or delivery["upstream_assets"]):
        raise ValueError(f"invalid E0 delivery for {row['assignment_id']}")

    baseline = f"inputs/baseline/{case}"
    case_files = {
        f"{baseline}/{name}": f"benchmark/sealed/design/eval-a/{baseline}/{name}"
        for name in ("case.json", "snapshot.c", "contract.md")
    }
    references = {ref["path"]: ref["sha256"]
                  for ref in common + METHOD_REFERENCES.get(method, [])}
    expected = case_files | {path: path for path in references}
    skill = None
    if condition == "S1":
        selected = skill_manifest["methods"][method]
        ref_hashes = {ref["path"]: ref["sha256"] for ref in selected["references"]}
        if (selected["version"] != "v2"
                or any(references.get(path) != sha for path, sha in ref_hashes.items())):
            raise ValueError(f"accepted {method} skill does not match frozen references")
        expected[SKILL_PATH] = selected["path"]
        skill = {"version": selected["version"], "content_sha256": selected["sha256"],
                 "reference_hashes": ref_hashes}

    files = {}
    for reference in delivery["files"]:
        target, source, sha = (reference[key] for key in ("destination", "path", "sha256"))
        path = PurePosixPath(target)
        if (path.is_absolute() or not path.parts or ".." in path.parts
                or str(path) != target or target in files or expected.get(target) != source):
            raise ValueError(f"invalid E0 delivery path {target!r}")
        if (target in references and sha != references[target]
                or target == SKILL_PATH and sha != skill["content_sha256"]):
            raise ValueError(f"E0 delivery has an unexpected digest for {target!r}")
        key = source, sha
        if key not in cache:
            cache[key] = pinned_bytes(reference, Path())
        files[target] = (cache[key], sha)
    if files.keys() != expected.keys():
        raise ValueError(f"incomplete E0 delivery for {row['assignment_id']}")

    schema = manifest["generated_file_catalog"][SCHEMA_PATH].encode()
    schema_digest = digest(schema)
    if (delivery["generated_files"] != [{"path": SCHEMA_PATH, "sha256": schema_digest}]
            or json.loads(schema) != RESULT_SCHEMA):
        raise ValueError("invalid frozen E0 result schema")
    files[SCHEMA_PATH] = (schema, schema_digest)
    snapshot_sha = files[f"{baseline}/snapshot.c"][1]
    metadata = json.loads(files[f"{baseline}/case.json"][0])
    if (metadata["id"] != case or metadata["baseline_id"] != case
            or metadata["target_id"] != row["component"]
            or metadata["snapshot_sha256"] != snapshot_sha):
        raise ValueError(f"public baseline metadata disagrees with {row['assignment_id']}")
    return files, skill, snapshot_sha


def _accepted_skill(manifest):
    skill = _pinned_json(manifest["skill"]["accepted"])
    if skill["release_status"] != "accepted_for_main" or set(skill["methods"]) != set(METHODS):
        raise ValueError("E0 requires all accepted v2 skill methods")
    return skill


def validated_assignments(manifest):
    """Check all E0 slots and their pinned sources, then return them in launch order."""
    rows = sorted(_e0_rows(manifest), key=lambda row: row["launch_rank"])
    expected = set(product(CASES, METHODS, SKILL_CONDITIONS, range(1, 6)))
    observed = {(row["case_id"], row["method"], row["skill_condition"], row["replicate"])
                for row in rows}
    if (observed != expected or len(rows) != len(expected)
            or [row["launch_rank"] for row in rows] != list(range(1, len(expected) + 1))):
        raise ValueError("E0 must contain 160 distinct allocations in frozen launch order")
    skill, common, cache = _accepted_skill(manifest), _common_references(), {}
    for row in rows:
        case, method, condition, replicate = (row[key] for key in (
            "case_id", "method", "skill_condition", "replicate",
        ))
        if (row["assignment_id"] != f"A-E0-{case}-R{replicate:02}-{method}-{condition}"
                or row["component"] != CASES[case] or row["change_id"] is not None):
            raise ValueError(f"invalid E0 identity for {row['assignment_id']}")
        _material(manifest, row, skill, common, cache)
    return [dict(row, phase=PHASE) for row in rows]


def stage(manifest, assignment, destination):
    """Recheck the selected inputs and publish a new, neutral trial input tree."""
    row = next((row for row in _e0_rows(manifest)
                if row["assignment_id"] == assignment["assignment_id"]), None)
    if row is None or assignment != dict(row, phase=PHASE):
        raise ValueError("input staging requires an exact frozen E0 assignment")
    files, skill, snapshot_sha = _material(
        manifest, row, _accepted_skill(manifest), _common_references(), {},
    )
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with TemporaryDirectory(prefix=".p4-input-", dir=destination.parent) as scratch:
        staged = Path(scratch) / "input"
        staged.mkdir(mode=0o700)
        for name, (data, _) in files.items():
            target = staged / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o444)
        staged.rename(destination)
    return {
        "study_stage": "P4", "phase": PHASE, "assignment_id": row["assignment_id"],
        "case_id": row["case_id"], "baseline_sha256": snapshot_sha,
        "frozen_manifest_sha256": FROZEN_SHA256, "delivery_sha256": row["delivery_sha256"],
        "skill": skill,
        "files": [{"path": name, "bytes": len(data), "sha256": sha}
                  for name, (data, sha) in files.items()],
    }


def input_broker(base_class, destination, distribution):
    class E0InputBroker(base_class):
        def read_input(self, name):
            if not isinstance(name, str) or not name.endswith(".pdf") or name not in self._data:
                return super().read_input(name)
            try:
                result = subprocess.run(
                    ["pdftotext", "-layout", "-", "-"], input=self._data[name],
                    capture_output=True, check=True, timeout=30,
                )
                return result.stdout.decode("utf-8")
            except (OSError, subprocess.SubprocessError, UnicodeDecodeError) as error:
                raise PermissionError("input_pdf_text_unavailable") from error

        def read_skill(self):
            result = super().read_skill()
            return {**result, "version": distribution["skill"]["version"],
                    "observation_scope": "full pinned SKILL.md content returned by read_skill"}

    return E0InputBroker(destination, distribution)


def prompt(assignment):
    case, method, condition = (assignment[key] for key in ("case_id", "method", "skill_condition"))
    baseline = f"inputs/baseline/{case}"
    skill = ("最初の操作で `read_skill` を呼び、返された当該手法のv2を読んでください。\n"
             if condition == "S1" else "")
    method_help = {
        "A0": "静的に仕様とソースを確認し、不変条件表、ソース参照、再確認項目を含む対象固有のメモを作成してください。",
        "A1": "Loomの有限モデルに `pub fn check(bound: usize)` を定義してください。",
        "A2": "GenMC系の有限モデルでRustは `option_env!(\"WMV_BOUND\")`、Cは `WMV_BOUND` を使えます。",
        "A3": "Dartagnanに渡すCの有限モデルでは `WMV_BOUND` と実効の探索境界を確認してください。",
    }
    verifier_help = (
        "検証器を呼ぶ場合は、有限モデルの source、公開snapshotとの対応・仮定を記した mapping、"
        "契約に対応する正の十進整数の bound を渡してください。採用するモデルの model_asset_id を提出に含めてください。\n"
        if method != "A0" else ""
    )
    return (
        f"{skill}公開基準 {case} の `{baseline}/case.json`、`{baseline}/snapshot.c`、"
        f"`{baseline}/contract.md` と `{SCHEMA_PATH}` を `read_input` で読んでください。\n"
        "同じ構成要素の後続評価に使う準備資産を作成してください。公開基準と配布済みの固定資料を使い、"
        "対象ソースと契約の対応、メモリ順序、仮定と検査の境界を記録してください。"
        "有限モデルで契約に反する実行を観測した場合はモデル内のイベント列と検査境界を記録してください。\n"
        f"{method_help[method]}\n{verifier_help}"
        "`result-schema.json` の preparation に従い、準備資産または失敗理由を `submit` で提出してください。"
    )
