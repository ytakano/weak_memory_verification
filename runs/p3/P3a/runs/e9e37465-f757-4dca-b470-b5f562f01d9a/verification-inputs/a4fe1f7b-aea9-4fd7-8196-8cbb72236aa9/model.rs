use loom::model::Builder;
use loom::sync::atomic::{
    AtomicU32,
    Ordering::{Acquire, Relaxed, Release},
};
use loom::sync::Arc;
use loom::thread;

struct Snapshot {
    copy_id: AtomicU32,
    copy: [AtomicU32; 2],
    global_version: AtomicU32,
    writer_version: AtomicU32,
}

impl Snapshot {
    fn new() -> Self {
        Self {
            copy_id: AtomicU32::new(0),
            copy: [AtomicU32::new(0), AtomicU32::new(0)],
            global_version: AtomicU32::new(0),
            writer_version: AtomicU32::new(2),
        }
    }

    fn announce(&self) {
        self.copy_id.store(1, Relaxed);
        self.copy[0].store(1, Relaxed);
        self.copy[1].store(1, Relaxed);
        self.writer_version.store(1, Relaxed);
        self.global_version.store(1, Release);
    }

    fn read_section(&self) -> (Selection, [u32; 2]) {
        let local = self.global_version.load(Acquire);
        let link = self.copy_id.load(Relaxed);
        if local != 0 && link == 1 && self.writer_version.load(Relaxed) <= local {
            let first = self.copy[0].load(Relaxed);
            let second = self.copy[1].load(Relaxed);
            (Selection::Copy, [first, second])
        } else {
            (Selection::Original, [0, 0])
        }
    }
}

#[derive(Debug)]
enum Selection {
    Original,
    Copy,
}

fn assert_record(reader: usize, (selection, values): (Selection, [u32; 2])) {
    let expected = match selection {
        Selection::Original => [0, 0],
        Selection::Copy => [1, 1],
    };
    assert_eq!(values, expected, "reader {} selected {:?}", reader, selection);
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "one announcement and one section per reader");
    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.check(|| {
        let state = Arc::new(Snapshot::new());
        let writer_state = Arc::clone(&state);
        let reader_one_state = Arc::clone(&state);
        let writer = thread::spawn(move || writer_state.announce());
        let reader_one = thread::spawn(move || reader_one_state.read_section());
        let reader_two = thread::spawn(move || state.read_section());

        writer.join().unwrap();
        let record_one = reader_one.join().unwrap();
        let record_two = reader_two.join().unwrap();
        assert_record(1, record_one);
        assert_record(2, record_two);
    });
}
