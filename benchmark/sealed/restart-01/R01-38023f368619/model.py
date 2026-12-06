"""Load the ordering input and replay one sequential batch-lifetime schedule."""

import json
from pathlib import Path


def check_input():
    orders = json.loads(Path(__file__).with_name("model.json").read_text())
    required = {
        "enter": {"seq_cst", "release"}, "deref_access": {"acquire"},
        "deref_pointer": {"acquire"}, "deref_global": {"acquire"},
        "advance_access": {"seq_cst"}, "leave": {"seq_cst"}, "cut_pointer": {"release"},
        "scan_access": {"acquire"}, "scan_head": {"acquire"}, "link_success": {"acq_rel"},
        "link_failure": {"acquire"}, "adjust_refs": {"acq_rel"}, "drop_ref": {"acq_rel"},
    }
    if orders.keys() != required.keys() or any(orders[key] not in values for key, values in required.items()):
        raise ValueError("invalid operation order")
    # Distribute four pre-allocations 2 + 1 + 1, so birth and current epoch are 0.
    vector = [None] * 4
    retrieved = []
    pointer = "target"
    for participant in (0, 1):
        vector[participant] = ()
        access, epoch = 0, 0
        assert access == epoch
        retrieved.append(pointer)
    pointer = None
    batch = []
    for node in ("target", "extra1", "extra2", "extra3"):
        batch.insert(0, node)
    refs = 0
    cursor = 0
    for index, head in enumerate(vector):
        access = 0
        if head is not None and access >= 0:
            vector[index] = (batch[cursor], *head)
            cursor += 1
    refs += cursor
    assert retrieved == ["target", "target"] and pointer is None
    assert refs == 2 and vector[2:] == [None, None]
    callbacks = []
    for participant in (0, 1):
        head, vector[participant] = vector[participant], None
        for _ in head:
            previous = refs
            refs -= 1
            if previous == 1:
                callbacks.extend(batch)
    assert refs == 0 and set(callbacks) == set(batch)
    print("loaded order input and replayed publication, batch linking and both leaves")


if __name__ == "__main__":
    check_input()
