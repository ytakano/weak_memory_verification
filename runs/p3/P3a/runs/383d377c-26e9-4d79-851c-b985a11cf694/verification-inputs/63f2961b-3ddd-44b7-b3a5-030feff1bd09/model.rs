const EMPTY: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;
const NODES: [usize; 4] = [A, B, C, D];
const CLASS: [usize; 5] = [0, 0, 1, 0, 1];
const VISIT_LIMIT: usize = 3;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Exit {
    Empty,
    Tail,
    MissingSuccessor,
    Cutoff,
}

fn selected(a: usize, b: usize) -> bool {
    CLASS[a] == CLASS[b]
}

fn shuffle(next: &mut [usize; 5], bound: usize) -> (Exit, usize, usize) {
    let mut last = A;
    let mut prev = A;
    let mut visits = 0;
    let mut completed_visits = 0;

    for _ in 0..bound {
        let curr = next[prev];
        visits += 1;
        if curr == EMPTY {
            return (Exit::Empty, visits, completed_visits);
        }
        if curr == D {
            return (Exit::Tail, visits, completed_visits);
        }

        if selected(A, curr) {
            if prev == last {
                (last, prev) = (curr, curr);
            } else {
                let succ = next[curr];
                if succ == EMPTY {
                    return (Exit::MissingSuccessor, visits, completed_visits);
                }
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = succ;
                last = curr;
            }
        } else {
            prev = curr;
        }
        completed_visits += 1;
    }
    (Exit::Cutoff, visits, completed_visits)
}

pub fn check(bound: usize) {
    assert_eq!(bound, VISIT_LIMIT, "case.md relocation visit limit");

    let mut builder = loom::model::Builder::new();
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;

    builder.check(move || {
        let mut next = [EMPTY, B, C, D, EMPTY];
        let (exit, visits, completed_visits) = shuffle(&mut next, bound);
        let cutoff_ok = (exit == Exit::Cutoff)
            == (visits == bound && completed_visits == bound);

        let mut order = [EMPTY; NODES.len()];
        let mut positions = [None; 5];
        let mut count = 0;
        let mut cursor = A;

        for slot in &mut order {
            if cursor == EMPTY || cursor > D || positions[cursor].is_some() {
                break;
            }
            *slot = cursor;
            positions[cursor] = Some(count);
            count += 1;
            cursor = next[cursor];
        }

        let reachable = &order[..count];
        let shape_ok = count == NODES.len()
            && reachable.last() == Some(&D)
            && cursor == EMPTY
            && next[D] == EMPTY;

        let selected_retained = NODES
            .iter()
            .copied()
            .filter(|&node| selected(A, node))
            .all(|node| positions[node].is_some());
        let unselected_order_ok = !selected_retained
            || reachable.iter().copied().filter(|&node| !selected(A, node))
                .eq(NODES.iter().copied().filter(|&node| !selected(A, node)));

        assert!(
            shape_ok && unselected_order_ok && cutoff_ok,
            "P1-5V2F: shape_ok={shape_ok}, unselected_order_ok={unselected_order_ok}, cutoff_ok={cutoff_ok}, selected_retained={selected_retained}; exit={exit:?}, visits={visits}, completed_visits={completed_visits}; next[0,A,B,C,D]={next:?}; reachable={reachable:?}, terminal={cursor}"
        );
    });
}
