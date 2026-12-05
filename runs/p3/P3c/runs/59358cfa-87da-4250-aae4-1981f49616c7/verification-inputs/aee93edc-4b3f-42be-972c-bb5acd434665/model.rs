use loom::sync::atomic::{AtomicU64, Ordering::{AcqRel, Acquire, Relaxed, SeqCst}};
use loom::sync::Arc;
use loom::thread;
use std::sync::{Arc as HostArc, atomic::AtomicUsize};

const ACTIVE: u64 = 1;
const ATTACHMENT: [u64; 2] = [2, 3];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Token { X, Y, Z }

const BATCH: [Token; 3] = [Token::X, Token::Y, Token::Z];
type ReturnLog = Option<[Token; 3]>;

struct Shared {
    slot: [AtomicU64; 2],
    refs: AtomicU64,
}

#[derive(Debug)]
struct Leave {
    previous_slot: u64,
    previous_refs: Option<u64>,
    returned: ReturnLog,
}

#[derive(Debug)]
struct Retire {
    attached: usize,
    previous_refs: Option<u64>,
    returned: ReturnLog,
    cutoff_slot: Option<usize>,
}

fn leave(shared: &Shared, i: usize) -> Leave {
    let previous_slot = shared.slot[i].swap(0, SeqCst);
    let previous_refs = (previous_slot == ATTACHMENT[i])
        .then(|| shared.refs.fetch_sub(1, AcqRel));
    let returned = (previous_refs == Some(1)).then_some(BATCH);
    Leave { previous_slot, previous_refs, returned }
}

fn retire(shared: &Shared, bound: usize, forced: [usize; 2]) -> Retire {
    let mut attached = 0usize;
    for i in 0..2 {
        let slot = &shared.slot[i];
        let mut previous = slot.load(Acquire);
        for attempt in 0..bound {
            if previous == 0 {
                break;
            }
            let result = if attempt < forced[i] {
                // A matching observation is a spurious failure. A nonmatching
                // observation is a value-mismatch failure. Neither writes.
                Err(slot.load(Acquire))
            } else {
                slot.compare_exchange_weak(previous, ATTACHMENT[i], AcqRel, Acquire)
            };
            match result {
                Ok(_) => {
                    attached += 1;
                    break;
                }
                Err(observed) => {
                    previous = observed;
                    if attempt + 1 == bound {
                        return Retire {
                            attached, previous_refs: None, returned: None,
                            cutoff_slot: Some(i),
                        };
                    }
                }
            }
        }
    }
    let added = attached.saturating_sub(1) as u64;
    let previous_refs = shared.refs.fetch_add(added, AcqRel);
    let returned = (previous_refs == 0u64.wrapping_sub(added)).then_some(BATCH);
    Retire { attached, previous_refs: Some(previous_refs), returned, cutoff_slot: None }
}

#[derive(Default)]
struct Stats {
    complete: AtomicUsize,
    cutoff: [AtomicUsize; 3],
    missing_hb: AtomicUsize,
    repeated: AtomicUsize,
    wrong_count: AtomicUsize,
    wrong_refs: AtomicUsize,
    wrong_batch: AtomicUsize,
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3);
    let stats = HostArc::new(Stats::default());
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1024;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;
    for first in 0..=bound {
        for second in 0..=bound {
            let forced = [first, second];
            let totals = HostArc::clone(&stats);
            builder.check(move || {
                let shared = Arc::new(Shared {
                    slot: [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)],
                    refs: AtomicU64::new(0),
                });
                let r0 = Arc::clone(&shared);
                let r1 = Arc::clone(&shared);
                let h0 = thread::spawn(move || leave(&r0, 0));
                let h1 = thread::spawn(move || leave(&r1, 1));
                let reclaimer = retire(&shared, bound, forced);
                let left = h0.join().unwrap();
                let right = h1.join().unwrap();
                let final_refs = shared.refs.load(Relaxed);
                let logs = [left.returned, right.returned, reclaimer.returned];
                let n = logs.iter().flatten().count();
                let cutoff = reclaimer.cutoff_slot.is_some();
                if let Some(slot) = reclaimer.cutoff_slot {
                    let category = if slot == 0 { 0 } else { 1 + reclaimer.attached };
                    totals.cutoff[category].fetch_add(1, Relaxed);
                } else {
                    totals.complete.fetch_add(1, Relaxed);
                }

                // Before the adjust, an unattached exchange reaches the
                // reclaimer on its slot (read of zero). The only path from
                // an attached exchange enters via its decrement. The old
                // adjust value counts these earlier decrements modulo 2^64.
                let reclaimer_missing_hb = reclaimer.returned.is_some()
                    && 2 - reclaimer.attached
                        + 0u64.wrapping_sub(reclaimer.previous_refs.unwrap()) as usize != 2;
                // A decrement can see 1 only after add(1) and before the
                // other decrement. Both slots are attached and only the
                // returning reader's own exchange reaches that decrement.
                let missing_hb = left.returned.is_some() || right.returned.is_some()
                    || reclaimer_missing_hb;
                let repeated = n > 1;
                let wrong_count = !cutoff && n != 1;
                let wrong_refs = !cutoff && final_refs != 0;
                let wrong_batch = logs.iter().flatten().any(|batch| *batch != BATCH);

                for (name, bad, counter) in [
                    ("missing_hb", missing_hb, &totals.missing_hb),
                    ("repeated", repeated, &totals.repeated),
                    ("wrong_count", wrong_count, &totals.wrong_count),
                    ("wrong_refs", wrong_refs, &totals.wrong_refs),
                    ("wrong_batch", wrong_batch, &totals.wrong_batch),
                ] {
                    if bad && counter.fetch_add(1, Relaxed) == 0 {
                        eprintln!(
                            "{name}: forced={forced:?} left=({}, {:?}, {:?}) right=({}, {:?}, {:?}) retire={reclaimer:?} final_refs={final_refs}",
                            left.previous_slot, left.previous_refs, left.returned,
                            right.previous_slot, right.previous_refs, right.returned,
                        );
                    }
                }
            });
        }
    }
    let complete = stats.complete.load(Relaxed);
    let cutoff = stats.cutoff.each_ref().map(|n| n.load(Relaxed));
    let bad = [
        stats.missing_hb.load(Relaxed), stats.repeated.load(Relaxed),
        stats.wrong_count.load(Relaxed), stats.wrong_refs.load(Relaxed),
        stats.wrong_batch.load(Relaxed),
    ];
    eprintln!("complete={complete} cutoff_by_slot_and_prior_attachment={cutoff:?} bad_hb_repeat_count_refs_batch={bad:?}");
    assert_eq!(bad, [0; 5], "P1-8F7A property violated after exploring all 16 failure-prefix settings");
}
