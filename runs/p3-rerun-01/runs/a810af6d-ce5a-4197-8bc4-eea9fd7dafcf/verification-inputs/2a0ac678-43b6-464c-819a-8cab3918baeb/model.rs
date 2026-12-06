use loom::model::Builder;
use loom::sync::atomic::Ordering::{AcqRel, Acquire, Relaxed, Release};
use loom::sync::atomic::{AtomicUsize, Ordering};
use loom::sync::Arc;
use loom::thread;

#[derive(Clone, Copy)]
struct Orders {
    tail_exchange: Ordering,
    link_store: Ordering,
    ready_poll: Ordering,
    lock_poll: Ordering,
    lock_cas: (Ordering, Ordering),
    next_load: Ordering,
    tail_cas: (Ordering, Ordering),
    link_poll: Ordering,
    ready_store: Ordering,
    payload_store: Ordering,
    payload_load: Ordering,
    owner_unlock: Ordering,
    waiter_unlock: Ordering,
}

const SNAPSHOT: Orders = Orders {
    tail_exchange: AcqRel,
    link_store: Release,
    ready_poll: Acquire,
    lock_poll: Relaxed,
    lock_cas: (Acquire, Relaxed),
    next_load: Acquire,
    tail_cas: (AcqRel, Acquire),
    link_poll: Acquire,
    ready_store: Release,
    payload_store: Relaxed,
    payload_load: Relaxed,
    owner_unlock: Release,
    waiter_unlock: Release,
};

#[derive(Clone, Copy)]
struct Limits {
    ready_loads: usize,
    lock_loads_per_await: usize,
    lock_attempts: usize,
    link_loads: usize,
}

struct Node {
    next: AtomicUsize,
    ready: AtomicUsize,
}

struct State {
    lock: AtomicUsize,
    tail: AtomicUsize,
    nodes: [Node; 2],
    payload: AtomicUsize,
}

impl State {
    fn new() -> Self {
        Self {
            lock: AtomicUsize::new(1),
            tail: AtomicUsize::new(0),
            nodes: std::array::from_fn(|_| Node {
                next: AtomicUsize::new(0),
                ready: AtomicUsize::new(0),
            }),
            payload: AtomicUsize::new(0),
        }
    }

    fn node(&self, id: usize) -> &Node {
        &self.nodes[id - 1]
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Read {
    TailExchange,
    ReadyPoll,
    LockPoll,
    LockCasSuccess,
    LockCasFailure,
    NextLoad,
    TailCasSuccess,
    TailCasFailure,
    LinkPoll,
    Payload,
}

type Trace = Vec<(Read, usize)>;

#[derive(Debug)]
enum Cutoff {
    ReadyPoll,
    LockPoll,
    LockAttempts,
    LinkPoll,
}

fn poll(
    cell: &AtomicUsize,
    order: Ordering,
    limit: usize,
    read: Read,
    accepts: impl Fn(usize) -> bool,
    trace: &mut Trace,
) -> Option<usize> {
    for _ in 0..limit {
        let value = cell.load(order);
        trace.push((read, value));
        if accepts(value) {
            return Some(value);
        }
    }
    None
}

fn acquire(
    state: &State,
    orders: Orders,
    limits: Limits,
    trace: &mut Trace,
) -> Result<(), Cutoff> {
    for _ in 0..limits.lock_attempts {
        poll(
            &state.lock,
            orders.lock_poll,
            limits.lock_loads_per_await,
            Read::LockPoll,
            |value| value == 0,
            trace,
        )
        .ok_or(Cutoff::LockPoll)?;
        match state.lock.compare_exchange(0, 1, orders.lock_cas.0, orders.lock_cas.1) {
            Ok(old) => {
                trace.push((Read::LockCasSuccess, old));
                return Ok(());
            }
            Err(old) => trace.push((Read::LockCasFailure, old)),
        }
    }
    Err(Cutoff::LockAttempts)
}

fn waiter(
    state: &State,
    id: usize,
    orders: Orders,
    limits: Limits,
    trace: &mut Trace,
) -> Result<(), Cutoff> {
    let node = state.node(id);
    let prev = state.tail.swap(id, orders.tail_exchange);
    trace.push((Read::TailExchange, prev));
    if prev != 0 {
        state.node(prev).next.store(id, orders.link_store);
        poll(
            &node.ready,
            orders.ready_poll,
            limits.ready_loads,
            Read::ReadyPoll,
            |value| value == 1,
            trace,
        )
        .ok_or(Cutoff::ReadyPoll)?;
    }

    acquire(state, orders, limits, trace)?;
    let mut next = node.next.load(orders.next_load);
    trace.push((Read::NextLoad, next));
    if next == 0 {
        match state.tail.compare_exchange(id, 0, orders.tail_cas.0, orders.tail_cas.1) {
            Ok(old) => trace.push((Read::TailCasSuccess, old)),
            Err(old) => {
                trace.push((Read::TailCasFailure, old));
                next = poll(
                    &node.next,
                    orders.link_poll,
                    limits.link_loads,
                    Read::LinkPoll,
                    |value| value != 0,
                    trace,
                )
                .ok_or(Cutoff::LinkPoll)?;
            }
        }
    }

    if next != 0 {
        state.node(next).ready.store(1, orders.ready_store);
    }
    trace.push((Read::Payload, state.payload.load(orders.payload_load)));
    state.lock.store(0, orders.waiter_unlock);
    Ok(())
}

fn run_waiter(
    state: Arc<State>,
    id: usize,
    orders: Orders,
    limits: Limits,
) -> (Result<(), Cutoff>, Trace) {
    let mut trace = Vec::new();
    let end = waiter(&state, id, orders, limits, &mut trace);
    (end, trace)
}

fn check_with(orders: Orders, limits: Limits) {
    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let owner = Arc::new(State::new());
        let for_a = Arc::clone(&owner);
        let for_b = Arc::clone(&owner);
        let a = thread::spawn(move || run_waiter(for_a, 1, orders, limits));
        let b = thread::spawn(move || run_waiter(for_b, 2, orders, limits));

        owner.payload.store(1, orders.payload_store);
        owner.lock.store(0, orders.owner_unlock);

        let runs = [a.join().unwrap(), b.join().unwrap()];
        // A local cutoff leaves the other waiter's trace available for checking.
        for (id, (_, trace)) in (1..=2).zip(runs.iter()) {
            let entries = trace
                .iter()
                .filter(|&&(event, _)| event == Read::LockCasSuccess)
                .count();
            assert!(
                entries <= 1,
                "waiter {id} entered {entries} times, A/B records {runs:?}",
            );
            for &(event, value) in trace {
                if event == Read::Payload {
                    assert_eq!(
                        entries, 1,
                        "waiter {id} read without an entry, A/B records {runs:?}",
                    );
                    assert_eq!(
                        value, 1,
                        "waiter {id} read stale payload, A/B records {runs:?}",
                    );
                }
            }
        }
    });
}

pub fn check(bound: usize) {
    assert!(bound > 0, "the program bound must be positive");
    check_with(
        SNAPSHOT,
        Limits {
            ready_loads: bound,
            lock_loads_per_await: bound,
            lock_attempts: bound,
            link_loads: bound,
        },
    );
}