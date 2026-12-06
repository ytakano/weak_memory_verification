use loom::{
    cell::UnsafeCell,
    model::Builder,
    sync::{atomic::{AtomicU64, Ordering::SeqCst}, Arc},
    thread,
};
use std::sync::{Arc as ReportArc, Mutex as ReportMutex};

const NODE_COUNT: usize = 2;
const ID_BITS: u32 = 48;
const ID_MASK: u64 = (1_u64 << ID_BITS) - 1;

fn unpack(word: u64) -> (u64, u16) {
    (word & ID_MASK, (word >> ID_BITS) as u16)
}

fn pack(id: u64, tag: u16) -> u64 {
    ((tag as u64) << ID_BITS) | id
}

struct State {
    top: AtomicU64,
    next: [UnsafeCell<u64>; NODE_COUNT],
}

// Each link has one producer and is read only after all workers join.
// Loom's tracked cell checks those accesses in every explored execution.
unsafe impl Sync for State {}

impl State {
    fn new() -> Self {
        Self {
            top: AtomicU64::new(0),
            next: std::array::from_fn(|_| UnsafeCell::new(0)),
        }
    }

    fn push(&self, id: u64, bound: usize) -> AttemptResult {
        for attempts in 1..=bound {
            let old = self.top.load(SeqCst);
            let (head, tag) = unpack(old);
            self.next[id as usize - 1].with_mut(|ptr| unsafe { *ptr = head });
            let new = pack(id, tag.checked_add(1).expect("tag cannot wrap"));
            if self.top.compare_exchange(old, new, SeqCst, SeqCst).is_ok() {
                return AttemptResult { status: Status::Returned, attempts };
            }
        }
        AttemptResult { status: Status::Cutoff, attempts: bound }
    }

    fn move_once(&self, bound: usize) -> (AttemptResult, Local) {
        let mut local = Local::default();
        if unpack(self.top.load(SeqCst)).1 == 0 {
            return (AttemptResult { status: Status::Returned, attempts: 0 }, local);
        }
        for attempts in 1..=bound {
            let old = self.top.load(SeqCst);
            let (head, tag) = unpack(old);
            if head == 0
                || self.top.compare_exchange(old, pack(0, 0), SeqCst, SeqCst).is_ok()
            {
                local = Local { head, len: usize::from(tag) };
                return (AttemptResult { status: Status::Returned, attempts }, local);
            }
        }
        (AttemptResult { status: Status::Cutoff, attempts: bound }, local)
    }

    fn walk(&self, mut head: u64) -> Walk {
        let mut walk = Walk::default();
        while head != 0 && walk.len < NODE_COUNT {
            if head > NODE_COUNT as u64 {
                return walk;
            }
            walk.counts[head as usize - 1] += 1;
            walk.len += 1;
            head = self.next[head as usize - 1].with(|ptr| unsafe { *ptr });
        }
        walk.terminated = head == 0;
        walk
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Status {
    Returned,
    Cutoff,
}

#[derive(Clone, Copy, Debug)]
struct AttemptResult {
    status: Status,
    attempts: usize,
}

#[derive(Clone, Copy, Debug, Default)]
struct Local {
    head: u64,
    len: usize,
}

#[derive(Clone, Copy, Debug)]
struct Observation {
    pushes: [AttemptResult; NODE_COUNT],
    owner: AttemptResult,
    remote_head: u64,
    remote_tag: u16,
    local: Local,
}

impl Observation {
    fn has_cutoff(self) -> bool {
        self.owner.status == Status::Cutoff
            || self.pushes.iter().any(|push| push.status == Status::Cutoff)
    }
}

#[derive(Clone, Copy, Debug, Default)]
struct Walk {
    terminated: bool,
    len: usize,
    counts: [usize; NODE_COUNT],
}

#[derive(Clone, Copy, Debug, Default)]
struct Failure {
    remote_termination: bool,
    local_termination: bool,
    ids: bool,
    remote_length: bool,
    local_length: bool,
}

impl Failure {
    fn any(self) -> bool {
        self.remote_termination || self.local_termination || self.ids
            || self.remote_length || self.local_length
    }
}

#[derive(Debug, Default)]
struct FailureCounts {
    remote_termination: usize,
    local_termination: usize,
    ids: usize,
    remote_length: usize,
    local_length: usize,
}

impl FailureCounts {
    fn record(&mut self, failure: Failure) {
        self.remote_termination += usize::from(failure.remote_termination);
        self.local_termination += usize::from(failure.local_termination);
        self.ids += usize::from(failure.ids);
        self.remote_length += usize::from(failure.remote_length);
        self.local_length += usize::from(failure.local_length);
    }
}

#[derive(Debug, Default)]
struct Report {
    complete: usize,
    cutoff: usize,
    first_cutoff: Option<Observation>,
    returned_on_bound: [usize; NODE_COUNT + 1],
    failures: usize,
    failures_by_property: FailureCounts,
    first_failure: Option<(Observation, Walk, Walk, Failure)>,
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let report = ReportArc::new(ReportMutex::new(Report::default()));
    let collected = ReportArc::clone(&report);
    let mut builder = Builder::new();
    builder.max_threads = 4; // main, two producers, and the span owner
    builder.max_branches = 1_000;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.checkpoint_interval = 20_000;
    builder.expect_explicit_explore = false;
    builder.location = false;
    builder.log = false;
    eprintln!("{builder:?}");

    builder.check(move || {
        let state = Arc::new(State::new());
        let producer_one = Arc::clone(&state);
        let producer_two = Arc::clone(&state);
        let span_owner = Arc::clone(&state);
        let one = thread::spawn(move || producer_one.push(1, bound));
        let two = thread::spawn(move || producer_two.push(2, bound));
        let owner = thread::spawn(move || span_owner.move_once(bound));

        let pushes = [one.join().unwrap(), two.join().unwrap()];
        let (owner, local) = owner.join().unwrap();
        let (remote_head, remote_tag) = unpack(state.top.load(SeqCst));
        let observed = Observation { pushes, owner, remote_head, remote_tag, local };

        let results = [pushes[0], pushes[1], owner];
        let returned_on_bound = results.map(|result| {
            usize::from(result.status == Status::Returned && result.attempts == bound)
        });
        if observed.has_cutoff() {
            let mut report = collected.lock().unwrap();
            report.cutoff += 1;
            for (total, count) in report.returned_on_bound.iter_mut().zip(returned_on_bound) {
                *total += count;
            }
            report.first_cutoff.get_or_insert(observed);
            return;
        }

        let remote = state.walk(observed.remote_head);
        let local = state.walk(observed.local.head);
        let failure = Failure {
            remote_termination: !remote.terminated,
            local_termination: !local.terminated,
            ids: (0..NODE_COUNT).any(|id| remote.counts[id] + local.counts[id] != 1),
            remote_length: remote.len != usize::from(observed.remote_tag),
            local_length: local.len != observed.local.len,
        };
        // Accumulate only after all modeled accesses in this execution.
        let mut report = collected.lock().unwrap();
        report.complete += 1;
        for (total, count) in report.returned_on_bound.iter_mut().zip(returned_on_bound) {
            *total += count;
        }
        report.failures_by_property.record(failure);
        if failure.any() {
            report.failures += 1;
            report.first_failure.get_or_insert((observed, remote, local, failure));
        }
    });

    let report = report.lock().unwrap();
    eprintln!("completed Loom exploration with no tracked race: {report:?}");
    assert!(report.complete + report.cutoff > 0);
    assert_eq!(report.failures, 0, "postconditions violated: {report:?}");
}
