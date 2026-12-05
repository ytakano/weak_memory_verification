use loom::sync::atomic::{
    AtomicU32,
    Ordering::{Acquire, Relaxed},
};
use loom::sync::Arc;
use loom::thread;

struct State {
    copy_id: AtomicU32,
    copy0: AtomicU32,
    copy1: AtomicU32,
    writer_version: AtomicU32,
    global_version: AtomicU32,
}

#[derive(Debug)]
enum Selection {
    Original,
    Copy,
}

#[derive(Debug)]
struct Observation {
    local: u32,
    link: u32,
    writer_version: Option<u32>,
    selection: Selection,
    values: (u32, u32),
}

impl Observation {
    fn satisfies_property(&self) -> bool {
        let expected = match self.selection {
            Selection::Original => (0, 0),
            Selection::Copy => (1, 1),
        };
        self.values == expected
    }
}

fn read_section(state: &State) -> Observation {
    let local = state.global_version.load(Acquire);
    let link = state.copy_id.load(Relaxed);
    let writer_version = if local != 0 && link == 1 {
        Some(state.writer_version.load(Relaxed))
    } else {
        None
    };
    let (selection, values) = match writer_version {
        Some(version) if version <= local => (
            Selection::Copy,
            (state.copy0.load(Relaxed), state.copy1.load(Relaxed)),
        ),
        _ => (Selection::Original, (0, 0)),
    };
    Observation { local, link, writer_version, selection, values }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "bound is one read section per reader and one announce");
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.check(|| {
        let state = Arc::new(State {
            copy_id: AtomicU32::new(0),
            copy0: AtomicU32::new(0),
            copy1: AtomicU32::new(0),
            writer_version: AtomicU32::new(2),
            global_version: AtomicU32::new(0),
        });
        let writer_state = Arc::clone(&state);
        let reader1_state = Arc::clone(&state);
        let reader2_state = Arc::clone(&state);

        let writer = thread::spawn(move || {
            writer_state.copy_id.store(1, Relaxed);
            writer_state.copy0.store(1, Relaxed);
            writer_state.copy1.store(1, Relaxed);
            writer_state.writer_version.store(1, Relaxed);
            writer_state.global_version.store(1, Relaxed);
        });
        let reader1 = thread::spawn(move || read_section(&reader1_state));
        let reader2 = thread::spawn(move || read_section(&reader2_state));

        writer.join().unwrap();
        let first = reader1.join().unwrap();
        let second = reader2.join().unwrap();
        assert!(
            first.satisfies_property() && second.satisfies_property(),
            "P1-9C3N selected value mismatch: reader1={first:?}; reader2={second:?}"
        );
    });
}
