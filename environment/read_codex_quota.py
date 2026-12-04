"""Read Codex ChatGPT quota through the local app-server without starting a model turn."""

import asyncio
import json
import os
import signal
from contextlib import suppress
from datetime import datetime, timezone


async def send(proc, **message):
    proc.stdin.write(json.dumps(message).encode() + b"\n")
    await proc.stdin.drain()


async def read_response(proc, request_id):
    while line := await proc.stdout.readline():
        message = json.loads(line)
        if message.get("id") != request_id:
            continue
        if "error" in message:
            raise RuntimeError(f"Codex app-server request {request_id} failed")
        return message["result"]
    raise RuntimeError(f"Codex app-server closed before responding to request {request_id}")


async def stop(proc):
    # The npm entrypoint can spawn the native CLI with inherited pipes.
    if proc.stdin is not None:
        proc.stdin.close()
    with suppress(ProcessLookupError):
        os.killpg(proc.pid, signal.SIGTERM)
    try:
        await asyncio.wait_for(proc.wait(), timeout=3)
    except TimeoutError:
        with suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        await proc.wait()


async def observe():
    env = {
        key: value for key, value in os.environ.items()
        if key not in {"OPENAI_API_KEY", "CODEX_API_KEY"}
    }
    login = await asyncio.create_subprocess_exec(
        "codex", "login", "status",
        env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    try:
        stdout, stderr = await asyncio.wait_for(login.communicate(), timeout=10)
    finally:
        if login.returncode is None:
            await stop(login)
    if login.returncode != 0 or b"Logged in using ChatGPT" not in stdout + stderr:
        raise RuntimeError("ChatGPT login has not been confirmed")

    proc = await asyncio.create_subprocess_exec(
        "codex", "app-server", "-c", 'forced_login_method="chatgpt"',
        "-c", 'model_provider="openai"', "--listen", "stdio://",
        env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL, start_new_session=True,
    )
    try:
        async with asyncio.timeout(25):
            await send(proc, id=1, method="initialize", params={
                "clientInfo": {"name": "weak_memory_preflight", "version": "0.1"},
            })
            await read_response(proc, 1)
            await send(proc, method="initialized")
            await send(proc, id=2, method="account/rateLimits/read")
            result = await read_response(proc, 2)
    finally:
        await stop(proc)

    identifiers = ("limitId", "limitName", "planType", "rateLimitReachedType")
    window_fields = ("usedPercent", "windowDurationMins", "resetsAt")
    buckets = result.get("rateLimitsByLimitId") or {}
    default = result.get("rateLimits") or {}
    if default.get("limitId") and default["limitId"] not in buckets:
        buckets[default["limitId"]] = default
    observations = {}
    for bucket, snapshot in buckets.items():
        observation = {field: snapshot.get(field) for field in identifiers}
        for name in ("primary", "secondary"):
            window = snapshot.get(name)
            observation[name] = {field: window.get(field) for field in window_fields} if window else None
        observations[bucket] = observation
    codex = observations.get("codex", {})
    if not any(
        codex.get(name) and codex[name]["usedPercent"] is not None and codex[name]["resetsAt"] is not None
        for name in ("primary", "secondary")
    ):
        raise RuntimeError("Codex quota usage or reset time is unavailable")
    return {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "auth_mode": "chatgpt",
        "model_provider": "openai",
        "rate_limits": observations,
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(observe()), indent=2))
