"""Finite projection of the one-leaf short-key execution under GNU C++ / TSO.

W is the only version writer. Its locked CAS compares the clean version and
sets the lock bit. The reader's dirty-mask and change predicates ignore this
bit. No insertion bit is set when the leaf is already in insert mode.

Immutable searches are projected to constraints on the four changed cells:
slot key, key length, payload and permutation. The setup write to the slot
payload precedes the installation of its value because they share an address.
Within the writer's locked interval, order between independent slot stores is
not observable until the TSO flushes. The publication fence constrains which
writes the abstract compiler may issue before the permutation store. The
unlock compiler fence follows all of these stores in either case. No x86 fence
is introduced at either compiler fence.
"""

from dataclasses import dataclass, replace


PUBLICATION_FENCE = "compiler"
STORES = (("zero", 3, 0), ("key", 1, 1), ("length", 2, 1),
          ("value", 3, 1), ("publish", 4, 1))
ALL_STORES = frozenset(name for name, _, _ in STORES)
MAX_RETRIES = 2
LOCK_BIT = 1


@dataclass(frozen=True)
class State:
    memory: tuple[int, ...] = (0, 0, 0, 0, 0)
    buffer: tuple[tuple[int, int], ...] = ()
    issued: frozenset[str] = frozenset()
    writer: str = "probe"
    reader: str = "stable"
    version: int = 0
    key: int = 0
    length: int = 0
    value: int | None = None
    found: bool = False
    retries: int = 0


def initial():
    return State()


def write_memory(state, cell, value):
    memory = list(state.memory)
    memory[cell] = value
    return tuple(memory)


def transitions(state):
    if state.buffer:
        cell, value = state.buffer[0]
        yield f"flush:{cell}", replace(
            state, memory=write_memory(state, cell, value), buffer=state.buffer[1:],
        )
    if state.writer == "probe":
        yield "w_probe_version_and_permutation", replace(state, writer="lock")
    elif state.writer == "lock":
        if not state.buffer and state.memory[0] == 0:
            yield "w_locked_cas", replace(state, writer="validate", memory=write_memory(state, 0, LOCK_BIT))
    elif state.writer == "validate":
        yield "w_check_version_and_permutation", replace(state, writer="slot")
    elif state.writer == "slot":
        for name, cell, value in STORES:
            if name in state.issued:
                continue
            if name == "value" and "zero" not in state.issued:
                continue
            if name == "publish" and PUBLICATION_FENCE == "compiler" and state.issued != ALL_STORES - {"publish"}:
                continue
            yield f"w_{name}", replace(
                state, issued=state.issued | {name}, buffer=state.buffer + ((cell, value),),
            )
        if state.issued == ALL_STORES:
            yield "w_unlock", replace(state, writer="done", buffer=state.buffer + ((0, 0),))

    if state.reader == "stable":
        yield "r_stable", replace(state, reader="perm", version=state.memory[0])
    elif state.reader == "perm":
        following = "key" if state.memory[4] else "validate"
        yield "r_permutation", replace(state, reader=following)
    elif state.reader == "key":
        yield "r_key", replace(state, reader="length", key=state.memory[1])
    elif state.reader == "length":
        found = state.key == 1 and state.memory[2] == 1
        following = "value" if found else "validate"
        yield "r_length", replace(state, reader=following, length=state.memory[2], found=found)
    elif state.reader == "value":
        yield "r_value", replace(state, reader="validate", value=state.memory[3])
    elif state.reader == "validate":
        changed = (state.version ^ state.memory[0]) > LOCK_BIT
        if changed and state.retries == MAX_RETRIES:
            yield "r_cutoff", replace(state, reader="pending")
        elif changed:
            yield "r_retry", replace(state, reader="stable", retries=state.retries + 1,
                                     found=False, key=0, length=0, value=None)
        else:
            yield "r_return", replace(state, reader="done")


def check_input():
    history = (
        "w_probe_version_and_permutation", "w_locked_cas", "w_check_version_and_permutation",
        "w_zero", "w_key", "w_length", "w_value", "w_publish",
        "flush:3", "flush:1", "flush:2", "flush:3", "flush:4",
        "r_stable", "r_permutation", "r_key", "r_length", "r_value", "r_return",
        "w_unlock", "flush:0",
    )
    state = initial()
    for wanted in history:
        choices = [new for event, new in transitions(state) if event == wanted]
        if len(choices) != 1:
            raise ValueError(f"event {wanted} has {len(choices)} matching transitions")
        state = choices[0]
    assert state.writer == state.reader == "done"
    assert state.found and state.value == 1
    print("checked ordinary insert and GET history")


if __name__ == "__main__":
    check_input()
