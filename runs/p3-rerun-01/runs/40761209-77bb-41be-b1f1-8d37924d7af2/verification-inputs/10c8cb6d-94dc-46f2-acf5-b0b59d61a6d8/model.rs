use loom::sync::atomic::{
    AtomicU64,
    Ordering::{AcqRel, Acquire, Relaxed},
};
use loom::{sync::Arc, thread};

const N: usize = 8;

struct State {
    head: AtomicU64,
    slots: [AtomicU64; N],
}

struct Observation {
    ticket: u64,
    observed: u64,
    index: Option<u64>,
}

fn map(t: u64) -> usize {
    (((t & 7) >> 1) | ((t << 2) & 7)) as usize
}

fn dequeue(state: &State) -> Observation {
    let ticket = state.head.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let slot = &state.slots[map(ticket >> 2)];
    let observed = slot.load(Acquire);
    let cycle = observed | 31;

    let index = if cycle != expected_cycle || (observed & 8) == 0 {
        None // OUTSIDE
    } else {
        slot.fetch_or(15, AcqRel);
        Some((observed ^ 1) & 7)
    };

    Observation { ticket, observed, index }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "the contract gives each consumer exactly one attempt");

    let mut builder = loom::model::Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;
    println!("P1-6N4T, attempts per consumer = {bound}, {builder:?}");

    builder.check(|| {
        let mut initial_entries = [u64::MAX; N];
        initial_entries[map(0)] = 26;
        initial_entries[map(1)] = 27;

        let state = Arc::new(State {
            head: AtomicU64::new(0),
            slots: initial_entries.map(AtomicU64::new),
        });

        let a = Arc::clone(&state);
        let b = Arc::clone(&state);
        let first = thread::spawn(move || dequeue(&a));
        let second = thread::spawn(move || dequeue(&b));

        let mut results = [first.join().unwrap(), second.join().unwrap()];
        results.sort_unstable_by_key(|result| result.ticket);

        let tickets = results.each_ref().map(|result| result.ticket);
        let observed = results.each_ref().map(|result| result.observed);
        let indices = results.map(|result| result.index);
        let low_bits = [0, 1].map(|t| state.slots[map(t)].load(Relaxed) & 15);

        assert_eq!(
            (tickets, indices, low_bits),
            ([0, 4], [Some(2), Some(3)], [15, 15]),
            "ticket-ordered entries observed by dequeue: {observed:?}"
        );
    });
}
