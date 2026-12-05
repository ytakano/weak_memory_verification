use loom::sync::atomic::AtomicU32;
use loom::sync::atomic::Ordering::{self, Acquire, Relaxed, Release};
use loom::sync::Arc;
use loom::thread;

const ORIGINAL: (u32, u32) = (0, 0);
const PUBLISHED_COPY: (u32, u32) = (1, 1);

#[derive(Clone, Copy)]
struct Orders {
    copy_id: Ordering,
    copy: [Ordering; 2],
    writer_version: Ordering,
    global_version: Ordering,
}

const ANNOUNCE: Orders = Orders {
    copy_id: Relaxed,
    copy: [Relaxed, Relaxed],
    writer_version: Relaxed,
    global_version: Release,
};

const OBSERVE: Orders = Orders {
    copy_id: Relaxed,
    copy: [Relaxed, Relaxed],
    writer_version: Relaxed,
    global_version: Acquire,
};

struct Snapshot {
    copy_id: AtomicU32,
    copy: [AtomicU32; 2],
    writer_version: AtomicU32,
    global_version: AtomicU32,
}

#[derive(Debug, PartialEq, Eq)]
enum Observation {
    Original((u32, u32)),
    Copy((u32, u32)),
}

impl Snapshot {
    fn new() -> Self {
        Self {
            copy_id: AtomicU32::new(0),
            copy: [AtomicU32::new(0), AtomicU32::new(0)],
            writer_version: AtomicU32::new(2),
            global_version: AtomicU32::new(0),
        }
    }

    fn announce(&self, order: Orders) {
        self.copy_id.store(1, order.copy_id);
        self.copy[0].store(PUBLISHED_COPY.0, order.copy[0]);
        self.copy[1].store(PUBLISHED_COPY.1, order.copy[1]);
        self.writer_version.store(1, order.writer_version);
        self.global_version.store(1, order.global_version);
    }

    fn read(&self, order: Orders) -> Observation {
        let local = self.global_version.load(order.global_version);
        let link = self.copy_id.load(order.copy_id);
        if local != 0 && link == 1 && self.writer_version.load(order.writer_version) <= local {
            let first = self.copy[0].load(order.copy[0]);
            let second = self.copy[1].load(order.copy[1]);
            Observation::Copy((first, second))
        } else {
            Observation::Original(ORIGINAL)
        }
    }
}

fn assert_observation(reader: usize, observation: Observation) {
    match observation {
        Observation::Original(values) => assert_eq!(values, (0, 0), "reader {reader} selected ORIGINAL"),
        Observation::Copy(values) => assert_eq!(values, (1, 1), "reader {reader} selected COPY"),
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 1, "the snapshot has one announce and one read section per reader");

    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.check(|| {
        let snapshot = Arc::new(Snapshot::new());
        let writer_state = Arc::clone(&snapshot);
        let reader1_state = Arc::clone(&snapshot);
        let reader2_state = Arc::clone(&snapshot);
        let writer = thread::spawn(move || writer_state.announce(ANNOUNCE));
        let reader1 = thread::spawn(move || reader1_state.read(OBSERVE));
        let reader2 = thread::spawn(move || reader2_state.read(OBSERVE));

        writer.join().unwrap();
        let first = reader1.join().unwrap();
        let second = reader2.join().unwrap();
        assert_observation(1, first);
        assert_observation(2, second);
    });
}
