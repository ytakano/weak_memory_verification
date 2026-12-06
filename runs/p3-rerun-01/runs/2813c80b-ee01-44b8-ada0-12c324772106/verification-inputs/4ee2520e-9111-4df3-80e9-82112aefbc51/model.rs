use loom::model::Builder;
use loom::sync::atomic::{AtomicU64, Ordering::{Acquire, AcqRel, Relaxed}};
use loom::sync::Arc;
use loom::thread;

const N: usize = 8;

struct State {
    head: AtomicU64,
    slots: [AtomicU64; N],
}

fn map(t: u64) -> usize {
    (((t & 7) >> 1) | ((t << 2) & 7)) as usize
}

impl State {
    fn new() -> Self {
        let mut entries = [u64::MAX; N];
        entries[map(0)] = 26;
        entries[map(1)] = 27;
        Self {
            head: AtomicU64::new(0),
            slots: entries.map(AtomicU64::new),
        }
    }

    fn dequeue(&self) -> Result<(u64, u64), (u64, u64)> {
        let ticket = self.head.fetch_add(4, AcqRel);
        let expected_cycle = ticket | 31;
        let slot = &self.slots[map(ticket >> 2)];
        let observed = slot.load(Acquire);
        let cycle = observed | 31;
        if cycle != expected_cycle || (observed & 8) == 0 {
            return Err((ticket, observed));
        }
        slot.fetch_or(15, AcqRel);
        Ok((ticket, observed & 7))
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "P1-9W3D fixes one attempt per consumer");

    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    builder.check(|| {
        let state = Arc::new(State::new());
        let workers = [Arc::clone(&state), Arc::clone(&state)]
            .map(|state| thread::spawn(move || state.dequeue()));
        let results = workers.map(|worker| worker.join().unwrap());
        let mut records = results.map(|result| result.expect("OUTSIDE (ticket, observed)"));
        records.sort_unstable_by_key(|&(ticket, _)| ticket);
        assert_eq!(records, [(0, 2), (4, 3)]);
        for t in [0, 1] {
            assert_eq!(state.slots[map(t)].load(Relaxed) & 15, 15);
        }
    });
}
