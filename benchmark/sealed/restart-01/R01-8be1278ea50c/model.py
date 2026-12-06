"""Validate the ordering input and replay a normal bounded reservation history."""

import json
from pathlib import Path


def check_input():
    options = json.loads(Path(__file__).with_name("model.json").read_text(encoding="utf-8"))
    if options["activate_head"] not in {"seq_cst", "release"}:
        raise ValueError("invalid head store order")
    if options["slot_count"] != 3 or options["node_count"] != 4:
        raise ValueError("invalid slot or node bound")

    epoch = options["initial_epoch"]
    invalid = "inactive"
    slots = [invalid] * options["slot_count"]
    slot_epochs = [0] * options["slot_count"]
    pointer = "target"
    observed = []
    for reader in range(2):
        if slot_epochs[reader] != epoch:
            assert slots[reader] == invalid
            slots[reader] = ()
            slot_epochs[reader] = epoch
        assert slot_epochs[reader] == epoch
        observed.append(pointer)

    pointer = None
    batch = []
    for node in ("target", "extra1", "extra2", "extra3"):
        batch.insert(0, node)
    assert observed == ["target", "target"] and pointer is None
    assert len(batch) == options["node_count"] == options["retire_threshold"]

    links = 0
    representative = batch[-1]
    for index, head in enumerate(slots):
        if head != invalid and slot_epochs[index] >= epoch:
            link = batch[links]
            assert link != representative
            slots[index] = (link, *head)
            links += 1
    assert links == 2
    refs = links

    callbacks = []
    for reader in range(2):
        head, slots[reader] = slots[reader], invalid
        for _ in head:
            previous = refs
            refs -= 1
            if previous == 1:
                callbacks.extend(batch)
        if reader == 0:
            assert not callbacks and refs == 1
    assert refs == 0 and callbacks == batch
    print("loaded input and reached reservation, batch registration and reclamation")


if __name__ == "__main__":
    check_input()
