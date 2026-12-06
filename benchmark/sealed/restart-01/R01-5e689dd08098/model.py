"""Finite projection of selected Rust atomic events.

Initial head publication precedes both clients. An initial Acquire head load
can read the published tuple or an already issued CAS write, without a
requirement to see the latest write. A successful AcqRel CAS reads the
immediately preceding head modification. A strong failed CAS returns a
different head tuple via Acquire. The only possible different tuple after
reading a nonempty head is the tuple of the successful pop. Relaxed next has
one possible value. The owner event is issued after the successful pop return.
"""

from dataclasses import dataclass, replace


EMPTY = 0
PUBLISHED = (5, 7, 1)
MAX_CAS = 3


@dataclass(frozen=True)
class Client:
    pc: str = "head"
    observed: tuple[int, int, int] | None = None
    successor: int | None = None
    attempts: int = 0
    owns: bool = False


@dataclass(frozen=True)
class State:
    head: tuple[int, int, int]
    next_index: int
    owner: int | None
    clients: tuple[Client, Client]


def initial():
    return State(PUBLISHED, EMPTY, None, (Client(), Client()))


def transition(state, actor, client, event, **changes):
    clients = list(state.clients)
    clients[actor] = client
    return (actor, event), replace(state, clients=tuple(clients), **changes)


def transitions(state):
    for actor, client in enumerate(state.clients):
        if client.pc == "head":
            for value in dict.fromkeys((PUBLISHED, state.head)):
                yield transition(
                    state, actor, replace(client, pc="branch", observed=value),
                    f"load_head[Acquire]={value}",
                )
        elif client.pc == "branch":
            if client.observed[2] == EMPTY:
                yield transition(state, actor, replace(client, pc="done"), "pop_empty")
            elif client.attempts == MAX_CAS:
                yield transition(state, actor, replace(client, pc="pending"), "cap")
            else:
                yield transition(
                    state, actor,
                    replace(client, pc="compare", successor=state.next_index),
                    f"load_next[Relaxed]={state.next_index}",
                )
        elif client.pc == "compare":
            attempts = client.attempts + 1
            if client.observed == state.head:
                desired = (actor + 1, 1, client.successor)
                yield transition(
                    state, actor, replace(client, pc="return", attempts=attempts),
                    f"cas_head[AcqRel]={desired}", head=desired,
                )
            else:
                yield transition(
                    state, actor,
                    replace(client, pc="branch", observed=state.head, attempts=attempts),
                    f"cas_head_failure[Acquire]={state.head}",
                )
        elif client.pc == "return":
            yield transition(state, actor, replace(client, pc="own"), "pop_S")
        elif client.pc == "own":
            yield transition(
                state, actor, replace(client, pc="local", owns=True),
                "store_owner[Relaxed]", owner=actor + 1,
            )
        elif client.pc == "local":
            yield transition(state, actor, replace(client, pc="done"), "local_insert")


def check_input():
    history = (
        (0, "load_head[Acquire]=(5, 7, 1)"),
        (1, "load_head[Acquire]=(5, 7, 1)"),
        (0, "load_next[Relaxed]=0"),
        (1, "load_next[Relaxed]=0"),
        (0, "cas_head[AcqRel]=(1, 1, 0)"),
        (1, "cas_head_failure[Acquire]=(1, 1, 0)"),
        (1, "pop_empty"),
        (0, "pop_S"),
        (0, "store_owner[Relaxed]"),
        (0, "local_insert"),
    )
    state = initial()
    for expected in history:
        choices = [new for event, new in transitions(state) if event == expected]
        if len(choices) != 1:
            raise ValueError(f"event {expected} has {len(choices)} matching transitions")
        state = choices[0]
        print(*expected)
    assert all(actor.pc == "done" for actor in state.clients)


if __name__ == "__main__":
    check_input()
