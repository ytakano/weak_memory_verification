"""Arms, prompts, staged inputs and the CLI launch of restart-02's second test (test2).

Two arms (protocol/restart-02/test-v2.md):
- vanilla: Claude Code with its default system prompt and built-in tools, in the base image. The workspace
  holds contract.md, source/ and submission-schema.json; `submit` is the way to submit.
- vanilla_skill_env: the same, in the treatment image (the eight tools and /opt/wmv/docs), with the frozen
  skill as a project skill under /work/.claude/skills/, and one more prompt line.
"""

import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil

from .claude_launch import EFFORT, MODEL
from .p2_inputs import REPO
from .p3_inputs import digest, load
from .restart_01_inputs import check_case, checked_file, contained_file, copy_pinned, file_hash, file_ref
from .restart_02_test_launch import CLI_PATH, CLI_SHA256, CLI_VERSION, RESUME_PROMPT
from .restart_02_test2_images import ENVIRONMENT, GENERATION, ROOT, STAGE, TAGS
from .restart_02_test2_submission import schema_bytes


ARMS = ("vanilla", "vanilla_skill_env")
TREATMENT = "vanilla_skill_env"
IMAGE_OF_ARM = {"vanilla": "base", TREATMENT: "treatment"}
SKILL_NAME = "weak-memory-method-selection"
SKILL_SOURCE = REPO / "skills/evaluated/restart-02/v1" / SKILL_NAME / "SKILL.md"
SKILL_SHA256 = "7864d419eb4344aa4ad5982826c39bdf0c5670b096ce7e82780062c62a938f5a"  # frozen v1, unchanged
SKILL_PATH = f".claude/skills/{SKILL_NAME}/SKILL.md"
ORDER_SEED = "restart-02-test2-order-v1"
CONTAINER_CLI = "/opt/claude/bin/claude"
CONTAINER_WORK = "/work"
CONTAINER_HOME = "/home/agent"
# WebFetch is kept because the real-CLI check showed that its fetch goes through the trial's proxy (spec §3):
# runs/restart-02/test2/operator/checks/real-webfetch-20261219T091353Z.json (domain lookup on the API host,
# then the page from the allowed host through the filter).
WEBFETCH_ENABLED = True
DISALLOWED_TOOLS = ("WebSearch",) if WEBFETCH_ENABLED else ("WebSearch", "WebFetch")
# The built-in tool list the CLI reports at init with these settings (WebSearch disallowed, WebFetch kept), in
# both arms; pinned from the real-CLI checks of 2026-12-19 (real-two-arms without WebFetch, real-webfetch with it)
# and confirmed by the real-two-arms check under these settings.
EXPECTED_TOOLS = ("Bash", "CronCreate", "CronDelete", "CronList", "Edit", "EnterWorktree", "ExitWorktree", "ListAgents",
                  "Monitor", "NotebookEdit", "Read", "RemoteTrigger", "ReportFindings", "ScheduleWakeup", "SendMessage",
                  "Skill", "Task", "TaskStop", "ToolSearch", "WebFetch", "Write")

COMMON_PROMPT = (
    "Verification task {case_id}.\n"
    "The working directory holds contract.md, the source under source/, and submission-schema.json.\n"
    "Determine whether the property stated in contract.md holds for this source, under the contract's "
    "initial state, operations, reference memory model and bounds. You may analyze it in any way you choose.\n"
    "Network access from this environment is filtered for security reasons: installing packages and tools is "
    "permitted, and other destinations may be refused.\n"
    "A shell command started in the foreground without a `timeout` is moved to the background after 2 minutes and "
    "goes on running there, although the shell tool's description gives a longer default; in the background, a "
    "command is stopped for time only when it was started there with a `timeout` and reaches it, and otherwise may "
    "run up to 2000000000 ms.\n"
    "Submit your conclusion and evidence with `submit <file>`, where the file is JSON that follows "
    "submission-schema.json. You may submit again; the last valid submission counts."
)
SKILL_LINE = ("The weak-memory-method-selection skill and a verification environment (tools, with their documents "
              "under /opt/wmv/docs) are installed here; use the skill.")

