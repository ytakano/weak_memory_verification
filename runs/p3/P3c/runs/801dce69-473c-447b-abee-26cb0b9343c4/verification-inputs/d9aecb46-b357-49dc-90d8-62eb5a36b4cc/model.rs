use loom::cell::UnsafeCell;
use loom::sync::atomic::{AtomicU64, Ordering::SeqCst};
use loom::sync::Arc;
use loom::thread;

const ID_MASK: u64 = (1_u64 << 48) - 1;
const NODES: usize = 2;

struct State {
    top: AtomicU64,
    next: [UnsafeCell<u64>; NODES],
}

// Each producer writes its own slot. The observer reads after both joins.
unsafe impl Sync for State {}

#[derive(Debug)]
enum MoveResult {
    Done { head: u64, len: u64 },
    Cutoff,
}

fn pack(id: u64, tag: u64) -> u64 {
    (tag << 48) | id
}

fn unpack(word: u64) -> (u64, u64) {
    (word & ID_MASK, word >> 48)
}

impl State {
    fn push(&self, id: usize, bound: usize) -> bool {
        for _ in 0..bound {
            let old = self.top.load(SeqCst);
            let (head, tag) = unpack(old);
            self.next[id - 1].with_mut(|slot| unsafe { *slot = head });
            let new = pack(id as u64, tag + 1);
            if self.top.compare_exchange(old, new, SeqCst, SeqCst).is_ok() {
                return true;
            }
        }
        false
    }

    fn move_to_local(&self, bound: usize) -> MoveResult {
        let (_, length) = unpack(self.top.load(SeqCst));
        if length == 0 {
            return MoveResult::Done { head: 0, len: 0 };
        }
        for _ in 0..bound {
            let old = self.top.load(SeqCst);
            let (head, tag) = unpack(old);
            if head == 0
                || self.top.compare_exchange(old, pack(0, 0), SeqCst, SeqCst).is_ok()
            {
                return MoveResult::Done { head, len: tag };
            }
        }
        MoveResult::Cutoff
    }

    fn observe(&self, mut head: u64, len: u64, counts: &mut [usize; NODES]) {
        let mut visited = 0;
        for _ in 0..NODES {
            if head == 0 {
                break;
            }
            assert!((1..=NODES as u64).contains(&head), "unknown node ID");
            let index = head as usize - 1;
            counts[index] += 1;
            visited += 1;
            head = self.next[index].with(|slot| unsafe { *slot });
        }
        assert_eq!(head, 0, "list has no zero terminator within two nodes");
        assert_eq!(visited, len, "list length differs from tag");
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3);
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;
    eprintln!("attempts per operation: {bound}, Loom builder: {builder:?}");
    builder.check(move || {
        let state = Arc::new(State {
            top: AtomicU64::new(pack(0, 0)),
            next: [UnsafeCell::new(0), UnsafeCell::new(0)],
        });
        let first = Arc::clone(&state);
        let second = Arc::clone(&state);
        let owner = Arc::clone(&state);
        let first = thread::spawn(move || first.push(1, bound));
        let second = thread::spawn(move || second.push(2, bound));
        let owner = thread::spawn(move || owner.move_to_local(bound));

        let first_done = first.join().unwrap();
        let second_done = second.join().unwrap();
        let local = owner.join().unwrap();
        if let (true, true, MoveResult::Done { head, len }) = (first_done, second_done, local) {
            let (remote_head, remote_len) = unpack(state.top.load(SeqCst));
            let mut counts = [0; NODES];
            state.observe(head, len, &mut counts);
            state.observe(remote_head, remote_len, &mut counts);
            assert_eq!(counts, [1, 1], "ID multiset differs from {1, 2}");
        }
    });
    eprintln!("Loom builder returned after exploration");
}
