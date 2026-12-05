use loom::sync::atomic::{AtomicU32, Ordering::{AcqRel, Acquire, Relaxed, Release}};
use loom::sync::Arc;
use loom::thread;

struct State {
    lock: AtomicU32,
    tail: AtomicU32,
    next: [AtomicU32; 2],
    ready: [AtomicU32; 2],
    payload: AtomicU32,
}

#[derive(Debug)]
enum Outcome {
    CutoffBeforeEntry,
    CutoffAfterEntry,
    Read(u32),
}

fn poll(bound: usize, mut load: impl FnMut() -> Option<u32>) -> Option<u32> {
    for _ in 0..bound {
        if let Some(value) = load() {
            return Some(value);
        }
    }
    None
}

fn slot(id: u32) -> usize {
    (id - 1) as usize
}

fn acquire(state: &State, bound: usize) -> bool {
    for _ in 0..bound {
        if poll(bound, || (state.lock.load(Relaxed) == 0).then_some(0)).is_none() {
            return false;
        }
        if state.lock.compare_exchange(0, 1, Acquire, Relaxed).is_ok() {
            return true;
        }
    }
    false
}

fn waiter(state: &State, id: u32, bound: usize) -> Outcome {
    let own = slot(id);
    let prev = state.tail.swap(id, AcqRel);
    if prev != 0 {
        state.next[slot(prev)].store(id, Release);
        if poll(bound, || (state.ready[own].load(Acquire) == 1).then_some(1)).is_none() {
            return Outcome::CutoffBeforeEntry;
        }
    }
    if !acquire(state, bound) {
        return Outcome::CutoffBeforeEntry;
    }

    let mut next = state.next[own].load(Acquire);
    if next == 0 && state.tail.compare_exchange(id, 0, AcqRel, Acquire).is_err() {
        let Some(link) = poll(bound, || {
            let link = state.next[own].load(Acquire);
            (link != 0).then_some(link)
        }) else {
            return Outcome::CutoffAfterEntry;
        };
        next = link;
    }
    if next != 0 {
        state.ready[slot(next)].store(1, Release);
    }
    let value = state.payload.load(Relaxed);
    state.lock.store(0, Release);
    Outcome::Read(value)
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.checkpoint_interval = 20_000;
    builder.check(move || {
        let state = Arc::new(State {
            lock: AtomicU32::new(1),
            tail: AtomicU32::new(0),
            next: [AtomicU32::new(0), AtomicU32::new(0)],
            ready: [AtomicU32::new(0), AtomicU32::new(0)],
            payload: AtomicU32::new(0),
        });
        let owner_state = Arc::clone(&state);
        let a_state = Arc::clone(&state);
        let b_state = Arc::clone(&state);
        let owner = thread::spawn(move || {
            owner_state.payload.store(1, Relaxed);
            owner_state.lock.store(0, Release);
        });
        let a = thread::spawn(move || waiter(&a_state, 1, bound));
        let b = thread::spawn(move || waiter(&b_state, 2, bound));

        owner.join().unwrap();
        let outcomes = [a.join().unwrap(), b.join().unwrap()];
        for (index, outcome) in outcomes.into_iter().enumerate() {
            if let Outcome::Read(value) = outcome {
                assert_eq!(value, 1, "waiter {} reached payload read", index + 1);
            }
        }
    });
}
