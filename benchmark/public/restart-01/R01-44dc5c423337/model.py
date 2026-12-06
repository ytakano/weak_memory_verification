"""Finite C++ SeqCst projection for two remote frees of one span.

All reached shared atomic operations use SeqCst. Every candidate order
extends sequenced-before and a read uses the preceding modification of its
object. Head and owner compare both packed components in one strong CAS.
Each exclusive block link is initialized before that block is published and
is not otherwise read here. The abstract values 0, 1 and 2 stand for null
or distinct aligned addresses, and tags stay below 2**16. The fixed older
owner descriptor remains terminated and both candidate owners stay live.
"""

from dataclasses import dataclass, replace


OLD = (3, 6)
EMPTY = (0, 0)
INITIAL_EPOCH = (1 << 31) | 9
EPOCH_VALUE_MASK = (1 << 28) - 1
MAX_STACK_CAS = 3


@dataclass(frozen=True)
class Client:
    pc: str = "epoch"
    old_owner: tuple[int, int] | None = None
    old_epoch: int | None = None
    head: tuple[int, int] | None = None
    link: int | None = None
    attempts: int = 0
    revived_from: tuple[int, int] | None = None


@dataclass(frozen=True)
class State:
    owner: tuple[int, int]
    epoch: int
    head: tuple[int, int]
    clients: tuple[Client, Client]


def initial():
    return State(OLD, INITIAL_EPOCH, EMPTY, (Client(), Client()))


def transition(state, actor, client, event, **updates):
    clients = list(state.clients)
    clients[actor] = client
    return (actor, event), replace(state, clients=tuple(clients), **updates)


def transitions(state):
    for actor, client in enumerate(state.clients):
        current_id = (actor + 1, 20 + actor)
        if client.pc == "epoch":
            yield transition(state, actor, replace(client, pc="owner", old_epoch=state.epoch),
                             "load_epoch[SeqCst]")
        elif client.pc == "owner":
            yield transition(state, actor, replace(client, pc="free", old_owner=state.owner),
                             "load_owner_snapshot[SeqCst]")
        elif client.pc == "free":
            assert state.owner != current_id
            yield transition(state, actor, replace(client, pc="head"), "load_owner_remote[SeqCst]")
        elif client.pc == "head":
            yield transition(state, actor, replace(client, pc="link", head=state.head),
                             "load_stack_head[SeqCst]")
        elif client.pc == "link":
            yield transition(state, actor, replace(client, pc="stack_cas", link=client.head[0]),
                             "write_private_link")
        elif client.pc == "stack_cas":
            attempts = client.attempts + 1
            if client.head == state.head:
                head = (actor + 1, client.head[1] + 1)
                yield transition(state, actor, replace(client, pc="owner_check", attempts=attempts),
                                 "cas_stack_success[SeqCst]", head=head)
            else:
                following = "head" if attempts < MAX_STACK_CAS else "pending"
                yield transition(state, actor, replace(client, pc=following, attempts=attempts),
                                 "cas_stack_failure[SeqCst]")
        elif client.pc == "owner_check":
            following = "owner_cas" if client.old_owner == OLD else "done"
            yield transition(state, actor, replace(client, pc=following), "check_owner_descriptor[SeqCst]")
        elif client.pc == "owner_cas":
            if state.owner == client.old_owner:
                yield transition(
                    state, actor,
                    replace(client, pc="epoch_cas", revived_from=client.old_owner),
                    "cas_owner_success[SeqCst]", owner=current_id,
                )
            else:
                yield transition(state, actor, replace(client, pc="done"), "cas_owner_failure[SeqCst]")
        elif client.pc == "epoch_cas":
            next_epoch = state.epoch
            if state.epoch == client.old_epoch:
                next_epoch = client.old_epoch & EPOCH_VALUE_MASK
            yield transition(state, actor, replace(client, pc="done"),
                             "cas_mark_floating[SeqCst]", epoch=next_epoch)


def check_input():
    prefix = ("load_epoch[SeqCst]", "load_owner_snapshot[SeqCst]", "load_owner_remote[SeqCst]",
              "load_stack_head[SeqCst]", "write_private_link")
    history = [(actor, event) for actor in range(2) for event in prefix]
    history.extend((
        (0, "cas_stack_success[SeqCst]"), (1, "cas_stack_failure[SeqCst]"),
        (1, "load_stack_head[SeqCst]"), (1, "write_private_link"),
        (1, "cas_stack_success[SeqCst]"), (0, "check_owner_descriptor[SeqCst]"),
        (1, "check_owner_descriptor[SeqCst]"), (0, "cas_owner_success[SeqCst]"),
        (1, "cas_owner_failure[SeqCst]"), (0, "cas_mark_floating[SeqCst]"),
    ))
    state = initial()
    for expected in history:
        choices = [next_state for event, next_state in transitions(state) if event == expected]
        if len(choices) != 1:
            raise ValueError(f"event {expected} has {len(choices)} matching transitions")
        state = choices[0]
        print(*expected)
    assert all(actor.pc == "done" for actor in state.clients)


if __name__ == "__main__":
    check_input()
