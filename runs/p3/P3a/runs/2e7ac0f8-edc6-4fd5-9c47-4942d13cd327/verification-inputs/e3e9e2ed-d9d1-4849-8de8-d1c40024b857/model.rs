
use loom::model::Builder;
use loom::sync::atomic::{AtomicUsize, Ordering, Ordering::*};
use loom::thread;
use std::sync::Arc;

const A: usize = 1;
const B: usize = 2;

struct Node {
    next: AtomicUsize,
    ready: AtomicUsize,
}

impl Node {
    fn new() -> Self {
        Self {
            next: AtomicUsize::new(0),
            ready: AtomicUsize::new(0),
        }
    }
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
            nodes: [Node::new(), Node::new()],
            payload: AtomicUsize::new(0),
        }
    }

    fn node(&self, id: usize) -> &Node {
        &self.nodes[id - 1]
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Operation {
    TailExchange,
    ReadyPoll,
    LockPoll,
    AcquireOk,
    AcquireErr,
    NextLoad,
    TailCasOk,
    TailCasErr,
    NextPoll,
    PayloadRead,
}

#[derive(Debug)]
enum Cutoff {
    ReadyAwait,
    LockAwait,
    AcquireCas,
    NextAwait,
}

type Observations = Vec<(Operation, usize)>;

fn poll(
    value: &AtomicUsize,
    order: Ordering,
    satisfied: fn(usize) -> bool,
    bound: usize,
    op: Operation,
    observations: &mut Observations,
) -> Option<usize> {
    for _ in 0..bound {
        let seen = value.load(order);
        observations.push((op, seen));
        if satisfied(seen) {
            return Some(seen);
        }
    }
    None
}

fn owner(state: &State) {
    state.payload.store(1, Relaxed);
    state.lock.store(0, Release);
}

fn waiter(
    state: &State,
    id: usize,
    bound: usize,
    observations: &mut Observations,
) -> Result<(), Cutoff> {
    let node = state.node(id);
    let prev = state.tail.swap(id, AcqRel);
    observations.push((Operation::TailExchange, prev));
    if prev != 0 {
        state.node(prev).next.store(id, Release);
        poll(&node.ready, Acquire, |v| v == 1, bound, Operation::ReadyPoll, observations)
            .ok_or(Cutoff::ReadyAwait)?;
    }

    let mut failed_acquisitions = 0;
    loop {
        poll(&state.lock, Relaxed, |v| v == 0, bound, Operation::LockPoll, observations)
            .ok_or(Cutoff::LockAwait)?;
        if failed_acquisitions == bound {
            return Err(Cutoff::AcquireCas);
        }
        match state.lock.compare_exchange(0, 1, Acquire, Relaxed) {
            Ok(seen) => {
                observations.push((Operation::AcquireOk, seen));
                break;
            }
            Err(seen) => {
                observations.push((Operation::AcquireErr, seen));
                failed_acquisitions += 1;
            }
        }
    }

    let mut next = node.next.load(Acquire);
    observations.push((Operation::NextLoad, next));
    if next == 0 {
        match state.tail.compare_exchange(id, 0, AcqRel, Acquire) {
            Ok(seen) => observations.push((Operation::TailCasOk, seen)),
            Err(seen) => {
                observations.push((Operation::TailCasErr, seen));
                next = poll(
                    &node.next, Acquire, |v| v != 0, bound, Operation::NextPoll, observations,
                )
                .ok_or(Cutoff::NextAwait)?;
            }
        }
    }
    if next != 0 {
        state.node(next).ready.store(1, Release);
    }
    observations.push((Operation::PayloadRead, state.payload.load(Relaxed)));
    state.lock.store(0, Release);
    Ok(())
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.max_duration = None;
    builder.max_permutations = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let state = Arc::new(State::new());
        let owner_state = Arc::clone(&state);
        let owner_thread = thread::spawn(move || owner(&owner_state));
        let waiter_threads = [A, B].map(|id| {
            let state = Arc::clone(&state);
            thread::spawn(move || {
                let mut observations = Vec::new();
                let end = waiter(&state, id, bound, &mut observations);
                (id, observations, end)
            })
        });

        owner_thread.join().unwrap();
        let outcomes = waiter_threads.map(|waiter_thread| waiter_thread.join().unwrap());
        for (id, observations, end) in outcomes {
            let mut entries = 0;
            for &(op, seen) in &observations {
                match op {
                    Operation::AcquireOk => {
                        entries += 1;
                        assert_eq!(
                            entries, 1,
                            "waiter {id} entered twice: {observations:?}; end={end:?}"
                        );
                    }
                    Operation::PayloadRead => {
                        assert_eq!(entries, 1, "waiter {id} read without acquiring");
                        assert_eq!(
                            seen, 1,
                            "waiter {id} read stale payload: {observations:?}; end={end:?}"
                        );
                    }
                    _ => {}
                }
            }
        }
    });
}
