use loom::sync::atomic::Ordering::{AcqRel, Acquire, Relaxed, SeqCst};
use loom::sync::atomic::AtomicU64;
use loom::sync::Arc;
use loom::thread;

const ACTIVE: u64 = 1;
const ATTACHMENT: [u64; 2] = [2, 3];
const BATCH: [char; 3] = ['X', 'Y', 'Z'];
const ALL_READERS: u8 = 0b11;

struct State {
    slots: [AtomicU64; 2],
    refs: AtomicU64,
}

#[derive(Clone, Copy)]
struct RefStep {
    old: u64,
    delta: u64,
    exchanges_before: u8,
    returned: Option<[char; 3]>,
}

struct LeaveLog {
    prev: u64,
    decrement: Option<RefStep>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum SlotOutcome {
    Unvisited,
    Detached,
    Attached,
    Cutoff,
}

struct RetireLog {
    slots: [SlotOutcome; 2],
    adjust: Option<RefStep>,
}

fn leave(state: &State, reader: usize) -> LeaveLog {
    let prev = state.slots[reader].swap(0, SeqCst);
    let decrement = (prev == ATTACHMENT[reader]).then(|| {
        let old = state.refs.fetch_sub(1, AcqRel);
        RefStep {
            old,
            delta: 0u64.wrapping_sub(1),
            exchanges_before: 1 << reader,
            returned: (old == 1).then_some(BATCH),
        }
    });
    LeaveLog { prev, decrement }
}

fn reserve(slot: &AtomicU64, attachment: u64, bound: usize, forced_prefix: usize) -> SlotOutcome {
    let mut prev = slot.load(Acquire);
    for attempt in 0..bound {
        if prev == 0 {
            return SlotOutcome::Detached;
        }
        let result = if attempt < forced_prefix {
            // Equal value is spurious failure. A different value is a mismatch.
            Err(slot.load(Acquire))
        } else {
            slot.compare_exchange(prev, attachment, AcqRel, Acquire)
        };
        match result {
            Ok(_) => return SlotOutcome::Attached,
            Err(observed) => prev = observed,
        }
    }
    SlotOutcome::Cutoff
}

fn retire(state: &State, bound: usize, forced_prefixes: [usize; 2]) -> RetireLog {
    let mut slots = [SlotOutcome::Unvisited; 2];
    let mut count = 0u64;
    let mut exchanges_before = 0u8;
    for reader in 0..slots.len() {
        slots[reader] = reserve(
            &state.slots[reader],
            ATTACHMENT[reader],
            bound,
            forced_prefixes[reader],
        );
        match slots[reader] {
            SlotOutcome::Detached => exchanges_before |= 1 << reader,
            SlotOutcome::Attached => count += 1,
            SlotOutcome::Cutoff => return RetireLog { slots, adjust: None },
            SlotOutcome::Unvisited => unreachable!(),
        }
    }
    let old = state.refs.fetch_add(count, AcqRel);
    let adjust = Some(RefStep {
        old,
        delta: count,
        exchanges_before,
        returned: (old == 0u64.wrapping_sub(count)).then_some(BATCH),
    });
    RetireLog { slots, adjust }
}

fn check_logs(readers: [LeaveLog; 2], retire: RetireLog, state: &State) {
    for (i, log) in readers.iter().enumerate() {
        assert!(log.prev == ACTIVE || log.prev == ATTACHMENT[i]);
        assert_eq!(log.decrement.is_some(), retire.slots[i] == SlotOutcome::Attached);
    }

    let completed = !retire.slots.contains(&SlotOutcome::Cutoff);
    assert_eq!(completed, retire.adjust.is_some());
    let mut steps = [readers[0].decrement, readers[1].decrement, retire.adjust];
    let mut value = 0u64;
    let mut returned = 0;
    let mut exchanges_before = 0u8;
    while steps.iter().any(Option::is_some) {
        // Each RMW reads the immediately preceding modification. Along any
        // valid trace its pre-value is unique while steps remain.
        let mut matches = steps
            .iter()
            .enumerate()
            .filter(|(_, step)| step.as_ref().is_some_and(|step| step.old == value));
        let (index, _) = matches.next().expect("missing successor in refs modification order");
        assert!(matches.next().is_none(), "ambiguous refs modification order");
        let step = steps[index].take().unwrap();
        value = value.wrapping_add(step.delta);
        // Each adjacent AcqRel RMW carries the exchanges of its predecessor.
        exchanges_before |= step.exchanges_before;
        if let Some(batch) = step.returned {
            assert_eq!(batch, BATCH);
            assert_eq!(exchanges_before, ALL_READERS, "exchange missing HB to RETURN");
            returned += 1;
        }
    }
    assert!(returned <= 1, "duplicate RETURN");
    if completed {
        assert_eq!(returned, 1, "missing RETURN");
        assert_eq!(state.refs.load(Relaxed), 0, "nonzero final refs");
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3);
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    for first in 0..=bound {
        for second in 0..=bound {
            builder.check(move || {
                let state = Arc::new(State {
                    slots: [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)],
                    refs: AtomicU64::new(0),
                });
                let left_state = Arc::clone(&state);
                let right_state = Arc::clone(&state);
                let reclaimer_state = Arc::clone(&state);
                let left = thread::spawn(move || leave(&left_state, 0));
                let right = thread::spawn(move || leave(&right_state, 1));
                let reclaimer = thread::spawn(move || retire(&reclaimer_state, bound, [first, second]));
                let readers = [left.join().unwrap(), right.join().unwrap()];
                let retire = reclaimer.join().unwrap();
                check_logs(readers, retire, &state);
            });
        }
    }
    println!("Completed Loom Builder::check for all 16 forced-spurious prefix pairs");
}
