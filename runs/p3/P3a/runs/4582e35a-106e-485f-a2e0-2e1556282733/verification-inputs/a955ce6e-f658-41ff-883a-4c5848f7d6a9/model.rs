use loom::model::Builder;
use loom::sync::atomic::{AtomicU32, Ordering::{Acquire, Relaxed, Release}};
use loom::sync::Arc;
use loom::thread;

struct State {
    copy_id: AtomicU32,
    copy: [AtomicU32; 2],
    global_version: AtomicU32,
    writer_version: AtomicU32,
}

enum Selection {
    Original,
    Copy,
}

fn writer(state: &State) {
    state.copy_id.store(1, Relaxed);
    state.copy[0].store(1, Relaxed);
    state.copy[1].store(1, Relaxed);
    state.writer_version.store(1, Relaxed);
    state.global_version.store(1, Release);
}

fn reader(state: &State) -> (Selection, (u32, u32)) {
    let local = state.global_version.load(Acquire);
    let link = state.copy_id.load(Relaxed);
    if local != 0 && link == 1 && state.writer_version.load(Relaxed) <= local {
        let first = state.copy[0].load(Relaxed);
        let second = state.copy[1].load(Relaxed);
        (Selection::Copy, (first, second))
    } else {
        (Selection::Original, (0, 0))
    }
}

fn assert_result((selection, value): (Selection, (u32, u32))) {
    match selection {
        Selection::Original => assert_eq!(value, (0, 0), "ORIGINAL selection"),
        Selection::Copy => assert_eq!(value, (1, 1), "COPY selection"),
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "one publication and one section per reader");

    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;

    builder.check(|| {
        let state = Arc::new(State {
            copy_id: AtomicU32::new(0),
            copy: [AtomicU32::new(0), AtomicU32::new(0)],
            global_version: AtomicU32::new(0),
            writer_version: AtomicU32::new(2),
        });

        let writer_state = Arc::clone(&state);
        let first_reader_state = Arc::clone(&state);
        let second_reader_state = Arc::clone(&state);

        let writer_handle = thread::spawn(move || writer(&writer_state));
        let first_reader = thread::spawn(move || reader(&first_reader_state));
        let second_reader = thread::spawn(move || reader(&second_reader_state));

        writer_handle.join().unwrap();
        assert_result(first_reader.join().unwrap());
        assert_result(second_reader.join().unwrap());
    });
}
