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
    Attached { attempts: usize },
    Cutoff { last_observed: u64 },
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
            Ok(_) => return Scan::Attached { attempts: attempt + 1 },
            Err(observed) => prev = observed,
        }
    }
    // Even observing zero on the final failed CAS exhausts the budget.
    Scan::Cutoff { last_observed: prev }
}

#[derive(Debug)]
struct Retirement {
    scans: [Option<Scan>; READERS],
    adjustment: Option<Update>,
}

fn retire(state: &State, bound: usize, fail_prefixes: [usize; READERS]) -> Retirement {
    let mut scans = [None; READERS];
    let mut count = 0_u64;
    let mut observed_exchanges = 0;
    for i in 0..READERS {
        let outcome = scan(&state.slots[i], attachment(i), bound, fail_prefixes[i]);
        scans[i] = Some(outcome);
        match outcome {
            Scan::Empty => observed_exchanges |= 1 << i,
            Scan::Attached { .. } => count += 1,
            Scan::Cutoff { .. } => return Retirement { scans, adjustment: None },
        }
    }

    let added = count.saturating_sub(1);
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

#[derive(Debug, Default, PartialEq, Eq)]
struct RefChecks {
    final_value: u64,
    returns: usize,
    missing_exchange: bool,
    invalid_batch: bool,
}

fn replay(updates: &[Option<Update>; 3], order: [usize; 3]) -> Option<RefChecks> {
    let mut checks = RefChecks::default();
    let mut exchanges = 0;
    for i in order {
        let Some(step) = updates[i] else { continue };
        if step.before != checks.final_value {
            return None;
        }
        checks.final_value = step.after;
        exchanges |= step.incoming_exchanges;
        if let Some(tokens) = step.returned {
            checks.returns += 1;
            checks.missing_exchange |= exchanges != ALL_EXCHANGES;
            checks.invalid_batch |= tokens != BATCH;
        }
    }
    Some(checks)
}

#[derive(Debug, Default)]
struct Totals {
    completed: usize,
    cutoff_end_postconditions_undetermined: usize,
    success_on_last_attempt: usize,
    final_failure_observing_zero: usize,
    final_failure_observing_active: usize,
    missing_exchange: usize,
    duplicate_return: usize,
    missing_return: usize,
    nonzero_final_refs: usize,
    invalid_batch: usize,
    violating: usize,
}

std::thread_local! {
    static TOTALS: Cell<Totals> = Cell::new(Totals::default());
}

fn observe(state: &State, leaves: [Option<Update>; READERS], retirement: Retirement, bound: usize) {
    let updates = [leaves[0], leaves[1], retirement.adjustment];
    let possible_orders = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
    let mut candidates = possible_orders.into_iter().filter_map(|order| replay(&updates, order));
    let checks = candidates.next().expect("no consistent refs modification order");
    assert!(candidates.all(|candidate| candidate == checks), "ambiguous property verdict");

    let cutoff = retirement.scans.iter().any(|scan| matches!(scan, Some(Scan::Cutoff { .. })));
    assert_eq!(cutoff, retirement.adjustment.is_none());
    let missing_return = !cutoff && checks.returns == 0;
    let nonzero_refs = if cutoff {
        false
    } else {
        let final_refs = state.refs.load(Relaxed);
        assert_eq!(final_refs, checks.final_value, "inconsistent final refs");
        final_refs != 0
    };
    let duplicate_return = checks.returns > 1;
    let violation = checks.missing_exchange || checks.invalid_batch || duplicate_return
        || missing_return || nonzero_refs;

    TOTALS.with(|cell| {
        let mut totals = cell.take();
        if cutoff {
            totals.cutoff_end_postconditions_undetermined += 1;
        } else {
            totals.completed += 1;
        }
        for scan in retirement.scans.iter().flatten() {
            match *scan {
                Scan::Attached { attempts } if attempts == bound => totals.success_on_last_attempt += 1,
                Scan::Cutoff { last_observed: 0 } => totals.final_failure_observing_zero += 1,
                Scan::Cutoff { last_observed: ACTIVE } => totals.final_failure_observing_active += 1,
                _ => {}
            }
        }
        if checks.missing_exchange && totals.missing_exchange == 0 {
            println!("First missing-HB witness: {leaves:?}, {retirement:?}, {checks:?}");
        }
        if missing_return && totals.missing_return == 0 {
            println!("First missing-RETURN witness: {leaves:?}, {retirement:?}, {checks:?}");
        }
        totals.missing_exchange += usize::from(checks.missing_exchange);
        totals.duplicate_return += usize::from(duplicate_return);
        totals.missing_return += usize::from(missing_return);
        totals.nonzero_final_refs += usize::from(nonzero_refs);
        totals.invalid_batch += usize::from(checks.invalid_batch);
        totals.violating += usize::from(violation);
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
                observe(&state, leaves, retirement, bound);
            });
        }
    }

    TOTALS.with(|cell| {
        let totals = cell.take();
        println!("Loom visits and boundary observations: {totals:?}");
        assert_eq!(totals.violating, 0, "P1-8F7A property violations");
    });
}
