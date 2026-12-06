use loom::cell::UnsafeCell;
use loom::model::Builder;
use loom::sync::atomic::{AtomicU64, Ordering, Ordering::SeqCst};
use loom::{sync::Arc, thread};

const ID_BITS: u32 = 48;
const ID_MASK: u64 = (1 << ID_BITS) - 1;
const BLOCKS: usize = 2;

#[derive(Clone, Copy)]
struct TopOrder {
    load: Ordering,
    success: Ordering,
    failure: Ordering,
}

const SC: TopOrder = TopOrder {
    load: SeqCst,
    success: SeqCst,
    failure: SeqCst,
};

const PUSH_ORDER: TopOrder = SC;
const MOVE_ORDER: TopOrder = SC;
const GUARD_ORDER: Ordering = SeqCst;

fn pack(id: u64, tag: u64) -> u64 {
    (tag << ID_BITS) | id
}

fn unpack(word: u64) -> (u64, u64) {
    (word & ID_MASK, word >> ID_BITS)
}

struct State {
    top: AtomicU64,
    next: [UnsafeCell<u64>; BLOCKS],
}

// Each next slot has a single producer; list observation starts after joins.
// Use Loom's tracked cell access for every ordinary shared read and write.
unsafe impl Sync for State {}

impl State {
    fn new() -> Self {
        Self {
            top: AtomicU64::new(pack(0, 0)),
            next: std::array::from_fn(|_| UnsafeCell::new(0)),
        }
    }

    fn replace_top(&self, old: u64, new: u64, order: TopOrder) -> bool {
        self.top
            .compare_exchange(old, new, order.success, order.failure)
            .is_ok()
    }

    fn push(&self, slot: usize, bound: usize) -> End {
        let id = slot as u64 + 1;
        for _ in 0..bound {
            let old = self.top.load(PUSH_ORDER.load);
            let (head, tag) = unpack(old);
            self.next[slot].with_mut(|ptr| unsafe { *ptr = head });
            if self.replace_top(old, pack(id, tag + 1), PUSH_ORDER) {
                return End::Done;
            }
        }
        End::Cutoff
    }

    fn move_to_local(&self, bound: usize) -> (Local, End) {
        let mut local = Local { head: 0, len: 0 };
        if unpack(self.top.load(GUARD_ORDER)).1 == 0 {
            return (local, End::Done);
        }
        for _ in 0..bound {
            let old = self.top.load(MOVE_ORDER.load);
            let (head, tag) = unpack(old);
            if head == 0 || self.replace_top(old, pack(0, 0), MOVE_ORDER) {
                local.head = head;
                local.len = tag + u64::from(head != 0);
                return (local, End::Done);
            }
        }
        (local, End::Cutoff)
    }

    fn walk(&self, mut head: u64) -> Walk {
        let mut walk = Walk {
            counts: [0; BLOCKS],
            len: 0,
            tail: head,
        };
        for _ in 0..BLOCKS {
            if !(1..=BLOCKS as u64).contains(&head) {
                break;
            }
            let slot = head as usize - 1;
            walk.counts[slot] += 1;
            walk.len += 1;
            head = self.next[slot].with(|ptr| unsafe { *ptr });
        }
        walk.tail = head;
        walk
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum End {
    Done,
    Cutoff,
}

#[derive(Debug)]
struct Local {
    head: u64,
    len: u64,
}

#[derive(Debug)]
struct Walk {
    counts: [usize; BLOCKS],
    len: u64,
    tail: u64,
}

#[derive(Debug)]
struct Observation {
    ends: [End; 3],
    remote_head: u64,
    remote_tag: u64,
    local: Local,
    lists: Option<(Walk, Walk)>,
}

impl Observation {
    fn assert_postcondition(&self) {
        let Some((remote, local)) = &self.lists else {
            return;
        };
        assert_eq!(remote.tail, 0, "remote must terminate: {self:?}");
        assert_eq!(local.tail, 0, "local must terminate: {self:?}");
        for slot in 0..BLOCKS {
            assert_eq!(
                remote.counts[slot] + local.counts[slot],
                1,
                "each block must occur once: {self:?}"
            );
        }
        assert_eq!(remote.len, self.remote_tag, "remote length/tag: {self:?}");
        assert_eq!(local.len, self.local.len, "local length/local_len: {self:?}");
    }
}

fn run(bound: usize) -> Observation {
    let state = Arc::new(State::new());
    let producers = std::array::from_fn::<_, BLOCKS, _>(|slot| {
        let state = Arc::clone(&state);
        thread::spawn(move || state.push(slot, bound))
    });
    let owner = {
        let state = Arc::clone(&state);
        thread::spawn(move || state.move_to_local(bound))
    };
    let [first, second] = producers.map(|producer| producer.join().unwrap());
    let (local, owner_end) = owner.join().unwrap();

    let ends = [first, second, owner_end];
    let (remote_head, remote_tag) = unpack(state.top.load(SeqCst));
    let lists = if ends.contains(&End::Cutoff) {
        None
    } else {
        Some((state.walk(remote_head), state.walk(local.head)))
    };
    Observation {
        ends,
        remote_head,
        remote_tag,
        local,
        lists,
    }
}

pub fn check(bound: usize) {
    assert!(bound > 0, "attempt bound must be positive");
    let mut builder = Builder::new();
    builder.max_threads = 4;
    builder.max_branches = 1_000;
    builder.preemption_bound = None;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    builder.check(move || {
        let observation = run(bound);
        let _partial_state = (observation.ends, observation.remote_head);
    });
    println!("Loom shared-access race pass completed");

    builder.check(move || run(bound).assert_postcondition());
}