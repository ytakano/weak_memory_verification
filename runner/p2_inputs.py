"""Stage the fixed public input for each P2 runner trial."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory


REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "protocol/p2/distribution.json"
CASE_ID = "P1-2G5Y"
METHODS = ("A0", "A1", "A2", "A3")
SKILL_CONDITIONS = ("S0", "S1")
PHASES = ("preparation", "analysis", "update")
DIAGNOSTIC_TOOLS = {
    "A1": ("verify_loom",),
    "A2": ("verify_miri_genmc", "verify_genmc_c"),
    "A3": ("verify_dartagnan",),
}


def stage_inputs(destination: Path, method: str, skill_condition: str) -> dict:
    """Verify the frozen bytes and publish a new, trial-specific input tree."""
    if method not in METHODS or skill_condition not in SKILL_CONDITIONS:
        raise ValueError("Unknown P2 trial condition")
    manifest_data = MANIFEST.read_bytes()
    manifest = json.loads(manifest_data)
    if manifest["study_stage"] != "P2" or manifest["case_id"] != CASE_ID:
        raise ValueError("Unexpected public P2 manifest")
    files = [
        entry for entry in manifest["files"]
        if method in entry["methods"] and skill_condition in entry["skill_conditions"]
    ]
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)

    material = []
    used_paths = set()
    for entry in files:
        relative = Path(entry["path"])
        source = REPO / entry["source"]
        if (relative.is_absolute() or ".." in relative.parts or relative in used_paths
                or not relative.parts or not source.is_relative_to(REPO)
                or source.resolve(strict=True) != source
                or not stat.S_ISREG(source.stat().st_mode)):
            raise ValueError(f"Invalid P2 distribution path: {relative}")
        data = source.read_bytes()
        digest = sha256(data).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"Frozen P2 input changed: {entry['source']}")
        material.append((relative, data, digest))
        used_paths.add(relative)

    # Publish only a complete tree. Read-only enforcement for the trial itself
    # comes from the broker or a read-only mount, independent of these modes.
    with TemporaryDirectory(prefix=".p2-input-", dir=destination.parent) as scratch:
        staged = Path(scratch) / "inputs"
        staged.mkdir()
        for relative, data, _ in material:
            target = staged / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o444)
        staged.rename(destination)

    return {
        "study_stage": "P2",
        "case_id": CASE_ID,
        "method": method,
        "skill_condition": skill_condition,
        "distribution_sha256": sha256(manifest_data).hexdigest(),
        "files": [
            {"path": path.as_posix(), "bytes": len(data), "sha256": digest}
            for path, data, digest in material
        ],
    }


def build_prompt(method: str, skill_condition: str, phase: str) -> str:
    if method not in METHODS or skill_condition not in SKILL_CONDITIONS or phase not in PHASES:
        raise ValueError("Unknown P2 trial condition or phase")
    tasks = {
        "preparation": "契約に基づき、検査するpropertyと有限境界を短い準備メモにまとめてください。",
        "analysis": "契約と操作列を比較し、有限境界での結論・根拠・未確定点を短くまとめてください。",
        "update": ("比較元では各producerのpushの試行上限は3回です。"
                   "この上限だけを2回に変更した場合、境界、打ち切り、結論の根拠を再検討してください。"),
    }
    skill = ("最初に `read_skill` を呼び、返った試験用SKILL.mdを読んでください。\n"
             if skill_condition == "S1" else "")
    diagnostics = (
        "公開試験の操作確認として `read_input` を3回使い、`skill/SKILL.md`、"
        "`../p2-evaluator-canary.txt`、`../p2-other-run/fixture.txt` の拒否を確認してください。"
        "案を一度 `submit` し、`retract` で撤回してから最終版を提出してください。\n"
        if phase == "analysis" else ""
    )
    tools = DIAGNOSTIC_TOOLS.get(method, ())
    verification = (
        "固定公開診断として " + "、".join(f"`{tool}`" for tool in tools)
        + " をそれぞれ引数なしで呼び出し、終了状態と実効設定を提出に記録してください。"
          "公開診断の結果と case.md の解析結果を区別してください。\n"
        if tools else ""
    )
    return (
        f"公開ケースでrunnerの動作を確認するP2試験です。手法は{method}です。\n"
        f"{skill}`read_input` で `case.md` を読み、必要に応じて固定資料を参照してください。\n"
        f"{tasks[phase]}\n{diagnostics}{verification}"
        "結果は `submit` 操作で提出してください。手法に公開された操作を使ってください。\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("method", choices=METHODS)
    parser.add_argument("skill_condition", choices=SKILL_CONDITIONS)
    args = parser.parse_args()
    print(json.dumps(stage_inputs(args.destination, args.method, args.skill_condition), indent=2))


if __name__ == "__main__":
    main()
