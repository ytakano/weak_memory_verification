use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicU64, Ordering::SeqCst};
use std::{ffi::c_void, ptr};

const BOUND: usize = match option_env!("WMV_BOUND") {
    Some(value) => {
        let digits = value.as_bytes();
        let mut bound = 0;
        let mut i = 0;
        while i < digits.len() {
            assert!(digits[i] >= b'0' && digits[i] <= b'9');
            bound = bound * 10 + (digits[i] - b'0') as usize;
            i += 1;
        }
        assert!(bound == 3);
        bound
    }
    None => panic!("WMV_BOUND is required"),
};
const ID_MASK: u64 = (1u64 << 48) - 1;

struct Shared {
    top: AtomicU64,
    next: [UnsafeCell<u64>; 2],
}

// Each producer writes only its own cell. The parent reads only after both joins.
unsafe impl Sync for Shared {}

fn pack(id: u64, tag: u64) -> u64 {
    (tag << 48) | id
}

fn unpack(word: u64) -> (u64, u64) {
    (word & ID_MASK, word >> 48)
}

fn push(shared: &Shared, id: usize) -> bool {
    for _ in 0..BOUND {
        let old = shared.top.load(SeqCst);
        let (head, tag) = unpack(old);
        unsafe { *shared.next[id - 1].get() = head };
        if shared.top.compare_exchange(old, pack(id as u64, tag + 1), SeqCst, SeqCst).is_ok() {
            return true;
        }
    }
    false
}

fn move_once(shared: &Shared) -> Option<(u64, u64)> {
    if unpack(shared.top.load(SeqCst)).1 == 0 {
        return Some((0, 0));
    }
    for _ in 0..BOUND {
        let old = shared.top.load(SeqCst);
        let (head, tag) = unpack(old);
        if head == 0 || shared.top.compare_exchange(old, pack(0, 0), SeqCst, SeqCst).is_ok() {
            return Some((head, tag));
        }
    }
    None
}

fn check_list(shared: &Shared, mut head: u64, tag: u64, counts: &mut [u8; 2]) -> bool {
    let mut len = 0;
    while head != 0 && len < 2 {
        if head > 2 {
            return false;
        }
        let index = (head - 1) as usize;
        counts[index] += 1;
        head = unsafe { *shared.next[index].get() };
        len += 1;
    }
    head == 0 && len == tag
}

type Outcome = Option<(u64, u64)>;

struct Task<'a> {
    shared: &'a Shared,
    role: usize,
    result: Outcome,
}

extern "C" {
    fn pthread_create(
        thread: *mut u64,
        attr: *const c_void,
        worker: extern "C" fn(*mut c_void) -> *mut c_void,
        arg: *mut c_void,
    ) -> i32;
    fn pthread_join(thread: u64, result: *mut *mut c_void) -> i32;
}

extern "C" fn worker(arg: *mut c_void) -> *mut c_void {
    let task = unsafe { &mut *arg.cast::<Task<'_>>() };
    task.result = if task.role == 0 {
        move_once(task.shared)
    } else if push(task.shared, task.role) {
        Some((0, 0))
    } else {
        None
    };
    ptr::null_mut()
}

fn main() {
    let shared = Shared {
        top: AtomicU64::new(pack(0, 0)),
        next: [UnsafeCell::new(0), UnsafeCell::new(0)],
    };
    let mut tasks = [1, 2, 0].map(|role| Task { shared: &shared, role, result: None });
    let mut threads = [0u64; 3];
    for i in 0..3 {
        let arg = ptr::addr_of_mut!(tasks[i]).cast();
        let code = unsafe { pthread_create(&mut threads[i], ptr::null(), worker, arg) };
        assert_eq!(code, 0);
    }
    for thread in threads {
        let code = unsafe { pthread_join(thread, ptr::null_mut()) };
        assert_eq!(code, 0);
    }

    if let [Some(_), Some(_), Some((head, len))] = tasks.map(|task| task.result) {
        let (remote_head, remote_tag) = unpack(shared.top.load(SeqCst));
        let mut counts = [0, 0];
        let local_ok = check_list(&shared, head, len, &mut counts);
        let remote_ok = check_list(&shared, remote_head, remote_tag, &mut counts);
        assert!(local_ok && remote_ok && counts == [1, 1]);
    }
}
