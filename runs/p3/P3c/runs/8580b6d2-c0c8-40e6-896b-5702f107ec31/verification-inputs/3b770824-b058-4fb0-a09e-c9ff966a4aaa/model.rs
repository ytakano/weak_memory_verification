#![cfg_attr(p0_miri, no_main)]

use std::cell::UnsafeCell;
use std::ffi::c_void;
use std::ptr;
use std::sync::atomic::{AtomicU64, Ordering::{Relaxed, SeqCst}};

const BOUND: usize = {
    let digits = match option_env!("WMV_BOUND") {
        Some(s) => s.as_bytes(),
        None => panic!("missing WMV_BOUND"),
    };
    let mut i = 0;
    let mut value = 0;
    while i < digits.len() {
        assert!(digits[i] >= b'0' && digits[i] <= b'9');
        value = 10 * value + (digits[i] - b'0') as usize;
        i += 1;
    }
    assert!(value == 3);
    value
};
const ID_MASK: u64 = (1u64 << 48) - 1;

struct State {
    top: AtomicU64,
    next: [UnsafeCell<u64>; 3],
    local_head: UnsafeCell<u64>,
    local_len: UnsafeCell<u64>,
    cutoff: [UnsafeCell<bool>; 3],
}

// Each plain slot has one writer and is inspected only after that writer joins.
unsafe impl Sync for State {}

static STATE: State = State {
    top: AtomicU64::new(0),
    next: [const { UnsafeCell::new(0) }; 3],
    local_head: UnsafeCell::new(0),
    local_len: UnsafeCell::new(0),
    cutoff: [const { UnsafeCell::new(false) }; 3],
};

extern "C" {
    fn pthread_create(
        thread: *mut u64,
        attr: *const c_void,
        start: extern "C" fn(*mut c_void) -> *mut c_void,
        arg: *mut c_void,
    ) -> i32;
    fn pthread_join(thread: u64, result: *mut *mut c_void) -> i32;
}

fn push(id: usize) {
    for _ in 0..BOUND {
        let old = STATE.top.load(SeqCst);
        let p = old & ID_MASK;
        let tag = old >> 48;
        unsafe { *STATE.next[id].get() = p };
        let new = ((tag + 1) << 48) | id as u64;
        if STATE.top.compare_exchange(old, new, SeqCst, SeqCst).is_ok() {
            return;
        }
    }
    unsafe { *STATE.cutoff[id].get() = true };
}

extern "C" fn push_one(_: *mut c_void) -> *mut c_void {
    push(1);
    ptr::null_mut()
}

extern "C" fn push_two(_: *mut c_void) -> *mut c_void {
    push(2);
    ptr::null_mut()
}

extern "C" fn move_list(_: *mut c_void) -> *mut c_void {
    if STATE.top.load(SeqCst) >> 48 == 0 {
        return ptr::null_mut();
    }
    for _ in 0..BOUND {
        let old = STATE.top.load(SeqCst);
        let p = old & ID_MASK;
        let tag = old >> 48;
        if p == 0 || STATE.top.compare_exchange(old, 0, SeqCst, SeqCst).is_ok() {
            unsafe {
                *STATE.local_head.get() = p;
                *STATE.local_len.get() = tag;
            }
            return ptr::null_mut();
        }
    }
    unsafe { *STATE.cutoff[0].get() = true };
    ptr::null_mut()
}

fn inspect(mut p: u64, len: u64, counts: &mut [u32; 3]) {
    let mut traversed = 0;
    while p != 0 && traversed < 2 {
        assert!(p == 1 || p == 2);
        counts[p as usize] += 1;
        p = unsafe { *STATE.next[p as usize].get() };
        traversed += 1;
    }
    assert_eq!(p, 0);
    assert_eq!(traversed, len);
}

fn run() {
    type Entry = extern "C" fn(*mut c_void) -> *mut c_void;
    let entries: [Entry; 3] = [push_one, push_two, move_list];
    let mut handles = [0u64; 3];
    for (slot, entry) in handles.iter_mut().zip(entries) {
        assert_eq!(unsafe { pthread_create(slot, ptr::null(), entry, ptr::null_mut()) }, 0);
    }
    for handle in handles {
        assert_eq!(unsafe { pthread_join(handle, ptr::null_mut()) }, 0);
    }

    if STATE.cutoff.iter().any(|flag| unsafe { *flag.get() }) {
        return;
    }
    let remote = STATE.top.load(Relaxed);
    let local_head = unsafe { *STATE.local_head.get() };
    let local_len = unsafe { *STATE.local_len.get() };
    let mut counts = [0; 3];
    inspect(local_head, local_len, &mut counts);
    inspect(remote & ID_MASK, remote >> 48, &mut counts);
    assert_eq!([counts[1], counts[2]], [1, 1]);
}

#[cfg(not(p0_miri))]
fn main() {
    run();
}

#[cfg(p0_miri)]
#[no_mangle]
fn miri_start(_argc: isize, _argv: *const *const u8) -> isize {
    run();
    0
}
