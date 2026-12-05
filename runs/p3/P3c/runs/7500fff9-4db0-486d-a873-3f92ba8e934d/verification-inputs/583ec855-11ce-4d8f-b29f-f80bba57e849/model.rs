use loom::cell::UnsafeCell;
use loom::model::Builder;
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

// Each next slot has one writer. The observer reads only after all joins.
unsafe impl Sync for State {}

impl State {
    fn new() -> Self {
        Self {
            top: AtomicU64::new(0),
            next: [UnsafeCell::new(0), UnsafeCell::new(0)],
        }
    }

    fn push(&self, id: u64, bound: usize) -> Option<(usize, u64)> {
        for attempt in 1..=bound {
            let old = self.top.load(SeqCst);
            let (head, tag) = unpack(old);
            self.next[id as usize - 1].with_mut(|ptr| unsafe { *ptr = head });
            if self.top.compare_exchange(old, pack(id, tag + 1), SeqCst, SeqCst).is_ok() {
                return Some((attempt, old));
            }
        }
        None
    }

    fn move_to_local(&self, bound: usize) -> Option<((u64, u64), u64, usize)> {
        let gate = self.top.load(SeqCst);
        if unpack(gate).1 == 0 {
            return Some(((0, 0), gate, 0));
        }
        for attempt in 1..=bound {
            let old = self.top.load(SeqCst);
            let (head, tag) = unpack(old);
            if head == 0 || self.top.compare_exchange(old, 0, SeqCst, SeqCst).is_ok() {
                return Some(((head, tag + u64::from(head != 0)), gate, attempt));
            }
        }
        None
    }

    fn scan(&self, mut head: u64) -> Scan {
        let mut ids = [0; 2];
        let mut len = 0;
        while len < ids.len() && (1..=2).contains(&head) {
            ids[len] = head;
            len += 1;
            head = self.next[head as usize - 1].with(|ptr| unsafe { *ptr });
        }
        Scan { ids, len, tail: head }
    }
}

#[derive(Debug)]
struct Scan {
    ids: [u64; 2],
    len: usize,
    tail: u64,
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3, "P1-2G5Y contract uses three attempts per loop");
    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;

    builder.check(move || {
        let state = Arc::new(State::new());
        let for_p1 = Arc::clone(&state);
        let for_owner = Arc::clone(&state);
        let for_p2 = Arc::clone(&state);
        let p1 = thread::spawn(move || for_p1.push(1, bound));
        let owner = thread::spawn(move || for_owner.move_to_local(bound));
        let p2 = thread::spawn(move || for_p2.push(2, bound));

        let pushed1 = p1.join().unwrap();
        let moved = owner.join().unwrap();
        let pushed2 = p2.join().unwrap();
        if let (Some(push1), Some(((local_head, local_len), gate, move_attempt)), Some(push2)) =
            (pushed1, moved, pushed2)
        {
            let (remote_head, remote_tag) = unpack(state.top.load(SeqCst));
            let remote = state.scan(remote_head);
            let local = state.scan(local_head);
            let mut ids = [remote.ids[0], remote.ids[1], local.ids[0], local.ids[1]];
            ids.sort_unstable();
            assert!(
                remote.tail == 0 && local.tail == 0 && ids == [0, 0, 1, 2]
                    && remote.len as u64 == remote_tag && local.len as u64 == local_len,
                "P1-2G5Y property violation: remote={remote:?} remote_tag={remote_tag}; \
                 local={local:?} local_len={local_len}; push1={push1:?} gate={gate:#x} \
                 move_attempt={move_attempt} push2={push2:?}"
            );
        }
    });
}