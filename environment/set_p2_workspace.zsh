# Source from the zsh session that will run the P2 runner.
if [[ $ZSH_EVAL_CONTEXT != *:file ]]; then
    print -u2 'Run with source environment/set_p2_workspace.zsh in your zsh shell.'
    exit 1
fi

() {
    emulate -L zsh
    unsetopt xtrace verbose

    local repo_root=${${(%):-%x}:A:h:h}
    local lookup
    lookup=$(
        cd -- "$repo_root" || exit 1
        python3 -B - <<'PY'
import asyncio
import json
import sys

from runner.codex_launch import check_workspace, read_selected_workspace_id


async def main():
    workspace_id = await read_selected_workspace_id()
    if workspace_id is None:
        raise SystemExit("選択中のワークスペースIDを取得できませんでした。")

    result = await check_workspace(workspace_id)
    if result["workspace_match_status"] != "matched":
        print(json.dumps(result), file=sys.stderr)
        return 1
    print(json.dumps(result))
    print(workspace_id)
    return 0


raise SystemExit(asyncio.run(main()))
PY
    ) || return 1

    typeset -gx WMV_P2_WORKSPACE_ID="${lookup#*$'\n'}" || return 1
    print -r -- "${lookup%%$'\n'*}"
}
