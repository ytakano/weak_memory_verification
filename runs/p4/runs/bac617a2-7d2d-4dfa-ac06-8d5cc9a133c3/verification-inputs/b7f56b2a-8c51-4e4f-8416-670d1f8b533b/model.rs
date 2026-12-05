use loom::sync::atomic::{fence, AtomicU32, Ordering::{Acquire, Relaxed, Release}};
use loom::sync::Arc;
use loom::thread;

const SLOTS: usize = 2;
const LEAF: u32 = 1 << 31;
const LOCK: u32 = 1;
const INSERTING: u32 = 2;
const SPLITTING: u32 = 4;
const DIRTY: u32 = INSERTING | SPLITTING;
const STEP: u32 = 8;

struct Leaf {
    version: AtomicU32,
    permutation: AtomicU32,
    keys: [AtomicU32; SLOTS],
    values: [AtomicU32; SLOTS],
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Outcome {
    Completed,
    BoundReached,
}

fn generation(word: u32) -> u32 {
    (word & !LEAF) / STEP
}

fn slot_for(epoch: u32) -> u32 {
    epoch % SLOTS as u32
}

fn value_for(epoch: u32) -> u32 {
    epoch * 5 + 2
}

impl Leaf {
    fn new() -> Self {
        Self {
            version: AtomicU32::new(LEAF),
            permutation: AtomicU32::new(slot_for(0)),
            keys: [AtomicU32::new(1), AtomicU32::new(0)],
            values: [AtomicU32::new(value_for(0)), AtomicU32::new(0)],
        }
    }

    fn insert_key(&self, retries: usize) -> Outcome {
        for _ in 0..retries {
            let prior = self.version.load(Relaxed);
            if prior & LOCK != 0 {
                continue;
            }

            let locked = prior | LOCK;
            if self.version.compare_exchange(prior, locked, Acquire, Relaxed).is_err() {
                continue;
            }

            let editing = locked | INSERTING;
            self.version.store(editing, Relaxed);
            fence(Release);

            let epoch = generation(prior) + 1;
            let slot = slot_for(epoch);
            self.keys[slot as usize].store(1, Relaxed);
            self.values[slot as usize].store(value_for(epoch), Relaxed);
            self.permutation.store(slot, Relaxed);

            let committed = (editing + STEP) & !(LOCK | DIRTY);
            self.version.store(committed, Release);
            return Outcome::Completed;
        }
        Outcome::BoundReached
    }

    fn lookup_key(&self, reader: usize, retries: usize) -> Outcome {
        // The attempt history is private to this reader and used in failure messages.
        let mut history = Vec::with_capacity(retries);
        for attempt in 1..=retries {
            let before = self.version.load(Acquire);
            if before & DIRTY != 0 {
                history.push((before, None));
                continue;
            }

            let slot = self.permutation.load(Relaxed);
            assert!(
                slot < SLOTS as u32,
                "EA004 slot range: reader={reader}, attempt={attempt}, before={before:#010x}, slot={slot}, earlier={history:?}"
            );
            let key = self.keys[slot as usize].load(Relaxed);
            let value = self.values[slot as usize].load(Relaxed);
            fence(Acquire);
            let after = self.version.load(Relaxed);
            history.push((before, Some((slot, key, value, after))));

            if (before ^ after) <= LOCK {
                let epoch = generation(before);
                assert!(
                    slot == slot_for(epoch) && key == 1 && value == value_for(epoch),
                    "EA004 validated-leaf-observation: reader={reader}, attempt={attempt}, epoch={epoch}, before-slot-key-value-after history={history:?}"
                );
                return Outcome::Completed;
            }
        }
        Outcome::BoundReached
    }
}

pub fn check(bound: usize) {
    assert!(bound > 0, "retry bound must be positive");

    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4; // Main, one writer, and two readers.
    builder.max_branches = 1000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;

    builder.check(move || {
        let leaf = Arc::new(Leaf::new());
        let writer_leaf = Arc::clone(&leaf);
        let first_reader_leaf = Arc::clone(&leaf);
        let second_reader_leaf = Arc::clone(&leaf);

        let writer = thread::spawn(move || writer_leaf.insert_key(bound));
        let first_reader = thread::spawn(move || first_reader_leaf.lookup_key(0, bound));
        let second_reader = thread::spawn(move || second_reader_leaf.lookup_key(1, bound));

        let outcomes = [writer, first_reader, second_reader].map(|actor| actor.join().unwrap());
        // The C main prints BOUND_REACHED if any actor exhausted its retry loop.
        // Keep that result local so observation adds no shared access to the model.
        let _bound_reached = outcomes.contains(&Outcome::BoundReached);
    });
}
