use loom::sync::atomic::{AtomicU32, Ordering::{Acquire, Relaxed}};
use loom::sync::Arc;
use loom::thread;

struct State {
    copy_id: AtomicU32,
    copy: [AtomicU32; 2],
    global_version: AtomicU32,
    writer_version: AtomicU32,
}

#[derive(Debug, PartialEq)]
enum Selection {
    Original,
    Copy,
}

fn read_once(state: &State) -> (Selection, u32, u32) {
    let local = state.global_version.load(Acquire);
    let link = state.copy_id.load(Relaxed);
    if local != 0 && link == 1 && state.writer_version.load(Relaxed) <= local {
        let first = state.copy[0].load(Relaxed);
        let second = state.copy[1].load(Relaxed);
        (Selection::Copy, first, second)
    } else {
        (Selection::Original, 0, 0)
    }
}

fn valid(record: &(Selection, u32, u32)) -> bool {
    matches!(record, (Selection::Original, 0, 0) | (Selection::Copy, 1, 1))
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "P1-9C3N has one announce and one section per reader");
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let state = Arc::new(State {
            copy_id: AtomicU32::new(0),
            copy: [AtomicU32::new(0), AtomicU32::new(0)],
            global_version: AtomicU32::new(0),
            writer_version: AtomicU32::new(2),
        });
        let writer_state = Arc::clone(&state);
        let reader1_state = Arc::clone(&state);
        let reader2_state = Arc::clone(&state);

        let writer = thread::spawn(move || {
            writer_state.copy_id.store(1, Relaxed);
            writer_state.copy[0].store(1, Relaxed);
            writer_state.copy[1].store(1, Relaxed);
            writer_state.writer_version.store(1, Relaxed);
            writer_state.global_version.store(1, Relaxed);
        });
        let reader1 = thread::spawn(move || read_once(&reader1_state));
        let reader2 = thread::spawn(move || read_once(&reader2_state));

        writer.join().unwrap();
        let first = reader1.join().unwrap();
        let second = reader2.join().unwrap();
        assert!(
            valid(&first) && valid(&second),
            "P1-9C3N property violation: reader 1 = {:?}, reader 2 = {:?}",
            first, second
        );
    });
}