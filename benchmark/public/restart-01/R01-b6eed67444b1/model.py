"""Validate the bounded ordering input and replay an ordinary sequential history."""

import json
from pathlib import Path


def check_input():
    path = Path(__file__).with_name("model.json")
    configuration = json.loads(path.read_text(encoding="utf-8"))
    fence = configuration["activate_fence"]
    if fence not in {"seq_cst", "none"}:
        raise ValueError("unknown activate fence")
    if configuration["advance_fence"] != "seq_cst":
        raise ValueError("advance fence must be sequentially consistent")

    global_epoch = configuration["initial_epoch"]
    slots = [-1]
    if configuration["slots"] != 2 or configuration["activation_attempts"] < 1:
        raise ValueError("invalid guard bounds")

    # Reader activates and obtains access while the initially published target exists.
    slots[0] = global_epoch
    assert slots[0] == global_epoch

    # The updater cuts the pointer and retires the target under its own guard.
    slots.append(global_epoch)
    assert slots[1] == global_epoch
    retired_epoch = slots[1]
    slots[1] = -1

    access_held = True
    delete_epoch = None
    for attempt in range(configuration["reclamation_calls"]):
        if all(slot in {-1, global_epoch} for slot in slots):
            global_epoch += 1
        assert global_epoch <= configuration["maximum_epoch"]
        if global_epoch >= retired_epoch + configuration["reclaim_offset"]:
            assert not access_held
            delete_epoch = global_epoch
        if attempt == 0:
            access_held = False
            slots[0] = -1
    assert delete_epoch == configuration["maximum_epoch"]
    print("loaded input and reached guard use, retirement and epoch-bounded reclamation")


if __name__ == "__main__":
    check_input()
