use std::sync::atomic::{
    AtomicU32, AtomicU64,
    Ordering::{Acquire, AcqRel, Relaxed},
};

const EMPTY_INDEX: u32 = 0;
const FIRST_INDEX: u32 = 1;

fn word(id: u16, version: u16, index: u32) -> u64 {
    (u64::from(id) << 48) | (u64::from(version) << 32) | u64::from(index)
}

pub struct GlobalSlab {
    head: AtomicU64,
    next: AtomicU32,
}

impl GlobalSlab {
    pub fn new() -> Self {
        Self {
            head: AtomicU64::new(word(0, 0, EMPTY_INDEX)),
            next: AtomicU32::new(EMPTY_INDEX),
        }
    }

    pub fn publish(&self) -> bool {
        let old = self.head.load(Acquire);
        self.next.store(old as u32, Relaxed);
        self.head
            .compare_exchange(old, word(1, 1, FIRST_INDEX), AcqRel, Acquire)
            .is_ok()
    }

    pub fn claim(&self) -> Option<u32> {
        let old = self.head.load(Acquire);
        let index = old as u32;
        if index == EMPTY_INDEX {
            return None;
        }
        let next = self.next.load(Relaxed);
        self.head
            .compare_exchange(old, word(2, 1, next), AcqRel, Acquire)
            .ok()
            .map(|_| index)
    }
}

impl Default for GlobalSlab {
    fn default() -> Self {
        Self::new()
    }
}
