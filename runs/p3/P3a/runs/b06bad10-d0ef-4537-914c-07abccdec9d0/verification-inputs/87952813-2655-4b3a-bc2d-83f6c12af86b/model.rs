const NIL: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;

struct Snapshot {
    initial_order: &'static [usize],
    class: &'static [usize],
    selected: fn(usize, usize) -> bool,
    last_link_target: fn(usize, usize) -> usize,
}

impl Snapshot {
    fn head(&self) -> usize {
        self.initial_order[0]
    }

    fn tail(&self) -> usize {
        *self.initial_order.last().unwrap()
    }

    fn selects(&self, node: usize) -> bool {
        (self.selected)(self.class[self.head()], self.class[node])
    }

    fn initial_links(&self) -> Vec<usize> {
        let mut next = vec![NIL; self.class.len()];
        for pair in self.initial_order.windows(2) {
            next[pair[0]] = pair[1];
        }
        next
    }
}

#[derive(Debug)]
enum Stop {
    Boundary,
    MissingSuccessor,
    Cutoff,
}

fn phase(snapshot: &Snapshot, next: &mut [usize], bound: usize) -> (Stop, usize) {
    let mut last = snapshot.head();
    let mut prev = last;
    let tail = snapshot.tail();

    for visit in 1..=bound {
        let curr = next[prev];
        if curr == NIL || curr == tail {
            return (Stop::Boundary, visit);
        }
        if !snapshot.selects(curr) {
            prev = curr;
            continue;
        }
        if prev == last {
            last = curr;
            prev = curr;
            continue;
        }

        let succ = next[curr];
        if succ == NIL {
            return (Stop::MissingSuccessor, visit);
        }
        next[prev] = succ;
        next[curr] = next[last];
        next[last] = (snapshot.last_link_target)(curr, succ);
        last = curr;
    }

    (Stop::Cutoff, bound)
}

fn check_final(snapshot: &Snapshot, next: &[usize], stop: Stop, visits: usize) {
    let mut node = snapshot.head();
    let mut walk = Vec::with_capacity(snapshot.initial_order.len());
    let mut seen = vec![false; next.len()];
    for _ in snapshot.initial_order {
        if node == NIL {
            break;
        }
        assert!(node < next.len(), "invalid node ID {node} after {walk:?}");
        assert!(!seen[node], "duplicate node {node} after {walk:?}");
        seen[node] = true;
        walk.push(node);
        node = next[node];
    }

    let missing: Vec<_> = snapshot
        .initial_order
        .iter()
        .copied()
        .filter(|&id| !seen[id])
        .collect();
    assert!(
        missing.is_empty() && node == NIL && walk.last() == Some(&snapshot.tail()),
        "list integrity: stop={stop:?}, visits={visits}, walk={walk:?}, missing={missing:?}, next={next:?}, trailing={node}"
    );

    // Integrity establishes that all selected nodes are still in the list.
    let unselected = |order: &[usize]| -> Vec<usize> {
        order.iter().copied().filter(|&id| !snapshot.selects(id)).collect()
    };
    assert_eq!(
        unselected(&walk),
        unselected(snapshot.initial_order),
        "relative order of unselected nodes: stop={stop:?}, visits={visits}, walk={walk:?}"
    );
}

pub fn check(bound: usize) {
    assert!(bound > 0, "the program visit bound must be positive");

    loom::model(move || {
        let snapshot = Snapshot {
            initial_order: &[A, B, C, D],
            class: &[0, 0, 1, 0, 1],
            selected: |a, b| a == b,
            last_link_target: |_curr, succ| succ,
        };
        let mut next = snapshot.initial_links();
        let (stop, visits) = phase(&snapshot, &mut next, bound);
        check_final(&snapshot, &next, stop, visits);
    });
}
