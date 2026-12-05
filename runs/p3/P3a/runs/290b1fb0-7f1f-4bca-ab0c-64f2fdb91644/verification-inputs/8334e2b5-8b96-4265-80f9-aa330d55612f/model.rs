const EMPTY: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;

const INITIAL_NEXT: [usize; D + 1] = [EMPTY, B, C, D, EMPTY];
const NUMA: [usize; D + 1] = [0, 0, 1, 0, 1];
const INITIAL_ORDER: [usize; D] = [A, B, C, D];

#[derive(Debug, PartialEq, Eq)]
enum Stop {
    Empty,
    Tail,
    EmptySuccessor,
    Cutoff,
}

fn selected(node: usize) -> bool {
    NUMA[A] == NUMA[node]
}

fn shuffle(next: &mut [usize; D + 1], bound: usize) -> (Stop, usize) {
    let mut last = A;
    let mut prev = A;
    for visits in 1..=bound {
        let curr = next[prev];
        if curr == EMPTY {
            return (Stop::Empty, visits);
        }
        if curr == D {
            return (Stop::Tail, visits);
        }
        if selected(curr) {
            if prev == last {
                (last, prev) = (curr, curr);
            } else {
                let succ = next[curr];
                if succ == EMPTY {
                    return (Stop::EmptySuccessor, visits);
                }
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    (Stop::Cutoff, bound)
}

fn assert_property(next: &[usize; D + 1]) {
    let mut rank = [None; D + 1];
    let mut node = A;
    let mut final_node = EMPTY;
    for index in 0..D {
        assert!((A..=D).contains(&node), "missing or invalid node at position {index}");
        assert!(rank[node].is_none(), "node {node} occurs more than once");
        rank[node] = Some(index);
        final_node = node;
        node = next[node];
    }
    assert_eq!(final_node, D, "the list must end at D");
    assert_eq!(node, EMPTY, "D.next must be empty");
    assert!(INITIAL_ORDER.iter().all(|&id| rank[id].is_some()));

    // The structural property above ensures that all selected nodes are retained.
    for (position, &left) in INITIAL_ORDER.iter().enumerate() {
        for &right in &INITIAL_ORDER[position + 1..] {
            if !selected(left) && !selected(right) {
                assert!(rank[left].unwrap() < rank[right].unwrap());
            }
        }
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3, "P1-8A9J allows three loop probes");
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 1;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let mut next = INITIAL_NEXT;
        let outcome = shuffle(&mut next, bound);
        assert_property(&next);
        assert_eq!(outcome, (Stop::Tail, 3), "expected tail guard on the third probe");
    });
}
