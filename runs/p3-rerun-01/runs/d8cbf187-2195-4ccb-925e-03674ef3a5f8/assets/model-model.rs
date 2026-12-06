
use loom::{
    sync::{
        atomic::{AtomicUsize, Ordering, Ordering::{AcqRel, Acquire, Relaxed, Release}},
        Arc,
    },
    thread,
};

#[derive(Clone, Copy, Debug)]
struct Orders {
    owner_payload: Ordering,
    owner_unlock: Ordering,
    tail_exchange: Ordering,
    next_publish: Ordering,
    ready_poll: Ordering,
    lock_poll: Ordering,
    lock_cas: (Ordering, Ordering),
    next_probe: Ordering,
    tail_cas: (Ordering, Ordering),
    next_poll: Ordering,
    ready_publish: Ordering,
    payload_read: Ordering,
    waiter_unlock: Ordering,
}

const BASELINE: Orders = Orders {
    owner_payload: Relaxed,
    owner_unlock: Release,
    tail_exchange: AcqRel,
    next_publish: Release,
    ready_poll: Acquire,
    lock_poll: Relaxed,
    lock_cas: (Relaxed, Relaxed),
    next_probe: Acquire,
    tail_cas: (AcqRel, Acquire),
    next_poll: Acquire,
    ready_publish: Release,
    payload_read: Relaxed,
    waiter_unlock: Release,
};

#[derive(Clone, Copy)]
struct Limits {
    await_loads: usize,
    lock_cas_attempts: usize,
}

struct Shared {
    lock: AtomicUsize,
    tail: AtomicUsize,
    next: [AtomicUsize; 2],
    ready: [AtomicUsize; 2],
    payload: AtomicUsize,
}

impl Shared {
    fn new() -> Self {
        Self {
            lock: AtomicUsize::new(1),
            tail: AtomicUsize::new(0),
            next: [AtomicUsize::new(0), AtomicUsize::new(0)],
            ready: [AtomicUsize::new(0), AtomicUsize::new(0)],
            payload: AtomicUsize::new(0),
        }
    }
}

#[derive(Debug)]
#[allow(dead_code)] // Some values are used only in the diagnostic trace.
enum Event {
    TailExchange(usize),
    NextPublish { predecessor: usize, successor: usize },
    ReadyPoll(usize),
    LockPoll(usize),
    LockCas(Result<usize, usize>),
    NextProbe(usize),
    TailCas(Result<usize, usize>),
    NextPoll(usize),
    ReadyPublish(usize),
    Payload(usize),
    Unlock,
}

#[derive(Debug)]
enum Cutoff {
    ReadyAwait,
    LockAwait,
    LockCasAttempts,
    NextAwait,
}

#[derive(Debug)]
struct Report {
    events: Vec<Event>,
    status: Result<(), Cutoff>,
}

fn load(
    atomic: &AtomicUsize,
    order: Ordering,
    event: fn(usize) -> Event,
    events: &mut Vec<Event>,
) -> usize {
    let value = atomic.load(order);
    events.push(event(value));
    value
}

fn poll(
    limit: usize,
    mut load: impl FnMut() -> usize,
    accepts: impl Fn(usize) -> bool,
) -> Option<usize> {
    (0..limit).map(|_| load()).find(|&value| accepts(value))
}

fn owner(shared: &Shared, orders: Orders) {
    shared.payload.store(1, orders.owner_payload);
    shared.lock.store(0, orders.owner_unlock);
}

fn waiter(
    shared: &Shared,
    id: usize,
    orders: Orders,
    limits: Limits,
    events: &mut Vec<Event>,
) -> Result<(), Cutoff> {
    let previous = shared.tail.swap(id, orders.tail_exchange);
    events.push(Event::TailExchange(previous));
    if previous != 0 {
        shared.next[previous - 1].store(id, orders.next_publish);
        events.push(Event::NextPublish { predecessor: previous, successor: id });
        poll(
            limits.await_loads,
            || load(&shared.ready[id - 1], orders.ready_poll, Event::ReadyPoll, events),
            |value| value == 1,
        ).ok_or(Cutoff::ReadyAwait)?;
    }

    let mut attempts = 0;
    loop {
        poll(
            limits.await_loads,
            || load(&shared.lock, orders.lock_poll, Event::LockPoll, events),
            |value| value == 0,
        ).ok_or(Cutoff::LockAwait)?;
        if attempts == limits.lock_cas_attempts {
            return Err(Cutoff::LockCasAttempts);
        }
        attempts += 1;
        let (success, failure) = orders.lock_cas;
        let result = shared.lock.compare_exchange(0, 1, success, failure);
        events.push(Event::LockCas(result));
        if result.is_ok() {
            break;
        }
    }

    let next = &shared.next[id - 1];
    let mut successor = load(next, orders.next_probe, Event::NextProbe, events);
    if successor == 0 {
        let (success, failure) = orders.tail_cas;
        let result = shared.tail.compare_exchange(id, 0, success, failure);
        events.push(Event::TailCas(result));
        if result.is_err() {
            successor = poll(
                limits.await_loads,
                || load(next, orders.next_poll, Event::NextPoll, events),
                |value| value != 0,
            ).ok_or(Cutoff::NextAwait)?;
        }
    }
    if successor != 0 {
        shared.ready[successor - 1].store(1, orders.ready_publish);
        events.push(Event::ReadyPublish(successor));
    }
    load(&shared.payload, orders.payload_read, Event::Payload, events);
    shared.lock.store(0, orders.waiter_unlock);
    events.push(Event::Unlock);
    Ok(())
}

fn check_with(orders: Orders, limits: Limits) {
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 4; // Harness and the three snapshot actors.
    builder.check(move || {
        let shared = Arc::new(Shared::new());
        let owner_state = Arc::clone(&shared);
        let waiter_states = [Arc::clone(&shared), Arc::clone(&shared)];

        let owner_handle = thread::spawn(move || owner(&owner_state, orders));
        let handles = waiter_states.into_iter().enumerate().map(|(index, state)| {
            thread::spawn(move || {
                let mut events = Vec::new();
                let status = waiter(&state, index + 1, orders, limits, &mut events);
                Report { events, status }
            })
        }).collect::<Vec<_>>();

        owner_handle.join().unwrap();
        let reports: Vec<_> = handles.into_iter().map(|handle| handle.join().unwrap()).collect();
        for (index, report) in reports.iter().enumerate() {
            let entries = report.events.iter()
                .filter(|event| matches!(event, Event::LockCas(Ok(_)))).count();
            let valid_reads = report.events.iter().all(|event| match event {
                Event::Payload(value) => entries == 1 && *value == 1,
                _ => true,
            });
            assert!(
                entries <= 1 && valid_reads,
                "waiter ID {}: entries={}, valid payload reads={}, status={:?}; orders={:?}; reports in A/B order={:?}",
                index + 1, entries, valid_reads, report.status, orders, reports,
            );
        }
    });
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    check_with(BASELINE, Limits { await_loads: bound, lock_cas_attempts: bound });
}
