"""Check public API histories against the restart-01 sequential FIFO contract."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path


EMPTY = "empty"
PARTICIPANTS = 2
CALLS_PER_KIND = 8
CAPACITY = 16
ITERATION_LIMIT = 256


@dataclass
class Call:
    actor: int
    op: str
    start: int
    argument: int | None
    end: int | None = None
    result: int | str | None = None


def value_id(value):
    return type(value) is int and 0 <= value < CAPACITY


def parse_history(events):
    if not isinstance(events, list):
        raise ValueError("api must be an array")
    calls = []
    active = {}
    suspended = set()
    issued = {}
    enqueued = set()

    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError(f"event {index}: expected an object")
        actor = event.get("actor")
        if type(actor) is not int or not 0 <= actor < PARTICIPANTS:
            raise ValueError(f"event {index}: invalid actor")
        if actor in suspended:
            raise ValueError(f"event {index}: actor already suspended")

        kind = event.get("event")
        value = event.get("value")
        if kind == "invoke":
            op = event.get("op")
            if actor in active or op not in ("enqueue", "dequeue"):
                raise ValueError(f"event {index}: invalid invocation")
            key = (actor, op)
            issued[key] = issued.get(key, 0) + 1
            if issued[key] > CALLS_PER_KIND:
                raise ValueError(f"event {index}: call limit exceeded")
            if op == "enqueue":
                if not value_id(value) or value in enqueued:
                    raise ValueError(f"event {index}: invalid or reused enqueue ID")
                enqueued.add(value)
            elif value is not None:
                raise ValueError(f"event {index}: dequeue takes no value")
            call = Call(actor, op, index, value)
            active[actor] = call
            calls.append(call)
        elif kind == "return":
            if actor not in active:
                raise ValueError(f"event {index}: return without invocation")
            call = active.pop(actor)
            if call.op == "dequeue":
                # An out-of-range integer observed at the API boundary is a
                # bad FIFO result, so let the checker reject it semantically.
                if type(value) is not int and value != EMPTY:
                    raise ValueError(f"event {index}: invalid dequeue result encoding")
            elif value is not None:
                raise ValueError(f"event {index}: enqueue returns no value")
            call.end = index
            call.result = value
        elif kind == "cutoff":
            if actor not in active or event.get("iterations") != ITERATION_LIMIT:
                raise ValueError(f"event {index}: invalid iteration cutoff")
            suspended.add(actor)
        else:
            raise ValueError(f"event {index}: unknown event")
    return calls


def linearize(calls):
    predecessors = []
    complete = 0
    for index, call in enumerate(calls):
        required = 0
        for earlier, other in enumerate(calls):
            if other.end is not None and other.end < call.start:
                required |= 1 << earlier
        predecessors.append(required)
        if call.end is not None:
            complete |= 1 << index

    failed = set()

    def search(placed, queue):
        if not complete & ~placed:
            return ()
        state = placed, queue
        if state in failed:
            return None
        for index, call in enumerate(calls):
            bit = 1 << index
            if placed & bit or predecessors[index] & ~placed:
                continue
            if call.op == "enqueue":
                if len(queue) == CAPACITY:
                    continue
                after, result = (*queue, call.argument), None
            else:
                after, result = (queue[1:], queue[0]) if queue else ((), EMPTY)
            if call.end is not None and call.result != result:
                continue
            tail = search(placed | bit, after)
            if tail is not None:
                return ({"call": index, "value": result}, *tail)
        failed.add(state)
        return None

    order = search(0, ())
    result = {
        "linearizable": order is not None,
        "states_rejected": len(failed),
    }
    if order is not None:
        used = {entry["call"] for entry in order}
        result["order"] = order
        result["omitted_pending"] = [index for index in range(len(calls)) if index not in used]
    return result


def check_history(events):
    calls = parse_history(events)
    result = linearize(calls)
    # Linearizability is prefix-closed. A linearization of the full history
    # gives one for each earlier prefix, with later responses treated as pending.
    if not result["linearizable"]:
        for end in range(1, len(events) + 1):
            prefix = linearize(parse_history(events[:end]))
            if not prefix["linearizable"]:
                result["first_bad_prefix"] = end
                break
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path, nargs="+")
    args = parser.parse_args()
    results = []
    for path in args.history:
        try:
            document = json.loads(path.read_bytes())
            events = document["api"] if isinstance(document, dict) else document
            results.append({"history": str(path), **check_history(events)})
        except (KeyError, OSError, ValueError) as error:
            parser.error(f"{path}: {error}")
    print(json.dumps(results, indent=2))
    return 0 if all(result["linearizable"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
