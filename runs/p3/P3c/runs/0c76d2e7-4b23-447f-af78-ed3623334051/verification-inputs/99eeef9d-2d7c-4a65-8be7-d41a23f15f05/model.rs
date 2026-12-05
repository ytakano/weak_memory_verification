use std::sync::atomic::{AtomicU64, Ordering::*};
use std::thread;

const BOUND: usize = match option_env!("WMV_BOUND") {
    Some(raw) => {
        let bytes = raw.as_bytes();
        let mut n = 0;
        let mut i = 0;
        while i < bytes.len() {
            assert!(bytes[i] >= b'0' && bytes[i] <= b'9');
            n = 10 * n + (bytes[i] - b'0') as usize;
            i += 1;
        }
        assert!(n == 3);
        n
    }
    None => panic!("missing WMV_BOUND"),
};
const ACTIVE: u64 = 1;
const ALL_READERS: u8 = 0b11;
const WHOLE_BATCH: u8 = 0b111;
static SLOTS: [AtomicU64; 2] = [AtomicU64::new(ACTIVE), AtomicU64::new(ACTIVE)];
static REFS: AtomicU64 = AtomicU64::new(0);

#[derive(Clone, Copy)]
struct RefLog {
    old: u64,
    delta: u64,
    exchanges_before: u8,
    returned: u8,
}

fn attachment(i: usize) -> u64 {
    2 + i as u64
}

fn leave(i: usize) -> Option<RefLog> {
    let prev = SLOTS[i].swap(0, SeqCst);
    if prev != attachment(i) {
        return None;
    }
    let old = REFS.fetch_sub(1, AcqRel);
    Some(RefLog {
        old,
        delta: u64::MAX,
        exchanges_before: 1 << i,
        returned: if old == 1 { WHOLE_BATCH } else { 0 },
    })
}

enum Retire {
    Adjust(RefLog),
    Cutoff,
}

fn retire() -> Retire {
    let mut count = 0;
    let mut observed_zero = 0;
    for (i, slot) in SLOTS.iter().enumerate() {
        let mut prev = slot.load(Acquire);
        let mut resolved = false;
        for _ in 0..BOUND {
            if prev == 0 {
                observed_zero |= 1 << i;
                resolved = true;
                break;
            }
            match slot.compare_exchange_weak(prev, attachment(i), AcqRel, Acquire) {
                Ok(_) => {
                    count += 1;
                    resolved = true;
                    break;
                }
                Err(actual) => prev = actual,
            }
        }
        if !resolved {
            return Retire::Cutoff;
        }
    }
    let old = REFS.fetch_add(count, AcqRel);
    Retire::Adjust(RefLog {
        old,
        delta: count,
        exchanges_before: observed_zero,
        returned: if old == 0u64.wrapping_sub(count) { WHOLE_BATCH } else { 0 },
    })
}

fn main() {
    let first = thread::spawn(|| leave(0));
    let second = thread::spawn(|| leave(1));
    let reclaim = thread::spawn(retire);
    let left = first.join().unwrap();
    let right = second.join().unwrap();
    let (adjust, cutoff) = match reclaim.join().unwrap() {
        Retire::Adjust(log) => (Some(log), false),
        Retire::Cutoff => (None, true),
    };

    let mut pending = [left, right, adjust];
    let count = pending.iter().flatten().count();
    let mut value = 0u64;
    let mut before = 0;
    let mut returns = 0;
    for _ in 0..count {
        let mut next = None;
        for (i, entry) in pending.iter().enumerate() {
            if let Some(log) = entry {
                if log.old == value {
                    assert!(next.is_none(), "ambiguous refs modification order");
                    next = Some(i);
                }
            }
        }
        let log = pending[next.expect("missing refs predecessor")].take().unwrap();
        value = value.wrapping_add(log.delta);
        before |= log.exchanges_before;
        if log.returned != 0 {
            assert_eq!(before, ALL_READERS, "exchange missing from RETURN HB");
            assert_eq!(log.returned, WHOLE_BATCH);
            returns += 1;
        }
    }
    assert!(returns <= 1);
    if !cutoff {
        assert_eq!(returns, 1);
        assert_eq!(REFS.load(Relaxed), 0);
    }
}