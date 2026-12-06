"""Run and publish separately metered, isolated P3-rerun-01 skill authoring."""

import argparse
import asyncio
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from . import p3_skill as original
from .codex_launch import codex_command, codex_environment, utc_now
from .p2_inputs import REPO
from .p2_resources import CGROUP_FS, TrialScope
from .p3_inputs import digest, load, pinned_bytes
from .p3_run import control_lock, final_submission, found_asset, read_optional, require_cli_version
from .p4_run import boot_id, interrupted_result, recovered_sample, sync_directory


GENERATION = "P3-rerun-01"
RUN_ROOT = REPO / "runs/p3-rerun-01"
SKILL_RUNS = RUN_ROOT / "P3b"
EVALUATOR = REPO / "adjudication/p3-rerun-01"
SKILL_ROOT = Path("skills/evaluated/p3-rerun-01")
EVIDENCE_ROOT = Path("skill_evidence/p3-rerun-01")
SCRIPT = Path(__file__).with_name("p3_rerun_isolation.py")
MEMORY = 16 * 2**30
LIMITS = {"token_limit": None, "elapsed_seconds": None, "tool_cpu_seconds": None,
          "memory_bytes": MEMORY, "swap_limit_bytes": 0}
ROLES = {"draft": ("v1", False), "review": ("v1", True), "revision": ("v2", False),
         "revision-review": ("v2", True)}
PROBE = """
import errno, json, pathlib, sys
scratch = pathlib.Path(sys.argv[1])
home = pathlib.Path.home()
assert (home / 'allowed.txt').read_text() == 'public fixture'
assert not list((home / '.codex').glob('**/SKILL.md'))
assert not list(pathlib.Path.cwd().iterdir())
checks = {}
for file in ('legacy/SKILL.md', 'evaluator/private.json', 'other-run/record.json'):
    try:
        (scratch / file).read_bytes()
    except OSError as error:
        checks[file] = error.errno == errno.EACCES
    else:
        checks[file] = False
assert all(checks.values()), checks
print(json.dumps(checks))
"""


def ref(path):
    return {"path": path.relative_to(REPO).as_posix(), "sha256": digest(path.read_bytes())}


def install(directory, name, value):
    installed = original.install_json((directory / name).relative_to(REPO).as_posix(), value)
    sync_directory(directory)
    return installed


@contextmanager
def isolated_environment(scratch, *, credentials=True):
    session_home = scratch / "home"
    session_home.mkdir(mode=0o700)
    control = scratch / "control"
    control.mkdir(mode=0o700)
    session_codex = session_home / ".codex"
    session_codex.mkdir(mode=0o700)
    default_codex = Path.home() / ".codex"
    credential_file = Path(os.environ.get("CODEX_HOME", default_codex)) / "auth.json"
    if credentials:
        with os.fdopen(os.open(credential_file, os.O_RDONLY | os.O_NOFOLLOW), "rb") as source:
            info = os.fstat(source.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077):
                raise ValueError("The registered CLI requires a private file-backed ChatGPT login")
            target = session_codex / "auth.json"
            with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as output:
                shutil.copyfileobj(source, output)
    temporary = session_home / "tmp"
    temporary.mkdir(mode=0o700)
    environment = codex_environment()
    environment.pop("DBUS_SESSION_BUS_ADDRESS", None)
    environment.pop("XDG_RUNTIME_DIR", None)
    environment.update(HOME=str(session_home), CODEX_HOME=str(session_codex), TMPDIR=str(temporary),
                       XDG_CONFIG_HOME=str(session_home / ".config"),
                       XDG_DATA_HOME=str(session_home / ".local/share"),
                       PATH="/usr/local/bin:/usr/bin:/bin")
    prefix = (sys.executable, "-I", "-B", str(SCRIPT), str(session_home), str(control))
    yield control, environment, prefix


def isolation_fixture():
    with TemporaryDirectory(prefix="wmv-p3b-fixture-", dir="/tmp") as directory:
        scratch = Path(directory)
        for name in ("legacy/SKILL.md", "evaluator/private.json", "other-run/record.json"):
            file = scratch / name
            file.parent.mkdir()
            file.write_text("synthetic denial fixture", encoding="utf-8")
        with isolated_environment(scratch, credentials=False) as (control, environment, prefix):
            (scratch / "home/allowed.txt").write_text("public fixture", encoding="utf-8")
            tested = subprocess.run([*prefix, sys.executable, "-I", "-B", "-c", PROBE, directory],
                                    cwd=control, env=environment, capture_output=True, text=True, check=True)
            cli = subprocess.run([*prefix, "codex", "--version"], cwd=control, env=environment,
                                 capture_output=True, text=True, check=True).stdout.strip()
            if cli != "codex-cli 0.174.0":
                raise RuntimeError("The isolated environment did not launch the fixed CLI")
    return {"schema_version": 1, "generation": GENERATION, "status": "verified",
            "cli": cli, "file_access_denied": json.loads(tested.stdout),
            "fresh_empty_control_directory": True, "discoverable_skills": 0}


