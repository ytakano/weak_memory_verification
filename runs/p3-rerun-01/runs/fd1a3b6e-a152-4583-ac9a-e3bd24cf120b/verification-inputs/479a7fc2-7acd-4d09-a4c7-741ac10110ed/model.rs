#![cfg_attr(miri, no_main)]

use std::ffi::c_void;
use std::ptr;
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering::{Acquire, AcqRel, Relaxed, SeqCst}};

const READERS: usize = 2;
const WORKERS: usize = READERS + 1;
const RECLAIMER: usize = READERS;
const ACTIVE: u32 = 1;
const BATCH: u8 = 0b111; // X, Y, Z, simultaneously returned.
const BOUND: usize = {
    let digits = match option_env!("WMV_BOUND") {
        Some(value) => value.as_bytes(),
        None => panic!("WMV_BOUND is required"),
    };
    let mut value = 0usize;
    let mut i = 0;
    while i < digits.len() {
        assert!(digits[i] >= b'0' && digits[i] <= b'9');
        value = value * 10 + (digits[i] - b'0') as usize;
        i += 1;
    }
    assert!(value > 0);
    value
};

// The relaxed selector is only a finite choice source. It has no role in
// the slot/refs protocol and is never used by the property observer.
const CHOICES: usize = (BOUND + 1).pow(READERS as u32);

struct State {
    choice: AtomicU32,
    slots: [AtomicU32; READERS],
    refs: AtomicU64,
}

fn attachment(i: usize) -> u32 { 2 + i as u32 }

#[derive(Clone, Copy)]
enum SlotEvent {
    Unvisited,
    Zero,
    Attach,
    Cutoff(u32),
}

#[derive(Clone, Copy)]
struct Log {
    exchange_old: u32,
    slots: [SlotEvent; READERS],
    addend: u64,
    refs_old: Option<u64>,
    returned: Option<u8>,
}

impl Log {
    fn new() -> Self {
        Self {
            exchange_old: 0,
            slots: [SlotEvent::Unvisited; READERS],
            addend: 0,
            refs_old: None,
            returned: None,
        }
    }
}

fn leave(state: &State, i: usize) -> Log {
    let mut log = Log::new();
    let old = state.slots[i].swap(0, SeqCst);
    if old == attachment(i) {
        let old_refs = state.refs.fetch_sub(1, AcqRel);
        log.refs_old = Some(old_refs);
        if old_refs == 1 {
            log.returned = Some(BATCH);
        }
    }
    log.exchange_old = old;
    log
}

fn retire(state: &State) -> Log {
    let mut log = Log::new();
    let mut choice = state.choice.load(Relaxed) as usize;
    let mut count = 0u64;
    for i in 0..READERS {
        let forced_failures = choice % (BOUND + 1);
        choice /= BOUND + 1;
        let mut prev = state.slots[i].load(Acquire);
        for attempt in 1..=BOUND {
            if prev == 0 {
                log.slots[i] = SlotEvent::Zero;
                break;
            }
            let result = if attempt <= forced_failures {
                // A failed weak CAS reads with Acquire and never writes.
                // A different value here is an ordinary compare failure.
                Err(state.slots[i].load(Acquire))
            } else {
                state.slots[i].compare_exchange(prev, attachment(i), AcqRel, Acquire)
            };
            match result {
                Ok(_) => {
                    log.slots[i] = SlotEvent::Attach;
                    count += 1;
                    break;
                }
                Err(observed) => {
                    prev = observed;
                    if attempt == BOUND {
                        log.slots[i] = SlotEvent::Cutoff(prev);
                        return log;
                    }
                }
            }
        }
    }
    log.addend = count.saturating_sub(1);
    let old_refs = state.refs.fetch_add(log.addend, AcqRel);
    log.refs_old = Some(old_refs);
    if old_refs == 0u64.wrapping_sub(log.addend) {
        log.returned = Some(BATCH);
    }
    log
}

// Observers run only after all workers have joined. Nodes for slot exchanges,
// retire's decisive slot operations, and refs RMWs have disjoint indices.
const NODES: usize = 3 * READERS + 1;
fn retire_slot(i: usize) -> usize { READERS + i }
fn refs_rmw(i: usize) -> usize { 2 * READERS + i }

