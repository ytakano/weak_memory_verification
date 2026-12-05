use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicU64, Ordering::SeqCst};
use std::thread;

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

fn main() {
    let shared = Shared {
        top: AtomicU64::new(pack(0, 0)),
        next: [UnsafeCell::new(0), UnsafeCell::new(0)],
    };
    let (push1, push2, moved) = thread::scope(|scope| {
        let p1 = scope.spawn(|| push(&shared, 1));
        let p2 = scope.spawn(|| push(&shared, 2));
        let owner = scope.spawn(|| move_once(&shared));
        (p1.join().unwrap(), p2.join().unwrap(), owner.join().unwrap())
    });

    if let (true, true, Some((head, len))) = (push1, push2, moved) {
        let (remote_head, remote_tag) = unpack(shared.top.load(SeqCst));
        let mut counts = [0, 0];
        let local_ok = check_list(&shared, head, len, &mut counts);
        let remote_ok = check_list(&shared, remote_head, remote_tag, &mut counts);
        assert!(local_ok && remote_ok && counts == [1, 1]);
    }
}
