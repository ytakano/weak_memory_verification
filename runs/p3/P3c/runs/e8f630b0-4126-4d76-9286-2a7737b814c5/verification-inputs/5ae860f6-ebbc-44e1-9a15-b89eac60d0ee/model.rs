use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicU64, Ordering::SeqCst};
use std::thread;

const ATTEMPTS: usize = {
    let value = match option_env!("WMV_BOUND") {
        Some(value) => value.as_bytes(),
        None => panic!("WMV_BOUND must be set"),
    };
    let mut attempts = 0;
    let mut i = 0;
    while i < value.len() {
        assert!(value[i] >= b'0' && value[i] <= b'9');
        attempts = attempts * 10 + (value[i] - b'0') as usize;
        i += 1;
    }
    assert!(attempts > 0);
    attempts
};
const MAX_NODES: u64 = 2;
const ID_MASK: u64 = (1 << 48) - 1;
static TOP: AtomicU64 = AtomicU64::new(0);

struct Links([UnsafeCell<u64>; 2]);
// Each slot has one fixed writer. The observing thread joins all workers before reading.
unsafe impl Sync for Links {}
static NEXT: Links = Links([UnsafeCell::new(0), UnsafeCell::new(0)]);

fn pack(id: u64, tag: u64) -> u64 {
    id | (tag << 48)
}

fn push(id: u64) -> bool {
    for _ in 0..ATTEMPTS {
        let old = TOP.load(SeqCst);
        let predecessor = old & ID_MASK;
        let tag = old >> 48;
        unsafe { *NEXT.0[(id - 1) as usize].get() = predecessor };
        if TOP.compare_exchange(old, pack(id, tag + 1), SeqCst, SeqCst).is_ok() {
            return false;
        }
    }
    true
}

fn move_list() -> Option<(u64, u64)> {
    if TOP.load(SeqCst) >> 48 == 0 {
        return Some((0, 0));
    }
    for _ in 0..ATTEMPTS {
        let old = TOP.load(SeqCst);
        let head = old & ID_MASK;
        let tag = old >> 48;
        if head == 0 || TOP.compare_exchange(old, pack(0, 0), SeqCst, SeqCst).is_ok() {
            return Some((head, tag + u64::from(head != 0)));
        }
    }
    None
}

fn walk(mut head: u64, counts: &mut [u32; 3]) -> u64 {
    let mut length = 0;
    while length < MAX_NODES && head != 0 {
        assert!(head == 1 || head == 2);
        counts[head as usize] += 1;
        head = unsafe { *NEXT.0[(head - 1) as usize].get() };
        length += 1;
    }
    assert!(head == 0, "list must terminate after at most two nodes");
    length
}

fn main() {
    let first = thread::spawn(|| push(1));
    let second = thread::spawn(|| push(2));
    let owner = thread::spawn(move_list);
    let first_cutoff = first.join().unwrap();
    let second_cutoff = second.join().unwrap();
    let local = owner.join().unwrap();
    let Some((local_head, local_len)) = local else { return };
    if first_cutoff || second_cutoff {
        return;
    }

    let remote = TOP.load(SeqCst);
    let mut counts = [0; 3];
    let remote_length = walk(remote & ID_MASK, &mut counts);
    let local_length = walk(local_head, &mut counts);
    assert!(counts[1] == 1 && counts[2] == 1);
    assert!(remote_length == remote >> 48);
    assert!(local_length == local_len, "local recorded length must equal actual length");
}