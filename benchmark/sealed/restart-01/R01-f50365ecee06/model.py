"""Bounded message-queue transitions and a sequential input replay."""

from dataclasses import dataclass, replace


ENQUEUE_EXCHANGE = "release"
NULL = ""
MAX_WAITS = 4


@dataclass(frozen=True)
class Access:
    location: str
    order: str
    read: str | None = None
    write: str | None = None


@dataclass(frozen=True)
class Producer:
    first: str
    last: str
    pc: str = "clear"
    prev: str = NULL


@dataclass(frozen=True)
class Consumer:
    call: int = 0
    pc: str = "entry"
    current: str = NULL
    next_node: str = NULL
    target: str = NULL
    waits: int = 0


@dataclass(frozen=True)
class State:
    producers: tuple[Producer, Producer]
    consumer: Consumer
    callbacks: tuple[str, ...] = ()


def initial(lengths):
    if len(lengths) != 2 or any(length not in (1, 2) for length in lengths):
        raise ValueError("two batch lengths, each 1 or 2, are required")
    memory = {"front": NULL, "back": NULL}
    producers = []
    for batch, length in zip(("A", "B"), lengths, strict=True):
        first = batch + "1"
        last = batch + str(length)
        memory[first] = last if length == 2 else NULL
        memory[last] = NULL
        producers.append(Producer(first, last))
    return State(tuple(producers), Consumer()), memory


def next_producer(state, actor, producer):
    producers = list(state.producers)
    producers[actor] = producer
    return replace(state, producers=tuple(producers))


def advance_call(state, consumer, callbacks=None):
    next_call = consumer.call + 1
    updates = {} if callbacks is None else {"callbacks": callbacks}
    return replace(state, consumer=Consumer(call=next_call, pc="entry" if next_call < 2 else "done"),
                   **updates)


def waited(consumer):
    waits = consumer.waits + 1
    return replace(consumer, waits=waits, pc="pending" if waits == MAX_WAITS else consumer.pc)


def events(state, actor, reads):
    if actor in (0, 1):
        producer = state.producers[actor]
        if producer.pc == "clear":
            result = next_producer(state, actor, replace(producer, pc="exchange"))
            yield "clear_tail", Access(producer.last, "relaxed", write=NULL), result
        elif producer.pc == "exchange":
            for prev in reads["back"]:
                result = next_producer(state, actor, replace(producer, pc="link", prev=prev))
                yield "enqueue_exchange", Access("back", ENQUEUE_EXCHANGE, prev, producer.last), result
        elif producer.pc == "link":
            result = next_producer(state, actor, replace(producer, pc="return"))
            if producer.prev == NULL:
                yield "publish_front", Access("front", "seq_cst", write=producer.first), result
            else:
                yield "publish_next", Access(producer.prev, "release", write=producer.first), result
        elif producer.pc == "return":
            yield "enqueue_return", None, next_producer(state, actor, replace(producer, pc="done"))
        return

    consumer = state.consumer
    if consumer.pc == "entry":
        if consumer.call == 1 and any(producer.pc != "done" for producer in state.producers):
            return
        for tail in reads["back"]:
            access = Access("back", "acquire", read=tail)
            following = replace(state, consumer=replace(consumer, pc="find_front"))
            yield "drain_check_back", access, following if tail else advance_call(state, consumer)
    elif consumer.pc == "find_front":
        for front in reads["front"]:
            following = replace(consumer, pc="clear_front", current=front) if front else waited(consumer)
            yield "drain_find_front", Access("front", "acquire", read=front), replace(state, consumer=following)
    elif consumer.pc == "clear_front":
        yield "drain_clear_front", Access("front", "relaxed", write=NULL), replace(
            state, consumer=replace(consumer, pc="reset"),
        )
    elif consumer.pc == "reset":
        for tail in reads["back"]:
            following = replace(consumer, pc="walk" if tail else "outside_contract", target=tail)
            yield "drain_reset", Access("back", "acq_rel", tail, NULL), replace(state, consumer=following)
    elif consumer.pc == "walk":
        if consumer.current == consumer.target:
            yield "drain_tail_callback", None, advance_call(
                state, consumer, callbacks=state.callbacks + (consumer.current,),
            )
        else:
            for successor in reads[consumer.current]:
                if successor:
                    following = replace(consumer, pc="callback", next_node=successor)
                    yield "drain_read_next", Access(consumer.current, "acquire", read=successor), replace(
                        state, consumer=following,
                    )
                else:
                    yield "drain_read_next", Access(consumer.current, "acquire", read=NULL), replace(
                        state, consumer=waited(consumer),
                    )
    elif consumer.pc == "callback":
        yield "drain_callback", None, replace(
            state, consumer=replace(consumer, pc="walk", current=consumer.next_node),
            callbacks=state.callbacks + (consumer.current,),
        )


def check_input():
    generations = (
        (0, "clear_tail"), (0, "enqueue_exchange"), (0, "publish_front"), (0, "enqueue_return"),
        (2, "drain_check_back"), (2, "drain_find_front"), (2, "drain_clear_front"), (2, "drain_reset"),
        (1, "clear_tail"), (1, "enqueue_exchange"), (1, "publish_front"), (1, "enqueue_return"),
        (2, "drain_read_next"), (2, "drain_callback"), (2, "drain_tail_callback"),
        (2, "drain_check_back"), (2, "drain_find_front"), (2, "drain_clear_front"), (2, "drain_reset"),
        (2, "drain_read_next"), (2, "drain_callback"), (2, "drain_tail_callback"),
    )
    delayed_link = (
        (0, "clear_tail"), (0, "enqueue_exchange"), (0, "publish_front"), (0, "enqueue_return"),
        (1, "clear_tail"), (1, "enqueue_exchange"),
        (2, "drain_check_back"), (2, "drain_find_front"), (2, "drain_clear_front"), (2, "drain_reset"),
        (2, "drain_read_next"), (2, "drain_callback"), (2, "drain_read_next"),
        (1, "publish_next"), (1, "enqueue_return"),
        (2, "drain_read_next"), (2, "drain_callback"),
        (2, "drain_read_next"), (2, "drain_callback"), (2, "drain_tail_callback"),
        (2, "drain_check_back"),
    )
    replay(generations)
    replay(delayed_link)
    print("checked two queue generations and delayed predecessor publication")


def replay(history):
    state, memory = initial((2, 2))
    for actor, wanted in history:
        reads = {location: (value,) for location, value in memory.items()}
        choices = [(access, new) for event, access, new in events(state, actor, reads) if event == wanted]
        if len(choices) != 1:
            raise ValueError(f"event {wanted} has {len(choices)} matching transitions")
        access, state = choices[0]
        if access is not None and access.write is not None:
            memory[access.location] = access.write
    assert state.consumer.pc == "done" and state.callbacks == ("A1", "A2", "B1", "B2")


if __name__ == "__main__":
    check_input()
