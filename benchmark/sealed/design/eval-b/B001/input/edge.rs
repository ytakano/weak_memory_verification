use std::sync::atomic::{
    AtomicU8,
    Ordering::{Acquire, AcqRel, Relaxed},
};
use std::thread;

const CHILD_MASK: u8 = 1;
const FROZEN: u8 = 2;
const OLD_CHILD: u8 = 0;
const NEW_CHILD: u8 = 1;
const NEW_VALUE: u8 = 17;

#[derive(Debug)]
pub struct Observation {
    pub publication_succeeded: bool,
    pub freeze_finished: bool,
    pub new_child_value: Option<u8>,
}

pub fn observe() -> Observation {
    let edge = AtomicU8::new(OLD_CHILD);
    let new_value = AtomicU8::new(0);
    thread::scope(|scope| {
        let publisher = scope.spawn(|| {
            let old = edge.load(Acquire);
            if old & FROZEN != 0 {
                return false;
            }
            new_value.store(NEW_VALUE, Relaxed);
            edge.compare_exchange(old, NEW_CHILD, AcqRel, Acquire)
                .is_ok()
        });
        let freezer = scope.spawn(|| {
            let mut old = edge.load(Relaxed);
            for _ in 0..2 {
                if old & FROZEN != 0 {
                    return true;
                }
                match edge.compare_exchange(old, old | FROZEN, Relaxed, Relaxed) {
                    Ok(_) => return true,
                    Err(conflict) => old = conflict,
                }
            }
            false
        });
        let reader = scope.spawn(|| {
            let observed = edge.load(Acquire);
            if observed & CHILD_MASK == NEW_CHILD {
                Some(new_value.load(Relaxed))
            } else {
                None
            }
        });
        Observation {
            publication_succeeded: publisher.join().unwrap(),
            freeze_finished: freezer.join().unwrap(),
            new_child_value: reader.join().unwrap(),
        }
    })
}
