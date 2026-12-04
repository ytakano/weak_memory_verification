"""Finite execution-graph oracle for partitioned memory litmus programs."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from itertools import combinations, permutations, product
import json
from pathlib import Path
import re


VERSION = "rc11-2017-corrigendum-finite-1"
RELEASE = {"rel", "ar", "sc"}
ACQUIRE = {"acq", "ar", "sc"}
ORDERS = {
    "read": {"na", "rlx", "acq", "sc"},
    "write": {"na", "rlx", "rel", "sc"},
    "cas": {"rlx", "acq", "rel", "ar", "sc"},
    "fence": {"rel", "acq", "ar", "sc"},
}
RMW_ORDER = {
    "rlx": ("rlx", "rlx"),
    "acq": ("acq", "rlx"),
    "rel": ("rlx", "rel"),
    "ar": ("acq", "rel"),
    "sc": ("sc", "sc"),
}


@dataclass(frozen=True)
class Cell:
    initial: int = 0
    bits: int = 32
    atomic: bool = True


@dataclass(frozen=True)
class Test:
    operation: str
    field: str
    equals: int | bool


@dataclass(frozen=True)
class Op:
    id: str
    kind: str
    cell: str | None = None
    order: str = "rlx"
    value: int | None = None
    expected: int | None = None
    failure: str | None = None
    weak: bool = False
    guard: tuple[Test, ...] = ()


@dataclass(frozen=True)
class Program:
    cells: dict[str, Cell]
    threads: tuple[tuple[Op, ...], ...]
    bad: tuple[tuple[Test, ...], ...]


@dataclass(frozen=True)
class Event:
    id: str
    kind: str
    cell: str | None
    order: str
    value: int | None = None


@dataclass(frozen=True)
class Result:
    read: int | None = None
    success: bool | None = None


@dataclass(frozen=True)
class Step:
    operation: str
    events: tuple[Event, ...]
    result: Result


@dataclass
class Budget:
    limit: int
    counts: dict[str, int] = field(default_factory=dict)

    def visit(self, key):
        if sum(self.counts.values()) == self.limit:
            raise LimitReached
        self.counts[key] = self.counts.get(key, 0) + 1


class LimitReached(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(program):
    ids = {}
    require(bool(program.cells), "at least one cell is required")
    require(bool(program.threads), "at least one thread is required")
    for name, cell in program.cells.items():
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", name), f"invalid cell id: {name!r}")
        require(type(cell.atomic) is bool, f"invalid atomic flag: {name}")
        require(type(cell.bits) is int and 1 <= cell.bits <= 64, f"invalid width: {name}")
        require(in_range(cell, cell.initial), f"invalid initial value: {name}")
    for thread in program.threads:
        earlier = {}
        for op in thread:
            require(re.fullmatch(r"[A-Za-z0-9_.-]+", op.id), f"invalid operation id: {op.id!r}")
            require(op.id not in ids, f"duplicate operation id: {op.id}")
            require(op.kind in ORDERS, f"unsupported operation: {op.kind}")
            require(op.order in ORDERS[op.kind], f"invalid ordering: {op.id}")
            check_tests(op.guard, earlier)
            if op.kind == "fence":
                require(op.cell is None, f"fence has a cell: {op.id}")
            else:
                require(op.cell in program.cells, f"unknown cell: {op.id}")
                cell = program.cells[op.cell]
                require(cell.atomic == (op.order != "na"), f"mixed access: {op.id}")
            if op.kind in {"write", "cas"}:
                require(in_range(cell, op.value), f"invalid write value: {op.id}")
            else:
                require(op.value is None, f"spurious write value: {op.id}")
            if op.kind == "cas":
                require(in_range(cell, op.expected), f"invalid expected value: {op.id}")
                require(type(op.weak) is bool, f"invalid weak flag: {op.id}")
                allowed = {"rlx", RMW_ORDER[op.order][0]}
                if op.order == "sc":
                    allowed.add("acq")
                require(op.failure in allowed, f"unsupported failure ordering: {op.id}")
            else:
                require(op.expected is None and op.failure is None and op.weak is False,
                        f"spurious CAS metadata: {op.id}")
            ids[op.id] = earlier[op.id] = op
    require(bool(program.bad), "a violation predicate is required")
    for clause in program.bad:
        check_tests(clause, ids)


def in_range(cell, value):
    return type(value) is int and 0 <= value < (1 << cell.bits)


def check_tests(tests, operations):
    for test in tests:
        require(test.operation in operations, f"unknown guard or observation: {test.operation}")
        kind = operations[test.operation].kind
        valid = (test.field == "read" and kind in {"read", "cas"} and type(test.equals) is int
                 or test.field == "success" and kind == "cas" and type(test.equals) is bool)
        require(valid, f"invalid guard or observation: {test}")


def enabled(tests, outcomes):
    return all(test.operation in outcomes
               and getattr(outcomes[test.operation], test.field) == test.equals
               for test in tests)


def execute(op, read=None, spurious=False, sc=False):
    order = "sc" if sc and op.order != "na" else op.order
    if op.kind == "cas":
        success = read == op.expected and not spurious
        failure = "sc" if sc else op.failure
        read_order, write_order = RMW_ORDER[order] if success else (failure, None)
        events = (Event(op.id + "/r", "read", op.cell, read_order, read),)
        if success:
            events += (Event(op.id + "/w", "write", op.cell, write_order, op.value),)
        return Step(op.id, events, Result(read, success))
    value = read if op.kind == "read" else op.value
    return Step(op.id, (Event(op.id, op.kind, op.cell, order, value),), Result(read))


def initial_events(program):
    return tuple(Event("init/" + cell, "write", cell, "na", spec.initial)
                 for cell, spec in program.cells.items())


def outcomes(paths):
    return {step.operation: step.result for path in paths for step in path}


def violates(program, paths):
    observed = outcomes(paths)
    return any(enabled(clause, observed) for clause in program.bad)


def do_spurious(op, value):
    return op.weak and value == op.expected


def value_domains(program):
    domains = {cell: {spec.initial} for cell, spec in program.cells.items()}
    for thread in program.threads:
        for op in thread:
            if op.kind in {"write", "cas"}:
                domains[op.cell].add(op.value)
    return {cell: sorted(values) for cell, values in domains.items()}


def thread_paths(ops, domains, budget, path=()):
    if not ops:
        budget.visit("thread_paths")
        yield path
        return
    op, *rest = ops
    if not enabled(op.guard, outcomes((path,))):
        yield from thread_paths(rest, domains, budget, path)
        return
    values = domains[op.cell] if op.kind in {"read", "cas"} else (None,)
    for value in values:
        yield from thread_paths(rest, domains, budget, path + (execute(op, value),))
        if do_spurious(op, value):
            yield from thread_paths(rest, domains, budget, path + (execute(op, value, True),))


def event_paths(paths):
    return tuple(tuple(event for step in path for event in step.events) for path in paths)


def compose(left, right):
    tails = {}
    for middle, end in right:
        tails.setdefault(middle, set()).add(end)
    return {(start, end) for start, middle in left for end in tails.get(middle, ())}


def closure(edges):
    relation = set(edges)
    while True:
        extended = relation | compose(relation, relation)
        if len(extended) == len(relation):
            return relation
        relation = extended


def identity(nodes):
    return {(node, node) for node in nodes}


def cyclic(edges):
    return any(start == end for start, end in closure(edges))


def ordered(nodes):
    return set(combinations(nodes, 2))


def graph_relations(program, paths, rf_sources, mo_orders):
    init = initial_events(program)
    events = {event.id: event for path in (init,) + paths for event in path}
    ids = tuple(events)
    writes = {event.id for event in events.values() if event.kind == "write"}
    reads = {event.id for event in events.values() if event.kind == "read"}
    require(set(rf_sources) == reads, "reads-from must assign every read exactly once")
    for read, source in rf_sources.items():
        require(source in writes, f"non-write reads-from source: {source}")
        r, w = events[read], events[source]
        require((r.cell, r.value) == (w.cell, w.value), f"reads-from cell/value mismatch: {read}")
    require(mo_orders.keys() == program.cells.keys(), "modification order cells do not match")
    for cell, order in mo_orders.items():
        expected = {w for w in writes if events[w].cell == cell}
        require(bool(order) and order[0] == "init/" + cell and len(order) == len(expected)
                and set(order) == expected, f"invalid modification order: {cell}")

    live_ids = set(ids) - {event.id for event in init}
    sb = {(event.id, live) for event in init for live in live_ids}
    for path in paths:
        sb |= ordered(event.id for event in path)
    rmw = {(event.id[:-2] + "/r", event.id)
           for path in paths for event in path if event.id.endswith("/w")}
    rf = {(source, read) for read, source in rf_sources.items()}
    mo = set().union(*(ordered(order) for order in mo_orders.values()))
    rb = compose({(read, source) for source, read in rf}, mo)
    eco = closure(rf | mo | rb)

    atomic_writes = {w for w in writes if events[w].order != "na"}
    atomic_reads = {r for r in reads if events[r].order != "na"}
    sb_location = {(a, b) for a, b in sb if events[a].cell is not None
                   and events[a].cell == events[b].cell}
    wb = {(a, b) for a, b in sb_location | identity(writes)
          if a in writes and b in atomic_writes}
    rs = compose(wb, identity(atomic_writes) | closure(compose(rf, rmw)))
    releases = {e.id for e in events.values() if e.order in RELEASE}
    acquires = {e.id for e in events.values() if e.order in ACQUIRE}
    fences = {e.id for e in events.values() if e.kind == "fence"}
    from_release = identity(releases) | {(a, b) for a, b in sb if a in fences & releases}
    to_acquire = identity(acquires) | {(a, b) for a, b in sb if b in fences & acquires}
    sw = compose(compose(compose(from_release, rs), rf),
                 {(a, b) for a, b in to_acquire if a in atomic_reads})
    hb = closure(sb | sw)

    adjacent_free_sb = sb - rmw
    scb = sb | compose(compose(adjacent_free_sb, hb), adjacent_free_sb) | mo | rb
    scb |= {(a, b) for a, b in hb if events[a].cell is not None
            and events[a].cell == events[b].cell}
    sc = {e.id for e in events.values() if e.order == "sc"}
    sc_fence = sc & fences
    psc_left = identity(sc) | {(a, b) for a, b in hb if a in sc_fence}
    psc_right = identity(sc) | {(a, b) for a, b in hb if b in sc_fence}
    psc_base = compose(compose(psc_left, scb), psc_right)
    psc_fence = {(a, b) for a, b in hb | compose(compose(hb, eco), hb)
                 if a in sc_fence and b in sc_fence}
    psc = psc_base | psc_fence
    raced = {(a, b) for a, b in combinations(ids, 2)
             if events[a].cell is not None and events[a].cell == events[b].cell
             and (a in writes or b in writes)
             and "na" in {events[a].order, events[b].order}
             and (a, b) not in hb and (b, a) not in hb}
    return {
        "sb": sb, "rf": rf, "mo": mo, "rmw": rmw, "rb": rb,
        "eco": eco, "rs": rs, "sw": sw, "hb": hb, "psc": psc, "races": raced,
    }


def consistency_errors(relations):
    sb, rf, mo, rmw, rb, eco, hb, psc = (
        relations[name] for name in ("sb", "rf", "mo", "rmw", "rb", "eco", "hb", "psc")
    )
    checks = {
        "coherence": any(a == b or (b, a) in eco for a, b in hb),
        "atomicity": bool(rmw & compose(rb, mo)),
        "partial_sc": cyclic(psc),
        "no_thin_air": cyclic(sb | rf),
    }
    return [name for name, failed in checks.items() if failed]


def candidate_graphs(program, paths, budget):
    events = initial_events(program) + tuple(event for path in paths for event in path)
    reads = tuple(e for e in events if e.kind == "read")
    writes = {cell: tuple(e for e in events if e.kind == "write" and e.cell == cell)
              for cell in program.cells}
    sources = [tuple(w.id for w in writes[r.cell] if w.value == r.value) for r in reads]
    orders = tuple(tuple(w.id for w in writes[cell][1:]) for cell in program.cells)
    for assignment in product(*sources):
        budget.visit("rc11_rf_assignments")
        rf = dict(zip((read.id for read in reads), assignment, strict=True))
        for orders_tail in modification_orders(orders):
            budget.visit("rc11_graphs")
            mo = {cell: ("init/" + cell,) + tail
                  for cell, tail in zip(program.cells, orders_tail, strict=True)}
            relations = graph_relations(program, paths, rf, mo)
            yield rf, mo, relations


def modification_orders(orders):
    if not orders:
        yield ()
        return
    for head in permutations(orders[0]):
        for tail in modification_orders(orders[1:]):
            yield (head,) + tail


def rc_certificate(paths, rf, mo):
    results = outcomes(paths)
    failures = [op for op, result in results.items() if result.success is False]
    return {
        "reads": {op: result.read for op, result in results.items() if result.read is not None},
        "cas_failures": failures,
        "rf": rf,
        "mo": mo,
    }


def rc_replay(program, certificate):
    require(set(certificate) == {"reads", "cas_failures", "rf", "mo"},
            "invalid RC11 certificate fields")
    reads = certificate["reads"]
    declared_failures = certificate["cas_failures"]
    require(isinstance(declared_failures, list), "CAS failures must be a list")
    failures = set(declared_failures)
    require(len(failures) == len(declared_failures), "duplicate CAS failure")
    paths = []
    seen_reads = set()
    seen_failures = set()
    for thread in program.threads:
        path = []
        for op in thread:
            if not enabled(op.guard, outcomes((path,))):
                continue
            read = None
            if op.kind in {"read", "cas"}:
                require(op.id in reads and in_range(program.cells[op.cell], reads[op.id]),
                        f"missing or invalid read: {op.id}")
                read = reads[op.id]
                seen_reads.add(op.id)
            failure = op.id in failures
            spurious = failure and read == op.expected
            require(not spurious or do_spurious(op, read), f"illegal spurious failure: {op.id}")
            step = execute(op, read, spurious)
            require(failure == (step.result.success is False), f"CAS outcome differs: {op.id}")
            if failure:
                seen_failures.add(op.id)
            path.append(step)
        paths.append(tuple(path))
    require(seen_reads == reads.keys() and seen_failures == failures,
            "certificate includes inactive reads or CAS failures")
    relations = graph_relations(program, event_paths(tuple(paths)), certificate["rf"],
                                certificate["mo"])
    errors = consistency_errors(relations)
    return {"consistent": not errors,
            "assertion_violation": violates(program, paths) and not errors and not relations["races"],
            "consistency_errors": errors,
            "relations": {name: sorted(edges) for name, edges in relations.items()}}


def racy_prefix(program, alternatives, budget):
    event_prefixes = []
    for options in alternatives:
        prefixes = {}
        for path in options:
            events, = event_paths((path,))
            for length in range(len(events) + 1):
                prefix = events[:length]
                if prefix not in prefixes:
                    budget.visit("rc11_thread_prefixes")
                    prefixes[prefix] = None
        event_prefixes.append(prefixes)
    for paths in product(*event_prefixes):
        budget.visit("rc11_prefix_shapes")
        for rf, mo, relations in candidate_graphs(program, paths, budget):
            if relations["races"] and not consistency_errors(relations):
                return {"events": [[e.id for e in path] for path in paths],
                        "rf": rf, "mo": mo, "races": sorted(relations["races"])}
    return None


def rc_search(program, budget):
    domains = value_domains(program)
    alternatives = [tuple(thread_paths(thread, domains, budget))
                    for thread in program.threads]
    if any(not cell.atomic for cell in program.cells.values()):
        race = racy_prefix(program, alternatives, budget)
        if race is not None:
            return {"state": "UNRESOLVED", "reason": "racy_rc11_prefix", "race": race}
    witness = None
    allowed = 0
    maximum_steps = [0] * len(program.threads)
    for paths in product(*alternatives):
        budget.visit("rc11_full_shapes")
        for rf, mo, relations in candidate_graphs(program, event_paths(paths), budget):
            if consistency_errors(relations):
                continue
            allowed += 1
            maximum_steps = [max(maximum, len(path))
                             for maximum, path in zip(maximum_steps, paths, strict=True)]
            if witness is None and violates(program, paths):
                witness = rc_certificate(paths, rf, mo)
    return {"state": "VIOLATION" if witness else "SATISFIES_IN_SCOPE",
            "consistent_full_graphs": allowed, "max_executed_operations_per_thread": maximum_steps,
            "witness": witness}


def next_enabled(ops, pc, path):
    while pc < len(ops) and not enabled(ops[pc].guard, outcomes((path,))):
        pc += 1
    return pc


def sc_step(op, latest, spurious):
    source = latest[op.cell] if op.kind in {"read", "cas"} else None
    require(not spurious or (source is not None and do_spurious(op, source.value)),
            f"illegal SC spurious failure: {op.id}")
    step = execute(op, None if source is None else source.value, spurious, sc=True)
    new_latest = dict(latest)
    if step.events[-1].kind == "write":
        new_latest[op.cell] = step.events[-1]
    return step, new_latest


def sc_graph(program, paths, order):
    events = initial_events(program) + tuple(event for step in order for event in step.events)
    latest = {}
    rf = {}
    mo = {cell: [] for cell in program.cells}
    for event in events:
        if event.kind == "read":
            rf[event.id] = latest[event.cell]
        elif event.kind == "write":
            latest[event.cell] = event.id
            mo[event.cell].append(event.id)
    return graph_relations(program, event_paths(paths), rf, mo)


def sc_schedules(program, budget, latest, paths, pcs, order=(), choices=()):
    budget.visit("sc_schedule_prefixes")
    next_pcs = tuple(next_enabled(ops, pc, path)
                     for ops, pc, path in zip(program.threads, pcs, paths, strict=True))
    if all(pc == len(ops) for pc, ops in zip(next_pcs, program.threads, strict=True)):
        yield paths, order, choices
        return
    for i, ops in enumerate(program.threads):
        pc = next_pcs[i]
        if pc == len(ops):
            continue
        op = ops[pc]
        alternatives = (False, True) if op.weak and do_spurious(op, latest[op.cell].value) else (False,)
        for spurious in alternatives:
            step, updated = sc_step(op, latest, spurious)
            next_paths = paths[:i] + (paths[i] + (step,),) + paths[i + 1:]
            next_pc = next_pcs[:i] + (pc + 1,) + next_pcs[i + 1:]
            yield from sc_schedules(program, budget, updated, next_paths, next_pc,
                                    order + (step,), choices + ((op.id, spurious),))


def sc_replay(program, schedule):
    latest = {event.cell: event for event in initial_events(program)}
    pcs = [0 for _ in program.threads]
    paths = [() for _ in program.threads]
    events = []
    op_threads = {op.id: i for i, thread in enumerate(program.threads) for op in thread}
    for name, spurious in schedule:
        require(name in op_threads and type(spurious) is bool, "invalid SC step")
        i = op_threads[name]
        ops = program.threads[i]
        pc = next_enabled(ops, pcs[i], paths[i])
        require(pc < len(ops) and ops[pc].id == name, f"SC schedule step not enabled: {name}")
        step, latest = sc_step(ops[pc], latest, spurious)
        paths[i] += (step,)
        pcs[i] = pc + 1
        events.append(step)
    for i, ops in enumerate(program.threads):
        require(next_enabled(ops, pcs[i], paths[i]) == len(ops), "incomplete SC schedule")
    relations = sc_graph(program, tuple(paths), events)
    return {"assertion_violation": violates(program, paths) and not relations["races"],
            "races": sorted(relations["races"])}


def sc_search(program, budget):
    latest = {event.cell: event for event in initial_events(program)}
    witness = None
    count = 0
    for paths, order, choices in sc_schedules(program, budget, latest,
                                              ((),) * len(program.threads),
                                              (0,) * len(program.threads)):
        if any(not c.atomic for c in program.cells.values()):
            races = sc_graph(program, paths, order)["races"]
            if races:
                return {"state": "SC_UNRESOLVED", "reason": "racy_sc_schedule", "races": sorted(races)}
        count += 1
        if witness is None and violates(program, paths):
            witness = choices
    return {"state": "SC_VIOLATION" if witness else "SC_SATISFIES",
            "complete_schedules": count, "witness": witness}


def effective_bounds(program, limit):
    return {
        "threads": len(program.threads),
        "cells_and_widths": {name: cell.bits for name, cell in program.cells.items()},
        "operation_caps_per_thread": [len(thread) for thread in program.threads],
        "event_caps_per_thread": [sum(2 if op.kind == "cas" else 1 for op in thread)
                                  for thread in program.threads],
        "read_domains": value_domains(program),
        "allocations_and_initializations_per_cell": 1,
        "deallocation_and_reallocation": 0,
        "dynamic_threads_or_unrolling": False,
        "candidate_visit_limit_per_model": limit,
    }


def analyze(program, limit):
    validate(program)
    require(type(limit) is int and limit > 0, "candidate visit limit must be positive")
    result = {"version": VERSION, "effective_bounds": effective_bounds(program, limit)}
    for name, search, unresolved in (("rc11", rc_search, "UNRESOLVED"),
                                     ("sc", sc_search, "SC_UNRESOLVED")):
        budget = Budget(limit)
        try:
            report = search(program, budget)
        except (LimitReached, RecursionError) as error:
            reason = "candidate_visit_limit" if isinstance(error, LimitReached) else "recursion_limit"
            report = {"state": unresolved, "reason": reason}
        result[name] = {**report, "visited": budget.counts,
                        "exhaustive": report["state"] != unresolved}
    return result


def from_json(data):
    require(set(data) == {"cells", "threads", "bad"}, "unknown or missing program fields")
    cells = {name: Cell(**spec) for name, spec in data["cells"].items()}
    threads = []
    for entries in data["threads"]:
        thread = []
        for entry in entries:
            op = dict(entry)
            op["guard"] = tuple(Test(**test) for test in op.get("guard", []))
            thread.append(Op(**op))
        threads.append(tuple(thread))
    return Program(cells, tuple(threads), tuple(tuple(Test(**test) for test in tests)
                                                 for tests in data["bad"]))


def load_json(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate key in JSON")
        return result

    return json.loads(Path(path).read_text(), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", help="finite program JSON")
    parser.add_argument("--limit", type=int, default=100_000)
    replay = parser.add_mutually_exclusive_group()
    replay.add_argument("--rc11-certificate")
    replay.add_argument("--sc-schedule")
    args = parser.parse_args()
    try:
        program = from_json(load_json(args.program))
        validate(program)
        if args.rc11_certificate:
            report = rc_replay(program, load_json(args.rc11_certificate))
        elif args.sc_schedule:
            report = sc_replay(program, load_json(args.sc_schedule))
        else:
            report = analyze(program, args.limit)
    except (KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