fn check(state: &State, logs: [Log; WORKERS]) {
    let retire = logs[RECLAIMER];
    let mut hb = [[false; NODES]; NODES];
    let mut previous: Option<usize> = None;
    let mut cutoff = false;

    for i in 0..READERS {
        let e = retire.slots[i];
        if !matches!(e, SlotEvent::Unvisited) {
            if let Some(p) = previous {
                hb[p][retire_slot(i)] = true;
            }
            previous = Some(retire_slot(i));
        }
        match e {
            SlotEvent::Attach => {
                assert!(logs[i].exchange_old == attachment(i));
                hb[retire_slot(i)][i] = true;
            }
            SlotEvent::Zero | SlotEvent::Cutoff(0) => {
                assert!(logs[i].exchange_old == ACTIVE);
                hb[i][retire_slot(i)] = true;
            }
            SlotEvent::Cutoff(value) => assert!(value == ACTIVE),
            SlotEvent::Unvisited => {}
        }
        cutoff |= matches!(e, SlotEvent::Cutoff(_));
        if logs[i].refs_old.is_some() {
            hb[i][refs_rmw(i)] = true;
        }
    }
    assert!(cutoff == retire.refs_old.is_none());
    if !cutoff {
        hb[previous.unwrap()][refs_rmw(RECLAIMER)] = true;
    }

    // The new addend can leave two decrements with the same old value.
    // Enumerate all ref modification orders consistent with the local logs.
    let mut valid_orders = 0;
    let mut unsafe_return = false;
    for order in [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]] {
        let mut edges = hb;
        let mut value = 0u64;
        let mut previous: Option<usize> = None;
        let mut matches_log = true;
        for worker in order {
            if let Some(old) = logs[worker].refs_old {
                if old != value {
                    matches_log = false;
                    break;
                }
                if let Some(p) = previous {
                    edges[refs_rmw(p)][refs_rmw(worker)] = true;
                }
                previous = Some(worker);
                if worker == RECLAIMER {
                    value = value.wrapping_add(retire.addend);
                } else {
                    value = value.wrapping_sub(1);
                }
            }
        }
        if !matches_log {
            continue;
        }
        valid_orders += 1;
        for via in 0..NODES {
            for from in 0..NODES {
                for to in 0..NODES {
                    edges[from][to] |= edges[from][via] && edges[via][to];
                }
            }
        }
        // A cycle eliminates a candidate that cannot be this execution.
        if (0..NODES).any(|node| edges[node][node]) {
            valid_orders -= 1;
            continue;
        }
        for worker in 0..WORKERS {
            if logs[worker].returned.is_some() {
                for reader in 0..READERS {
                    unsafe_return |= !edges[reader][refs_rmw(worker)];
                }
            }
        }
    }
    assert!(valid_orders > 0, "refs log admits no acyclic modification order");
    let mut returns = 0;
    for log in logs {
        if let Some(tokens) = log.returned {
            assert!(tokens == BATCH, "RETURN must contain the whole batch");
            returns += 1;
        }
    }
    let refs_final = if cutoff { None } else { Some(state.refs.load(Relaxed)) };
    assert!(!unsafe_return, "RETURN without both exchanges happens-before");
    assert!(returns <= 1, "multiple RETURN events");
    if let Some(refs_final) = refs_final {
        assert!(returns == 1, "normal completion without exactly one RETURN");
        assert!(refs_final == 0, "nonzero refs at normal completion");
    }
}

struct Task<'a> {
    state: &'a State,
    id: usize,
    log: Log,
}

extern "C" {
    fn pthread_create(
        thread: *mut u64, attr: *const c_void,
        start: extern "C" fn(*mut c_void) -> *mut c_void,
        arg: *mut c_void,
    ) -> i32;
    fn pthread_join(thread: u64, result: *mut *mut c_void) -> i32;
}

extern "C" fn start(arg: *mut c_void) -> *mut c_void {
    let task = unsafe { &mut *arg.cast::<Task<'_>>() };
    task.log = if task.id == RECLAIMER {
        retire(task.state)
    } else {
        if task.id == 0 {
            for choice in 1..CHOICES {
                task.state.choice.store(choice as u32, Relaxed);
            }
        }
        leave(task.state, task.id)
    };
    ptr::null_mut()
}

fn run() {
    assert!(CHOICES - 1 <= u32::MAX as usize);
    let state = State {
        choice: AtomicU32::new(0),
        slots: [const { AtomicU32::new(ACTIVE) }; READERS],
        refs: AtomicU64::new(0),
    };
    let mut tasks: [Task<'_>; WORKERS] = std::array::from_fn(|id| Task {
        state: &state,
        id,
        log: Log::new(),
    });
    let base = tasks.as_mut_ptr();
    let mut threads = [0; WORKERS];
    for i in 0..WORKERS {
        let arg = unsafe { base.add(i) }.cast();
        assert!(unsafe { pthread_create(&mut threads[i], ptr::null(), start, arg) } == 0);
    }
    for thread in threads {
        assert!(unsafe { pthread_join(thread, ptr::null_mut()) } == 0);
    }
    check(&state, tasks.map(|task| task.log));
}

#[cfg(miri)]
#[no_mangle]
fn miri_start(_argc: isize, _argv: *const *const u8) -> isize {
    run();
    0
}

#[cfg(not(miri))]
fn main() {
    run();
}
