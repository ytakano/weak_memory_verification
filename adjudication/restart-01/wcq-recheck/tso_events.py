"""Enumerate local x86-TSO event projections from the wCQ GCC mapping."""

from collections import deque
from dataclasses import dataclass, replace
import json


@dataclass(frozen=True)
class Word:
    value: int
    writer: str
    generation: int = 0


@dataclass(frozen=True)
class State:
    memory: tuple
    owner: int = 0
    reader: int = 0
    buffer: tuple = ()
    reads: tuple = ()
    local_cas: bool | None = None
    clear_cas: bool | None = None


def write(memory, updates):
    result = list(memory)
    for address, word in updates:
        result[address] = word
    return tuple(result)


def values(words):
    return tuple(word.value for word in words)


def explore(initial, transitions, observe):
    previous = {initial: None}
    work = deque([initial])
    evidence = {}
    while work:
        state = work.popleft()
        for label, words in observe(state):
            if label not in evidence:
                history = []
                node = state
                while previous[node] is not None:
                    node, event = previous[node]
                    history.append(event)
                evidence[label] = {
                    "events": history[::-1],
                    "reads": [word.__dict__ for word in words],
                }
        for event, new_state in transitions(state):
            if new_state not in previous:
                previous[new_state] = (state, event)
                work.append(new_state)
    return {"states": len(previous), "observations": evidence}


# The first two words are the same adjacent pair used by wide and half accesses.
ADDON, ENTRY, SEQ1, LOCAL, CNT, SEQ2, COUNTER = range(7)


def phase2(publication):
    initial = State(tuple(Word(value, "init") for value in (0, 0, 1, 0, 0, 0, 0)))
    owner = []
    for sequence, count in ((2, 0), (3, 1)):
        for name, kind, updates, expected in (
            ("reserve", "locked", ((COUNTER, count + 2),), (0,)),
            ("seq1", "locked", ((SEQ1, sequence),), None),
            ("local", "store", ((LOCAL, COUNTER),), None),
            ("cnt", "store", ((CNT, count),), None),
            ("seq2", publication, ((SEQ2, sequence),), None),
            ("publish", "locked", ((ADDON, 1), (ENTRY, count + 1)), (0, count)),
            ("fix_local", "locked", ((COUNTER, count),), (count + 2,)),
            ("clear", "locked", ((ADDON, 0), (ENTRY, count + 1)), (1, count + 1)),
        ):
            event = f"owner.{sequence}.{name}"
            owner.append((event, kind, tuple((address, Word(value, event, sequence))
                                            for address, value in updates), expected))

    def transitions(state):
        if state.buffer:
            store, *rest = state.buffer
            yield f"drain {store[1].writer}", replace(
                state, memory=write(state.memory, (store,)), buffer=tuple(rest))
        if state.owner < len(owner):
            event, kind, updates, expected = owner[state.owner]
            if kind == "store":
                yield f"issue {event}", replace(state, owner=state.owner + 1,
                                                buffer=state.buffer + updates)
            elif not state.buffer:
                observed = values(state.memory[address] for address, _ in updates)
                success = expected is None or observed == expected
                if event.endswith((".reserve", ".publish")):
                    assert success, "owner branches outside the selected local projection"
                if success and event.endswith(".publish"):
                    generation = updates[0][1].generation
                    assert all(state.memory[address].generation == generation
                               for address in (SEQ1, SEQ2, LOCAL, CNT))
                yield f"{event} success={success}", replace(
                    state, owner=state.owner + 1,
                    memory=write(state.memory, updates) if success else state.memory)

        if state.reader == 0:
            if state.memory[ADDON].value == 1:
                yield "helper.locked_load addon,entry", replace(
                    state, reader=1, reads=(state.memory[ADDON], state.memory[ENTRY]))
        elif state.reader <= 4:
            address = (SEQ2, LOCAL, CNT, SEQ1)[state.reader - 1]
            name = ("seq2", "local", "cnt", "seq1")[state.reader - 1]
            yield f"helper.load {name}", replace(state, reader=state.reader + 1,
                                                  reads=state.reads + (state.memory[address],))
        elif state.reader == 5:
            _, _, seq2, local, count, seq1 = values(state.reads)
            checked = seq1 == seq2
            success = checked and state.memory[local].value == count + 2
            memory = write(state.memory, ((local, Word(count, "helper.fix_local", seq1)),)) \
                if success else state.memory
            yield f"helper.local_check={checked} local_CAS={success}", replace(
                state, reader=6, memory=memory, local_cas=success if checked else None)
        elif state.reader == 6:
            success = values(state.memory[:2]) == values(state.reads[:2])
            memory = write(state.memory, ((ADDON, Word(0, "helper.clear")),
                                          (ENTRY, replace(state.reads[1], writer="helper.clear")))) \
                if success else state.memory
            yield f"helper.clear_CAS2={success}", replace(
                state, reader=7, memory=memory, clear_cas=success)

    def observe(state):
        if state.reader != 7:
            return
        addon, _, seq2, local, count, seq1 = state.reads
        if seq2.value != seq1.value:
            yield "different_sequence_values_skip_local_cas", state.reads
        elif seq2.generation == local.generation == count.generation == seq1.generation:
            if addon.generation == seq1.generation and state.local_cas:
                yield "same_addon_and_descriptor_generation_local_cas_succeeds", state.reads
            if addon.generation != seq1.generation and state.local_cas and not state.clear_cas:
                yield "old_addon_new_descriptor_local_cas_succeeds_old_clear_fails", state.reads
        else:
            raise AssertionError("accepted mixed descriptor fields in this local projection")

    return explore(initial, transitions, observe)


def split_pair():
    initial = State((Word(0, "init"), Word(128, "init")))

    def transitions(state):
        if state.owner == 0:
            # The note-only CAS2 still compares both halves and writes both halves.
            success = values(state.memory) == (0, 128)
            memory = (Word(1, "writer.note_CAS2"), Word(128, "writer.note_CAS2")) \
                if success else state.memory
            yield "writer.change_note_CAS2", replace(
                state, owner=1, memory=memory)
        elif state.owner == 1:
            # The partial RMW uses the high word of the same 16-byte object.
            success = state.memory[ENTRY].value == 128
            memory = (state.memory[ADDON], Word(129, "writer.entry_CAS64")) \
                if success else state.memory
            yield "writer.change_entry_CAS64", replace(
                state, owner=2, memory=memory)
        if state.reader < 2:
            address = state.reader
            yield f"reader.load_half_at_offset_{8 * address}", replace(
                state, reader=state.reader + 1, reads=state.reads + (state.memory[address],))
        elif state.reader == 2:
            success = values(state.memory) == values(state.reads)
            memory = (Word(2, "reader.CAS2"), Word(130, "reader.CAS2")) if success else state.memory
            yield f"reader.validate_CAS2={success}", replace(state, reader=3, memory=memory,
                                                             clear_cas=success)

    def observe(state):
        if state.reader == 3 and values(state.reads) == (0, 129):
            assert not state.clear_cas
            yield "split_pair_never_existed_validation_fails", state.reads

    return explore(initial, transitions, observe)


def main():
    results = {"seq_cst": phase2("locked"), "release": phase2("store"), "split": split_pair()}
    required_phase2 = {
        "different_sequence_values_skip_local_cas",
        "same_addon_and_descriptor_generation_local_cas_succeeds",
        "old_addon_new_descriptor_local_cas_succeeds_old_clear_fails",
    }
    assert all(set(results[variant]["observations"]) == required_phase2
               for variant in ("seq_cst", "release"))
    assert results["split"]["observations"]
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