def observations(stage):
    from analysis.p3_rerun_acceptance import load_public_observations

    stamp, approved = load_public_observations(REPO, stage)
    return approved["observations"], stamp["sha256"]


def existing_candidate(role):
    directory = SKILL_RUNS / role
    record = read_optional(directory / "record.json")
    path = directory / "candidate.json"
    if (record.get("generation") != GENERATION or record.get("role") != role
            or record.get("run_state") != "finished" or record.get("stop_reason") != "REVIEW_COMPLETED"
            or record.get("candidate_sha256") != digest(path.read_bytes())):
        raise ValueError("The P3b candidate is not bound to a successful new-generation submission")
    return load(path)[0]


def prompt_for(role, catalogs, candidate_sha):
    references = "\n".join(f"{method} = {', '.join(paths)}" for method, paths in catalogs.items())
    if ROLES[role][1]:
        instructions = (
            "candidate.json の4手法の手順と対応する公開観察、固定一次資料を照合してください。"
            "一般性、記載する前提と境界、許可操作、観察との対応、Agent Skillsの形式を確認してください。"
            "候補は読み取り専用です。verdict に accepted または rejected、findings に根拠を含む文字列の配列、"
            f"candidate_sha256 に {candidate_sha} を入れたJSONを提出してください。"
        )
    else:
        instructions = original.AUTHOR_INSTRUCTIONS
        if role == "revision":
            instructions = ("candidate.json の変更は承認済みS1観察に対応する訂正が必要な手順に限ってください。\n"
                            + instructions)
    return ("list_inputs で一覧を確認し、observations/S0.json と必要な固定資料を読んでください。"
            "PDFの本文は対応する .pdf.txt で確認できます。\n"
            f"{instructions}\n固定一次資料\n{references}")


def attempt_paths(directory):
    return sorted((directory / "attempts").glob("[0-9][0-9][0-9][0-9]"))


def running(attempt):
    checkpoint = read_optional(attempt / "run-checkpoint.json")
    path_text = checkpoint.get("cgroup_path")
    if not path_text or checkpoint.get("boot_id") != boot_id():
        return False
    group = Path(path_text)
    if not group.is_relative_to(CGROUP_FS) or group.name != f"trial-{checkpoint['run_id']}":
        raise ValueError("Invalid P3b cgroup checkpoint")
    events = group / "cgroup.events"
    return events.is_file() and "populated 1" in events.read_text().splitlines()


def finish(directory, state, attempt, result):
    submission = final_submission(attempt)
    data = found_asset(attempt, submission)
    checkpoint = read_optional(attempt / "run-checkpoint.json")
    sample, coverage, _observed = recovered_sample(checkpoint, attempt)
    before = read_optional(attempt / "cgroup-before.json")
    sample = sample or {}
    usage = result.get("usage", {})
    resource_ref = (ref(attempt / "cgroup-post-exit.json") if (attempt / "cgroup-post-exit.json").is_file() else None)
    output = {**state, "run_state": "finished", "finished_at_utc": utc_now(),
              "stop_reason": result["stop_reason"], "stop_trigger": result.get("stop_trigger"),
              "thread_id": result.get("thread_id"), "turn_id": result.get("turn_id"),
              "inputs_sha256": digest((directory / "inputs.json").read_bytes()),
              "usage": usage, "submission_sha256": digest(data) if data else None,
              "final_submission_file": ref(attempt / "assets" / submission["path"]) if data else None,
              "resource_record": resource_ref, "resource_coverage": coverage,
              "resource_sample": sample or None,
              "memory_event_deltas": {key: value - before["memory_events"][key]
                                      for key, value in sample.get("memory_events", {}).items()
                                      if key in before.get("memory_events", {})}}
    if data:
        try:
            payload = json.loads(data)
            role = state["role"]
            if ROLES[role][1]:
                if (not isinstance(payload, dict) or set(payload) != {"candidate_sha256", "verdict", "findings"}
                        or payload["candidate_sha256"] != state["subject_sha256"]
                        or payload["verdict"] not in {"accepted", "rejected"}
                        or not isinstance(payload["findings"], list) or not payload["findings"]
                        or not all(original.required_text(item) for item in payload["findings"])):
                    raise ValueError("Invalid review verdict payload")
                path = "verdict.json"
            else:
                original.method_documents(payload, state["reference_catalog"], set(state["observation_ids"]))
                path = "candidate.json"
            original.install_file((directory / path).relative_to(REPO).as_posix(), data)
            if path == "candidate.json":
                output["candidate_sha256"] = digest(data)
            else:
                output["verdict_sha256"] = digest(data)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            output["submission_validation_error"] = str(error)
    install(directory, "record.json", output)
    return output


