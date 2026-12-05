use loom::model::Builder;
use loom::sync::atomic::{
    AtomicU64,
    Ordering::{AcqRel, Acquire, Relaxed},
};
use loom::{sync::Arc, thread};

struct Entries {
    head: AtomicU64,
    slots: [AtomicU64; 8],
}

fn slot_index(position: u64) -> usize {
    (((position & 7) >> 1) | ((position << 2) & 7)) as usize
}

fn dequeue(entries: &Entries) -> Option<(u64, u64)> {
    let ticket = entries.head.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let slot = &entries.slots[slot_index(ticket >> 2)];
    let observed = slot.load(Acquire);
    let cycle = observed | 31;
    if cycle != expected_cycle || (observed & 8) == 0 {
        return None;
    }
    slot.fetch_or(15, AcqRel);
    Some((ticket, observed & 7))
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "P1-9W3D requires one attempt per consumer");

    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;
    builder.log = false;
    builder.check(|| {
        let entries = Arc::new(Entries {
            head: AtomicU64::new(0),
            slots: std::array::from_fn(|index| {
                AtomicU64::new(match index {
                    0 => 26,
                    4 => 27,
                    _ => u64::MAX,
                })
            }),
        });
        let left = Arc::clone(&entries);
        let right = Arc::clone(&entries);
        let left = thread::spawn(move || dequeue(&left));
        let right = thread::spawn(move || dequeue(&right));

        let mut records = [
            left.join().expect("first consumer panicked"),
            right.join().expect("second consumer panicked"),
        ]
        .map(|record| record.expect("dequeue returned OUTSIDE"));
        records.sort_unstable_by_key(|&(ticket, _)| ticket);
        assert_eq!(records, [(0, 2), (4, 3)]);
        assert_eq!(entries.slots[0].load(Relaxed) & 15, 15);
        assert_eq!(entries.slots[4].load(Relaxed) & 15, 15);
    });
    eprintln!("P1-9W3D Loom Builder returned after state exploration");
}
