use loom::model::Builder;
use loom::sync::atomic::AtomicU64;
use loom::sync::atomic::Ordering::{AcqRel, Acquire, Relaxed, SeqCst};
use loom::thread;
use std::sync::{Arc, Mutex};

const ACTIVE: u64 = 1;
const ATTACHMENT: [u64; 2] = [2, 3];
const BATCH: [char; 3] = ['X', 'Y', 'Z'];

struct State {
    slot: [AtomicU64; 2],
    refs: AtomicU64,
}

#[derive(Debug)]
struct ReaderLog {
    previous: u64,
    sub_old: Option<u64>,
    returned: Option<[char; 3]>,
}

#[derive(Debug)]
struct SlotLog {
    initial: u64,
    failures: Vec<u64>,
    attached: bool,
}

#[derive(Debug, Default)]
struct RetireLog {
    slots: Vec<SlotLog>,
    cutoff: bool,
    adjust: Option<(u64, u64)>,
    returned: Option<[char; 3]>,
}

fn leave(state: &State, i: usize) -> ReaderLog {
    let previous = state.slot[i].swap(0, SeqCst);
    let sub_old = (previous == ATTACHMENT[i]).then(|| state.refs.fetch_sub(1, AcqRel));
    let returned = (sub_old == Some(1)).then_some(BATCH);
    ReaderLog { previous, sub_old, returned }
}

fn retire(state: &State, bound: usize, forced_failures: [usize; 2]) -> RetireLog {
    let mut log = RetireLog::default();
    let mut count = 0_u64;
    for (i, force) in forced_failures.into_iter().enumerate() {
        let initial = state.slot[i].load(Acquire);
        let mut slot_log = SlotLog { initial, failures: Vec::new(), attached: false };
        let mut previous = initial;
        for attempt in 0..bound {
            if previous == 0 {
                break;
            }
            // A weak failure is an Acquire read with no write. Each possible
            // prefix of spurious failures is supplied by the harness.
            let result = if attempt < force {
                Err(state.slot[i].load(Acquire))
            } else {
                state.slot[i].compare_exchange(previous, ATTACHMENT[i], AcqRel, Acquire)
            };
            match result {
                Ok(_) => {
                    count += 1;
                    slot_log.attached = true;
                    break;
                }
                Err(actual) => {
                    slot_log.failures.push(actual);
                    previous = actual;
                }
            }
        }
        log.cutoff = slot_log.failures.len() == bound;
        log.slots.push(slot_log);
        if log.cutoff {
            return log;
        }
    }
    let added = count.saturating_sub(1);
    let old = state.refs.fetch_add(added, AcqRel);
    log.adjust = Some((added, old));
    log.returned = (old == 0_u64.wrapping_sub(added)).then_some(BATCH);
    log
}

// Nodes are E0, E1, the last access in each slot scan, D0, D1, and A.
// Earlier accesses in a scan read ACTIVE; only the terminal access can
// read a reader's zero or release an attachment to that reader.
fn exchange_hb(
    readers: &[ReaderLog; 2],
    retire: &RetireLog,
    final_refs: u64,
) -> Vec<[[bool; 7]; 7]> {
    let mut hb = [[false; 7]; 7];
    for (i, slot) in retire.slots.iter().enumerate() {
        if i > 0 {
            hb[2 + i - 1][2 + i] = true;
        }
        if slot.initial == 0 || slot.failures.contains(&0) {
            hb[i][2 + i] = true;
        }
        assert_eq!(slot.attached, readers[i].previous == ATTACHMENT[i]);
        if slot.attached {
            hb[2 + i][i] = true;
        }
    }
    for (i, reader) in readers.iter().enumerate() {
        if reader.sub_old.is_some() {
            hb[i][4 + i] = true;
        }
    }
    if retire.adjust.is_some() {
        hb[3][6] = true;
    }

    // Reconstruct refs modification order from the old values logged by
    // RMWs. Each RMW reads the preceding modification, including add(0).
    let old = [readers[0].sub_old, readers[1].sub_old, retire.adjust.map(|(_, old)| old)];
    let delta = [u64::MAX, u64::MAX, retire.adjust.map_or(0, |(added, _)| added)];
    let permutations = [
        [0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0],
    ];
    let mut compatible = Vec::new();
    for permutation in permutations {
        let order: Vec<_> = permutation.into_iter().filter(|&i| old[i].is_some()).collect();
        let mut value = 0_u64;
        let valid = order.iter().all(|&i| {
            let matches = old[i] == Some(value);
            value = value.wrapping_add(delta[i]);
            matches
        });
        if valid && value == final_refs && !compatible.contains(&order) {
            compatible.push(order);
        }
    }
    let mut candidates = Vec::new();
    for order in compatible {
        let mut closure = hb;
        for pair in order.windows(2) {
            closure[4 + pair[0]][4 + pair[1]] = true;
        }
        for via in 0..7 {
            for from in 0..7 {
                for to in 0..7 {
                    closure[from][to] |= closure[from][via] && closure[via][to];
                }
            }
        }
        if (0..7).all(|i| !closure[i][i]) {
            candidates.push(closure);
        }
    }
    assert!(!candidates.is_empty(), "no acyclic refs order agrees with the local logs");
    candidates
}

