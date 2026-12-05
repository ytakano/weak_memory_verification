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

fn main() {
    let a = std::thread::spawn(dequeue);
    let b = std::thread::spawn(dequeue);
    let a = a.join().unwrap();
    let b = b.join().unwrap();
    let first = Some((0, 2));
    let second = Some((4, 3));
    assert!((a == first && b == second) || (a == second && b == first));
    assert_eq!(SLOTS[map(0)].load(Relaxed) & 15, 15);
    assert_eq!(SLOTS[map(1)].load(Relaxed) & 15, 15);
}