use loom::cell::UnsafeCell;
use loom::sync::atomic::{AtomicU64, Ordering::SeqCst};
use loom::sync::Arc;
use loom::thread;

const ID_MASK: u64 = (1_u64 << 48) - 1;

fn pack(id: u64, tag: u64) -> u64 {
    (tag << 48) | id
}

fn unpack(word: u64) -> (u64, u64) {
    (word & ID_MASK, word >> 48)
}

struct State {
    top: AtomicU64,
    next: [UnsafeCell<u64>; 2],
}

// Each slot has one producer writer. The observer reads only after all joins.
// Use Loom's tracked cell accesses so a conflicting access is reported separately.
unsafe impl Sync for State {}

#[derive(Clone, Copy, Default)]
struct List {
    head: u64,
    len: u64,
}

enum MoveResult {
    Local(List),
    Cutoff,
}

fn push(state: &State, id: u64, bound: usize) -> bool {
    let slot = &state.next[(id - 1) as usize];
    for _ in 0..bound {
        let old = state.top.load(SeqCst);
        let (head, tag) = unpack(old);
        slot.with_mut(|ptr| unsafe { *ptr = head });
        if state.top.compare_exchange(old, pack(id, tag + 1), SeqCst, SeqCst).is_ok() {
            return true;
        }
    }
    false
}

fn move_list(state: &State, bound: usize) -> MoveResult {
    let (_, len) = unpack(state.top.load(SeqCst));
    if len == 0 {
        return MoveResult::Local(List::default());
    }
    for _ in 0..bound {
        let old = state.top.load(SeqCst);
        let (head, len) = unpack(old);
        if head == 0 || state.top.compare_exchange(old, pack(0, 0), SeqCst, SeqCst).is_ok() {
            return MoveResult::Local(List { head, len });
        }
    }
    MoveResult::Cutoff
}

fn walk(state: &State, mut head: u64, counts: &mut [usize; 2]) -> (bool, u64) {
    let mut len = 0;
    for _ in 0..2 {
        let index = match head {
            0 => return (true, len),
            1 => 0,
            2 => 1,
            _ => return (false, len),
        };
        counts[index] += 1;
        len += 1;
        head = state.next[index].with(|ptr| unsafe { *ptr });
    }
    (head == 0, len)
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    builder.check(move || {
        let state = Arc::new(State {
            top: AtomicU64::new(pack(0, 0)),
            next: [UnsafeCell::new(0), UnsafeCell::new(0)],
        });

        let first_state = Arc::clone(&state);
        let second_state = Arc::clone(&state);
        let owner_state = Arc::clone(&state);
        let first = thread::spawn(move || push(&first_state, 1, bound));
        let second = thread::spawn(move || push(&second_state, 2, bound));
        let owner = thread::spawn(move || move_list(&owner_state, bound));

        let first_done = first.join().unwrap();
        let second_done = second.join().unwrap();
        let owner_result = owner.join().unwrap();
        let (local, owner_done) = match owner_result {
            MoveResult::Local(list) => (list, true),
            MoveResult::Cutoff => (List::default(), false),
        };
        let (remote_head, remote_tag) = unpack(state.top.load(SeqCst));
        let mut counts = [0; 2];
        let (local_terminated, local_count) = walk(&state, local.head, &mut counts);
        let (remote_terminated, remote_count) = walk(&state, remote_head, &mut counts);

        if first_done && second_done && owner_done {
            assert!(local_terminated && remote_terminated, "P1-3M8W: list must terminate");
            assert_eq!(local_count, local.len, "P1-3M8W: local length");
            assert_eq!(remote_count, remote_tag, "P1-3M8W: remote length");
            assert_eq!(counts, [1, 1], "P1-3M8W: block multiset");
        }
    });
}