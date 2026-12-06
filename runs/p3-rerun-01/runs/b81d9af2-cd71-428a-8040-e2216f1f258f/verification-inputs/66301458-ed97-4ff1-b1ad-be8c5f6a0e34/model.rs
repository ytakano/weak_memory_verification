const NIL: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;
const TAIL: usize = D;
const INITIAL_ORDER: [usize; 4] = [A, B, C, D];
const NUMA: [usize; 5] = [0, 0, 1, 0, 1];

fn selected(a: usize, b: usize) -> bool {
    NUMA[a] == NUMA[b]
}

#[derive(Debug, PartialEq, Eq)]
enum Exit {
    AtEnd,
    AtTail,
    NoSuccessor,
    Cutoff,
}

fn shuffle(next: &mut [usize; 5], bound: usize) -> (Exit, usize) {
    let mut last = A;
    let mut prev = A;
    for visit in 1..=bound {
        let curr = next[prev];
        if curr == NIL {
            return (Exit::AtEnd, visit);
        }
        if curr == TAIL {
            return (Exit::AtTail, visit);
        }
        if selected(A, curr) {
            if prev == last {
                last = curr;
                prev = curr;
            } else {
                let succ = next[curr];
                if succ == NIL {
                    return (Exit::NoSuccessor, visit);
                }
                next[prev] = succ;
                let after_last = next[last];
                next[curr] = after_last;
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    (Exit::Cutoff, bound)
}

fn check_final_list(next: &[usize; 5]) {
    let mut position = [None; 5];
    let mut node = A;
    for index in 0..INITIAL_ORDER.len() {
        assert!((A..=D).contains(&node), "invalid node at position {}", index);
        assert!(position[node].is_none(), "repeated node {}", node);
        position[node] = Some(index);
        node = next[node];
    }
    assert!(INITIAL_ORDER.iter().all(|&id| position[id].is_some()));
    assert_eq!(position[TAIL], Some(INITIAL_ORDER.len() - 1));
    assert_eq!(node, NIL, "D.next must be zero");

    // All selected nodes are present by the membership check above.
    let mut previous_position = None;
    for id in INITIAL_ORDER.into_iter().filter(|&id| !selected(A, id)) {
        let current_position = position[id].unwrap();
        if let Some(previous) = previous_position {
            assert!(previous < current_position, "unselected order changed");
        }
        previous_position = Some(current_position);
    }
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3, "P1-8A9J allows three shuffle visits");
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 1;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let mut next = [NIL, B, C, D, NIL];
        let outcome = shuffle(&mut next, bound);
        check_final_list(&next);
        assert_eq!(outcome, (Exit::AtTail, 3));
    });
}