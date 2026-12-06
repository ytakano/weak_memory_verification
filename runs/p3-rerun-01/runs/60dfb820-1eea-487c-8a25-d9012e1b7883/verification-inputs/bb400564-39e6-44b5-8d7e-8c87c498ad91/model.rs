use loom::model::Builder;
use loom::sync::atomic::{
    AtomicU64,
    Ordering::{AcqRel, Acquire, Relaxed},
};
use loom::{sync::Arc, thread};

const SLOT_COUNT: usize = 8;

struct Snapshot {
    head: u64,
    entries: [u64; SLOT_COUNT],
}

struct ProjectedQueue {
    head: AtomicU64,
    entries: [AtomicU64; SLOT_COUNT],
}

#[derive(Debug, PartialEq, Eq)]
enum Outcome {
    Completed(u64),
    Outside,
}

#[derive(Debug)]
struct Observation {
    ticket: u64,
    observed: u64,
    outcome: Outcome,
}

fn map(position: u64) -> usize {
    (((position & 7) >> 1) | ((position << 2) & 7)) as usize
}

impl ProjectedQueue {
    fn dequeue_once(&self) -> Observation {
        let ticket = self.head.fetch_add(4, AcqRel);
        let expected_cycle = ticket | 31;
        let entry = &self.entries[map(ticket >> 2)];
        let observed = entry.load(Acquire);
        let cycle = observed | 31;
        let outcome = if cycle != expected_cycle || (observed & 8) == 0 {
            Outcome::Outside
        } else {
            entry.fetch_or(15, AcqRel);
            Outcome::Completed((observed ^ 1) & 7)
        };
        Observation { ticket, observed, outcome }
    }
}

fn check_snapshot<const CONSUMERS: usize>(
    snapshot: Snapshot,
    expected: [(u64, Outcome); CONSUMERS],
    expected_slot_low_bits: &[(usize, u64)],
) {
    let mut builder = Builder::new();
    builder.max_threads = CONSUMERS + 1;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    // Move owned input into Loom's repeatable closure.
    let expected_slot_low_bits = expected_slot_low_bits.to_vec();
    builder.check(move || {
        let queue = Arc::new(ProjectedQueue {
            head: AtomicU64::new(snapshot.head),
            entries: snapshot.entries.map(AtomicU64::new),
        });
        let workers: [_; CONSUMERS] = std::array::from_fn(|_| {
            let queue = Arc::clone(&queue);
            thread::spawn(move || queue.dequeue_once())
        });
        let mut observations = workers.map(|worker| worker.join().unwrap());
        observations.sort_unstable_by_key(|observation| observation.ticket);
        for (observation, (ticket, outcome)) in observations.iter().zip(&expected) {
            assert_eq!(observation.ticket, *ticket, "{observation:?}");
            assert_eq!(
                &observation.outcome, outcome,
                "ticket {} observed {:#018x}", observation.ticket, observation.observed,
            );
        }
        for &(physical_slot, low_bits) in &expected_slot_low_bits {
            assert_eq!(
                queue.entries[physical_slot].load(Relaxed) & 15,
                low_bits,
                "final entry at physical slot {physical_slot}",
            );
        }
    });
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "one attempt per consumer");
    let unused = u64::MAX;
    check_snapshot(
        Snapshot {
            head: 0,
            entries: [26, unused, unused, unused, 27, unused, unused, unused],
        },
        [(0, Outcome::Completed(2)), (4, Outcome::Completed(3))],
        &[(0, 15), (4, 15)],
    );
}
