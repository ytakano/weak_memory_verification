use loom::model::Builder;
use loom::sync::atomic::{AtomicU64, Ordering::{Acquire, AcqRel, Relaxed}};
use loom::sync::Arc;
use loom::thread;

const N: usize = 8;
const UNUSED: u64 = u64::MAX;

fn map(ticket_number: u64) -> usize {
    (((ticket_number & 7) >> 1) | ((ticket_number << 2) & 7)) as usize
}

#[derive(Clone, Copy)]
struct Snapshot {
    head: u64,
    entries: [u64; N],
}

struct Queue {
    head: AtomicU64,
    entries: [AtomicU64; N],
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Outcome {
    Outside,
    Completed(u64),
}

#[derive(Clone, Copy, Debug)]
struct Attempt {
    ticket: u64,
    observed: u64,
    outcome: Outcome,
}

impl Queue {
    fn new(snapshot: Snapshot) -> Self {
        Self {
            head: AtomicU64::new(snapshot.head),
            entries: snapshot.entries.map(AtomicU64::new),
        }
    }

    fn dequeue_nonempty(&self) -> Attempt {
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
        Attempt { ticket, observed, outcome }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Postcondition {
    tickets: [u64; 2],
    outcomes: [Outcome; 2],
    slot_low_bits: [u64; 2],
}

#[derive(Clone, Copy)]
struct FastPathCase {
    snapshot: Snapshot,
    final_slots: [usize; 2],
    expected: Postcondition,
}

const BASELINE: FastPathCase = FastPathCase {
    snapshot: Snapshot {
        head: 0,
        entries: [26, UNUSED, UNUSED, UNUSED, 27, UNUSED, UNUSED, UNUSED],
    },
    final_slots: [0, 4],
    expected: Postcondition {
        tickets: [0, 4],
        outcomes: [Outcome::Completed(2), Outcome::Completed(3)],
        slot_low_bits: [15, 15],
    },
};

fn check_case(case: FastPathCase) {
    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    builder.check(move || {
        let queue = Arc::new(Queue::new(case.snapshot));
        let consumers = [Arc::clone(&queue), Arc::clone(&queue)];
        let handles = consumers.map(|queue| thread::spawn(move || queue.dequeue_nonempty()));
        let mut attempts = handles.map(|handle| handle.join().unwrap());
        attempts.sort_by_key(|attempt| attempt.ticket);
        let actual = Postcondition {
            tickets: attempts.map(|attempt| attempt.ticket),
            outcomes: attempts.map(|attempt| attempt.outcome),
            slot_low_bits: case.final_slots.map(|i| queue.entries[i].load(Relaxed) & 15),
        };
        let observations = attempts.map(|attempt| attempt.observed);
        assert_eq!(actual, case.expected, "ticket-ordered entry observations: {:?}", observations);
    });
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "the contract allows one attempt per consumer");
    check_case(BASELINE);
}
