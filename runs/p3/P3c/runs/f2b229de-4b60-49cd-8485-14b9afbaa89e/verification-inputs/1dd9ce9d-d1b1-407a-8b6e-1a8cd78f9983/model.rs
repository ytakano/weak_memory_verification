use loom::sync::atomic::{
    AtomicU64, Ordering::{AcqRel, Acquire, Relaxed, SeqCst},
};
use loom::sync::Arc;
use loom::thread;
use std::sync::atomic::AtomicUsize;

const ACTIVE: u64 = 1;
const ATTACHMENT: [u64; 2] = [2, 3];
const TOKENS: [char; 3] = ['X', 'Y', 'Z'];

struct Batch {
    slots: [AtomicU64; 2],
    refs: AtomicU64,
}

struct Leave {
    previous: u64,
    old_refs: Option<u64>,
    returned: Option<[char; 3]>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Scan {
    Unvisited,
    Detached,
    Attached,
    Cutoff,
}

struct Retire {
    scans: [Scan; 2],
    old_refs: Option<u64>,
    returned: Option<[char; 3]>,
}

fn leave(batch: &Batch, reader: usize) -> Leave {
    let previous = batch.slots[reader].swap(0, SeqCst);
    let old_refs = (previous == ATTACHMENT[reader])
        .then(|| batch.refs.fetch_sub(1, AcqRel));
    let returned = (old_refs == Some(1)).then_some(TOKENS);
    Leave { previous, old_refs, returned }
}

fn scan(slot: &AtomicU64, token: u64, bound: usize, fail_prefix: usize) -> Scan {
    let mut previous = slot.load(Acquire);
    for attempt in 0..bound {
        if previous == 0 {
            return Scan::Detached;
        }
        let result = if attempt < fail_prefix {
            // Failure is an Acquire read with no write. Equality is spurious.
            Err(slot.load(Acquire))
        } else {
            slot.compare_exchange(previous, token, AcqRel, Acquire)
        };
        match result {
            Ok(_) => return Scan::Attached,
            Err(observed) => previous = observed,
        }
    }
    Scan::Cutoff
}

fn retire(batch: &Batch, bound: usize, fail_prefix: [usize; 2]) -> Retire {
    let mut scans = [Scan::Unvisited; 2];
    let mut added = 0_u64;
    for i in 0..2 {
        scans[i] = scan(&batch.slots[i], ATTACHMENT[i], bound, fail_prefix[i]);
        match scans[i] {
            Scan::Attached => added += 1,
            Scan::Detached => {},
            Scan::Cutoff => return Retire { scans, old_refs: None, returned: None },
            Scan::Unvisited => unreachable!(),
        }
    }
    let old = batch.refs.fetch_add(added, AcqRel);
    let returned = (old == 0_u64.wrapping_sub(added)).then_some(TOKENS);
    Retire { scans, old_refs: Some(old), returned }
}

#[derive(Clone, Copy)]
struct Update {
    old: u64,
    delta: u64,
    exchange_hb: [bool; 2],
    returned: bool,
}

fn check_returns(leaves: [Leave; 2], retired: Retire, batch: &Batch) -> bool {
    let mut updates = [None; 3];
    for i in 0..2 {
        let log = &leaves[i];
        assert!([ACTIVE, ATTACHMENT[i]].contains(&log.previous));
        assert_eq!(log.previous == ATTACHMENT[i], retired.scans[i] == Scan::Attached);
        let mut exchange_hb = [false; 2];
        exchange_hb[i] = true;
        updates[i] = log.old_refs.map(|old| Update {
            old, delta: u64::MAX, exchange_hb, returned: log.returned.is_some(),
        });
    }
    let attached = retired.scans.iter().filter(|&&s| s == Scan::Attached).count();
    updates[2] = retired.old_refs.map(|old| Update {
        old,
        delta: attached as u64,
        exchange_hb: retired.scans.map(|s| s == Scan::Detached),
        returned: retired.returned.is_some(),
    });

    // rf of each RMW comes from its immediate coherence predecessor.
    // Its Acquire half imports the preceding RMW's Release history.
    let mut found = false;
    for order in [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]] {
        let mut value = 0_u64;
        let mut exchange_hb = [false; 2];
        let mut compatible = true;
        let mut return_hb = true;
        for i in order {
            if let Some(update) = updates[i] {
                if update.old != value {
                    compatible = false;
                    break;
                }
                value = value.wrapping_add(update.delta);
                for j in 0..2 {
                    exchange_hb[j] |= update.exchange_hb[j];
                }
                if update.returned {
                    return_hb &= exchange_hb == [true; 2];
                }
            }
        }
        if compatible {
            found = true;
            assert!(return_hb, "an exchange lacks happens-before at RETURN");
        }
    }
    assert!(found, "no refs coherence order fits the logged RMW reads");

    let returns = [leaves[0].returned, leaves[1].returned, retired.returned];
    let count = returns.iter().flatten().count();
    assert!(count <= 1, "multiple RETURN records");
    let cutoff = retired.scans.contains(&Scan::Cutoff);
    if !cutoff {
        assert_eq!(count, 1);
        assert_eq!(batch.refs.load(Relaxed), 0);
        assert_eq!(returns.into_iter().flatten().next(), Some(TOKENS));
    }
    cutoff
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3, "attempt bound for P1-5L1X");
    let checked = std::sync::Arc::new(AtomicUsize::new(0));
    let cutoffs = std::sync::Arc::new(AtomicUsize::new(0));
    for first in 0..=bound {
        for second in 0..=bound {
            let mut builder = loom::model::Builder::new();
            builder.max_threads = 4;
            builder.max_branches = 1000;
            builder.max_permutations = None;
            builder.max_duration = None;
            builder.preemption_bound = None;
            builder.checkpoint_file = None;
            builder.expect_explicit_explore = false;
            let checked = std::sync::Arc::clone(&checked);
            let cutoffs = std::sync::Arc::clone(&cutoffs);
            builder.check(move || {
                let batch = Arc::new(Batch {
                    slots: [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)],
                    refs: AtomicU64::new(0),
                });
                let first_reader = Arc::clone(&batch);
                let second_reader = Arc::clone(&batch);
                let reclaimer = Arc::clone(&batch);
                let first_leave = thread::spawn(move || leave(&first_reader, 0));
                let second_leave = thread::spawn(move || leave(&second_reader, 1));
                let retire = thread::spawn(move || retire(&reclaimer, bound, [first, second]));
                let leaves = [first_leave.join().unwrap(), second_leave.join().unwrap()];
                let retired = retire.join().unwrap();
                if check_returns(leaves, retired, &batch) {
                    cutoffs.fetch_add(1, Relaxed);
                }
                checked.fetch_add(1, Relaxed);
            });
        }
    }
    let total = checked.load(Relaxed);
    let cutoff = cutoffs.load(Relaxed);
    println!(
        "P1-5L1X permutations={} normal={} cutoff_terminal_unjudged={} spurious_prefix_configurations=16",
        total, total - cutoff, cutoff,
    );
}