def collect(directory):
    current = read_optional(directory / "record.json")
    if current:
        return current
    state = read_optional(directory / "start.json")
    attempts = attempt_paths(directory)
    if not state:
        return {"state": "not_started"}
    if not attempts:
        return {"state": "waiting", "run_id": state["run_id"], "reason": "no_model_turn_requested"}
    attempt = attempts[-1]
    if running(attempt):
        return {"state": "active", "run_id": state["run_id"]}
    if not (attempt / "turn-request.json").exists():
        return {"state": "waiting", "run_id": state["run_id"], "reason": "no_model_turn_requested"}
    result = read_optional(attempt / "codex-result.json") or interrupted_result(attempt, "p3b_worker_interrupted")
    return finish(directory, state, attempt, result)


def run(role):
    from .p3_rerun_host import fingerprint
    from .p3_rerun_inputs import load_registered
    from .p3_rerun_launch import run_session

    expected = os.environ.get("WMV_P2_WORKSPACE_ID")
    binding = read_optional(RUN_ROOT / "operator/host/pro-workspace.json")
    if not expected or binding.get("workspace_sha256") != fingerprint(expected):
        raise ValueError("Start through the registered P3-rerun-01 host wrapper")
    require_cli_version()
    isolated = isolation_fixture()
    isolation_ref = install(RUN_ROOT / "operator/host", "p3b-isolation.json", isolated)
    directory = SKILL_RUNS / role
    recovered = collect(directory)
    if recovered.get("run_state") == "finished" or recovered.get("state") == "active":
        return recovered
    v, reviewer = ROLES[role]
    s0, s0_sha = observations("P3a")
    s1, s1_sha = observations("P3c") if v == "v2" else ([], None)
    _, public, _, _ = load_registered("P3a")
    catalogs = original.reference_catalog(public)
    candidate_role = "draft" if v == "v1" or not reviewer else "revision"
    subject = existing_candidate(candidate_role) if reviewer or v == "v2" else None
    subject_sha = (read_optional(SKILL_RUNS / candidate_role / "record.json").get("candidate_sha256")
                   if subject else None)
    run_id = recovered.get("run_id") or str(uuid4())
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    state = {"schema_version": 1, "generation": GENERATION, "study_stage": "P3b", "role": role,
             "phase": role, "resource_phase": "preparation", "version": v, "run_id": run_id, "limits": LIMITS,
             "s0_observations_sha256": s0_sha, "s1_observations_sha256": s1_sha,
             "observation_ids": sorted({row["observation_id"] for row in s0 + s1}),
             "reference_catalog": catalogs, "subject_sha256": subject_sha, "isolation_fixture": isolation_ref}
    install(directory, "start.json", state)
    attempt = directory / "attempts" / f"{len(attempt_paths(directory)) + 1:04d}"
    attempt.mkdir(parents=True, mode=0o700)
    with TemporaryDirectory(prefix="wmv-p3b-isolated-", dir="/tmp") as temporary:
        scratch = Path(temporary)
        inputs = scratch / "public-inputs"
        distribution = original.stage_inputs(inputs, s0, s1, catalogs, None)
        if subject is not None:
            data = (SKILL_RUNS / candidate_role / "candidate.json").read_bytes()
            if digest(data) != subject_sha:
                raise ValueError("P3b candidate changed before isolated staging")
            path = inputs / "candidate.json"
            path.write_bytes(data)
            path.chmod(0o444)
            distribution["files"].append({"path": "candidate.json", "bytes": len(data), "sha256": subject_sha})
        install(directory, "inputs.json", distribution)
        broker = original.input_broker(inputs, distribution, retry=False)
        command_prompt = prompt_for(role, catalogs, subject_sha)
        original.install_file((directory / "prompt.txt").relative_to(REPO).as_posix(), command_prompt.encode())
        with isolated_environment(scratch) as (control, environment, prefix):
            async def start_server(command, cwd):
                return await asyncio.create_subprocess_exec(
                    *command, cwd=cwd, env=environment, stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                    start_new_session=True, limit=2 * 1024 * 1024,
                )

            trial = TrialScope().trial(run_id, MEMORY)
            try:
                install(attempt, "run-checkpoint.json", {"run_id": run_id, "cgroup_path": str(trial.path),
                                                         "token_limit": None, "cgroup_before": trial.before,
                                                         "boot_id": boot_id()})
                result = asyncio.run(run_session(
                    run_id=run_id, run_directory=attempt, cwd=control, command=(*prefix, *codex_command()),
                    prompt=command_prompt, broker=broker, cgroup=trial, expected_workspace_id=expected,
                    study_stage="P3b", phase="preparation", server_launcher=start_server,
                    on_turn_request=lambda: install(attempt, "turn-request.json", {
                        "generation": GENERATION, "run_id": run_id, "requested_at_utc": utc_now(),
                    }),
                ))
                if not (attempt / "turn-request.json").is_file():
                    return {"state": "waiting", "run_id": run_id, "reason": result.get("stop_trigger")}
                return finish(directory, state, attempt, result)
            finally:
                trial.recover_after_exit()
                trial.remove()


