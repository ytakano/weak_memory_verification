use loom::model::Builder;
use loom::sync::atomic::{AtomicU64, Ordering::{Acquire, AcqRel, Relaxed}};
use loom::sync::Arc;
use loom::thread;

struct State {
    head: AtomicU64,
    slots: [AtomicU64; 8],
}

fn map(ticket_index: u64) -> usize {
    (((ticket_index & 7) >> 1) | ((ticket_index << 2) & 7)) as usize
}

fn dequeue(state: &State) -> Option<(u64, u64)> {
    let ticket = state.head.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let slot = &state.slots[map(ticket >> 2)];
    let observed = slot.load(Acquire);
    let cycle = observed | 31;
    if cycle != expected_cycle || (observed & 8) == 0 {
        return None;
    }

    slot.fetch_or(15, AcqRel);
    Some((ticket, (observed ^ 1) & 7))
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "P1-6N4T requires one attempt per consumer");

    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;

    builder.check(|| {
        let state = Arc::new(State {
            head: AtomicU64::new(0),
            slots: std::array::from_fn(|idx| {
                let entry = if idx == map(0) {
                    26
                } else if idx == map(1) {
                    27
                } else {
                    u64::MAX
                };
                AtomicU64::new(entry)
            }),
        });

        let state_a = Arc::clone(&state);
        let state_b = Arc::clone(&state);
        let a = thread::spawn(move || dequeue(&state_a));
        let b = thread::spawn(move || dequeue(&state_b));

        let mut results = [a.join().unwrap(), b.join().unwrap()];
        results.sort_unstable();

        let final_low_bits = [
            state.slots[map(0)].load(Relaxed) & 15,
            state.slots[map(1)].load(Relaxed) & 15,
        ];
        assert_eq!(
            (results, final_low_bits),
            ([Some((0, 2)), Some((4, 3))], [15, 15]),
            "P1-6N4T completed result (ticket, index) and final slot low bits"
        );
    });
}
