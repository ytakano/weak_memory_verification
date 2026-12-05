use loom::sync::atomic::{fence, AtomicU32, Ordering::{Acquire, Relaxed, Release}};
use loom::sync::Arc;
use loom::thread;
use std::time::Duration;

const SLOTS: u32 = 2;
const LOCK: u32 = 1;
const INSERTING: u32 = 2;
const SPLITTING: u32 = 4;
const DIRTY: u32 = INSERTING | SPLITTING;
const STEP: u32 = 8;
const LEAF: u32 = 1 << 31;

struct Leaf {
    version: AtomicU32,
    permutation: AtomicU32,
    keys: [AtomicU32; SLOTS as usize],
    values: [AtomicU32; SLOTS as usize],
}

fn generation(version: u32) -> u32 {
    (version & !LEAF) / STEP
}

fn slot_for(epoch: u32) -> u32 {
    epoch % SLOTS
}

fn value_for(epoch: u32) -> u32 {
    epoch * 5 + 2
}

impl Leaf {
    fn new() -> Self {
        let version = AtomicU32::new(LEAF);
        let permutation = AtomicU32::new(slot_for(0));
        let key0 = AtomicU32::new(1);
        let value0 = AtomicU32::new(value_for(0));
        let key1 = AtomicU32::new(0);
        let value1 = AtomicU32::new(0);
        Self {
            version,
            permutation,
            keys: [key0, key1],
            values: [value0, value1],
        }
    }

    fn insert_key(&self, bound: usize) -> bool {
        for _ in 0..bound {
            let prior = self.version.load(Relaxed);
            if prior & LOCK != 0 {
                continue;
            }
            let locked = prior | LOCK;
            let prior = match self.version.compare_exchange(prior, locked, Acquire, Relaxed) {
                Ok(observed) => observed,
                Err(_) => continue,
            };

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
            return true;
        }
        false
    }

    fn lookup_key(&self, reader: usize, bound: usize) -> bool {
        let mut previously_rejected = Vec::new();
        for attempt in 1..=bound {
            let before = self.version.load(Acquire);
            if before & DIRTY != 0 {
                previously_rejected.push((before, None));
                continue;
            }

            let slot = self.permutation.load(Relaxed);
            assert!(
                slot < SLOTS,
                "EA004 slot bounds: reader={reader} attempt={attempt} before={before:#010x} slot={slot} prior={previously_rejected:?}"
            );
            let key = self.keys[slot as usize].load(Relaxed);
            let value = self.values[slot as usize].load(Relaxed);
            fence(Acquire);
            let after = self.version.load(Relaxed);
            if (before ^ after) <= LOCK {
                let epoch = generation(before);
                assert!(
                    (slot, key, value) == (slot_for(epoch), 1, value_for(epoch)),
                    "EA004 accepted lookup: reader={reader} attempt={attempt} before={before:#010x} slot={slot} key={key} value={value} after={after:#010x} prior={previously_rejected:?}"
                );
                return true;
            }
            previously_rejected.push((before, Some((slot, key, value, after))));
        }
        false
    }
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.checkpoint_interval = 1_000;
    builder.max_permutations = Some(20_000);
    builder.max_duration = Some(Duration::from_secs(5));
    builder.check(move || {
        let leaf = Arc::new(Leaf::new());
        let writer_leaf = Arc::clone(&leaf);
        let first_leaf = Arc::clone(&leaf);
        let second_leaf = Arc::clone(&leaf);

        let writer = thread::spawn(move || writer_leaf.insert_key(bound));
        let first = thread::spawn(move || first_leaf.lookup_key(0, bound));
        let second = thread::spawn(move || second_leaf.lookup_key(1, bound));
        let cut = [
            writer.join().unwrap(),
            first.join().unwrap(),
            second.join().unwrap(),
        ]
        .into_iter()
        .filter(|completed| !*completed)
        .count();
        // cut != 0 corresponds to BOUND_REACHED. It is not an assertion.
        let _ = cut;
    });
}