# The CLI's environment inside the container, identical in both arms. The token is a placeholder that only
# the trial's proxy can exchange (runner.restart_02_test2_network). Headless mode would otherwise stop
# background tasks at a ceiling and cap a background command's timeout; both are lifted so that a long
# verification can run in the background, as the spec requires, without telling the agent of the one-week
# limit. 2,000,000,000 ms stays below the 32-bit timer limit of the runtime. CLI 2.1.346 has no separate
# variable for the default background limit (BASH_DEFAULT_BACKGROUND_TIMEOUT_MS is not read): BASH_DEFAULT_TIMEOUT_MS
# sets the default `timeout` of a foreground command, the limit of a background command started without one, and
# the limit of a command after it was moved from the foreground to the background (the user's decision of
# 2026-12-19, 「モデル検査などは10分以上かかる実行はよくあるので、10分制限は厳しそう」: those two limits are lifted;
# test-v2.md §23). The PreToolUse hook below keeps the foreground default at the CLI's 120000 ms.
CLI_ENVIRONMENT = {
    "HOME": CONTAINER_HOME, "USER": "agent", "LANG": "C.UTF-8", "TERM": "dumb",
    "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0",
    "BASH_MAX_TIMEOUT_MS": "2000000000",
    "BASH_DEFAULT_TIMEOUT_MS": "2000000000",
}
# The PreToolUse hook that gives a foreground Bash call without a `timeout` argument `timeout: 120000`, the CLI's
# own default, so that such a command is still moved to the background after two minutes (test-v2.md §23). It is
# a static executable (Rust, musl) built from environment/restart-02/test2/harness/bash-foreground-timeout/ by its
# build.sh, kept on the host next to the CLI and mounted read-only into the trial container of both arms; the CLI
# spawns it in exec form (`args`), without a shell. It thus depends on nothing in the container that the agent can
# change (test-v2.md §24: with the earlier Python hook, a broken /usr/bin/python3 either blocked every Bash call or
# left foreground calls at the 2000000000 ms default). It is configured through --settings on the command line, so
# it is the same in both arms and nothing of it is in /work. The Python version
# (harness/bash_foreground_timeout.py) is kept only for the records that ran with it.
HOOK_SOURCE_DIRECTORY = ENVIRONMENT / "harness" / "bash-foreground-timeout"
HOOK_SOURCE_FILES = ("Cargo.toml", "Cargo.lock", "src/main.rs", "build.sh")
HOOK_BUILDER_IMAGE = "rust@sha256:68c96a48cf7f805dc474b7f73379b03b79753d9894bf35d2fbdfa5c59b06e8b0"
HOOK_BINARY = Path.home() / ".local/share/wmv/restart-02-test2-bash-foreground-timeout"
HOOK_SHA256 = "1dbb9e0be70e7b0eaf98e6b0d53b84957ae70509f0a93f53f87495e6826b2364"
CONTAINER_HOOK = "/opt/claude/hooks/bash-foreground-timeout"
HOOK_SETTINGS = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
    {"type": "command", "command": CONTAINER_HOOK, "args": []}]}]}}
# Environment values that the harness sets and that differ from a plain installation, for the record.
HARNESS_DEVIATIONS = {
    "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0: headless mode waits for background tasks instead of stopping them",
    "BASH_MAX_TIMEOUT_MS": "2000000000: the longest `timeout` the agent may give a command (foreground or "
                           "background) instead of 600000 / 7200000",
    "BASH_DEFAULT_TIMEOUT_MS": "2000000000 instead of 120000: a background command started without `timeout`, and a "
                               "command moved from the foreground to the background, may run up to 2000000000 ms "
                               "(about 23 days, longer than a trial) instead of being stopped after 600000 ms (the "
                               "user's decision of 2026-12-19: model checking often runs longer than 10 minutes). The "
                               "Bash tool's description then gives 2000000000 as the default `timeout` of a foreground "
                               "command too; the PreToolUse hook keeps the foreground default at 120000 ms (test-v2.md "
                               "§23)",
    "--settings": "a PreToolUse hook on Bash (/opt/claude/hooks/bash-foreground-timeout, a static executable mounted "
                  "read-only and spawned without a shell): a "
                  "foreground call without `timeout` gets `timeout: 120000`, so it is moved to the background after two "
                  "minutes as in a plain CLI; the move message then says it may run 23d 3h 33m in the background. "
                  "The agent's own tool call in the conversation keeps its input; the description's foreground default "
                  "(2000000000) differs from what happens (120000). The hook and the limits apply to Bash calls in "
                  "subagents too (test-v2.md §24)",
    "CLAUDE_CODE_OAUTH_TOKEN": "a placeholder; the trial proxy substitutes the subscription token on API requests",
    "--disallowedTools": ",".join(DISALLOWED_TOOLS),
}


