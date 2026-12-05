"""Gate, run and release separately metered P3b skill development sessions."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4

from analysis.p3_freeze import check_pilot

from .codex_launch import CLI_VERSION, MODEL, codex_command, run_session, write_json
from .p2_inputs import METHODS, REPO
from .p2_resources import CGROUP_FS, PHASE_LIMITS, TrialScope
from .p3_inputs import METHOD_REFERENCES, PUBLIC_INPUTS, digest, load, pinned_bytes
from .p3_run import (
    broker_class, control_lock, final_submission, found_asset, interrupted_result,
    preflight, read_optional, require_cli_version,
)


P3 = REPO / "protocol/p3"
BASE_ROOT = REPO / "runs/p3/P3b"
RETRY_ROOT = REPO / "runs/p3/P3b-retry-01"
AMENDMENT_PATH = P3 / "skill-draft-amendment-01.json"
REVIEW_AMENDMENT_PATH = P3 / "skill-acceptance-amendment-01.json"
REVIEW_RETRY_AMENDMENT_PATH = P3 / "skill-acceptance-retry-01.json"
REVIEW_RETRY_DIRECTORY = "acceptance-retry-01"
ERRATUM_PATH = P3 / "skill-v2-erratum.json"
ERRATUM_DIRECTORY = "erratum-v2"
ERRATUM_REVIEW_DIRECTORY = "acceptance-v2-01"
RETRY_CAP = 125000
REVIEW_CAP = 100000
REVIEW_RETRY_CAP = 250000
BUDGET_KEYS = {"draft": "draft", "revision": "public_s1_revision", "acceptance": "edit_free_acceptance"}
TOKEN_LIMITS = {"draft": 40000, "revision": 25000, "acceptance": 10000}
OPERATIONS = {
    "A0": {"inspect", "search", "reason", "submit"},
    "A1": {"inspect", "search", "reason", "submit", "verify_loom"},
    "A2": {"inspect", "search", "reason", "submit", "verify_miri_genmc", "verify_genmc_c"},
    "A3": {"inspect", "search", "reason", "submit", "verify_dartagnan"},
}
OBS_FIELDS = {"observation_id", "run_ids", "mechanism", "observation", "applicability"}
VERSION = re.compile(r"v[1-9][0-9]*")
PUBLIC_CASE_ID = re.compile(r"\b(?:P1-[A-Z0-9]{4}|E[AB][0-9]{3})\b")


def required_text(value):
    return isinstance(value, str) and bool(value.strip())


def draft_amendment(root, path, observation_path):
    if path is None:
        if root != BASE_ROOT:
            raise ValueError("the additional draft control root requires --amendment")
        return None
    if root != RETRY_ROOT or path.resolve(strict=True) != AMENDMENT_PATH:
        raise ValueError("the amendment is bound to its fixed P3b retry root and record")
    amendment, checksum = load(path)
    expected = {
        "schema_version": 1, "id": "P3B-DRAFT-AMENDMENT-01", "study_stage": "P3b",
        "authorized_additional_draft_sessions": 1, "token_limit": RETRY_CAP,
        "control_root": "runs/p3/P3b-retry-01", "authorization": "operator_authorized",
    }
    if any(amendment.get(key) != value for key, value in expected.items()):
        raise ValueError("invalid additional P3b draft authorization")
    prior_ref = amendment["prior_draft_record"]
    prior_path = BASE_ROOT / "draft/record.json"
    prior, prior_sha = load(prior_path)
    if (prior_ref != {"path": "runs/p3/P3b/draft/record.json", "sha256": prior_sha}
            or prior.get("study_stage") != "P3b" or prior.get("phase") != "draft"
            or prior.get("run_state") != "finished" or prior.get("stop_reason") != "BUDGET_EXHAUSTED"
            or prior.get("token_limit") != TOKEN_LIMITS["draft"]
            or prior.get("final_submission_file") is not None or prior.get("submission_sha256") is not None):
        raise ValueError("amendment does not match the original stopped draft and its empty submission")
    obs_ref = amendment["approved_observations"]
    obs_path = REPO / "adjudication/p3/P3a-approved-observations.json"
    if (obs_ref != {"path": "adjudication/p3/P3a-approved-observations.json",
                    "sha256": digest(obs_path.read_bytes())}
            or observation_path is not None and observation_path.resolve(strict=True) != obs_path):
        raise ValueError("amendment does not match the approved observation file")
    prior_binding = read_optional(root / "draft/start.json")
    if prior_binding and prior_binding.get("amendment_sha256") != checksum:
        raise ValueError("additional draft is already bound to a different amendment")
    return checksum


def review_amendment(root, path, release_path, draft_sha):
    prior = read_optional(root / "acceptance/start.json")
    if path is None:
        if prior.get("review_amendment_sha256"):
            raise ValueError("the acceptance session is bound to --review-amendment")
        return None
    if root != RETRY_ROOT or path.resolve(strict=True) != REVIEW_AMENDMENT_PATH:
        raise ValueError("the review amendment requires its fixed control root and record")
    amendment, checksum = load(path)
    expected = {
        "schema_version": 1, "id": "P3B-ACCEPTANCE-AMENDMENT-01", "study_stage": "P3b",
        "phase": "acceptance", "authorization": "operator_authorized", "sessions": 1,
        "token_limit": REVIEW_CAP, "prior_token_limit": TOKEN_LIMITS["acceptance"],
        "control_root": str(root.relative_to(REPO)), "draft_amendment_sha256": draft_sha,
        "preregistration_sha256": digest((P3 / "preregistration.json").read_bytes()),
    }
    if any(amendment.get(key) != value for key, value in expected.items()):
        raise ValueError("invalid edit-free acceptance budget amendment")
    ref = amendment["p3c_release"]
    pinned_bytes(ref, "skills/evaluated")
    if release_path is not None and release_path.resolve(strict=True) != REPO / ref["path"]:
        raise ValueError("the review amendment identifies a different P3c release")
    if prior and prior.get("review_amendment_sha256") != checksum:
        raise ValueError("the acceptance session was started with a different budget")
    return checksum


def review_retry_amendment(root, path, release_path, review_sha):
    if path is None:
        return None
    if root != RETRY_ROOT or path.resolve(strict=True) != REVIEW_RETRY_AMENDMENT_PATH:
        raise ValueError("the review retry requires its fixed control root and amendment")
    amendment, checksum = load(path)
    expected = {
        "schema_version": 1, "id": "P3B-ACCEPTANCE-RETRY-01", "study_stage": "P3b",
        "phase": "acceptance", "authorization": "operator_authorized",
        "authorized_additional_review_sessions": 1, "token_limit": REVIEW_RETRY_CAP,
        "control_root": str(root.relative_to(REPO)), "attempt_directory": REVIEW_RETRY_DIRECTORY,
        "review_amendment_sha256": review_sha,
    }
    if not review_sha or any(amendment.get(key) != value for key, value in expected.items()):
        raise ValueError("invalid edit-free acceptance retry authorization")
    original = root / "acceptance/record.json"
    prior, prior_sha = load(original)
    if (amendment.get("prior_acceptance_record") != {
            "path": original.relative_to(REPO).as_posix(), "sha256": prior_sha,
        } or prior.get("study_stage") != "P3b" or prior.get("phase") != "acceptance"
            or prior.get("run_state") != "finished" or prior.get("stop_reason") != "BUDGET_EXHAUSTED"
            or prior.get("token_limit") != REVIEW_CAP or prior.get("review_amendment_sha256") != review_sha
            or prior.get("final_submission_file") is not None or prior.get("submission_sha256") is not None
            or final_submission(original.parent) is not None):
        raise ValueError("retry does not match the original acceptance stopped without a verdict")
    release_ref = amendment["p3c_release"]
    release = json.loads(pinned_bytes(release_ref, "skills/evaluated"))
    if release_path is not None and release_path.resolve(strict=True) != REPO / release_ref["path"]:
        raise ValueError("the review retry identifies a different P3c release")
    _, candidate_sha = completed(root / "draft")
    if (release.get("release_status") != "released_for_P3c"
            or amendment.get("candidate_sha256") != candidate_sha
            or prior.get("candidate_sha256") != candidate_sha or release.get("candidate_sha256") != candidate_sha):
        raise ValueError("retry must point to the identical released candidate")
    audit = amendment["p3c_audit"]
    if audit["path"] != "runs/p3/P3c/acceptance-check.json":
        raise ValueError("the review retry identifies a different P3c audit")
    pinned_bytes(audit, "runs/p3/P3c")
    saved = read_optional(root / REVIEW_RETRY_DIRECTORY / "start.json")
    if saved and saved.get("review_retry_amendment_sha256") != checksum:
        raise ValueError("the acceptance retry was started with a different amendment")
    return checksum


def authorized_erratum(root, path, release_path, review_retry_sha):
    if root != RETRY_ROOT or path.resolve(strict=True) != ERRATUM_PATH or not review_retry_sha:
        raise ValueError("the v2 erratum requires its fixed control root and prior review lineage")
    erratum, checksum = load(path)
    expected = {
        "schema_version": 1, "id": "P3B-V2-ERRATUM", "study_stage": "P3b",
        "authorization": "operator_authorized", "control_root": str(root.relative_to(REPO)),
        "attempt_directory": ERRATUM_REVIEW_DIRECTORY, "authorized_review_sessions": 1, "token_limit": None,
    }
    if any(key not in erratum or erratum[key] != value for key, value in expected.items()):
        raise ValueError("invalid v2 erratum authorization")
    prior_dir = root / REVIEW_RETRY_DIRECTORY
    record = prior_dir / "record.json"
    prior, prior_sha = load(record)
    verdict, verdict_sha = completed(prior_dir)
    if (erratum.get("prior_review_record") != {"path": record.relative_to(REPO).as_posix(), "sha256": prior_sha}
            or prior.get("review_retry_amendment_sha256") != review_retry_sha
            or prior.get("token_limit") != REVIEW_RETRY_CAP or verdict.get("verdict") != "reject"
            or not verdict.get("findings") or erratum.get("prior_verdict_submission_sha256") != verdict_sha):
        raise ValueError("v2 erratum requires the authorized prior review's exact reject verdict")
    release_ref = erratum["v1_release"]
    release = json.loads(pinned_bytes(release_ref, "skills/evaluated"))
    if release_path is not None and release_path.resolve(strict=True) != REPO / release_ref["path"]:
        raise ValueError("the v2 erratum identifies a different P3c release")
    candidate, candidate_sha = completed(root / "draft")
    if (release.get("release_status") != "released_for_P3c" or release.get("candidate_sha256") != candidate_sha
            or prior.get("candidate_sha256") != candidate_sha or erratum.get("v1_candidate_sha256") != candidate_sha):
        raise ValueError("v2 erratum must correct the previously evaluated and reviewed v1 draft")
    audit = erratum["p3c_audit"]
    if audit["path"] != "runs/p3/P3c/acceptance-check.json":
        raise ValueError("the v2 erratum identifies a different P3c audit")
    pinned_bytes(audit, "runs/p3/P3c")
    replacements = erratum["replacements"]
    if set(replacements) != set(METHODS):
        raise ValueError("the deterministic erratum must identify the exact clause for each method")
    for method, change in replacements.items():
        if set(change) != {"old", "new"}:
            raise ValueError("erratum replacements require old and new clauses")
        old, new = change["old"], change["new"]
        entry = candidate["methods"][method]
        if (not required_text(old) or not required_text(new) or not old.startswith("CATの `racy` flag")
                or not new.startswith("CATの `racy` flag") or old == new or len(new) <= len(old)
                or "\n" in old or "\n" in new or entry["body"].count(old) != 1):
            raise ValueError(f"{method} does not contain exactly one authorized CAT clause")
        if entry["body"].encode() != pinned_bytes(release["methods"][method], "skills/evaluated"):
            raise ValueError(f"{method} candidate does not match the released v1 bytes")
        entry["body"] = entry["body"].replace(old, new, 1)
    saved = read_optional(root / ERRATUM_REVIEW_DIRECTORY / "start.json")
    if saved and saved.get("erratum_sha256") != checksum:
        raise ValueError("the v2 review was started with a different erratum")
    return erratum, checksum, candidate


def erratum_candidate(root, authorized, *, create=False):
    erratum, checksum, candidate = authorized
    data = (json.dumps(candidate, ensure_ascii=False, indent=2) + "\n").encode()
    draft_record = read_optional(root / "draft/record.json")
    record = {
        "schema_version": 1, "study_stage": "P3b", "phase": "erratum",
        "mode": "deterministic_local_erratum", "erratum_sha256": checksum,
        "candidate_sha256": digest(data), "v1_candidate_sha256": erratum["v1_candidate_sha256"],
        "v1_release": erratum["v1_release"], "p3c_audit": erratum["p3c_audit"],
        "prior_review_record": erratum["prior_review_record"],
        "prior_verdict_submission_sha256": erratum["prior_verdict_submission_sha256"],
        "amendment_sha256": draft_record["amendment_sha256"],
        "s0_observations_sha256": draft_record["s0_observations_sha256"], "s1_observations_sha256": None,
    }
    directory = root / ERRATUM_DIRECTORY
    if create:
        relative = directory.relative_to(REPO).as_posix()
        install_file(f"{relative}/candidate.json", data)
        install_json(f"{relative}/record.json", record)
    if ((directory / "candidate.json").read_bytes() != data
            or read_optional(directory / "record.json") != record):
        raise ValueError("persisted v2 candidate differs from the deterministic erratum")
    return candidate, record


def verify_erratum_review_input(directory, candidate_sha):
    distribution = read_optional(directory / "inputs.json")
    candidates = [entry["sha256"] for entry in distribution.get("files", [])
                  if entry["path"] == "candidate.json"]
    if candidates != [candidate_sha]:
        raise ValueError("the edit-free review's distributed candidate differs from the persisted v2 bytes")


def observation_rows(blob, stage, validated):
    if (blob.get("schema_version") != 1 or blob.get("study_stage") != stage
            or blob.get("status") != "approved_for_skill_authoring"
            or not required_text(blob.get("approved_by")) or not required_text(blob.get("approved_at"))):
        raise ValueError(f"missing evaluator approval for {stage} observations")
    rows = blob["observations"]
    names = set()
    for row in rows:
        if (set(row) != OBS_FIELDS or any(not required_text(row[key]) for key in OBS_FIELDS - {"run_ids"})
                or not isinstance(row["run_ids"], list) or not row["run_ids"]
                or any(run_id not in validated for run_id in row["run_ids"])):
            raise ValueError(f"invalid sanitized observation for {stage}")
        name = row["observation_id"]
        if name in names:
            raise ValueError(f"duplicate observation ID: {name}")
        names.add(name)
    if not names:
        raise ValueError(f"no approved {stage} observations")
    return rows


def observations(stage, manifest, run_root, grade_root, skill_manifest=None):
    """Check terminal graded evidence in the controller and return only the approved public text."""
    source = P3 / f"{stage}-assignments.json"
    available = check_pilot(stage, source, run_root, grade_root, [skill_manifest] if skill_manifest else [])
    run_ids = {row["run_id"] for row in available["records"].values()}
    for run_id in run_ids:
        directory = run_root / run_id
        terminal = read_optional(directory / "codex-result.json")
        record = read_optional(directory / "record.json")
        agent = record.get("agent", {})
        if (terminal.get("study_stage") != stage or terminal.get("run_id") != run_id
                or terminal.get("model_id") != MODEL or terminal.get("cli_version") != CLI_VERSION
                or agent.get("auth_mode") != "chatgpt" or agent.get("model_provider") != "openai"
                or not agent.get("thread_id") or not agent.get("turn_id")):
            raise ValueError(f"grading evidence does not identify a live {stage} run: {run_id}")
    blob, checksum = load(manifest)
    return observation_rows(blob, stage, run_ids), checksum


def reference_catalog(public):
    common = {row["path"]: row["sha256"] for row in public["fixed_references"]}
    by_method = {
        method: common | {row["path"]: row["sha256"] for row in METHOD_REFERENCES.get(method, [])
                          if not row["path"].endswith("/model.rs.txt")}
        for method in METHODS
    }
    return by_method


def method_documents(candidate, catalogs, observation_ids):
    if set(candidate) != {"methods"} or set(candidate["methods"]) != set(METHODS):
        raise ValueError("skill candidate requires all four methods")
    for method, entry in candidate["methods"].items():
        if set(entry) != {"body", "references", "steps"}:
            raise ValueError(f"{method} candidate fields do not match the format")
        body = entry["body"]
        if not required_text(body) or PUBLIC_CASE_ID.search(body):
            raise ValueError(f"{method} body must be general-purpose Markdown")
        name = f"weak-memory-{method.lower()}"
        frontmatter = body.split("\n---\n", 1)
        if (len(frontmatter) != 2 or not frontmatter[0].startswith("---\n")
                or f"name: {name}" not in frontmatter[0].splitlines()
                or not re.search(r"(?m)^description:\s*\S", frontmatter[0])):
            raise ValueError(f"{method} requires Agent Skills name and description frontmatter")
        declared = set(entry["references"])
        if not declared or not declared <= catalogs[method].keys():
            raise ValueError(f"{method} references must be matching fixed primary materials")
        if not entry["steps"]:
            raise ValueError(f"{method} has no procedure evidence")
        step_ids = set()
        for step in entry["steps"]:
            citations, inputs, operations = map(set, (step["references"], step["observation_ids"], step["operations"]))
            step_id = step["step_id"]
            if (not required_text(step_id) or step_id in step_ids or not required_text(step["mechanism"])
                    or not required_text(step["applicability"]) or not citations or not citations <= declared
                    or not inputs or not inputs <= observation_ids or not operations
                    or not operations <= OPERATIONS[method]):
                raise ValueError(f"invalid procedure evidence in {method}")
            step_ids.add(step_id)
    return candidate["methods"]


def stage_inputs(destination, s0, s1, catalogs, subject, review_audit=None):
    destination.mkdir()
    materials = {}

    def stage(name, data):
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o444)
        materials[name] = {"path": name, "bytes": len(data), "sha256": digest(data)}

    def stage_json(name, value):
        stage(name, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())

    stage_json("observations/S0.json", s0)
    if s1:
        stage_json("observations/S1.json", s1)
    if subject:
        stage_json("candidate.json", subject)
    if review_audit is not None:
        stage_json("observations/P3c-acceptance.json", review_audit)
    for path, checksum in sorted({path: checksum for catalog in catalogs.values()
                                  for path, checksum in catalog.items()}.items()):
        raw = pinned_bytes({"path": path, "sha256": checksum}, "references/preflight")
        stage(path, raw)
        if path.endswith(".pdf"):
            text = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw, check=True,
                                  capture_output=True, timeout=30).stdout
            stage(f"{path}.txt", text)
            materials[f"{path}.txt"]["derived_from_sha256"] = checksum
    return {"files": list(materials.values())}


AUTHOR_INSTRUCTIONS = """配布済みの公開観察と固定一次資料を使い、有限の弱メモリ検証手順を作成してください。
ケース固有の答え、修正差分、完成済みharness、評価用データは含めません。
方法は A0〜A3 です。静的条件 A0 の操作は inspect、search、reason、submit に限ります。
A1 は verify_loom、A2 は verify_miri_genmc と verify_genmc_c、A3 は verify_dartagnan を追加できます。
提出はJSONで、methods 配下に各 A0〜A3 の body、references、steps を含めてください。
body は name が weak-memory-a0〜weak-memory-a3 で description を含む Agent Skills形式のMarkdownです。
references は当該方法の配布済み一次資料のパスを文字列の配列で示してください。
steps の各項目に step_id、observation_ids、mechanism、applicability、operations、references を入れてください。
手順に対応する観察IDと一次資料を示し、仕様、検査可能範囲、観察された問題、許可操作を反映してください。
"""


def task_prompt(phase, catalogs, *, retry=False, amended_review=False, review_retry=False, erratum=False):
    resources = "\n".join(f"{method} = {', '.join(catalogs[method])}" for method in METHODS)
    if phase == "acceptance":
        message = ("candidate.json の評価用skillを編集せず点検してください。根拠、一般性、操作範囲、"
                   "S1読込、情報隔離、形式を確認し、verdict（accept または reject）と"
                   "findings（確認内容）をJSONで提出してください。")
    elif phase == "revision":
        message = ("candidate.json の方法別skillを、採用済み公開S1観察が根拠になる箇所に限って改訂してください。\n"
                   + AUTHOR_INSTRUCTIONS)
    else:
        message = AUTHOR_INSTRUCTIONS
    if erratum:
        return (
            f"{message}\nまず candidate.json と observations/P3c-acceptance.json を read_input で各一回読み、"
            "要点を確認して verdict と findings を早めに submit してください。"
            "点検対象は評価済みv1に承認済みの訂正だけを加えた候補です。"
            "CAT racy の候補対に少なくとも一つの書込みが必要で、原子性と hb の除外条件も合っているか確認してください。"
            "観測トークンで停止する上限はありません。経過時間、Tool CPU、メモリ上限は適用されます。"
            f"\n固定一次資料\n{resources}"
        )
    if review_retry:
        return (
            f"観測トークン上限は {REVIEW_RETRY_CAP:,} です。\n{message}\n"
            "まず candidate.json と observations/P3c-acceptance.json を read_input で各一回読み、"
            "判定に必要な場合だけ該当する承認済み観察または一次資料を確認してください。"
            "再読や補足調査の前に、根拠を添えた完全な verdict と findings を submit してください。"
            f"\n固定一次資料\n{resources}"
        )
    limit = REVIEW_CAP if amended_review else RETRY_CAP if retry else TOKEN_LIMITS[phase]
    if amended_review:
        research = (
            "まず read_input で candidate.json と observations/P3c-acceptance.json を読み、"
            "配布済み観察と必要な固定資料を指定して確認してください。"
            "上限前に verdict と findings を submit し、候補の編集は行わないでください。"
        )
        return f"観測トークン上限は {limit:,} です。{research}\n固定一次資料\n{resources}\n{message}"
    research = (
        "最初に observations/S0.json を read_input で読み、既知のパスから必要な一次資料だけを直接読んでください。"
        "PDFの本文を確認する場合は対応する .pdf.txt を使ってください。"
        if retry else "承認済み観察を優先し、一次資料は該当箇所を search_input で確認してください。"
    )
    priority = (
        f"このセッションの観測トークン上限は {limit:,} です。{research}"
        "上限まで余裕があるうちに、必須項目をすべて含む最初の提出物を submit してください。"
        "追加のセッションはありません。"
    )
    if retry:
        return f"{priority}\n固定一次資料\n{resources}\n{message}"
    return f"まず list_inputs で配布一覧を確認してください。\n{priority}\n固定一次資料\n{resources}\n{message}"


def input_broker(inputs, distributed, *, retry):
    base = broker_class("trial", "InputBroker")
    if retry:
        class RetryInputBroker(base):
            def __init__(self, root, manifest):
                super().__init__(root, manifest)
                self._actions.pop("search_input")

        return RetryInputBroker(inputs, distributed)
    return base(inputs, distributed)


def completed(directory):
    envelope = read_optional(directory / "record.json")
    run = read_optional(directory / "codex-result.json")
    stop = run.get("stop_reason")
    special_acceptance = directory.name in {REVIEW_RETRY_DIRECTORY, ERRATUM_REVIEW_DIRECTORY}
    phase = "acceptance" if special_acceptance else directory.name
    if (envelope.get("run_state") != "finished" or envelope.get("stop_reason") != stop
            or stop not in {"REVIEW_COMPLETED", "BUDGET_EXHAUSTED"}
            or envelope.get("study_stage") != "P3b" or envelope.get("phase") != phase
            or special_acceptance and envelope.get("attempt_directory") != directory.name
            or run.get("study_stage") != "P3b" or not run.get("run_id")
            or envelope.get("run_id") != run.get("run_id")):
        raise ValueError(f"{directory.name} has no completed review and submission")
    submission = final_submission(directory)
    data = found_asset(directory, submission)
    if (not data or digest(data) != envelope.get("submission_sha256")
            or f"assets/{submission['path']}" != envelope.get("final_submission_file")
            or envelope["final_submission_file"] != run.get("final_submission_file")):
        raise ValueError(f"{directory.name} final submission failed integrity verification")
    payload = json.loads(data)
    if not isinstance(payload, dict):
        raise ValueError(f"{directory.name} submission must be a JSON object")
    return payload, digest(data)


def released_skill(root, path):
    if path is None:
        raise ValueError("the P3c release manifest is required")
    candidate, checksum = completed(root / "draft")
    release, _ = load(path)
    if (release.get("release_status") != "released_for_P3c"
            or release.get("candidate_sha256") != checksum or set(release.get("methods", {})) != set(METHODS)):
        raise ValueError("manifest does not identify the released P3c draft")
    versions = set()
    for method, item in release["methods"].items():
        body = pinned_bytes(item, "skills/evaluated")
        if body != candidate["methods"][method]["body"].encode():
            raise ValueError("P3c release skill differs from the draft")
        versions.add(item["version"])
    if len(versions) != 1:
        raise ValueError("P3c release must identify one version")
    return versions.pop()


def receipt(directory, state, result):
    submission = final_submission(directory)
    data = found_asset(directory, submission)
    write_json(directory / "record.json", {
        **state, "run_state": "finished", "usage": result.get("usage", {}),
        "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger"),
        "submission_sha256": digest(data) if data else None,
        "final_submission_file": f"assets/{submission['path']}" if data else None,
    })


def recover(root, phase, review_retry=False, erratum=False):
    directory = root / (ERRATUM_REVIEW_DIRECTORY if erratum else REVIEW_RETRY_DIRECTORY if review_retry else phase)
    state = read_optional(directory / "start.json")
    if not state:
        return {"phase": phase, "state": "not_started"}
    recorded = read_optional(directory / "record.json")
    if recorded:
        return recorded
    cgroup = Path(state["cgroup_path"])
    if not cgroup.is_relative_to(CGROUP_FS) or cgroup.name != f"trial-{state['run_id']}":
        raise ValueError("invalid authoring cgroup evidence")
    events = cgroup / "cgroup.events"
    if events.is_file() and "populated 1" in events.read_text().splitlines():
        return {"phase": phase, "state": "processes_remain", "run_id": state["run_id"]}
    for name in ("codex-result.json.tmp", "record.json.tmp"):
        (directory / name).unlink(missing_ok=True)
    result = read_optional(directory / "codex-result.json")
    if not result:
        result = interrupted_result(directory, "authoring_worker_interrupted")
        write_json(directory / "codex-result.json", result)
    receipt(directory, state, result)
    return read_optional(directory / "record.json")


def run(root, phase, args, amendment_sha, review_sha, review_retry_sha=None, authorized=None):
    erratum = authorized is not None
    review_retry = phase == "acceptance" and review_retry_sha is not None
    directory = root / (ERRATUM_REVIEW_DIRECTORY if erratum else REVIEW_RETRY_DIRECTORY if review_retry else phase)
    if directory.exists():
        raise ValueError("the registered session for this phase already has a record directory")
    if not args.execute_live:
        raise ValueError("live execution requires the operator to set --execute-live")
    s0, s0_sha = observations("P3a", args.observations, args.p3a_runs, args.p3a_grades)
    s1, s1_sha = [], None
    subject = subject_sha = None
    review_audit = None
    if phase != "draft":
        released_skill(root, args.released_skill_manifest)
    if phase == "revision" or phase == "acceptance" and args.subject == "revision":
        if not args.s1_observations:
            raise ValueError("revised skill requires approved S1 observations")
        s1, s1_sha = observations("P3c", args.s1_observations, args.p3c_runs, args.p3c_grades,
                                  args.released_skill_manifest)
    if phase == "acceptance":
        audit = check_pilot("P3c", P3 / "P3c-assignments.json", args.p3c_runs, args.p3c_grades,
                            [args.released_skill_manifest])
        if erratum or review_retry:
            amendment = authorized[0] if erratum else load(REVIEW_RETRY_AMENDMENT_PATH)[0]
            if json.loads(pinned_bytes(amendment["p3c_audit"], "runs/p3/P3c")) != audit:
                raise ValueError("approved P3c audit differs from current records")
        review_audit = {
            "study_stage": audit["study_stage"],
            "release_manifest_sha256": digest(args.released_skill_manifest.read_bytes()),
            "phase_summary": {
                stage_phase: {key: value for key, value in counts.items() if key != "token_cap_reached_run_ids"}
                for stage_phase, counts in audit["phase_summary"].items()
            },
        }
    if erratum:
        subject, erratum_record = erratum_candidate(root, authorized)
        subject_sha = erratum_record["candidate_sha256"]
        if erratum_record["s0_observations_sha256"] != s0_sha:
            raise ValueError("the v2 review must use the original approved observations")
    elif phase != "draft":
        subject_name = "draft" if phase == "revision" else args.subject
        subject, subject_sha = completed(root / subject_name)
    registration = load(P3 / "preregistration.json")[0]
    registered = registration["skill_development_budget"][BUDGET_KEYS[phase]]
    if registered != {"sessions": 1, "tokens": TOKEN_LIMITS[phase]}:
        raise ValueError("skill session budget differs from the preregistration")
    retry = phase == "draft" and amendment_sha is not None
    amended_review = phase == "acceptance" and review_sha is not None
    token_limit = (None if erratum else REVIEW_RETRY_CAP if review_retry else REVIEW_CAP if amended_review
                   else RETRY_CAP if retry else TOKEN_LIMITS[phase])
    public = load(PUBLIC_INPUTS)[0]
    catalogs = reference_catalog(public)
    if subject:
        ids = {row["observation_id"] for row in s0 + s1}
        method_documents(subject, catalogs, ids)
    require_cli_version()
    quota, account = preflight(root, 20)
    if quota.status != "available":
        return {"phase": phase, "state": "waiting", "preflight": account}
    limits = PHASE_LIMITS["preparation"]
    run_id = str(uuid4())
    with TemporaryDirectory(prefix="wmv-p3b-") as scratch:
        scratch = Path(scratch)
        cwd = scratch / "control"
        cwd.mkdir()
        inputs = scratch / "inputs"
        distributed = stage_inputs(inputs, s0, s1, catalogs, subject, review_audit)
        broker = input_broker(inputs, distributed, retry=retry or amended_review)
        trial = TrialScope().trial(run_id, limits["memory_bytes"])
        try:
            directory.mkdir(mode=0o700)
            state = {
                "study_stage": "P3b", "phase": phase, "run_id": run_id,
                "token_limit": token_limit, "cgroup_path": str(trial.path),
                "s0_observations_sha256": s0_sha, "s1_observations_sha256": s1_sha,
                "candidate_sha256": subject_sha, "preflight": account, "amendment_sha256": amendment_sha,
            }
            if amended_review:
                state["review_amendment_sha256"] = review_sha
            if review_retry:
                state["review_retry_amendment_sha256"] = review_retry_sha
                state["attempt_directory"] = directory.name
            if erratum:
                state["erratum_sha256"] = authorized[1]
            write_json(directory / "start.json", state)
            write_json(directory / "run-checkpoint.json", {"token_limit": state["token_limit"]})
            write_json(directory / "inputs.json", distributed)
            # A fresh, ephemeral App Server only sees this staged broker and prompt.
            prompt = task_prompt(phase, catalogs, retry=retry, amended_review=amended_review,
                                 review_retry=review_retry, erratum=erratum)
            (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
            result = asyncio.run(run_session(
                run_id=run_id, run_directory=directory, cwd=cwd, command=codex_command(),
                prompt=prompt, broker=broker, cgroup=trial, expected_workspace_id=os.environ.get("WMV_P2_WORKSPACE_ID"),
                token_limit=state["token_limit"], elapsed_limit_seconds=limits["elapsed_seconds"],
                tool_cpu_limit_seconds=limits["tool_cpu_seconds"], study_stage="P3b",
            ))
            receipt(directory, state, result)
        finally:
            trial.recover_after_exit()
            trial.remove()
    return read_optional(directory / "record.json")


def install_file(relative, data):
    target = REPO / relative
    if target.resolve() != target:
        raise ValueError(f"skill output path is a symlink: {relative}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file():
        if target.read_bytes() != data:
            raise ValueError(f"skill version would overwrite different bytes: {relative}")
    else:
        with TemporaryDirectory(dir=target.parent, prefix=".skill-publish-") as scratch:
            staged = Path(scratch) / target.name
            with staged.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(staged, target)
    return {"path": relative, "sha256": digest(data)}


def install_json(relative, value):
    return install_file(relative, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def publish(root, args, amendment_sha, review_amendment_sha, review_retry_sha=None, authorized=None):
    review, review_sha = load(args.review)
    if authorized:
        candidate, candidate_run = erratum_candidate(root, authorized)
        candidate_sha = candidate_run["candidate_sha256"]
    else:
        candidate, candidate_sha = completed(root / args.subject)
        candidate_run = read_optional(root / args.subject / "record.json")
    if candidate_run.get("amendment_sha256") != amendment_sha:
        raise ValueError("candidate is bound to a different amendment")
    version = review["version"]
    decision = review["decision"]
    if (review.get("schema_version") != 1 or not VERSION.fullmatch(version)
            or not required_text(review.get("reviewer")) or not required_text(review.get("reviewed_at"))
            or not required_text(review.get("rationale")) or review.get("candidate_sha256") != candidate_sha
            or decision not in {"release_p3c", "accept_main"}):
        raise ValueError("parent review must approve these exact candidate bytes")
    accepted_hash = None
    if decision == "release_p3c":
        if args.subject != "draft" or review_amendment_sha is not None or authorized:
            raise ValueError("P3c can only start with the draft approved by the parent")
    else:
        released_version = released_skill(root, args.released_skill_manifest)
        if (args.subject == "draft") != (version == released_version):
            raise ValueError("the unchanged draft keeps the released version and a revision needs a new version")
        if authorized and version != "v2":
            raise ValueError("the approved erratum uses version v2")
        directory = root / (ERRATUM_REVIEW_DIRECTORY if authorized else REVIEW_RETRY_DIRECTORY if review_retry_sha
                            else "acceptance")
        assessment, accepted_hash = completed(directory)
        acceptance = read_optional(directory / "record.json")
        if (acceptance.get("candidate_sha256") != candidate_sha or assessment.get("verdict") != "accept"
                or not assessment.get("findings")
                or acceptance.get("review_amendment_sha256") != review_amendment_sha
                or acceptance.get("review_retry_amendment_sha256") != review_retry_sha
                or review_retry_sha is not None and "token_limit" not in acceptance
                or review_retry_sha is not None and acceptance["token_limit"] != (None if authorized else REVIEW_RETRY_CAP)
                or authorized and acceptance.get("erratum_sha256") != authorized[1]
                or review.get("acceptance_sha256") != accepted_hash):
            raise ValueError("main version requires the matching edit-free acceptance verdict")
        if authorized:
            verify_erratum_review_input(directory, candidate_sha)

    s0, s0_sha = observations("P3a", args.observations, args.p3a_runs, args.p3a_grades)
    s1, s1_sha = [], None
    if args.subject == "revision":
        if not args.s1_observations or not args.released_skill_manifest:
            raise ValueError("revised publication requires approved S1 observations")
        s1, s1_sha = observations("P3c", args.s1_observations, args.p3c_runs, args.p3c_grades,
                                  args.released_skill_manifest)
    if (candidate_run["s0_observations_sha256"], candidate_run["s1_observations_sha256"]) != (s0_sha, s1_sha):
        raise ValueError("approved observations differ from the author's session")
    ids = {row["observation_id"] for row in s0 + s1}
    if len(ids) != len(s0) + len(s1):
        raise ValueError("S0 and S1 observation identifiers must be disjoint")
    catalogs = reference_catalog(load(PUBLIC_INPUTS)[0])
    methods = method_documents(candidate, catalogs, ids)
    evidence = install_json(f"skill_evidence/{version}/procedures.json", {
        "candidate_sha256": candidate_sha, "s0_observations_sha256": s0_sha,
        "s1_observations_sha256": s1_sha, "observations": s0 + s1,
        "amendment_sha256": amendment_sha,
        **({"erratum": candidate_run} if authorized else {}),
        "methods": {method: content["steps"] for method, content in methods.items()},
    })
    files = {}
    for method, content in methods.items():
        path = f"skills/evaluated/{version}/weak-memory-{method.lower()}/SKILL.md"
        files[method] = {
            **install_file(path, content["body"].encode()), "version": version,
            "references": [{"path": ref, "sha256": catalogs[method][ref]} for ref in content["references"]],
        }
    status = "released_for_P3c" if decision == "release_p3c" else "accepted_for_main"
    manifest = {
        "schema_version": 1, "release_status": status, "candidate_sha256": candidate_sha,
        "review_sha256": review_sha, "acceptance_sha256": accepted_hash,
        "amendment_sha256": amendment_sha,
        "development_evidence_manifest": evidence["path"], "development_evidence_sha256": evidence["sha256"],
        "methods": files,
    }
    if review_amendment_sha is not None:
        manifest["review_amendment_sha256"] = review_amendment_sha
    if review_retry_sha is not None:
        manifest["review_retry_amendment_sha256"] = review_retry_sha
    if authorized:
        manifest["erratum_sha256"] = authorized[1]
        manifest["erratum_artifact"] = {
            "path": (root / ERRATUM_DIRECTORY / "record.json").relative_to(REPO).as_posix(),
            "sha256": digest((root / ERRATUM_DIRECTORY / "record.json").read_bytes()),
        }
    return install_json(f"skills/evaluated/{version}/{status}.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=("run", "collect", "publish", "prepare-erratum"))
    parser.add_argument("--phase", choices=TOKEN_LIMITS)
    parser.add_argument("--subject", choices=("draft", "revision", "erratum"), default="draft")
    parser.add_argument("--execute-live", action="store_true")
    parser.add_argument("--amendment", type=Path, help="Fixed operator record authorizing the one additional draft")
    parser.add_argument("--review-amendment", type=Path, help="Fixed operator record setting the edit-free review cap")
    parser.add_argument("--review-retry-amendment", type=Path, help="Fixed operator authorization for one extra review")
    parser.add_argument("--erratum", type=Path, help="Fixed operator authorization for the deterministic v2 correction")
    parser.add_argument("--observations", type=Path)
    parser.add_argument("--s1-observations", type=Path)
    parser.add_argument("--released-skill-manifest", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--p3a-runs", type=Path, default=REPO / "runs/p3/P3a/runs")
    parser.add_argument("--p3c-runs", type=Path, default=REPO / "runs/p3/P3c/runs")
    parser.add_argument("--p3a-grades", type=Path, default=REPO / "adjudication/p3/P3a")
    parser.add_argument("--p3c-grades", type=Path, default=REPO / "adjudication/p3/P3c")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action in {"run", "collect"} and not args.phase:
        parser.error("--phase is required")
    if args.action in {"run", "publish"} and args.observations is None:
        parser.error("--observations from the evaluator is required")
    if args.action == "run" and not args.execute_live:
        parser.error("run requires --execute-live")
    if args.action == "publish" and args.review is None:
        parser.error("publish requires the parent review")
    if args.erratum:
        if args.action != "prepare-erratum" and (args.subject != "erratum"
                or args.action != "publish" and args.phase != "acceptance"):
            parser.error("--erratum applies only to its preparation or independent acceptance")
    elif args.action == "prepare-erratum" or args.subject == "erratum":
        parser.error("the v2 correction requires --erratum")
    amendment_sha = draft_amendment(root, args.amendment, args.observations)
    if args.review_amendment and args.action != "publish" and args.phase != "acceptance":
        parser.error("--review-amendment applies only to acceptance")
    if args.review_retry_amendment and ((args.action != "publish" and args.phase != "acceptance")
                                        or args.subject != "draft"):
        parser.error("--review-retry-amendment applies only to the released draft's acceptance")
    review_path = args.review_amendment or (REVIEW_AMENDMENT_PATH if args.review_retry_amendment or args.erratum else None)
    review_sha = (review_amendment(root, review_path, args.released_skill_manifest, amendment_sha)
                  if args.action in {"publish", "prepare-erratum"} or args.phase == "acceptance" else None)
    retry_path = args.review_retry_amendment or (REVIEW_RETRY_AMENDMENT_PATH if args.erratum else None)
    review_retry_sha = review_retry_amendment(root, retry_path, args.released_skill_manifest, review_sha)
    authorized = (authorized_erratum(root, args.erratum, args.released_skill_manifest, review_retry_sha)
                  if args.erratum else None)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with control_lock(root, "authoring", blocking=False) as acquired:
        if not acquired:
            output = {"state": "active"}
        elif args.action == "collect":
            output = recover(root, args.phase, review_retry=review_retry_sha is not None, erratum=authorized is not None)
        elif args.action == "run":
            output = run(root, args.phase, args, amendment_sha, review_sha, review_retry_sha, authorized)
        elif args.action == "prepare-erratum":
            _, output = erratum_candidate(root, authorized, create=True)
        else:
            output = publish(root, args, amendment_sha, review_sha, review_retry_sha, authorized)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