def publish(version, main=False):
    from .p3_rerun_inputs import load_registered

    author = "draft" if version == "v1" else "revision"
    reviewer = "review" if version == "v1" else "revision-review"
    candidate = existing_candidate(author)
    candidate_path = SKILL_RUNS / author / "candidate.json"
    candidate_sha = digest(candidate_path.read_bytes())
    reviewer_dir = SKILL_RUNS / reviewer
    review_record = load(reviewer_dir / "record.json")[0]
    verdict_path = reviewer_dir / "verdict.json"
    verdict, verdict_sha = load(verdict_path)
    review_path = EVALUATOR / "P3b" / f"{version}.json"
    review = load(review_path)[0]
    if (review.get("generation") != GENERATION or review.get("version") != version
            or review.get("candidate_sha256") != candidate_sha or review.get("verdict") != "accepted"
            or review_record.get("generation") != GENERATION or review_record.get("role") != reviewer
            or review_record.get("stop_reason") != "REVIEW_COMPLETED"
            or review_record.get("verdict_sha256") != verdict_sha
            or verdict.get("candidate_sha256") != candidate_sha or verdict.get("verdict") != "accepted"):
        raise ValueError("The exact candidate must pass separately recorded, edit-free independent review")
    if main:
        from analysis.p3_rerun_acceptance import audit_stage

        audit_stage(REPO, "P3c")
    elif version != "v1":
        raise ValueError("Only the independently reviewed initial version is released for P3c")
    s0, s0_sha = observations("P3a")
    s1, s1_sha = observations("P3c") if version == "v2" else ([], None)
    observations_by_id = {row["observation_id"]: row for row in s0 + s1}
    _, public, _, _ = load_registered("P3a")
    catalogs = original.reference_catalog(public)
    methods = original.method_documents(candidate, catalogs, set(observations_by_id))
    method_refs = {}
    procedures = {}
    for method, entry in methods.items():
        references = [{"path": path, "sha256": catalogs[method][path]} for path in entry["references"]]
        for item in references:
            pinned_bytes(item, "references/preflight")
        body = original.install_file((SKILL_ROOT / version / method / "SKILL.md").as_posix(),
                                     entry["body"].encode())
        method_refs[method] = {**body, "version": version, "references": references}
        procedures[method] = [step | {"run_ids": sorted({run_id for observation_id in step["observation_ids"]
                                                       for run_id in observations_by_id[observation_id]["run_ids"]})}
                              for step in entry["steps"]]
    evidence = original.install_json((EVIDENCE_ROOT / version / "procedures.json").as_posix(), {
        "generation": GENERATION, "version": version, "candidate": ref(candidate_path),
        "authoring": ref(SKILL_RUNS / author / "record.json"), "review_session": ref(reviewer_dir / "record.json"),
        "independent_review": ref(review_path), "s0_observations_sha256": s0_sha,
        "s1_observations_sha256": s1_sha, "procedures": procedures,
    })
    status = "accepted_for_main" if main else "released_for_P3c"
    return original.install_json((SKILL_ROOT / version / f"{status}.json").as_posix(), {
        "schema_version": 1, "generation": GENERATION, "release_status": status,
        "version": version, "candidate_sha256": candidate_sha, "independent_review": ref(review_path),
        "development_evidence_manifest": evidence, "methods": method_refs,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "collect"):
        commands.add_parser(action).add_argument("role", choices=ROLES)
    commands.add_parser("preflight")
    release = commands.add_parser("publish")
    release.add_argument("version", choices=("v1", "v2"))
    release.add_argument("--main", action="store_true")
    args = parser.parse_args()
    if args.action == "preflight":
        result = isolation_fixture()
        print(json.dumps(install(RUN_ROOT / "operator/host", "p3b-isolation.json", result), indent=2))
        return
    SKILL_RUNS.mkdir(parents=True, exist_ok=True, mode=0o700)
    with control_lock(RUN_ROOT, "worker", blocking=False) as acquired:
        if not acquired:
            result = {"state": "worker_active"}
        elif args.action == "collect":
            result = collect(SKILL_RUNS / args.role)
        elif args.action == "publish":
            result = publish(args.version, args.main)
        else:
            result = run(args.role)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