def trial_prompt(case_id, arm):
    """The task prompt; the treatment arm has exactly one more line, at the end."""
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    prompt = COMMON_PROMPT.format(case_id=case_id)
    return prompt + ("\n" + SKILL_LINE if arm == TREATMENT else "")


def prompt_difference(case_id):
    """The lines that only one arm's prompt has (a check: only SKILL_LINE, only in the treatment)."""
    vanilla, treatment = (trial_prompt(case_id, arm).split("\n") for arm in ARMS)
    return {"only_vanilla": [line for line in vanilla if line not in treatment],
            "only_treatment": [line for line in treatment if line not in vanilla],
            "common_in_order": [line for line in treatment if line in vanilla] == vanilla}


def cli_command(prompt, *, resume=None, model=MODEL):
    """The CLI's argv inside the container. The prompt stays directly after -p. model is the trial model;
    only the environment checks pass another one (the user's decision of 2026-12-19: checks run with Opus)."""
    command = [CONTAINER_CLI, "-p", prompt]
    if resume is not None:
        command += ["--resume", resume]
    command += ["--output-format", "stream-json", "--verbose", "--model", model, "--effort", EFFORT,
                "--permission-mode", "bypassPermissions", "--permission-prompts", "none",
                "--setting-sources", "project", "--settings", json.dumps(HOOK_SETTINGS, separators=(",", ":")),
                "--strict-mcp-config", "--disallowedTools", ",".join(DISALLOWED_TOOLS)]
    return command


def json_form(value):
    """The value as the registration holds it after a JSON round trip (tuples become lists, keys strings), so that
    a live value compares equal to the registered one. Values that JSON cannot hold raise TypeError."""
    return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))


def agent_conditions():
    if file_hash(CLI_PATH) != CLI_SHA256:
        raise ValueError("The fixed Claude Code CLI binary of the test is missing or changed")
    if not HOOK_BINARY.is_file() or file_hash(HOOK_BINARY) != HOOK_SHA256:
        raise ValueError("The Bash hook of test2 is missing or changed")
    return json_form({"agent": "claude-code-headless-in-container", "cli_version": CLI_VERSION, "cli_sha256": CLI_SHA256,
            "cli_container_path": CONTAINER_CLI, "model": MODEL, "effort": EFFORT,
            "system_prompt": "default", "argv_without_prompt": cli_command("<prompt>")[3:],
            "environment": CLI_ENVIRONMENT, "harness_deviations": HARNESS_DEVIATIONS,
            "bash_hook": {"sha256": HOOK_SHA256, "host_path": str(HOOK_BINARY), "container_path": CONTAINER_HOOK,
                          "source": [file_ref(HOOK_SOURCE_DIRECTORY / name, REPO) for name in HOOK_SOURCE_FILES],
                          "builder_image": HOOK_BUILDER_IMAGE, "settings": HOOK_SETTINGS,
                          "foreground_timeout_ms": 120000},
            "webfetch_enabled": WEBFETCH_ENABLED, "expected_tools": EXPECTED_TOOLS,
            "authentication": "placeholder token in the container; the proxy substitutes the subscription token",
            "session_persistence": True, "resume_prompt": RESUME_PROMPT,
            "resume_condition": "every reported window is allowed"})


def arm_files(arm):
    """What an arm finds in /work besides its case, by path, with SHA-256."""
    files = {"submission-schema.json": digest(schema_bytes())}
    if arm == TREATMENT:
        files[SKILL_PATH] = SKILL_SHA256
    return files


