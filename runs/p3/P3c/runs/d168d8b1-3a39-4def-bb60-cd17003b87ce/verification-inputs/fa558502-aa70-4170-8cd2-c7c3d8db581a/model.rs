use loom::model::Builder;
use loom::sync::atomic::AtomicU64;
use loom::sync::atomic::Ordering::{AcqRel, Acquire, Relaxed};
use loom::sync::Arc;
use loom::thread;

struct Queue {
    head: AtomicU64,
    slots: [AtomicU64; 8],
}

fn map(ticket_number: u64) -> usize {
    (((ticket_number & 7) >> 1) | ((ticket_number << 2) & 7)) as usize
}

fn dequeue(queue: &Queue) -> Option<(u64, u64)> {
    let ticket = queue.head.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let slot = &queue.slots[map(ticket >> 2)];
    let observed = slot.load(Acquire);
    let cycle = observed | 31;
    if cycle != expected_cycle || (observed & 8) == 0 {
        return None;
    }
    slot.fetch_or(15, AcqRel);
    Some((ticket, (observed ^ 1) & 7))
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "the contract has one attempt per consumer");

    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    builder.check(|| {
        let queue = Arc::new(Queue {
            head: AtomicU64::new(0),
            slots: std::array::from_fn(|slot| {
                let value = match slot {
                    0 => 26,
                    4 => 27,
                    _ => u64::MAX,
                };
                AtomicU64::new(value)
            }),
        });
        let first_queue = Arc::clone(&queue);
        let second_queue = Arc::clone(&queue);
        let first = thread::spawn(move || dequeue(&first_queue));
        let second = thread::spawn(move || dequeue(&second_queue));
        let mut results = [first.join().unwrap(), second.join().unwrap()];
        results.sort_by_key(|result| result.map(|(ticket, _)| ticket));

        let final_low_bits = [
            queue.slots[0].load(Relaxed) & 15,
            queue.slots[4].load(Relaxed) & 15,
        ];
        assert_eq!(
            (results, final_low_bits),
            ([Some((0, 2)), Some((4, 3))], [15, 15]),
            "P1-6N4T: ticket-ordered completion records and final slot low bits"
        );
    });
}
