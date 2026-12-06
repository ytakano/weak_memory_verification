use loom::sync::atomic::{AtomicU64, Ordering};
use loom::sync::atomic::Ordering::{Acquire, AcqRel, Relaxed, Release, SeqCst};
use loom::sync::Arc;
use loom::thread;
use std::sync::atomic::AtomicUsize;

const READERS: usize = 2;
const ACTIVE: u64 = 1;
const ATTACHMENT: [u64; READERS] = [2, 3];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Token {
    X,
    Y,
    Z,
}

const BATCH: [Token; 3] = [Token::X, Token::Y, Token::Z];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Location {
    Slot(usize),
    Refs,
}

#[derive(Clone, Copy, Debug)]
enum Event {
    Access {
        at: Location,
        old: u64,
        write: Option<u64>,
        order: Ordering,
    },
    Return([Token; 3]),
}

type Log = Vec<Event>;

fn access(log: &mut Log, at: Location, old: u64, write: Option<u64>, order: Ordering) {
    log.push(Event::Access { at, old, write, order });
}

struct State {
    slot: [AtomicU64; READERS],
    refs: AtomicU64,
}

impl State {
    fn new() -> Self {
        Self {
            slot: std::array::from_fn(|_| AtomicU64::new(ACTIVE)),
            refs: AtomicU64::new(0),
        }
    }

    fn leave(&self, reader: usize) -> Log {
        let mut log = Vec::new();
        let prev = self.slot[reader].swap(0, SeqCst);
        access(&mut log, Location::Slot(reader), prev, Some(0), SeqCst);
        if prev == ATTACHMENT[reader] {
            let old = self.refs.fetch_sub(1, AcqRel);
            access(&mut log, Location::Refs, old, Some(old.wrapping_sub(1)), AcqRel);
            if old == 1 {
                log.push(Event::Return(BATCH));
            }
        }
        log
    }

    fn retire(&self, bound: usize, spurious: usize) -> (Log, RetireStatus) {
        let mut log = Vec::new();
        let mut added = 0u64;
        for (reader, slot) in self.slot.iter().enumerate() {
            let mut prev = slot.load(Acquire);
            access(&mut log, Location::Slot(reader), prev, None, Acquire);

            for attempt in 0..bound {
                if prev == 0 {
                    break;
                }

                // A forced failure has exactly the read effect of a failed CAS.
                let failure_bit = reader * bound + attempt;
                let result = if spurious & (1usize << failure_bit) != 0 {
                    Err(slot.load(Acquire))
                } else {
                    slot.compare_exchange_weak(prev, ATTACHMENT[reader], AcqRel, Acquire)
                };
                match result {
                    Ok(old) => {
                        access(&mut log, Location::Slot(reader), old, Some(ATTACHMENT[reader]), AcqRel);
                        added += 1;
                        break;
                    }
                    Err(observed) => {
                        access(&mut log, Location::Slot(reader), observed, None, Acquire);
                        prev = observed;
                        if attempt + 1 == bound {
                            return (log, RetireStatus::Cutoff { reader, observed_zero: prev == 0 });
                        }
                    }
                }
            }
        }

        let old = self.refs.fetch_add(added, AcqRel);
        access(&mut log, Location::Refs, old, Some(old.wrapping_add(added)), AcqRel);
        if old == 0u64.wrapping_sub(added) {
            log.push(Event::Return(BATCH));
        }
        (log, RetireStatus::Completed)
    }
}

#[derive(Clone, Copy, Debug)]
enum RetireStatus {
    Completed,
    Cutoff { reader: usize, observed_zero: bool },
}

fn modification_order(events: &[Event], at: Location, initial: u64) -> (Vec<usize>, u64) {
    let mut writes: Vec<_> = events
        .iter()
        .enumerate()
        .filter_map(|(index, event)| match *event {
            Event::Access { at: loc, old, write: Some(new), .. } if loc == at => {
                Some((index, old, new))
            }
            _ => None,
        })
        .collect();

    let mut order = Vec::with_capacity(writes.len());
    let mut current = initial;
    while !writes.is_empty() {
        let mut matches = writes.iter().enumerate().filter(|(_, write)| write.1 == current);
        let (position, _) = matches.next().expect("missing RMW successor");
        assert!(matches.next().is_none(), "ambiguous RMW successor at {at:?}");
        let (index, _, new) = writes.swap_remove(position);
        order.push(index);
        current = new;
    }
    (order, current)
}

fn access_order(event: Event) -> Ordering {
    match event {
        Event::Access { order, .. } => order,
        Event::Return(_) => unreachable!(),
    }
}

