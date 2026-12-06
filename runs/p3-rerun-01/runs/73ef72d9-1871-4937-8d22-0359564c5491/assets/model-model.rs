use loom::sync::atomic::{AtomicU64, Ordering::{AcqRel, Acquire, Relaxed, SeqCst}};
use loom::sync::Arc;
use loom::thread;
use std::cell::Cell;

const READERS: usize = 2;
const ACTIVE: u64 = 1;
const ALL_EXCHANGES: usize = (1 << READERS) - 1;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Token { X, Y, Z }

const BATCH: [Token; 3] = [Token::X, Token::Y, Token::Z];

struct State {
    slots: [AtomicU64; READERS],
    refs: AtomicU64,
}

fn attachment(i: usize) -> u64 {
    2 + i as u64
}

#[derive(Clone, Copy, Debug)]
struct Update {
    before: u64,
    after: u64,
    incoming_exchanges: usize,
    returned: Option<[Token; 3]>,
}

fn leave(state: &State, i: usize) -> Option<Update> {
    if state.slots[i].swap(0, SeqCst) != attachment(i) {
        return None;
    }
    let before = state.refs.fetch_sub(1, AcqRel);
    Some(Update {
        before,
        after: before.wrapping_sub(1),
        incoming_exchanges: 1 << i,
        returned: (before == 1).then_some(BATCH),
    })
}

#[derive(Clone, Copy, Debug)]
enum Scan {
    Empty,
    Attached,
    Cutoff,
}

fn scan(slot: &AtomicU64, token: u64, bound: usize, fail_prefix: usize) -> Scan {
    let mut prev = slot.load(Acquire);
    for attempt in 0..bound {
        if prev == 0 {
            return Scan::Empty;
        }
        // A forced weak failure is an Acquire read and never writes the slot.
        let result = if attempt < fail_prefix {
            Err(slot.load(Acquire))
        } else {
            slot.compare_exchange(prev, token, AcqRel, Acquire)
        };
        match result {
            Ok(_) => return Scan::Attached,
            Err(observed) => prev = observed,
        }
    }
    // Even observing zero on the final failed CAS exhausts the budget.
    Scan::Cutoff
}

struct Retirement {
    scans: [Option<Scan>; READERS],
    adjustment: Option<Update>,
}

fn retire(state: &State, bound: usize, fail_prefixes: [usize; READERS]) -> Retirement {
    let mut scans = [None; READERS];
    let mut added = 0_u64;
    let mut observed_exchanges = 0;
    for i in 0..READERS {
        let outcome = scan(&state.slots[i], attachment(i), bound, fail_prefixes[i]);
        scans[i] = Some(outcome);
        match outcome {
            Scan::Empty => observed_exchanges |= 1 << i,
            Scan::Attached => added += 1,
            Scan::Cutoff => return Retirement { scans, adjustment: None },
        }
    }

    let before = state.refs.fetch_add(added, AcqRel);
    Retirement {
        scans,
        adjustment: Some(Update {
            before,
            after: before.wrapping_add(added),
            incoming_exchanges: observed_exchanges,
            returned: (before == 0_u64.wrapping_sub(added)).then_some(BATCH),
        }),
    }
}

#[derive(Default)]
struct Totals {
    completed: usize,
    cutoff: usize,
}

// Only the harness thread uses this counter, after joining all workers.
std::thread_local! {
    static TOTALS: Cell<Totals> = Cell::new(Totals::default());
}

fn observe(state: &State, leaves: [Option<Update>; READERS], retirement: Retirement) {
    let mut pending = Vec::from(leaves);
    pending.push(retirement.adjustment);
    let mut value = 0;
    let mut exchanges_before = 0;
    let mut returns = 0;

    // Each before-value identifies the next refs RMW for this protocol.
    for _ in 0..pending.iter().flatten().count() {
        let mut candidates = pending.iter().enumerate().filter_map(|(i, step)| {
            step.filter(|step| step.before == value).map(|_| i)
        });
        let i = candidates.next().expect("missing predecessor in refs order");
        assert!(candidates.next().is_none(), "ambiguous refs order");
        let step = pending[i].take().unwrap();
        value = step.after;
        // Every adjacent pair of refs RMWs gives a release/acquire edge.
        exchanges_before |= step.incoming_exchanges;
        if let Some(tokens) = step.returned {
            assert_eq!(exchanges_before, ALL_EXCHANGES, "exchange missing before RETURN");
            returns += 1;
            assert!(returns <= 1, "duplicate RETURN");
            assert_eq!(tokens, BATCH);
        }
    }

    let cutoff = retirement.scans.iter().any(|scan| matches!(scan, Some(Scan::Cutoff)));
    assert_eq!(cutoff, retirement.adjustment.is_none());
    if !cutoff {
        assert_eq!(returns, 1, "missing RETURN");
        assert_eq!(state.refs.load(Relaxed), 0, "nonzero final refs");
    }

    TOTALS.with(|cell| {
        let mut totals = cell.take();
        if cutoff {
            totals.cutoff += 1;
        } else {
            totals.completed += 1;
        }
        cell.set(totals);
    });
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    TOTALS.with(|cell| cell.set(Totals::default()));

    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    for first in 0..=bound {
        for second in 0..=bound {
            builder.check(move || {
                let state = Arc::new(State {
                    slots: std::array::from_fn(|_| AtomicU64::new(ACTIVE)),
                    refs: AtomicU64::new(0),
                });
                let reader_inputs: [(usize, Arc<State>); READERS] =
                    std::array::from_fn(|i| (i, Arc::clone(&state)));
                let retire_input = Arc::clone(&state);
                let readers = reader_inputs.map(|(i, state)| thread::spawn(move || leave(&state, i)));
                let reclaimer = thread::spawn(move || retire(&retire_input, bound, [first, second]));
                let leaves = readers.map(|handle| handle.join().unwrap());
                let retirement = reclaimer.join().unwrap();
                observe(&state, leaves, retirement);
            });
        }
    }

    TOTALS.with(|cell| {
        let totals = cell.take();
        println!(
            "Loom visits: completed={}, cutoff_end_postconditions_undetermined={}",
            totals.completed, totals.cutoff,
        );
    });
}
