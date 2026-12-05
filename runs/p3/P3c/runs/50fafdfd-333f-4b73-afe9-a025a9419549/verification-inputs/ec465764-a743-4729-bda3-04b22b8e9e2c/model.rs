use std::{ffi::c_void, ptr};
use std::sync::atomic::{AtomicU64, Ordering::{AcqRel, Acquire, Relaxed}};

const _: () = match option_env!("WMV_BOUND") {
    Some(value) => match value.as_bytes() {
        [b'1'] => (),
        _ => panic!("WMV_BOUND must equal one"),
    },
    None => panic!("WMV_BOUND is required"),
};

static HEAD: AtomicU64 = AtomicU64::new(0);
static SLOTS: [AtomicU64; 8] = [
    AtomicU64::new(26), AtomicU64::new(u64::MAX),
    AtomicU64::new(u64::MAX), AtomicU64::new(u64::MAX),
    AtomicU64::new(27), AtomicU64::new(u64::MAX),
    AtomicU64::new(u64::MAX), AtomicU64::new(u64::MAX),
];

fn map(t: u64) -> usize {
    (((t & 7) >> 1) | ((t << 2) & 7)) as usize
}

fn dequeue() -> Option<(u64, u64)> {
    let ticket = HEAD.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let entry = &SLOTS[map(ticket >> 2)];
    let observed = entry.load(Acquire);
    if (observed | 31) != expected_cycle || (observed & 8) == 0 {
        return None;
    }
    entry.fetch_or(15, AcqRel);
    Some((ticket, observed & 7))
}

extern "C" {
    fn pthread_create(
        thread: *mut u64,
        attr: *const c_void,
        start: extern "C" fn(*mut c_void) -> *mut c_void,
        arg: *mut c_void,
    ) -> i32;
    fn pthread_join(thread: u64, result: *mut *mut c_void) -> i32;
}

extern "C" fn worker(arg: *mut c_void) -> *mut c_void {
    // Each worker has a separate, initialized result object in main.
    unsafe { arg.cast::<Option<(u64, u64)>>().write(dequeue()) };
    ptr::null_mut()
}

fn main() {
    let mut a = None::<(u64, u64)>;
    let mut b = None::<(u64, u64)>;
    let mut thread_a = 0;
    let mut thread_b = 0;
    let start_a = unsafe {
        pthread_create(&mut thread_a, ptr::null(), worker, ptr::addr_of_mut!(a).cast())
    };
    let start_b = unsafe {
        pthread_create(&mut thread_b, ptr::null(), worker, ptr::addr_of_mut!(b).cast())
    };
    assert!(start_a == 0 && start_b == 0);
    let join_a = unsafe { pthread_join(thread_a, ptr::null_mut()) };
    let join_b = unsafe { pthread_join(thread_b, ptr::null_mut()) };
    assert!(join_a == 0 && join_b == 0);
    let first = Some((0, 2));
    let second = Some((4, 3));
    assert!((a == first && b == second) || (a == second && b == first));
    assert_eq!(SLOTS[map(0)].load(Relaxed) & 15, 15);
    assert_eq!(SLOTS[map(1)].load(Relaxed) & 15, 15);
}