fn add_synchronization(
    events: &[Event],
    hb: &mut [Vec<bool>],
    at: Location,
    order: &[usize],
    initial: u64,
) {
    for (reader, event) in events.iter().enumerate() {
        let Event::Access { at: loc, old, write, order: ordering } = *event else {
            continue;
        };
        if loc != at || !matches!(ordering, Acquire | AcqRel | SeqCst) {
            continue;
        }

        // Every write in these traces is an RMW. A source at position p
        // belongs to the release sequence of every release in order[..=p].
        let preceding_writes = if write.is_some() {
            order.iter().position(|&index| index == reader).unwrap()
        } else if old == initial {
            0
        } else {
            let mut candidates = order.iter().enumerate().filter(|&(_, &index)| {
                matches!(events[index], Event::Access { write: Some(value), .. } if value == old)
            });
            let (pos, _) = candidates.next().expect("missing read source");
            assert!(candidates.next().is_none(), "ambiguous read source");
            pos + 1
        };

        for &head in &order[..preceding_writes] {
            if matches!(access_order(events[head]), Release | AcqRel | SeqCst) {
                hb[head][reader] = true;
            }
        }
    }
}

fn check_logs(readers: [Log; READERS], retire: Log, joined_refs: Option<u64>) {
    let mut events = Vec::new();
    let mut exchanges = [0; READERS];
    let mut program_order = Vec::new();
    for (index, log) in readers.into_iter().chain(std::iter::once(retire)).enumerate() {
        if index < READERS {
            exchanges[index] = events.len();
        }
        let start = events.len();
        events.extend(log);
        program_order.extend((start + 1..events.len()).map(|i| (i - 1, i)));
    }

    let mut hb = vec![vec![false; events.len()]; events.len()];
    for (from, to) in program_order {
        hb[from][to] = true;
    }
    for reader in 0..READERS {
        let at = Location::Slot(reader);
        let (order, _) = modification_order(&events, at, ACTIVE);
        add_synchronization(&events, &mut hb, at, &order, ACTIVE);
    }
    let (refs_order, refs_final) = modification_order(&events, Location::Refs, 0);
    add_synchronization(&events, &mut hb, Location::Refs, &refs_order, 0);

    for via in 0..events.len() {
        for from in 0..events.len() {
            if hb[from][via] {
                for to in 0..events.len() {
                    if hb[via][to] {
                        hb[from][to] = true;
                    }
                }
            }
        }
    }

    let mut returns = 0;
    for (index, event) in events.iter().enumerate() {
        if let Event::Return(tokens) = *event {
            returns += 1;
            assert_eq!(tokens, BATCH);
            for (reader, &exchange) in exchanges.iter().enumerate() {
                assert!(hb[exchange][index], "reader {reader} exchange does not happen before RETURN in {events:?}");
            }
        }
    }
    assert!(returns <= 1, "duplicate RETURN in {events:?}");
    if let Some(refs) = joined_refs {
        assert_eq!(returns, 1, "completed path without exactly one RETURN in {events:?}");
        assert_eq!(refs, refs_final);
        assert_eq!(refs, 0, "completed path with outstanding refs in {events:?}");
    }
}

#[derive(Default)]
struct Coverage {
    completed: AtomicUsize,
    cutoff: [[AtomicUsize; 2]; READERS],
}

pub fn check(bound: usize) {
    assert!(bound > 0 && bound <= (usize::BITS as usize - 1) / READERS);
    let coverage = std::sync::Arc::new(Coverage::default());

    let mut builder = loom::model::Builder::new();
    builder.max_threads = READERS + 2;
    builder.max_branches = 256;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;

    for spurious in 0..(1usize << (READERS * bound)) {
        let coverage = std::sync::Arc::clone(&coverage);
        builder.check(move || {
            let state = Arc::new(State::new());
            let reader_states: [_; READERS] = std::array::from_fn(|_| Arc::clone(&state));
            let retire_state = Arc::clone(&state);
            let readers = reader_states
                .into_iter()
                .enumerate()
                .map(|(id, state)| thread::spawn(move || state.leave(id)))
                .collect::<Vec<_>>();
            let retire = thread::spawn(move || retire_state.retire(bound, spurious));

            let reader_logs: [Log; READERS] = readers
                .into_iter()
                .map(|handle| handle.join().unwrap())
                .collect::<Vec<_>>()
                .try_into()
                .unwrap();
            let (retire_log, status) = retire.join().unwrap();
            let joined_refs = match status {
                RetireStatus::Completed => Some(state.refs.load(Relaxed)),
                RetireStatus::Cutoff { .. } => None,
            };
            check_logs(reader_logs, retire_log, joined_refs);

            // Host-only coverage, after all workers have terminated.
            match status {
                RetireStatus::Completed => &coverage.completed,
                RetireStatus::Cutoff { reader, observed_zero } => {
                    &coverage.cutoff[reader][usize::from(observed_zero)]
                }
            }
            .fetch_add(1, Relaxed);
        });
    }

    let completed = coverage.completed.load(Relaxed);
    let cutoff = coverage
        .cutoff
        .each_ref()
        .map(|by_observation| by_observation.each_ref().map(|n| n.load(Relaxed)));
    assert!(completed > 0);
    for counts in cutoff {
        assert!(counts.into_iter().all(|count| count > 0));
    }
    println!("bound={bound}, completed={completed}, cutoff by slot [nonzero, zero]={cutoff:?}");
}
