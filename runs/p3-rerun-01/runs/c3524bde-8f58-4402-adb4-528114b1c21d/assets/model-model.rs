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

impl State {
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

    fn read_section(&self) -> Observation {
        let local = self.global_version.load(Acquire);
        let link = self.copy_id.load(Relaxed);
        if local != 0 && link == 1 && self.writer_version.load(Relaxed) <= local {
            let first = self.copy[0].load(Relaxed);
            let second = self.copy[1].load(Relaxed);
            Observation::Copy([first, second])
        } else {
            Observation::Original([0, 0])
        }
    }
}

enum Observation {
    Original([u32; 2]),
    Copy([u32; 2]),
}

impl Observation {
    fn assert_contract(self, reader: usize) {
        match self {
            Self::Original(values) => assert_eq!(values, [0, 0], "reader {reader}: ORIGINAL"),
            Self::Copy(values) => assert_eq!(values, [1, 1], "reader {reader}: COPY"),
        }
    }
}

pub fn check(bound: usize) {
    // bound counts reader sections. Each reader runs one section.
    assert!((1..=2).contains(&bound), "expected one or two readers");

    let mut builder = Builder::new();
    builder.max_threads = bound + 2; // model driver, writer, and readers
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;

    builder.check(move || {
        let state = Arc::new(State::new());
        let writer_state = Arc::clone(&state);
        let reader_states: Vec<_> = (0..bound).map(|_| Arc::clone(&state)).collect();

        let writer = thread::spawn(move || writer_state.announce());
        let readers: Vec<_> = reader_states
            .into_iter()
            .enumerate()
            .map(|(reader, state)| {
                thread::spawn(move || state.read_section().assert_contract(reader + 1))
            })
            .collect();

        writer.join().unwrap();
        for reader in readers {
            reader.join().unwrap();
        }
    });
}
