"""Preregister and stage the fixed-source restart-01 training inputs."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from .codex_launch import CLI_VERSION, EFFORT, MODEL
from .p2_inputs import REPO
from .p3_inputs import digest, load
from .p4_run import publish
from .recovery import json_text


GENERATION = "restart-01"
STAGE = "training"
ROOT = REPO / "runs" / GENERATION
EVALUATOR = REPO / "adjudication" / GENERATION
BASELINE = EVALUATOR / "pre-evaluation-freeze.json"
BASELINE_SHA256 = "b642596bd4cbd6ef79dfea4d2fa856987c5bdbdbda11f72e7116098130e8d20a"
FIXTURE_ID = "3cc9755d-b57b-46cf-a9a7-b9c5ea61db46"
MEMORY_BYTES = 8 * 2**30
LIMITS = {
    "memory_bytes": MEMORY_BYTES, "swap_limit_bytes": 0,
    "elapsed_seconds": None, "tool_cpu_seconds": None, "token_limit": None,
}
CASES = {
    "OS01": "R01-9b404dcadd0a", "OS02": "R01-0d3f8f370b97", "OS04": "R01-5b25ba7be145",
    "OS07": "R01-9e6d1c179698", "EX01": "R01-44dc5c423337", "EX02": "R01-ed3407d640a5",
    "EX05": "R01-b6eed67444b1",
}
TOOL_DOCS = {
    "loom": ("loom/README.md", "loom/model.rs.txt", "loom/LICENSE"),
    "miri-genmc": ("miri/genmc.md", "miri/LICENSE-APACHE", "miri/LICENSE-MIT"),
    "genmc-c": ("genmc/README.md", "genmc/LICENSE-APACHE", "genmc/LICENSE-MIT",
                *(f"genmc/doc/manual/{name}.md" for name in
                  ("index", "usage", "cli", "features", "api", "references"))),
    "dartagnan": ("dartagnan/README.md", "dartagnan/rc11.cat"),
}
TOOL_LABELS = {
    "loom": "Loom", "miri-genmc": "Miri-GenMC", "genmc-c": "GenMC C/LLVM",
    "dartagnan": "Dartagnan",
}


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def file_ref(path, root):
    return {"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size,
            "sha256": file_hash(path)}


def contained_file(root, relative):
    path = Path(relative)
    if not path.parts or path.is_absolute() or ".." in path.parts or path.as_posix() != relative:
        raise ValueError(f"Invalid relative file path: {relative!r}")
    full = root / path
    if full.resolve() != full or not full.is_file():
        raise ValueError(f"Missing regular file or indirect path: {full}")
    return full


def checked_file(root, reference):
    file = contained_file(root, reference["path"])
    if file.stat().st_size != reference["bytes"] or file_hash(file) != reference["sha256"]:
        raise ValueError(f"Pinned file differs: {file}")
    return file


def baseline_receipt():
    data, sha = load(BASELINE)
    if sha != BASELINE_SHA256 or data["generation"] != GENERATION or data["status"] != "frozen":
        raise ValueError("The accepted pre-evaluation freeze changed")
    training = data["targets_by_split"]["training"]
    test = data["targets_by_split"]["test"]
    if training != list(CASES) or len(set(test)) != 8 or set(training) & set(test):
        raise ValueError("The fixed training and test split does not match restart-01")
    commit = data["snapshot_commit"]
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("The pre-evaluation commit is invalid")
    for path, expected in data["snapshot_files_sha256"].items():
        source = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=REPO)
        if digest(source) != expected:
            raise ValueError(f"Frozen file differs: {path}")
    for path, expected in data["snapshot_git_trees"].items():
        tree = subprocess.check_output(["git", "rev-parse", f"{commit}:{path}"], cwd=REPO, text=True)
        if tree.strip() != expected:
            raise ValueError(f"Frozen tree differs: {path}")
    return {"receipt": file_ref(BASELINE, REPO), "snapshot_commit": commit,
            "file_count": len(data["snapshot_files_sha256"]), "tree_count": len(data["snapshot_git_trees"]),
            "training": training, "test": test}


def distribution_manifest(root, *, ready=True):
    folder = root / "distribution"
    manifest, sha = load(folder / "manifest.json")
    entries = manifest["entries"]
    if (manifest["generation"] != GENERATION or len(entries) != len(CASES)
            or {entry["target_id"]: entry["neutral_id"] for entry in entries} != CASES):
        raise ValueError("Distribution does not contain the seven fixed training cases")
    for entry in entries:
        if entry["variant"] != "unchanged":
            raise ValueError("Training distribution must use the selected unchanged version")
        if ready:
            if entry["status"] != "ready":
                raise ValueError(f"Distribution is blocked for {entry['target_id']}: {entry['blockers']}")
            check_case(folder, entry)
    return manifest, sha


def check_case(folder, entry):
    case = folder / entry["neutral_id"]
    source = case / "source"
    if entry["source_path"] != f"{entry['neutral_id']}/source" or (
        entry["contract_path"] != f"{entry['neutral_id']}/contract.md"
    ):
        raise ValueError(f"Unexpected distribution paths: {entry['neutral_id']}")
    rows = entry["files"]
    paths = ["contract.md", *(f"source/{row['path']}" for row in rows)]
    actual = sorted(path.relative_to(case).as_posix() for path in case.rglob("*")
                    if path.is_file() or path.is_symlink())
    if sorted(paths) != actual or not rows:
        raise ValueError(f"Distribution allowlist differs: {entry['neutral_id']}")
    for row in rows:
        file = checked_file(source, row)
        if bool(file.stat().st_mode & 0o111) != row["executable"]:
            raise ValueError(f"Fixed source executable mode differs: {file}")
    contract = contained_file(case, "contract.md")
    if file_hash(contract) != entry["contract_sha256"]:
        raise ValueError(f"Verification contract differs: {entry['neutral_id']}")
    canonical = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if digest(canonical.encode()) != entry["source_sha256"]:
        raise ValueError(f"Source file list SHA-256 differs: {entry['neutral_id']}")


def documentation(tool_id):
    pins, _ = load(REPO / "environment/p0-tools/sources.json")
    available = {pin["file"]: pin for pin in pins}
    docs = REPO / "references/preflight"
    result = []
    for name in TOOL_DOCS[tool_id]:
        source = contained_file(docs, name)
        reference = file_ref(source, REPO)
        pin = available[name]
        if pin["git_blob_sha256"] != reference["sha256"]:
            raise ValueError(f"Fixed upstream tool documentation changed: {name}")
        result.append(reference | {"destination": f"docs/{name}", "upstream_commit": pin["git_commit"]})
    return result


def registration(root):
    """Freeze the exact Cartesian product only after the synthetic gates pass."""
    fixed = baseline_receipt()
    distribution, distribution_sha = distribution_manifest(root)
    assessment_path = EVALUATOR / "training-assessment-preflight.json"
    assessment, _ = load(assessment_path)
    from .restart_01_submission import schema_bytes

    if (assessment["distribution"]["sha256"] != distribution_sha
            or assessment["reference_freeze"]["sha256"] != fixed["receipt"]["sha256"]
            or assessment["rubric"]["sha256"] != file_hash(EVALUATOR / "training-rubric.md")
            or assessment["submission_schema"] != {
                "sha256": digest(schema_bytes()), "trial_path": "submission-schema.json",
            }):
        raise ValueError("Independent assessment is bound to different distribution, baseline or rubric bytes")
    gates, _ = load(root / "operator" / "preflight.json")
    if gates["generation"] != GENERATION or gates["fixture_id"] != FIXTURE_ID or not gates["accepted"]:
        raise ValueError("The synthetic restart-01 preflight has not passed")
    for key in ("local_preflight", "transport"):
        check, _ = load(checked_file(root, gates[key]))
        if check["generation"] != GENERATION or check["accepted"] is not True:
            raise ValueError(f"Unaccepted synthetic check: {key}")
        if key == "local_preflight" and check["distribution_sha256"] != distribution_sha:
            raise ValueError("The local staging check used a different distribution")
    route_file = checked_file(root, gates["tool_smoke"])
    route_evidence, _ = load(route_file)
    routes = {route["tool_id"]: route for route in route_evidence["routes"]}
    if tuple(routes) != tuple(TOOL_DOCS) or len(routes) != len(route_evidence["routes"]):
        raise ValueError("Tool smoke must account for each candidate route")
    tools = []
    for tool_id, route in routes.items():
        if route["status"] == "passed":
            tools.append({"tool_id": tool_id, "name": TOOL_LABELS[tool_id],
                          "asset_pins": route["asset_pins"], "operations": route["operations"],
                          "documentation": documentation(tool_id)})
        elif route["status"] != "unavailable" or not route.get("reason"):
            raise ValueError(f"Unresolved tool preflight: {tool_id}")
    if not tools:
        raise ValueError("No verification tools passed")
    entries = {entry["target_id"]: entry for entry in distribution["entries"]}
    assignments = []
    for target, neutral in CASES.items():
        entry = entries[target]
        for tool in tools:
            tool_id = tool["tool_id"]
            assignments.append({"assignment_id": f"{neutral}/{tool_id}", "stage": STAGE,
                                "target_id": target, "case_id": neutral, "tool_id": tool_id,
                                "source_sha256": entry["source_sha256"],
                                "contract_sha256": entry["contract_sha256"],
                                "launch_rank": len(assignments)})
    scaffold_files = ("restart_01.py", "restart_01_fixture.py", "restart_01_inputs.py", "restart_01_launch.py",
                      "restart_01_tools.py", "restart_01_submission.py")
    value = {
        "generation": GENERATION, "stage": STAGE, "schema_version": 1,
        "source_distribution_sha256": distribution_sha, "baseline": fixed,
        "agent": {"cli_version": CLI_VERSION, "model": MODEL, "reasoning_effort": EFFORT},
        "host": "hx90", "limits": LIMITS, "concurrency": 1, "tools": tools,
        "runtime_image": route_evidence["image_id"],
        "tool_versions": file_ref(REPO / "environment/p0-tools/versions.txt", REPO),
        "preflight": file_ref(root / "operator" / "preflight.json", root),
        "scaffold": [file_ref(REPO / "runner" / name, REPO) for name in scaffold_files],
        "rubric": file_ref(EVALUATOR / "training-rubric.md", REPO),
        "assessment_preflight": file_ref(assessment_path, REPO),
        "assignments": assignments, "planned_trials": len(assignments),
    }
    publish(root / "registration.json", value)
    return value


def validate_registration(root, *, check_scaffold):
    manifest, sha = load(root / "registration.json")
    if manifest["generation"] != GENERATION or manifest["limits"] != LIMITS:
        raise ValueError("Registration scope or limits changed")
    if check_scaffold:
        for ref in (*manifest["scaffold"], manifest["rubric"], manifest["tool_versions"],
                    manifest["assessment_preflight"]):
            checked_file(REPO, ref)
        checked_file(root, manifest["preflight"])
        if file_hash(root / "distribution/manifest.json") != manifest["source_distribution_sha256"]:
            raise ValueError("Distribution manifest changed after preregistration")
    return manifest, sha


def stage_case(root, assignment, registration, destination):
    # Restart-02's weakened cases live in their own registered folder, named by the assignment.
    folder = root / assignment.get("distribution", "distribution")
    manifest, _ = load(folder / "manifest.json")
    entry = next(entry for entry in manifest["entries"] if entry["target_id"] == assignment["target_id"])
    if entry["neutral_id"] != assignment["case_id"]:
        raise ValueError("The trial's case is not the registered case of its distribution")
    tool = next(tool for tool in registration["tools"] if tool["tool_id"] == assignment["tool_id"])
    check_case(folder, entry)
    if any(assignment[key] != entry[key] for key in ("source_sha256", "contract_sha256")):
        raise ValueError("The trial does not match the registered source and contract")
    destination.mkdir(mode=0o700)
    case = folder / assignment["case_id"]
    source = case / "source"
    copy_pinned(contained_file(case, "contract.md"), destination, "contract.md", entry["contract_sha256"])
    for ref in entry["files"]:
        copy_pinned(checked_file(source, ref), destination, f"source/{ref['path']}", ref["sha256"],
                    executable=ref["executable"])
    for ref in tool["documentation"]:
        copy_pinned(checked_file(REPO, ref), destination, ref["destination"], ref["sha256"])
    from .restart_01_submission import schema_bytes

    schema = destination / "submission-schema.json"
    schema.write_bytes(schema_bytes())
    schema.chmod(0o400)
    files = [file_ref(file, destination) for file in sorted(destination.rglob("*")) if file.is_file()]
    return {"case_id": assignment["case_id"], "tool_id": assignment["tool_id"],
            "source_sha256": entry["source_sha256"], "contract_sha256": entry["contract_sha256"],
            "file_manifest_sha256": digest(json_text(files).encode()), "files": files}


def copy_pinned(source, destination, relative, sha, *, executable=False):
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as original, target.open("xb") as copy:
        shutil.copyfileobj(original, copy)
    if file_hash(target) != sha:
        raise ValueError(f"Source changed while staging: {source}")
    target.chmod(0o500 if executable else 0o400)


def trial_prompt(assignment):
    identifier, tool_id = assignment["case_id"], assignment["tool_id"]
    return (
        f"Training verification trial {identifier}. Use {TOOL_LABELS[tool_id]} ({tool_id}).\n"
        "List the delivered files and read contract.md and submission-schema.json. "
        "The fixed source is under source/ and the general tool documentation is under docs/. "
        "Check the property for the initial state, operations, reference model and finite boundary in the contract. "
        "Use the assigned verifier on a model or harness you create in the trial work area when applicable. "
        "Trace shared operations, assumptions and transformations back to the delivered source. "
        "Record the actual command, logs, generated artifacts, and the covered execution scope. "
        "A static argument is permitted when it supports the conclusion. Record actual tool use and limitations. "
        "Submit the evidence and conclusion through the submit operation. Use diagnostics to correct format errors."
    )
