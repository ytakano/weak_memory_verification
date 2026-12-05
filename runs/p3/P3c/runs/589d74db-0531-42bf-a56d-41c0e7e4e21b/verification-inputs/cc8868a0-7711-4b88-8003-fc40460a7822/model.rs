#![cfg_attr(miri, no_main)]
use std::ffi::c_void;
use std::ptr;
use std::sync::atomic::{AtomicU64, Ordering::*};

const BOUND: usize = match option_env!("WMV_BOUND") {
    Some(value) => match value.as_bytes() {
        [b'3'] => 3,
        _ => panic!("P1-5L1X requires WMV_BOUND=3"),
    },
    None => panic!("WMV_BOUND is required"),
};
const ACTIVE: u64 = 1;
const BATCH: u8 = 0b111;
const BOTH_READERS: u8 = 0b11;
static SLOTS: [AtomicU64; 2] = [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)];
static REFS: AtomicU64 = AtomicU64::new(0);

#[derive(Clone, Copy)]
struct RefEvent {
    old: u64,
    change: u64,
    detach_origins: u8,
    returned_tokens: u8,
}

impl RefEvent {
    fn record_return(&mut self) {
        self.returned_tokens = BATCH;
    }
}

fn attachment(i: usize) -> u64 {
    2 + i as u64
}

fn leave(i: usize) -> Option<RefEvent> {
    let prev = SLOTS[i].swap(0, SeqCst);
    if prev != attachment(i) {
        return None;
    }
    let old = REFS.fetch_sub(1, AcqRel);
    let mut event = RefEvent { old, change: u64::MAX, detach_origins: 1 << i, returned_tokens: 0 };
    if old == 1 {
        event.record_return();
    }
    Some(event)
}

fn retire() -> Option<RefEvent> {
    let mut added = 0u64;
    let mut skipped = 0u8;
    for i in 0..2 {
        let slot = &SLOTS[i];
        let mut prev = slot.load(Acquire);
        let mut failures = 0;
        while failures < BOUND {
            if prev == 0 {
                skipped |= 1 << i;
                break;
            }
            match slot.compare_exchange_weak(prev, attachment(i), AcqRel, Acquire) {
                Ok(_) => {
                    added += 1;
                    break;
                }
                Err(actual) => {
                    prev = actual;
                    failures += 1;
                }
            }
        }
        if failures == BOUND {
            return None;
        }
    }
    let old = REFS.fetch_add(added, AcqRel);
    let mut event = RefEvent { old, change: added, detach_origins: skipped, returned_tokens: 0 };
    if old == 0u64.wrapping_sub(added) {
        event.record_return();
    }
    Some(event)
}

fn check_history(events: [Option<RefEvent>; 3], final_refs: u64) {
    const ORDERS: [[usize; 3]; 6] = [
        [0, 1, 2], [0, 2, 1], [1, 0, 2],
        [1, 2, 0], [2, 0, 1], [2, 1, 0],
    ];
    let cutoff = events[2].is_none();
    let mut returns = 0;
    for event in events.iter().flatten() {
        assert!(event.returned_tokens == 0 || event.returned_tokens == BATCH);
        returns += u32::from(event.returned_tokens != 0);
    }
    assert!(returns <= 1);
    if !cutoff {
        assert!(returns == 1 && final_refs == 0);
    }

    let mut matched = false;
    for order in ORDERS {
        let mut value = 0u64;
        let mut origins = 0;
        let mut safe = true;
        let mut matching = true;
        for i in order {
            let Some(event) = events[i] else { continue };
            if event.old != value {
                matching = false;
                break;
            }
            value = value.wrapping_add(event.change);
            origins |= event.detach_origins;
            if event.returned_tokens != 0 && origins != BOTH_READERS {
                safe = false;
            }
        }
        if matching {
            matched = true;
            assert!(safe);
        }
    }
    assert!(matched);
}

#[cfg(miri)]
mod miri_entry {
    use super::*;

    struct Task {
        id: usize,
        event: Option<RefEvent>,
    }

    unsafe extern "C" {
        fn pthread_create(
            thread: *mut u64,
            attr: *const c_void,
            start: extern "C" fn(*mut c_void) -> *mut c_void,
            arg: *mut c_void,
        ) -> i32;
        fn pthread_join(thread: u64, result: *mut *mut c_void) -> i32;
    }

    extern "C" fn start(arg: *mut c_void) -> *mut c_void {
        // Each task has exactly one owner between the create and join.
        let task = unsafe { &mut *arg.cast::<Task>() };
        task.event = if task.id < 2 { leave(task.id) } else { retire() };
        ptr::null_mut()
    }

    #[unsafe(no_mangle)]
    fn miri_start(_argc: isize, _argv: *const *const u8) -> isize {
        let mut tasks = [0, 1, 2].map(|id| Task { id, event: None });
        let mut threads = [0; 3];
        let task_ptr = tasks.as_mut_ptr();
        for (i, thread) in threads.iter_mut().enumerate() {
            let arg = unsafe { task_ptr.add(i) }.cast();
            let result = unsafe { pthread_create(thread, ptr::null(), start, arg) };
            assert_eq!(result, 0);
        }
        for thread in threads {
            let result = unsafe { pthread_join(thread, ptr::null_mut()) };
            assert_eq!(result, 0);
        }
        check_history(tasks.map(|task| task.event), REFS.load(Relaxed));
        0
    }
}

#[cfg(not(miri))]
fn main() {
    let left = std::thread::spawn(|| leave(0));
    let right = std::thread::spawn(|| leave(1));
    let reclaimer = std::thread::spawn(retire);
    let events = [left.join().unwrap(), right.join().unwrap(), reclaimer.join().unwrap()];
    check_history(events, REFS.load(Relaxed));
}
