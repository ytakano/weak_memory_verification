use loom::sync::atomic::{AtomicUsize, Ordering::{Acquire, AcqRel, Relaxed, Release}};
use loom::{model::Builder, sync::Arc, thread};

struct State {
    lock: AtomicUsize,
    tail: AtomicUsize,
    next: [AtomicUsize; 2],
    ready: [AtomicUsize; 2],
    payload: AtomicUsize,
}

impl State {
    fn new() -> Self {
        Self {
            lock: AtomicUsize::new(1),
            tail: AtomicUsize::new(0),
            next: [AtomicUsize::new(0), AtomicUsize::new(0)],
            ready: [AtomicUsize::new(0), AtomicUsize::new(0)],
            payload: AtomicUsize::new(0),
        }
    }

    fn owner(&self) {
        self.payload.store(1, Relaxed);
        self.lock.store(0, Release);
    }

    fn waiter(&self, id: usize, bound: usize, trace: &mut Trace) -> Result<usize, &'static str> {
        let prev = self.tail.swap(id, AcqRel);
        trace.push(("tail.exchange.old", prev));
        if prev != 0 {
            self.next[prev - 1].store(id, Release);
            trace.push(("next[prev].store", id));
            poll(bound, trace, "ready.await", || self.ready[id - 1].load(Acquire), |v| v == 1)
                .ok_or("CUTOFF: ready await")?;
        }

        let mut attempts = 0;
        loop {
            poll(bound, trace, "lock.await", || self.lock.load(Relaxed), |v| v == 0)
                .ok_or("CUTOFF: lock await")?;
            if attempts == bound {
                return Err("CUTOFF: lock CAS");
            }
            attempts += 1;
            match self.lock.compare_exchange(0, 1, Relaxed, Relaxed) {
                Ok(old) => {
                    trace.push(("lock.CAS.success.old", old));
                    break;
                }
                Err(old) => trace.push(("lock.CAS.failure.old", old)),
            }
        }

        let mut next = self.next[id - 1].load(Acquire);
        trace.push(("next.load", next));
        if next == 0 {
            match self.tail.compare_exchange(id, 0, AcqRel, Acquire) {
                Ok(old) => trace.push(("tail.CAS.success.old", old)),
                Err(old) => {
                    trace.push(("tail.CAS.failure.old", old));
                    next = poll(
                        bound, trace, "next.await",
                        || self.next[id - 1].load(Acquire), |v| v != 0,
                    ).ok_or("CUTOFF: next await")?;
                }
            }
        }
        if next != 0 {
            self.ready[next - 1].store(1, Release);
            trace.push(("ready[next].store", 1));
        }
        let value = self.payload.load(Relaxed);
        trace.push(("payload.load", value));
        self.lock.store(0, Release);
        trace.push(("lock.unlock", 0));
        Ok(value)
    }
}

type Trace = Vec<(&'static str, usize)>;

fn poll(
    bound: usize,
    trace: &mut Trace,
    name: &'static str,
    mut load: impl FnMut() -> usize,
    accept: impl Fn(usize) -> bool,
) -> Option<usize> {
    for _ in 0..bound {
        let value = load();
        trace.push((name, value));
        if accept(value) {
            return Some(value);
        }
    }
    None
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let state = Arc::new(State::new());
        let owner_state = Arc::clone(&state);
        let a_state = Arc::clone(&state);
        let b_state = Arc::clone(&state);
        let owner = thread::spawn(move || owner_state.owner());
        let a = thread::spawn(move || {
            let mut trace = Vec::new();
            let result = a_state.waiter(1, bound, &mut trace);
            (result, trace)
        });
        let b = thread::spawn(move || {
            let mut trace = Vec::new();
            let result = b_state.waiter(2, bound, &mut trace);
            (result, trace)
        });
        owner.join().unwrap();
        let a = a.join().unwrap();
        let b = b.join().unwrap();
        let satisfies = |result: Result<usize, &'static str>| {
            match result {
                Ok(value) => value == 1,
                Err(_) => true,
            }
        };
        assert!(
            satisfies(a.0) && satisfies(b.0),
            "payload after successful acquisition must be 1; A={:?}; B={:?}",
            a, b,
        );
    });
}