use loom::sync::atomic::{
    AtomicU64,
    Ordering::{AcqRel, Acquire, Relaxed, SeqCst},
};
use loom::{sync::Arc, thread};

const ACTIVE: u64 = 1;
const ATTACHMENT: [u64; 2] = [2, 3];
const BATCH: [&str; 3] = ["X", "Y", "Z"];

struct State {
    slots: [AtomicU64; 2],
    refs: AtomicU64,
}

#[derive(Debug)]
struct Leave {
    exchange_old: u64,
    decrement_old: Option<u64>,
    returned: Option<[&'static str; 3]>,
}

#[derive(Debug, Default)]
struct Probe {
    initial_load: Option<u64>,
    attempts: [Option<Result<u64, u64>>; 3],
}

#[derive(Debug, Default)]
struct Retire {
    probes: [Probe; 2],
    count: u64,
    cutoff_slot: Option<usize>,
    adjust_old: Option<u64>,
    returned: Option<[&'static str; 3]>,
}

fn leave(state: &State, i: usize) -> Leave {
    let exchange_old = state.slots[i].swap(0, SeqCst);
    let decrement_old = (exchange_old == ATTACHMENT[i])
        .then(|| state.refs.fetch_sub(1, AcqRel));
    Leave {
        exchange_old,
        decrement_old,
        returned: (decrement_old == Some(1)).then_some(BATCH),
    }
}

fn retire(state: &State, bound: usize, force_failure: usize) -> Retire {
    let mut result = Retire::default();
    for i in 0..state.slots.len() {
        let slot = &state.slots[i];
        let mut prev = slot.load(Acquire);
        result.probes[i].initial_load = Some(prev);
        for attempt in 0..bound {
            if prev == 0 {
                break;
            }
            let failure_bit = 1 << (i * bound + attempt);
            let outcome = if force_failure & failure_bit != 0 {
                Err(slot.load(Acquire))
            } else {
                slot.compare_exchange_weak(prev, ATTACHMENT[i], AcqRel, Acquire)
            };
            result.probes[i].attempts[attempt] = Some(outcome);
            match outcome {
                Ok(_) => {
                    result.count += 1;
                    break;
                }
                Err(observed) => {
                    prev = observed;
                    if attempt + 1 == bound {
                        result.cutoff_slot = Some(i);
                        return result;
                    }
                }
            }
        }
    }

    let added = result.count.saturating_sub(1);
    let old = state.refs.fetch_add(added, AcqRel);
    result.adjust_old = Some(old);
    if old == 0u64.wrapping_sub(added) {
        result.returned = Some(BATCH);
    }
    result
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3, "case requires three attempts per slot");

    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 256;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    for force_failure in 0..(1 << (2 * bound)) {
        builder.check(move || {
            let state = Arc::new(State {
                slots: [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)],
                refs: AtomicU64::new(0),
            });
            let retiring_state = Arc::clone(&state);
            let first_state = Arc::clone(&state);
            let second_state = Arc::clone(&state);
            let reclaimer = thread::spawn(move || retire(&retiring_state, bound, force_failure));
            let first = thread::spawn(move || leave(&first_state, 0));
            let second = thread::spawn(move || leave(&second_state, 1));

            let retiring = reclaimer.join().unwrap();
            let first = first.join().unwrap();
            let second = second.join().unwrap();
            let refs = state.refs.load(Relaxed);

            let returns = [retiring.returned, first.returned, second.returned];
            let return_count = returns.iter().flatten().count();
            let batches_ok = returns.iter().flatten().all(|batch| *batch == BATCH);

            // A RETURN by a reader needs adjust(+1) before both decrements.
            // A reclaimer RETURN with any attachment has a later decrement.
            // Neither RETURN has an HB path from the other attached exchange.
            // A reclaimer RETURN with no attachments acquired both zero writes.
            let return_hb_ok = first.returned.is_none()
                && second.returned.is_none()
                && (retiring.returned.is_none() || retiring.count == 0);
            let terminal_ok = retiring.cutoff_slot.is_some()
                || (return_count == 1 && refs == 0 && batches_ok);

            assert!(
                return_hb_ok && return_count <= 1 && terminal_ok,
                "P1-8F7A property violation: hb_ok={return_hb_ok}, terminal_ok={terminal_ok}, \
                 returns={return_count}, refs={refs}, force_failure={force_failure:#x}, \
                 retire={retiring:?}, reader0=({}, {:?}, {:?}), reader1=({}, {:?}, {:?})",
                first.exchange_old, first.decrement_old, first.returned,
                second.exchange_old, second.decrement_old, second.returned,
            );
        });
    }
}