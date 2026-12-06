"""Bind the operator-selected Pro workspace and start a command with that binding."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import socket

from .codex_launch import read_selected_workspace_id, utc_now
from .p2_inputs import REPO
from .p4_launch import check_pro_workspace
from .p3_skill import install_json


RECEIPT = Path("runs/p3-rerun-01/operator/host/pro-workspace.json")


async def active_pro_workspace():
    if socket.gethostname().split(".", 1)[0] != "hx90":
        raise RuntimeError("Run on the registered host hx90")
    selected = await read_selected_workspace_id()
    if not selected:
        raise RuntimeError("The active ChatGPT workspace could not be determined")
    account = await check_pro_workspace(selected)
    if (account.get("workspace_match_status") != "matched" or account.get("plan_type") != "pro"
            or account.get("auth_mode") != "chatgpt" or account.get("effective_config_checked") is not True):
        raise RuntimeError("The active workspace is not a verified ChatGPT Pro workspace")
    return selected


def fingerprint(workspace):
    return hashlib.sha256(workspace.encode()).hexdigest()


async def confirmed_workspace():
    receipt_path = REPO / RECEIPT
    if receipt_path.resolve(strict=True) != receipt_path:
        raise ValueError("The workspace receipt must be stored directly in the new generation")
    receipt = json.loads(receipt_path.read_bytes())
    if (receipt.get("generation") != "P3-rerun-01" or receipt.get("plan_type") != "pro"
            or receipt.get("workspace_match_status") != "matched" or not receipt.get("confirmed_at_utc")):
        raise ValueError("Invalid workspace receipt")
    selected = await active_pro_workspace()
    if fingerprint(selected) != receipt.get("workspace_sha256"):
        raise RuntimeError("The active workspace differs from the operator-confirmed workspace")
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    subcommands.add_parser("confirm-workspace", help="Record the workspace after the operator has verified it")
    subcommands.add_parser("check-workspace")
    run = subcommands.add_parser("run")
    run.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.action == "confirm-workspace":
        if (REPO / RECEIPT).exists():
            selected = asyncio.run(confirmed_workspace())
        else:
            selected = asyncio.run(active_pro_workspace())
            install_json(RECEIPT.as_posix(), {
                "schema_version": 1, "generation": "P3-rerun-01", "host": "hx90",
                "plan_type": "pro", "workspace_match_status": "matched",
                "workspace_sha256": fingerprint(selected), "confirmed_at_utc": utc_now(),
            })
    else:
        selected = asyncio.run(confirmed_workspace())
    if args.action == "run":
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        if not command:
            parser.error("run requires a command")
        environment = {key: value for key, value in os.environ.items()
                       if key not in {"OPENAI_API_KEY", "CODEX_API_KEY"}}
        environment["WMV_P2_WORKSPACE_ID"] = selected
        os.execvpe(command[0], command, environment)
    print(json.dumps({"workspace_match_status": "matched", "plan_type": "pro", "receipt": str(RECEIPT)}))


if __name__ == "__main__":
    main()