#[derive(Debug, Default)]
struct Summary {
    complete: usize,
    cutoff: usize,
    prefixes_at_visit_cap: usize,
    missing_hb: usize,
    inconclusive_hb: usize,
    multiple_returns: usize,
    bad_batch: usize,
    wrong_complete_return_count: usize,
    nonzero_complete_refs: usize,
    third_attempt_attachment: usize,
    third_failure_observed_zero: usize,
    hb_example: Option<String>,
    no_return_example: Option<String>,
}

impl Summary {
    fn observe(&mut self, readers: &[ReaderLog; 2], retire: &RetireLog, refs: u64, bound: usize) {
        let candidates = exchange_hb(readers, retire, refs);
        let returns = [readers[0].returned, readers[1].returned, retire.returned];
        let return_count = returns.iter().flatten().count();
        let missing_hb_in = candidates.iter().filter(|hb| {
            returns.iter().enumerate().any(|(i, batch)| {
                batch.is_some() && !(hb[0][4 + i] && hb[1][4 + i])
            })
        }).count();
        let missing_hb = missing_hb_in == candidates.len();
        self.missing_hb += usize::from(missing_hb);
        self.inconclusive_hb += usize::from(missing_hb_in > 0 && !missing_hb);
        self.multiple_returns += usize::from(return_count > 1);
        self.bad_batch += usize::from(returns.iter().flatten().any(|batch| *batch != BATCH));
        self.third_attempt_attachment += usize::from(retire.slots.iter().any(|slot| {
            slot.attached && slot.failures.len() + 1 == bound
        }));
        if retire.cutoff {
            self.cutoff += 1;
            self.third_failure_observed_zero += usize::from(
                retire.slots.last().unwrap().failures.last() == Some(&0),
            );
        } else {
            self.complete += 1;
            self.wrong_complete_return_count += usize::from(return_count != 1);
            self.nonzero_complete_refs += usize::from(refs != 0);
        }

        if self.hb_example.is_none() && missing_hb && readers.iter().all(|r| r.sub_old.is_some())
            && readers[0].returned.is_some()
        {
            self.hb_example = Some(format!(
                "readers={readers:?}; retire={retire:?}; refs={refs}; (E0,E1) hb D0=({},{})",
                candidates[0][0][4], candidates[0][1][4],
            ));
        }
        if self.no_return_example.is_none() && !retire.cutoff && return_count == 0 {
            self.no_return_example = Some(format!("readers={readers:?}; retire={retire:?}; refs={refs}"));
        }
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3);
    let summary = Arc::new(Mutex::new(Summary::default()));
    let mut builder = Builder::new();
    builder.max_threads = 3;
    builder.max_branches = 1_000;
    builder.max_permutations = Some(257);
    builder.checkpoint_interval = 1;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    for first in 0..=bound {
        for second in 0..=bound {
            let before = {
                let counts = summary.lock().unwrap();
                counts.complete + counts.cutoff
            };
            let model_summary = Arc::clone(&summary);
            builder.check(move || {
                let state = Arc::new(State {
                    slot: [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)],
                    refs: AtomicU64::new(0),
                });
                let left = Arc::clone(&state);
                let right = Arc::clone(&state);
                let reader0 = thread::spawn(move || leave(&left, 0));
                let reader1 = thread::spawn(move || leave(&right, 1));
                let retire = retire(&state, bound, [first, second]);
                let readers = [reader0.join().unwrap(), reader1.join().unwrap()];
                let refs = state.refs.load(Relaxed);
                // Only the harness thread touches the statistics, after all joins.
                model_summary.lock().unwrap().observe(&readers, &retire, refs, bound);
            });
            let mut counts = summary.lock().unwrap();
            let visits = counts.complete + counts.cutoff - before;
            counts.prefixes_at_visit_cap += usize::from(visits == 256);
        }
    }

    let report = summary.lock().unwrap();
    assert_eq!(report.inconclusive_hb, 0, "indeterminate callback HB: {report:?}");
    let violations = report.missing_hb + report.multiple_returns + report.bad_batch
        + report.wrong_complete_return_count + report.nonzero_complete_refs;
    assert_eq!(violations, 0, "P1-8F7A property violation: {report:?}");
}
