use loom::cell::UnsafeCell;
use loom::model::Builder;
use loom::sync::atomic::{AtomicU64, AtomicUsize, Ordering::*};
use loom::sync::Arc;
use loom::thread;
use std::sync::atomic::AtomicUsize as HostCounter;
use std::sync::Arc as HostArc;

const ACTIVE: usize = 1;
const ATTACHMENT: [usize; 2] = [2, 3];
const ARENA: [char; 3] = ['X', 'Y', 'Z'];
type Batch = Option<[char; 3]>;

struct State {
    slots: [AtomicUsize; 2],
    refs: AtomicU64,
    before_exchange: [UnsafeCell<bool>; 2],
}

// Each marker has one writer. Loom checks the reads in the callback for races.
unsafe impl Sync for State {}

impl State {
    fn new() -> Self {
        Self {
            slots: std::array::from_fn(|_| AtomicUsize::new(ACTIVE)),
            refs: AtomicU64::new(0),
            before_exchange: std::array::from_fn(|_| UnsafeCell::new(false)),
        }
    }

    fn record_return(&self) -> Batch {
        for marker in &self.before_exchange {
            marker.with(|p| assert!(unsafe { *p }, "RETURN before a reader's exchange marker"));
        }
        Some(ARENA)
    }

    fn leave(&self, i: usize) -> Batch {
        self.before_exchange[i].with_mut(|p| unsafe { *p = true });
        let previous = self.slots[i].swap(0, SeqCst);
        if previous == ATTACHMENT[i] && self.refs.fetch_sub(1, AcqRel) == 1 {
            return self.record_return();
        }
        None
    }

    fn retire(&self, bound: usize, failure_choices: usize) -> (bool, Batch) {
        let mut added = 0u64;
        for (i, slot) in self.slots.iter().enumerate() {
            let mut previous = slot.load(Acquire);
            for attempt in 0..bound {
                if previous == 0 {
                    break;
                }
                let result = if failure_choices & (1 << (i * bound + attempt)) != 0 {
                    // A weak CAS failure is an Acquire read, including when equal.
                    Err(slot.load(Acquire))
                } else {
                    slot.compare_exchange(previous, ATTACHMENT[i], AcqRel, Acquire)
                };
                match result {
                    Ok(_) => {
                        added += 1;
                        break;
                    }
                    Err(observed) => {
                        previous = observed;
                        if attempt + 1 == bound {
                            return (true, None);
                        }
                    }
                }
            }
        }
        let old = self.refs.fetch_add(added, AcqRel);
        let returned = if old == 0u64.wrapping_sub(added) {
            self.record_return()
        } else {
            None
        };
        (false, returned)
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3);
    let normal = HostArc::new(HostCounter::new(0));
    let cutoff = HostArc::new(HostCounter::new(0));
    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    for failure_choices in 0..(1usize << (2 * bound)) {
        let normal = HostArc::clone(&normal);
        let cutoff = HostArc::clone(&cutoff);
        builder.check(move || {
            let state = Arc::new(State::new());
            let left = Arc::clone(&state);
            let right = Arc::clone(&state);
            let reclaimer = Arc::clone(&state);
            let left = thread::spawn(move || left.leave(0));
            let right = thread::spawn(move || right.leave(1));
            let reclaimer = thread::spawn(move || reclaimer.retire(bound, failure_choices));

            let left = left.join().unwrap();
            let right = right.join().unwrap();
            let (was_cutoff, retired) = reclaimer.join().unwrap();

            let mut count = 0;
            for batch in [left, right, retired].into_iter().flatten() {
                assert_eq!(batch, ARENA, "RETURN must contain the entire batch");
                count += 1;
            }
            assert!(count <= 1, "duplicate RETURN");
            if was_cutoff {
                cutoff.fetch_add(1, Relaxed);
            } else {
                assert_eq!(count, 1, "missing RETURN");
                assert_eq!(state.refs.load(Relaxed), 0, "refs at normal termination");
                normal.fetch_add(1, Relaxed);
            }
        });
    }
    let normal = normal.load(Relaxed);
    let cutoff = cutoff.load(Relaxed);
    assert!(normal > 0 && cutoff > 0, "both end states must be explored");
    println!("failure_choice_masks=64 normal_explorations={normal} cutoff_end_conditions_unchecked={cutoff}");
}
