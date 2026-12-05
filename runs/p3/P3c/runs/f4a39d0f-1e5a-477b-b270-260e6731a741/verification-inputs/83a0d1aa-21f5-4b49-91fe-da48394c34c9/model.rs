#![cfg_attr(miri, no_main)]

use std::sync::atomic::{AtomicU64, Ordering::{AcqRel, Acquire, Relaxed}};

const _: () = match option_env!("WMV_BOUND") {
    Some(value) => {
        let bytes = value.as_bytes();
        assert!(bytes.len() == 1 && bytes[0] == b'1');
    }
    None => panic!("WMV_BOUND must be set to 1"),
};

static HEAD: AtomicU64 = AtomicU64::new(0);
static SLOTS: [AtomicU64; 8] = [
    AtomicU64::new(26),
    AtomicU64::new(u64::MAX),
    AtomicU64::new(u64::MAX),
    AtomicU64::new(u64::MAX),
    AtomicU64::new(27),
    AtomicU64::new(u64::MAX),
    AtomicU64::new(u64::MAX),
    AtomicU64::new(u64::MAX),
];

#[derive(Clone, Copy)]
enum Outcome {
    Outside,
    Dequeued { ticket: u64, index: u64 },
}

fn map(t: u64) -> usize {
    (((t & 7) >> 1) | ((t << 2) & 7)) as usize
}

fn consume() -> Outcome {
    let ticket = HEAD.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let i = map(ticket >> 2);
    let observed = SLOTS[i].load(Acquire);
    let cycle = observed | 31;
    if cycle != expected_cycle || (observed & 8) == 0 {
        return Outcome::Outside;
    }
    SLOTS[i].fetch_or(15, AcqRel);
    Outcome::Dequeued { ticket, index: observed & 7 }
}

fn property(a: Outcome, b: Outcome) -> bool {
    let final0 = SLOTS[map(0)].load(Relaxed);
    let final1 = SLOTS[map(1)].load(Relaxed);
    let correct_results = matches!(
        (a, b),
        (Outcome::Dequeued { ticket: 0, index: 2 }, Outcome::Dequeued { ticket: 4, index: 3 })
        | (Outcome::Dequeued { ticket: 4, index: 3 }, Outcome::Dequeued { ticket: 0, index: 2 })
    );
    correct_results && (final0 & 15) == 15 && (final1 & 15) == 15
}

#[cfg(not(miri))]
fn main() {
    let a = std::thread::spawn(consume);
    let b = std::thread::spawn(consume);
    assert!(property(a.join().unwrap(), b.join().unwrap()));
}

#[cfg(miri)]
#[no_mangle]
fn miri_start(_argc: isize, _argv: *const *const u8) -> isize {
    use std::{ffi::c_void, ptr};

    extern "C" {
        fn pthread_create(
            thread: *mut u64,
            attr: *const c_void,
            start: extern "C" fn(*mut c_void) -> *mut c_void,
            arg: *mut c_void,
        ) -> i32;
        fn pthread_join(thread: u64, result: *mut *mut c_void) -> i32;
    }

    extern "C" fn start(arg: *mut c_void) -> *mut c_void {
        unsafe { arg.cast::<Outcome>().write(consume()) };
        ptr::null_mut()
    }

    let mut a = Outcome::Outside;
    let mut b = Outcome::Outside;
    let mut ta = 0;
    let mut tb = 0;

    unsafe {
        if pthread_create(&mut ta, ptr::null(), start, ptr::addr_of_mut!(a).cast()) != 0 {
            std::process::abort();
        }
        if pthread_create(&mut tb, ptr::null(), start, ptr::addr_of_mut!(b).cast()) != 0 {
            std::process::abort();
        }
        if pthread_join(ta, ptr::null_mut()) != 0 || pthread_join(tb, ptr::null_mut()) != 0 {
            std::process::abort();
        }
    }

    if !property(a, b) {
        std::process::abort();
    }
    0
}