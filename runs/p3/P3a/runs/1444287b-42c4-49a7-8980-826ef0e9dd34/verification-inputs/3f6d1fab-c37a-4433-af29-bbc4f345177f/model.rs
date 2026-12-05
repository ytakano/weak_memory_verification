const NULL: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;
const SLOTS: usize = 5;

type Policy = fn(u8, u8) -> bool;

struct Snapshot {
    head: usize,
    tail: usize,
    next: [usize; SLOTS],
    class: [u8; SLOTS],
}

const BASELINE: Snapshot = Snapshot {
    head: A,
    tail: D,
    next: [NULL, B, C, D, NULL],
    class: [0, 0, 1, 0, 1],
};

fn same_class(a: u8, b: u8) -> bool {
    a == b
}

#[derive(Debug, PartialEq, Eq)]
enum Stop {
    Null,
    Tail,
    NullSuccessor,
    Cutoff,
}

#[derive(Debug)]
struct Visit {
    curr: usize,
    successor: Option<usize>,
}

fn shuffle(snapshot: &Snapshot, policy: Policy, bound: usize)
    -> ([usize; SLOTS], Stop, Vec<Visit>)
{
    let mut next = snapshot.next;
    let mut last = snapshot.head;
    let mut prev = snapshot.head;
    let mut visits = Vec::new();

    for _ in 0..bound {
        let curr = next[prev];
        visits.push(Visit { curr, successor: None });
        if curr == NULL {
            return (next, Stop::Null, visits);
        }
        if curr == snapshot.tail {
            return (next, Stop::Tail, visits);
        }

        if !policy(snapshot.class[snapshot.head], snapshot.class[curr]) {
            prev = curr;
        } else if prev == last {
            last = curr;
            prev = curr;
        } else {
            let succ = next[curr];
            visits.last_mut().unwrap().successor = Some(succ);
            if succ == NULL {
                return (next, Stop::NullSuccessor, visits);
            }
            next[prev] = succ;
            next[curr] = next[last];
            next[last] = succ;
            last = curr;
        }
    }

    (next, Stop::Cutoff, visits)
}

#[derive(Debug)]
struct Scan {
    order: Vec<usize>,
    remainder: usize,
}

fn scan(next: &[usize; SLOTS], head: usize) -> Scan {
    let mut order = Vec::new();
    let mut curr = head;
    while order.len() < SLOTS - 1
        && curr != NULL
        && curr < SLOTS
        && !order.contains(&curr)
    {
        order.push(curr);
        curr = next[curr];
    }
    Scan { order, remainder: curr }
}

fn is_complete(scan: &Scan, tail: usize) -> bool {
    scan.order.len() == SLOTS - 1
        && scan.order.last() == Some(&tail)
        && scan.remainder == NULL
}

fn preserves_order(snapshot: &Snapshot, before: &Scan, after: &Scan, policy: Policy) -> bool {
    let selected = |node: usize| {
        node != snapshot.head
            && node != snapshot.tail
            && policy(snapshot.class[snapshot.head], snapshot.class[node])
    };
    if before.order.iter().any(|&node| selected(node) && !after.order.contains(&node)) {
        return true;
    }

    let expected = before.order.iter().copied().filter(|&node| {
        !selected(node) && after.order.contains(&node)
    });
    after.order.iter().copied().filter(|&node| !selected(node)).eq(expected)
}

fn terminal_visit(visit: &Visit, tail: usize) -> Option<Stop> {
    if visit.curr == NULL {
        Some(Stop::Null)
    } else if visit.curr == tail {
        Some(Stop::Tail)
    } else if visit.successor == Some(NULL) {
        Some(Stop::NullSuccessor)
    } else {
        None
    }
}

fn valid_stop(visits: &[Visit], stop: &Stop, tail: usize, bound: usize) -> bool {
    let Some((last, earlier)) = visits.split_last() else {
        return false;
    };
    if visits.len() > bound || earlier.iter().any(|visit| terminal_visit(visit, tail).is_some()) {
        return false;
    }

    match terminal_visit(last, tail) {
        Some(expected) => *stop == expected,
        None => *stop == Stop::Cutoff && visits.len() == bound,
    }
}

fn check_case(snapshot: &Snapshot, policy: Policy, bound: usize) {
    let initial = scan(&snapshot.next, snapshot.head);
    assert!(is_complete(&initial, snapshot.tail), "invalid initial list: {:?}", initial);

    let (next, stop, visits) = shuffle(snapshot, policy, bound);
    let final_list = scan(&next, snapshot.head);
    let complete = is_complete(&final_list, snapshot.tail);
    let stable = preserves_order(snapshot, &initial, &final_list, policy);
    let stops_correctly = valid_stop(&visits, &stop, snapshot.tail, bound);

    assert!(
        complete && stable && stops_correctly,
        "final-list property failed: complete={}, conditional_order={}, valid_stop={}; next={:?}, reachable={:?}, stop={:?}, visits={:?}",
        complete, stable, stops_correctly, next, final_list, stop, visits
    );
}

pub fn check(bound: usize) {
    assert!(bound > 0, "visit bound must be positive");
    loom::model(move || check_case(&BASELINE, same_class, bound));
}
