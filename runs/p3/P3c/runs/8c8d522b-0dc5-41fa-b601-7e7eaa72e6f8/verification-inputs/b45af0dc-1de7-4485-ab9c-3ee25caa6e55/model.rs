use std::sync::atomic::{
    AtomicU64,
    Ordering::{AcqRel, Acquire, Relaxed, SeqCst},
};
use std::thread;

const BOUND: usize = match option_env!("WMV_BOUND") {
    Some(value) => match value.as_bytes() {
        b"3" => 3,
        _ => panic!("P1-8F7A needs WMV_BOUND=3"),
    },
    None => panic!("WMV_BOUND is required"),
};
const ATTACHMENT: [u64; 2] = [2, 3];
const BATCH: u8 = 0b111;

struct State {
    slots: [AtomicU64; 2],
    refs: AtomicU64,
}

#[derive(Default)]
struct ReaderResult {
    previous_slot: u64,
    previous_refs: u64,
    returned_tokens: u8,
}

#[derive(Default)]
struct ReclaimerResult {
    attempts: [usize; 2],
    attached: u64,
    cutoff: bool,
    previous_refs: u64,
    returned_tokens: u8,
}

fn leave(state: &State, i: usize) -> ReaderResult {
    let mut r = ReaderResult::default();
    r.previous_slot = state.slots[i].swap(0, SeqCst);
    if r.previous_slot == ATTACHMENT[i] {
        r.previous_refs = state.refs.fetch_sub(1, AcqRel);
        if r.previous_refs == 1 {
            r.returned_tokens = BATCH;
        }
    }
    r
}

fn retire(state: &State) -> ReclaimerResult {
    let mut r = ReclaimerResult::default();
    for i in 0..2 {
        let mut prev = state.slots[i].load(Acquire);
        while prev != 0 {
            r.attempts[i] += 1;
            match state.slots[i].compare_exchange_weak(prev, ATTACHMENT[i], AcqRel, Acquire) {
                Ok(_) => {
                    r.attached += 1;
                    break;
                }
                Err(actual) => {
                    prev = actual;
                    if r.attempts[i] == BOUND {
                        r.cutoff = true;
                        return r;
                    }
                }
            }
        }
    }
    let added = r.attached.saturating_sub(1);
    r.previous_refs = state.refs.fetch_add(added, AcqRel);
    if r.previous_refs == 0_u64.wrapping_sub(added) {
        r.returned_tokens = BATCH;
    }
    r
}

fn main() {
    let state = State {
        slots: [AtomicU64::new(1), AtomicU64::new(1)],
        refs: AtomicU64::new(0),
    };
    let (w, r0, r1) = thread::scope(|scope| {
        let w = scope.spawn(|| retire(&state));
        let r0 = scope.spawn(|| leave(&state, 0));
        let r1 = scope.spawn(|| leave(&state, 1));
        (w.join().unwrap(), r0.join().unwrap(), r1.join().unwrap())
    });
    let witness = !w.cutoff
        && w.attached == 2
        && w.attempts == [1, 1]
        && w.previous_refs == 0
        && w.returned_tokens == 0
        && r0.previous_slot == ATTACHMENT[0]
        && r1.previous_slot == ATTACHMENT[1]
        && r0.previous_refs == 1
        && r0.returned_tokens == BATCH
        && r1.previous_refs == 0
        && r1.returned_tokens == 0
        && state.refs.load(Relaxed) == u64::MAX;
    assert!(!witness, "P1-8F7A premature batch RETURN and nonzero final refs");
}
