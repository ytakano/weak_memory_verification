use std::sync::atomic::{AtomicU64, Ordering::{Acquire, AcqRel, Relaxed, SeqCst}};
use std::thread;

const INACTIVE: u64 = 0;
const ACTIVE: u64 = 1;
const ATTACHMENT: [u64; 2] = [2, 3];

struct State {
    slots: [AtomicU64; 2],
    refs: AtomicU64,
}

enum RetireResult {
    Cutoff,
    Done { count: u64, returned: bool },
}

fn leave(state: &State, i: usize) -> bool {
    let prev = state.slots[i].swap(INACTIVE, SeqCst);
    prev == ATTACHMENT[i] && state.refs.fetch_sub(1, AcqRel) == 1
}

fn retire(state: &State, bound: usize) -> RetireResult {
    let mut count = 0u64;
    for i in 0..state.slots.len() {
        let mut prev = state.slots[i].load(Acquire);
        let mut failures = 0;
        for _ in 0..bound {
            if prev == INACTIVE {
                break;
            }
            match state.slots[i].compare_exchange_weak(prev, ATTACHMENT[i], AcqRel, Acquire) {
                Ok(_) => {
                    count += 1;
                    break;
                }
                Err(observed) => {
                    prev = observed;
                    failures += 1;
                }
            }
        }
        if failures == bound {
            return RetireResult::Cutoff;
        }
    }
    let added = count.saturating_sub(1);
    let returned = state.refs.fetch_add(added, AcqRel) == 0u64.wrapping_sub(added);
    RetireResult::Done { count, returned }
}

fn main() {
    let bound: usize = option_env!("WMV_BOUND").expect("WMV_BOUND").parse().unwrap();
    assert_eq!(bound, 3);
    let state = &State {
        slots: [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)],
        refs: AtomicU64::new(0),
    };
    let (r0, r1, retire_outcome) = thread::scope(|scope| {
        let first = scope.spawn(|| leave(state, 0));
        let second = scope.spawn(|| leave(state, 1));
        let reclaimer = scope.spawn(|| retire(state, bound));
        (first.join().unwrap(), second.join().unwrap(), reclaimer.join().unwrap())
    });
    let (cutoff, count, retired_return) = match retire_outcome {
        RetireResult::Cutoff => (true, 0, false),
        RetireResult::Done { count, returned } => (false, count, returned),
    };

    let returns = u8::from(r0) + u8::from(r1) + u8::from(retired_return);
    assert!(!r0 && !r1 && (!retired_return || count == 0), "both exchanges HB RETURN");
    assert!(returns <= 1);
    if !cutoff {
        assert_eq!(returns, 1, "exactly one whole-batch RETURN");
        assert_eq!(state.refs.load(Relaxed), 0, "refs must end at zero");
    }
}