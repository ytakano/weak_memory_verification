const NULL: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;
const TAIL: usize = D;
const CLASSES: [usize; 5] = [0, 0, 1, 0, 1];
const INITIAL_ORDER: [usize; 4] = [A, B, C, D];

#[derive(Debug)]
enum Exit {
    End,
    Tail,
    NoSuccessor,
    Cutoff,
}

fn selected(a: usize, b: usize) -> bool {
    CLASSES[a] == CLASSES[b]
}

fn relocate(
    next: &mut [usize; 5],
    visits: &mut Vec<usize>,
    bound: usize,
) -> Exit {
    let mut last = A;
    let mut prev = A;
    for _ in 0..bound {
        let curr = next[prev];
        visits.push(curr);
        if curr == NULL {
            return Exit::End;
        }
        if curr == TAIL {
            return Exit::Tail;
        }
        if selected(A, curr) {
            if prev == last {
                last = curr;
                prev = curr;
            } else {
                let succ = next[curr];
                if succ == NULL {
                    return Exit::NoSuccessor;
                }
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = succ;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    Exit::Cutoff
}

fn check_snapshot(bound: usize) {
    let mut next = [NULL, B, C, D, NULL];
    let mut visits = Vec::new();
    let exit = relocate(&mut next, &mut visits, bound);

    let mut order = Vec::new();
    let mut counts = [0; 5];
    let mut positions = [None; 5];
    let mut node = A;
    for position in 0..INITIAL_ORDER.len() {
        if node == NULL {
            break;
        }
        order.push(node);
        counts[node] += 1;
        positions[node] = Some(position);
        node = next[node];
    }
    let ends_at_tail = order.last() == Some(&TAIL) && node == NULL && next[TAIL] == NULL;
    let once_each = INITIAL_ORDER.iter().all(|&id| counts[id] == 1);

    let selected_retained = INITIAL_ORDER.iter()
        .filter(|&&id| selected(A, id))
        .all(|&id| positions[id].is_some());
    let unselected_order_preserved = INITIAL_ORDER.iter().enumerate().all(|(i, &left)| {
        selected(A, left) || INITIAL_ORDER[i + 1..].iter().all(|&right| {
            selected(A, right) || matches!(
                (positions[left], positions[right]),
                (Some(l), Some(r)) if l < r
            )
        })
    });
    let conditional_order = !selected_retained || unselected_order_preserved;

    assert!(
        ends_at_tail && once_each && conditional_order,
        "P1-5V2F property failed: 1=A 2=B 3=C 4=D 0=null; exit={:?}, visits={:?}, next={:?}, reachable={:?}, counts={:?}, ends_at_tail={}, once_each={}, selected_retained={}, conditional_order={}",
        exit, visits, next, order, counts, ends_at_tail, once_each,
        selected_retained, conditional_order
    );
}

pub fn check(bound: usize) {
    assert_eq!(bound, 3, "P1-5V2F requires a three-visit relocation bound");
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 1;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.expect_explicit_explore = false;
    builder.check(move || check_snapshot(bound));
}
