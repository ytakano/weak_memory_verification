use loom::model::Builder;
use loom::sync::atomic::{AtomicU64, Ordering::{AcqRel, Acquire, Relaxed}};
use loom::sync::Arc;
use loom::thread;

const SLOT_COUNT: usize = 8;

struct Queue {
    head: AtomicU64,
    slots: [AtomicU64; SLOT_COUNT],
}

fn map(value: u64) -> usize {
    (((value & 7) >> 1) | ((value << 2) & 7)) as usize
}

impl Queue {
    fn snapshot() -> Self {
        let slots = std::array::from_fn(|slot| {
            let entry = if slot == map(0) {
                26
            } else if slot == map(1) {
                27
            } else {
                u64::MAX
            };
            AtomicU64::new(entry)
        });
        Self {
            head: AtomicU64::new(0),
            slots,
        }
    }

    fn dequeue(&self) -> Option<(u64, u64)> {
        let ticket = self.head.fetch_add(4, AcqRel);
        let expected_cycle = ticket | 31;
        let slot = &self.slots[map(ticket >> 2)];
        let observed = slot.load(Acquire);
        if (observed | 31) != expected_cycle || (observed & 8) == 0 {
            return None;
        }
        slot.fetch_or(15, AcqRel);
        Some((ticket, observed & 7))
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "The contract fixes one attempt per consumer");
    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;
    builder.check(|| {
        let queue = Arc::new(Queue::snapshot());
        let left_queue = Arc::clone(&queue);
        let right_queue = Arc::clone(&queue);
        let left = thread::spawn(move || left_queue.dequeue());
        let right = thread::spawn(move || right_queue.dequeue());
        let left_result = left.join().unwrap();
        let right_result = right.join().unwrap();

        let left_record = left_result.expect("left consumer returned OUTSIDE");
        let right_record = right_result.expect("right consumer returned OUTSIDE");
        let by_ticket = if left_record.0 <= right_record.0 {
            [left_record, right_record]
        } else {
            [right_record, left_record]
        };
        assert_eq!(by_ticket, [(0, 2), (4, 3)]);
        assert_eq!(queue.slots[map(0)].load(Relaxed) & 15, 15);
        assert_eq!(queue.slots[map(1)].load(Relaxed) & 15, 15);
    });
    println!("P1-9W3D: Loom Builder::check returned with no truncation settings enabled");
}