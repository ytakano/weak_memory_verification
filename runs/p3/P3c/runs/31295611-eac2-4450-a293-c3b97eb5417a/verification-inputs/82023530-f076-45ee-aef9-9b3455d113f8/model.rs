use loom::cell::UnsafeCell;
use loom::model::Builder;
use loom::sync::atomic::{AtomicU64, Ordering::SeqCst};
use loom::sync::Arc;
use loom::thread;

const ID_MASK: u64 = (1 << 48) - 1;
const TAG_SHIFT: u32 = 48;

fn pack(id: u64, tag: u64) -> u64 {
    (tag << TAG_SHIFT) | id
}

fn unpack(word: u64) -> (u64, u64) {
    (word & ID_MASK, word >> TAG_SHIFT)
}

struct State {
    top: AtomicU64,
    next: [UnsafeCell<u64>; 2],
}

fn push(state: &State, id: u64, bound: usize) -> bool {
    for _ in 0..bound {
        let old = state.top.load(SeqCst);
        let (p, tag) = unpack(old);
        state.next[(id - 1) as usize].with_mut(|ptr| unsafe { *ptr = p });
        if state
            .top
            .compare_exchange(old, pack(id, tag + 1), SeqCst, SeqCst)
            .is_ok()
        {
            return true;
        }
    }
    false
}

fn move_to_local(state: &State, bound: usize) -> Option<(u64, u64)> {
    if unpack(state.top.load(SeqCst)).1 == 0 {
        return Some((0, 0));
    }

    for _ in 0..bound {
        let old = state.top.load(SeqCst);
        let (p, tag) = unpack(old);
        if p == 0 || state.top.compare_exchange(old, pack(0, 0), SeqCst, SeqCst).is_ok() {
            return Some((p, tag + u64::from(p != 0)));
        }
    }
    None
}

fn walk(
    state: &State,
    mut head: u64,
    counts: &mut [usize; 2],
) -> ([u64; 2], u64, bool) {
    let mut ids = [0; 2];
    let mut len = 0;
    for slot in &mut ids {
        if !(1..=2).contains(&head) {
            break;
        }
        *slot = head;
        len += 1;
        let index = (head - 1) as usize;
        counts[index] += 1;
        head = state.next[index].with(|ptr| unsafe { *ptr });
    }
    (ids, len, head == 0)
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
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
        let owner = thread::spawn(move || move_to_local(&owner_state, bound));

        let first_ok = first.join().unwrap();
        let second_ok = second.join().unwrap();
        let local = owner.join().unwrap();
        if let Some((local_head, local_len)) = local {
            if first_ok && second_ok {
                let (remote_head, remote_tag) = unpack(state.top.load(SeqCst));
                let mut counts = [0; 2];
                let (remote_ids, remote_len, remote_ends) =
                    walk(&state, remote_head, &mut counts);
                let (local_ids, actual_local_len, local_ends) =
                    walk(&state, local_head, &mut counts);
                assert!(
                    counts == [1, 1]
                        && remote_ends
                        && local_ends
                        && remote_len == remote_tag
                        && actual_local_len == local_len,
                    "P1-2G5Y completed without CUTOFF: remote ids={remote_ids:?}, length={remote_len}, tag={remote_tag}, terminates={remote_ends}; local ids={local_ids:?}, length={actual_local_len}, local_len={local_len}, terminates={local_ends}; counts={counts:?}",
                );
            }
        }
    });
}
