use std::sync::atomic::{AtomicU64, Ordering::{Acquire, AcqRel}};
use std::thread;

const BOUND: Option<&str> = option_env!("WMV_BOUND");

#[repr(align(16))]
struct Entry(AtomicU64);

impl Entry {
    const fn new(value: u64) -> Self {
        Self(AtomicU64::new(value))
    }
}

struct State {
    head: Entry,
    slots: [Entry; 8],
}

fn map(t: u64) -> usize {
    (((t & 7) >> 1) | ((t << 2) & 7)) as usize
}

fn dequeue(state: &State) -> Option<(u64, u64)> {
    let ticket = state.head.0.fetch_add(4, AcqRel);
    let expected_cycle = ticket | 31;
    let entry = &state.slots[map(ticket >> 2)].0;
    let observed = entry.load(Acquire);
    let cycle = observed | 31;
    if cycle != expected_cycle || observed & 8 == 0 {
        return None;
    }
    entry.fetch_or(15, AcqRel);
    Some((ticket, (observed ^ 1) & 7))
}

fn main() {
    assert_eq!(BOUND, Some("1"), "one attempt per consumer is required");
    let state = State {
        head: Entry::new(0),
        slots: [
            Entry::new(26), Entry::new(u64::MAX), Entry::new(u64::MAX), Entry::new(u64::MAX),
            Entry::new(27), Entry::new(u64::MAX), Entry::new(u64::MAX), Entry::new(u64::MAX),
        ],
    };
    let (first, second) = thread::scope(|scope| {
        let left = scope.spawn(|| dequeue(&state));
        let right = scope.spawn(|| dequeue(&state));
        (left.join().unwrap(), right.join().unwrap())
    });
    let mut first = first.expect("left returned OUTSIDE");
    let mut second = second.expect("right returned OUTSIDE");
    if first.0 > second.0 {
        std::mem::swap(&mut first, &mut second);
    }
    assert_eq!((first.0, second.0), (0, 4), "tickets");
    assert_eq!(state.slots[map(0)].0.load(Acquire) & 15, 15, "slot for ticket 0");
    assert_eq!(state.slots[map(1)].0.load(Acquire) & 15, 15, "slot for ticket 4");
    assert_eq!((first.1, second.1), (2, 3), "indices in ticket order");
}