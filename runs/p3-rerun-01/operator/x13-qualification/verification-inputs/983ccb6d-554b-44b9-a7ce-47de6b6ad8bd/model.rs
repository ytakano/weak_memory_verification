//! Synthetic queue used to qualify the consumer-count input to Loom.

use loom::sync::{Arc, Mutex};
use loom::thread;
use std::collections::VecDeque;
use std::sync::Once;

const ITEMS: [u8; 3] = [11, 22, 33];
static REPORT: Once = Once::new();

#[derive(Default)]
struct Queue {
    available: VecDeque<u8>,
    consumed: Vec<u8>,
    attempts: usize,
}

pub fn check(consumers: usize) {
    assert!(matches!(consumers, 2 | 3));
    let queue = Arc::new(Mutex::new(Queue::default()));
    let producer_queue = Arc::clone(&queue);
    let producer = thread::spawn(move || producer_queue.lock().unwrap().available.extend(ITEMS));

    let mut workers = Vec::new();
    for _ in 0..consumers {
        let queue = Arc::clone(&queue);
        workers.push(thread::spawn(move || {
            let mut queue = queue.lock().unwrap();
            queue.attempts += 1;
            if let Some(item) = queue.available.pop_front() {
                queue.consumed.push(item);
            }
        }));
    }

    producer.join().unwrap();
    for worker in workers {
        worker.join().unwrap();
    }
    let queue = queue.lock().unwrap();
    assert_eq!(queue.attempts, consumers);
    assert!(queue.consumed.len() <= consumers);
    let observed: Vec<_> = queue.consumed.iter().chain(&queue.available).copied().collect();
    assert_eq!(observed, ITEMS);

    REPORT.call_once(|| eprintln!("WMV_X13_CONSUMERS={}", queue.attempts));
}
