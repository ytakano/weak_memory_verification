use loom::sync::atomic::{
    AtomicU32,
    Ordering::{Acquire, AcqRel, Relaxed, Release},
};
use loom::sync::Arc;
use loom::thread;

struct State {
    lock: AtomicU32,
    tail: AtomicU32,
    next: [AtomicU32; 2],
    ready: [AtomicU32; 2],
    payload: AtomicU32,
}

impl State {
    fn new() -> Self {
        Self {
            lock: AtomicU32::new(1),
            tail: AtomicU32::new(0),
            next: [AtomicU32::new(0), AtomicU32::new(0)],
            ready: [AtomicU32::new(0), AtomicU32::new(0)],
            payload: AtomicU32::new(0),
        }
    }
}

#[derive(Default)]
struct Observation {
    events: Vec<(&'static str, u32)>,
    cutoff: Option<&'static str>,
    payload: Option<u32>,
}

impl Observation {
    fn poll(
        &mut self,
        label: &'static str,
        bound: usize,
        mut load: impl FnMut() -> u32,
        accepts: impl Fn(u32) -> bool,
    ) -> Option<u32> {
        for _ in 0..bound {
            let value = load();
            self.events.push((label, value));
            if accepts(value) {
                return Some(value);
            }
        }
        self.cutoff = Some(label);
        None
    }
}

fn waiter(state: &State, id: u32, bound: usize) -> Observation {
    let mut seen = Observation::default();
    let index = (id - 1) as usize;

    let prev = state.tail.swap(id, AcqRel);
    seen.events.push(("tail.swap prev", prev));
    if prev != 0 {
        state.next[(prev - 1) as usize].store(id, Release);
        seen.events.push(("next[prev].store prev", prev));
        if seen.poll("ready.load", bound, || state.ready[index].load(Acquire), |v| v == 1).is_none() {
            return seen;
        }
    }

    let mut attempts = 0;
    loop {
        if seen.poll("lock.load", bound, || state.lock.load(Relaxed), |v| v == 0).is_none() {
            return seen;
        }
        if attempts == bound {
            seen.cutoff = Some("lock.cas");
            return seen;
        }
        attempts += 1;
        match state.lock.compare_exchange(0, 1, Relaxed, Relaxed) {
            Ok(value) => {
                seen.events.push(("lock.cas ok", value));
                break;
            }
            Err(value) => seen.events.push(("lock.cas err", value)),
        }
    }

    let mut next = state.next[index].load(Acquire);
    seen.events.push(("next.load", next));
    if next == 0 {
        match state.tail.compare_exchange(id, 0, AcqRel, Acquire) {
            Ok(value) => seen.events.push(("tail.cas ok", value)),
            Err(value) => {
                seen.events.push(("tail.cas err", value));
                match seen.poll("next.await", bound, || state.next[index].load(Acquire), |v| v != 0) {
                    Some(value) => next = value,
                    None => return seen,
                }
            }
        }
    }
    if next != 0 {
        state.ready[(next - 1) as usize].store(1, Release);
        seen.events.push(("ready[next].store next", next));
    }

    let value = state.payload.load(Relaxed);
    seen.payload = Some(value);
    seen.events.push(("payload.load", value));
    state.lock.store(0, Release);
    seen.events.push(("lock.store", 0));
    seen
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let state = Arc::new(State::new());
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
        let a = a.join().unwrap();
        let b = b.join().unwrap();

        assert!(
            a.payload.map_or(true, |v| v == 1) && b.payload.map_or(true, |v| v == 1),
            "P1-2Z4H stale payload; A cutoff={:?}, events={:?}; B cutoff={:?}, events={:?}",
            a.cutoff, a.events, b.cutoff, b.events,
        );
    });
}
