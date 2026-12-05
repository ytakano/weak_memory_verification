use loom::sync::atomic::{
    fence, AtomicU32,
    Ordering::{Acquire, Relaxed, Release},
};
use loom::{sync::Arc, thread};
use std::{cell::Cell, time::Duration};

std::thread_local! {
    // Host-thread bookkeeping for Loom's serial exploration loop.
    static COMPLETED_EXECUTIONS: Cell<usize> = const { Cell::new(0) };
}

const LEAF: u32 = 1 << 31;
const LOCK: u32 = 1;
const INSERTING: u32 = 2;
const SPLITTING: u32 = 4;
const DIRTY: u32 = INSERTING | SPLITTING;
const STEP: u32 = 8;
const SLOTS: usize = 2;

struct LeafState {
    version: AtomicU32,
    permutation: AtomicU32,
    keys: [AtomicU32; SLOTS],
    values: [AtomicU32; SLOTS],
}

impl LeafState {
    fn new() -> Self {
        Self {
            version: AtomicU32::new(LEAF),
            permutation: AtomicU32::new(slot_for(0)),
            keys: [AtomicU32::new(1), AtomicU32::new(0)],
            values: [AtomicU32::new(value_for(0)), AtomicU32::new(0)],
        }
    }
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

fn insert_key(state: &LeafState, bound: usize) -> bool {
    for _ in 0..bound {
        let prior = state.version.load(Relaxed);
        if prior & LOCK != 0 {
            continue;
        }
        let locked = prior | LOCK;
        if state
            .version
            .compare_exchange(prior, locked, Acquire, Relaxed)
            .is_err()
        {
            continue;
        }

        let editing = locked | INSERTING;
        state.version.store(editing, Relaxed);
        fence(Release);

        let epoch = generation(prior) + 1;
        let slot = slot_for(epoch);
        state.keys[slot as usize].store(1, Relaxed);
        state.values[slot as usize].store(value_for(epoch), Relaxed);
        state.permutation.store(slot, Relaxed);

        let committed = (editing + STEP) & !(LOCK | DIRTY);
        state.version.store(committed, Release);
        return true;
    }
    false
}

fn lookup_key(state: &LeafState, bound: usize, reader: usize) -> bool {
    for attempt in 0..bound {
        let before = state.version.load(Acquire);
        if before & DIRTY != 0 {
            continue;
        }

        let slot = state.permutation.load(Relaxed);
        assert!(
            slot < SLOTS as u32,
            "EA004 slot-range reader={reader} attempt={attempt} before={before:#010x} slot={slot}"
        );
        let key = state.keys[slot as usize].load(Relaxed);
        let value = state.values[slot as usize].load(Relaxed);
        fence(Acquire);
        let after = state.version.load(Relaxed);
        if (before ^ after) <= LOCK {
            let epoch = generation(before);
            assert!(
                (slot, key, value) == (slot_for(epoch), 1, value_for(epoch)),
                "EA004 validated-leaf-observation reader={reader} attempt={attempt} \
                 before={before:#010x} after={after:#010x} slot={slot} key={key} value={value}"
            );
            return true;
        }
    }
    false
}

fn run_once(bound: usize) -> usize {
    let state = Arc::new(LeafState::new());
    let writer_state = Arc::clone(&state);
    let writer = thread::spawn(move || insert_key(&writer_state, bound));
    let first_reader_state = Arc::clone(&state);
    let first_reader = thread::spawn(move || lookup_key(&first_reader_state, bound, 0));
    let second_reader_state = Arc::clone(&state);
    let second_reader = thread::spawn(move || lookup_key(&second_reader_state, bound, 1));

    let writer_cut = !writer.join().unwrap();
    let first_reader_cut = !first_reader.join().unwrap();
    let second_reader_cut = !second_reader.join().unwrap();
    writer_cut as usize + first_reader_cut as usize + second_reader_cut as usize
}

pub fn check(bound: usize) {
    assert!(bound > 0, "the retry bound must be positive");
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.max_permutations = Some(100_000);
    builder.max_duration = Some(Duration::from_secs(8));
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.checkpoint_interval = 1_000;
    builder.expect_explicit_explore = false;
    builder.location = false;
    builder.log = false;
    eprintln!("EA004 retry bound {bound}; {builder:?}");
    COMPLETED_EXECUTIONS.with(|count| count.set(0));
    builder.check(move || {
        // The C program reports BOUND_REACHED when this count is nonzero.
        // Keep the count in the joining thread, without modeled logging.
        let _cuts = run_once(bound);
        COMPLETED_EXECUTIONS.with(|count| count.set(count.get() + 1));
    });
    let completed = COMPLETED_EXECUTIONS.with(Cell::get);
    eprintln!("EA004 completed model callbacks {completed}");
}
