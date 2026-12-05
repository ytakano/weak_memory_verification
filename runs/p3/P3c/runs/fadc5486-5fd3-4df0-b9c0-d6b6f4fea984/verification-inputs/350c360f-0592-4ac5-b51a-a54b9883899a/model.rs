use std::sync::atomic::{AtomicU64, Ordering::{Acquire, AcqRel, Relaxed}};
use std::thread;

const ATTEMPTS_PER_CONSUMER: usize = match option_env!("WMV_BOUND") {
    Some(digits) => match digits.as_bytes() {
        [b'1'] => 1,
        _ => panic!("P1-6N4T requires WMV_BOUND=1"),
    },
    None => panic!("WMV_BOUND must be supplied"),
};
const _: () = assert!(ATTEMPTS_PER_CONSUMER == 1);

#[repr(C, align(16))]
struct Pair {
    entry: AtomicU64,
    _addon: u64,
}

impl Pair {
    const fn new(entry: u64, addon: u64) -> Self {
        Self { entry: AtomicU64::new(entry), _addon: addon }
    }
}

static HEAD: Pair = Pair::new(0, 0);
static _TAIL: Pair = Pair::new(8, 0);
const EMPTY_ENTRY: u64 = u64::MAX;
const SLOT_ADDON: u64 = u64::MAX - 8;

static SLOTS: [Pair; 8] = [
    Pair::new(26, SLOT_ADDON),
    Pair::new(EMPTY_ENTRY, SLOT_ADDON),
    Pair::new(EMPTY_ENTRY, SLOT_ADDON),
    Pair::new(EMPTY_ENTRY, SLOT_ADDON),
    Pair::new(27, SLOT_ADDON),
    Pair::new(EMPTY_ENTRY, SLOT_ADDON),
    Pair::new(EMPTY_ENTRY, SLOT_ADDON),
    Pair::new(EMPTY_ENTRY, SLOT_ADDON),
];

fn map(t: u64) -> usize {
    (((t & 7) >> 1) | ((t << 2) & 7)) as usize
}

fn dequeue() -> Option<(u64, u64)> {
    let ticket = HEAD.entry.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let entry = &SLOTS[map(ticket >> 2)].entry;
    let observed = entry.load(Acquire);
    let cycle = observed | 31;
    if cycle != expected_cycle || observed & 8 == 0 {
        return None;
    }
    entry.fetch_or(15, AcqRel);
    Some((ticket, (observed ^ 1) & 7))
}

fn main() {
    let caller0 = thread::spawn(dequeue);
    let caller1 = thread::spawn(dequeue);
    let result0 = caller0.join().unwrap();
    let result1 = caller1.join().unwrap();
    assert!(
        (result0, result1) == (Some((0, 2)), Some((4, 3))) ||
        (result0, result1) == (Some((4, 3)), Some((0, 2)))
    );
    assert_eq!(SLOTS[map(0)].entry.load(Relaxed) & 15, 15);
    assert_eq!(SLOTS[map(1)].entry.load(Relaxed) & 15, 15);
}