def delivered():
    """What each arm sees, for the registration."""
    if file_hash(SKILL_SOURCE) != SKILL_SHA256:
        raise ValueError("The frozen skill changed")
    return json_form({"arms": {arm: {"image": IMAGE_OF_ARM[arm], "files": arm_files(arm),
                           "prompt_template_sha256": digest(trial_prompt("{case_id}", arm).encode())}
                     for arm in ARMS},
            "skill": file_ref(SKILL_SOURCE, REPO), "skill_line": SKILL_LINE,
            "submission_schema_sha256": digest(schema_bytes()),
            "treatment_documents": [{"destination": f"/opt/wmv/docs/{destination}"} | file_ref(REPO / path, REPO)
                                    for destination, path in treatment_documents()]})


def treatment_documents():
    from .restart_02_test2_images import documents
    return documents()


def stage_workspace(distribution_root, assignment, destination, registered=None):
    """Copy one trial's case, schema and (treatment) skill into a fresh workspace folder, each file checked."""
    from .restart_02_test_cases import UNCHANGED, WEAKENED

    if assignment["arm"] not in ARMS or assignment["distribution"] not in (UNCHANGED, WEAKENED):
        raise ValueError("The assignment names an unknown arm or distribution")
    folder = Path(distribution_root) / assignment["distribution"]
    entries = load(folder / "manifest.json")[0]["entries"]
    entry = next(entry for entry in entries if entry["target_id"] == assignment["target_id"])
    if entry["neutral_id"] != assignment["case_id"] or entry["variant"] != assignment["variant"]:
        raise ValueError("The trial's case is not the registered case of its distribution")
    check_case(folder, entry)
    if any(assignment[key] != entry[key] for key in ("source_sha256", "contract_sha256")):
        raise ValueError("The trial does not match the registered source and contract")
    destination = Path(destination)
    destination.mkdir(mode=0o755)
    case = folder / assignment["case_id"]
    copy_pinned(contained_file(case, "contract.md"), destination, "contract.md", entry["contract_sha256"])
    for ref in entry["files"]:
        copy_pinned(checked_file(case / "source", ref), destination, f"source/{ref['path']}", ref["sha256"],
                    executable=ref["executable"])
    schema = destination / "submission-schema.json"
    schema.write_bytes(schema_bytes())
    schema.chmod(0o444)
    if assignment["arm"] == TREATMENT:
        target = destination / SKILL_PATH
        target.parent.mkdir(parents=True)
        shutil.copyfile(SKILL_SOURCE, target)
        if file_hash(target) != SKILL_SHA256:
            raise ValueError("The frozen skill changed while staging")
        target.chmod(0o444)
    # Folders stay writable for the agent (uid 1000 in the container is the operator's uid on the host);
    # the delivered files are read-only, as in the earlier stages.
    for path in [destination, *destination.rglob("*")]:
        if path.is_dir():
            path.chmod(0o755)
    files = [file_ref(path, destination) for path in sorted(destination.rglob("*")) if path.is_file()]
    staged = {"files": files, "file_manifest_sha256": digest(json.dumps(files, sort_keys=True).encode())}
    expected = arm_files(assignment["arm"]) | {"contract.md": entry["contract_sha256"]} | {
        f"source/{ref['path']}": ref["sha256"] for ref in entry["files"]}
    if {item["path"]: item["sha256"] for item in files} != expected:
        raise ValueError("The staged files differ from the registered case, schema or skill")
    return staged | {"case_id": assignment["case_id"], "arm": assignment["arm"], "source_sha256": entry["source_sha256"],
                     "contract_sha256": entry["contract_sha256"]}


__all__ = ["ARMS", "json_form", "CLI_ENVIRONMENT", "CONTAINER_CLI", "CONTAINER_HOOK", "HOOK_BINARY", "HOOK_SETTINGS", "HOOK_SHA256", "HOOK_SOURCE_DIRECTORY", "DISALLOWED_TOOLS", "EXPECTED_TOOLS", "GENERATION",
           "HARNESS_DEVIATIONS", "IMAGE_OF_ARM", "ORDER_SEED", "ROOT", "SKILL_LINE", "SKILL_NAME", "SKILL_PATH",
           "STAGE", "TAGS", "TREATMENT", "WEBFETCH_ENABLED", "agent_conditions", "arm_files", "cli_command",
           "delivered", "prompt_difference", "stage_workspace", "trial_prompt"]
