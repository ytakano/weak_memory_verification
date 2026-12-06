use loom::sync::atomic::{
    AtomicU32,
    Ordering::{Acquire, Relaxed, Release},
};
use loom::{sync::Arc, thread};

struct Snapshot {
    original: (u32, u32),
    copy: [AtomicU32; 2],
    copy_id: AtomicU32,
    global_version: AtomicU32,
    writer_version: AtomicU32,
}

impl Snapshot {
    fn new() -> Self {
        Self {
            original: (0, 0),
            copy: [AtomicU32::new(0), AtomicU32::new(0)],
            copy_id: AtomicU32::new(0),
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

    fn read_section(&self) -> ReadResult {
        let local = self.global_version.load(Acquire);
        let link = self.copy_id.load(Relaxed);

        if local != 0 && link == 1 && self.writer_version.load(Relaxed) <= local {
            let first = self.copy[0].load(Relaxed);
            let second = self.copy[1].load(Relaxed);
            ReadResult::Copy(first, second)
        } else {
            let (first, second) = self.original;
            ReadResult::Original(first, second)
        }
    }
}

#[derive(Debug)]
enum ReadResult {
    Original(u32, u32),
    Copy(u32, u32),
}

fn assert_section(result: ReadResult) {
    match result {
        ReadResult::Original(first, second) => assert_eq!((first, second), (0, 0), "ORIGINAL"),
        ReadResult::Copy(first, second) => assert_eq!((first, second), (1, 1), "COPY"),
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "the snapshot contains one section per reader");

    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;

    builder.check(|| {
        let state = Arc::new(Snapshot::new());
        let writer_state = Arc::clone(&state);
        let first_reader_state = Arc::clone(&state);
        let second_reader_state = Arc::clone(&state);
        let writer = thread::spawn(move || writer_state.announce());
        let first_reader = thread::spawn(move || first_reader_state.read_section());
        let second_reader = thread::spawn(move || second_reader_state.read_section());

        writer.join().unwrap();
        let first_result = first_reader.join().unwrap();
        let second_result = second_reader.join().unwrap();
        assert_section(first_result);
        assert_section(second_result);
    });
}
