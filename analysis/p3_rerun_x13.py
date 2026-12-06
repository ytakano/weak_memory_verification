"""Run and verify the registered public X13 consumer-count qualification."""

from datetime import UTC, datetime
from pathlib import Path
import socket
from uuid import UUID

from analysis.p3_rerun_acceptance import (
    ADJUDICATION, GENERATION, REGISTRATION, ROOT, decode, digest, nonblank, pinned, publish, reference, require,
)

AMENDMENT = REGISTRATION.parent / "x13-qualification.json"
STAGE = "X13-public-qualification"
CONTROL = Path("runs/p3-rerun-01")
RECEIPTS = CONTROL / "operator" / "x13-qualification"
REVIEW = ADJUDICATION / "X13-public-qualification-review.json"
OPERATION = "verify_loom"


def load_amendment(root):
    amendment = reference(root, AMENDMENT)
    config = decode(pinned(root, amendment))
    require(
        config["schema_version"] == 1 and config["generation"] == GENERATION
        and config["id"] == "P3-rerun-01-x13-qualification-01"
        and config["base_registration"] == reference(root, REGISTRATION)
        and (config["method"], config["skill_condition"], config["parameter"], config["values"])
        == ("A1", "S0", "CONSUMERS", [2, 3]),
        "unexpected X13 qualification registration",
    )
    source = pinned(root, config["model"], under=Path("benchmark/public/memory-model")).decode("utf-8")
    return amendment, config, source


def receipt_path(consumers):
    return RECEIPTS / f"consumers-{consumers}.json"


def verify_receipt(root, amendment, config, consumers):
    receipt = reference(root, receipt_path(consumers))
    record = decode(pinned(root, receipt))
    call = record["verification"]
    require(
        record["generation"] == GENERATION and record["registration"] == amendment
        and record["method"] == config["method"] and record["skill_condition"] == config["skill_condition"]
        and record["parameters"] == {config["parameter"]: consumers}
        and record["host"] == config["host"]
        and datetime.fromisoformat(record["started_at"]) >= datetime.fromisoformat(config["registered_at"])
        and call["study_stage"] == STAGE and call["parent_run_id"] == config["fixture_slice"]
        and call["operation"] == OPERATION and call["requested_bound"] == consumers,
        "qualification receipt does not identify the registered public execution",
    )
    require(
        call["source_sha256"] == config["model"]["sha256"]
        and call["mapping_sha256"] == digest(config["mapping"].encode("utf-8"))
        and call["image_id"] == config["image_id"]
        and call["pinned_tool_sha256"] == config["pinned_tool_sha256"],
        "qualification source, mapping or toolchain differs from preregistration",
    )
    require(
        call["exit_code"] == 0 and call["oom_killed"] is False and call["budget_trigger"] is None
        and call["docker_network_mode"] == "none"
        and call["mount_writable"] and all(value is False for value in call["mount_writable"].values())
        and call["cgroup_before"]["memory.max"] == config["memory_bytes"]
        and call["cgroup_before"]["memory.swap.max"] == 0,
        "qualification did not complete under the registered limits and isolation",
    )
    asset_id = call["model_asset_id"]
    require(str(UUID(asset_id)) == asset_id, "invalid qualification model asset ID")
    archive = RECEIPTS / "verification-inputs" / asset_id
    for name, expected in (
        ("model.rs", config["model"]["sha256"]),
        ("mapping.txt", call["mapping_sha256"]),
        ("driver.rs", config["pinned_tool_sha256"]["loom_driver.rs"]),
    ):
        pinned(root, {"path": (archive / name).as_posix(), "sha256": expected}, under=archive)
    output = pinned(root, {"path": (archive / "output.txt").as_posix(), "sha256": call["output_sha256"]}, under=archive)
    lines = output.decode("utf-8").splitlines()
    counts = [line for line in lines if line.startswith("WMV_X13_CONSUMERS=")]
    require(
        counts == [f"WMV_X13_CONSUMERS={consumers}"]
        and lines.count("WMV_LOOM_DRIVER_RETURNED") == 1 and lines[-1] == "WMV_LOOM_DRIVER_RETURNED",
        "qualification output lacks the effective consumer count or the driver's completion marker",
    )
    return receipt


def verified_parameters(root, review_ref, method):
    amendment, config, _ = load_amendment(root)
    require(review_ref["path"] == REVIEW.as_posix(), "unexpected X13 qualification review path")
    review = decode(pinned(root, review_ref, under=ADJUDICATION))
    require(
        review["generation"] == GENERATION and review["registration"] == amendment
        and review["status"] == "accepted" and review["method"] == method == config["method"]
        and review["skill_condition"] == config["skill_condition"]
        and nonblank(review["reviewer"]) and nonblank(review["rationale"])
        and datetime.fromisoformat(review["reviewed_at"]).utcoffset() == UTC.utcoffset(None)
        and review["parameters_demonstrated"] == [config["parameter"]],
        "X13 qualification needs independent acceptance for the selected S0 method",
    )
    expected = [verify_receipt(root, amendment, config, consumers) for consumers in config["values"]]
    require(review["receipts"] == expected, "X13 qualification review does not bind both registered executions")
    return set(review["parameters_demonstrated"])


def execute(root):
    from runner.p2_resources import SystemTrialScope
    from runner.p3_run import broker_class, control_lock

    amendment, config, source = load_amendment(root)
    host = socket.gethostname().split(".", 1)[0]
    require(host == config["host"], "run public qualification on the registered host")
    directory = root / RECEIPTS
    directory.mkdir(mode=0o700, exist_ok=True)
    broker_type = broker_class("p4_verifiers", "P4VerificationBroker")
    with control_lock(root / CONTROL, "worker", blocking=False) as idle:
        require(idle, "wait for the existing generation worker to finish")
        for consumers in config["values"]:
            if not (root / receipt_path(consumers)).exists():
                trial = SystemTrialScope.trial(config["fixture_slice"], config["memory_bytes"])
                started = datetime.now(UTC).isoformat()
                try:
                    broker = broker_type(
                        None, config["method"], config["tool_root"], trial=trial,
                        limits={"memory_bytes": config["memory_bytes"], "wall_seconds": None, "cpu_seconds": None},
                        assignment={"stage": STAGE}, input_root=directory, run_directory=directory,
                    )
                    broker.preflight()
                    call = broker.invoke(OPERATION, {"source": source, "mapping": config["mapping"], "bound": str(consumers)})
                    publish(root, receipt_path(consumers), {
                        "generation": GENERATION, "registration": amendment, "host": host, "started_at": started,
                        "method": config["method"], "skill_condition": config["skill_condition"],
                        "parameters": {config["parameter"]: consumers}, "verification": call,
                    })
                finally:
                    trial.recover_after_exit()
                    trial.remove()
            verified = verify_receipt(root, amendment, config, consumers)
            print(f"{verified['sha256']}  {verified['path']}")


if __name__ == "__main__":
    execute(ROOT)
