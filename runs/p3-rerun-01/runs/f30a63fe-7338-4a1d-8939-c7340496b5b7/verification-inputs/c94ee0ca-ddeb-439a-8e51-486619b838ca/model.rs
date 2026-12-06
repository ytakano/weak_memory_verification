use loom::model::Builder;
use loom::sync::atomic::{AtomicU32, Ordering::{Acquire, Relaxed}};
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
        self.global_version.store(1, Relaxed);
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

#[derive(Debug)]
enum Observation {
    Original([u32; 2]),
    Copy([u32; 2]),
}

impl Observation {
    fn satisfies_contract(&self) -> bool {
        match self {
            Self::Original(values) => *values == [0, 0],
            Self::Copy(values) => *values == [1, 1],
        }
    }
}

pub fn check(bound: usize) {
    // bound counts reader sections. Each reader runs one section.
    assert_eq!(bound, 2, "the snapshot has exactly two readers");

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
            .map(|state| thread::spawn(move || state.read_section()))
            .collect();

        writer.join().unwrap();
        let observations: Vec<_> = readers
            .into_iter()
            .map(|reader| reader.join().unwrap())
            .collect();
        for (index, observation) in observations.iter().enumerate() {
            let reader = index + 1;
            assert!(
                observation.satisfies_contract(),
                "reader {reader} violates the contract: {observations:?}"
            );
        }
    });
}
