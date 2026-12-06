const EMPTY: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;
const TAIL: usize = D;
const NODES: [usize; 4] = [A, B, C, D];
const CLASS: [usize; 5] = [0, 0, 1, 0, 1];

fn selected(a: usize, b: usize) -> bool {
    CLASS[a] == CLASS[b]
}

#[derive(Debug)]
enum Exit {
    Empty,
    Tail,
    NoSuccessor,
    Cutoff,
}

fn relocate(next: &mut [usize; 5], visits: &mut Vec<usize>, bound: usize) -> Exit {
    let mut last = A;
    let mut prev = A;
    for _ in 0..bound {
        let curr = next[prev];
        visits.push(curr);
        if curr == EMPTY {
            return Exit::Empty;
        }
        if curr == TAIL {
            return Exit::Tail;
        }

        if selected(A, curr) {
            if prev == last {
                (last, prev) = (curr, curr);
            } else {
                let succ = next[curr];
                if succ == EMPTY {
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

pub fn check(bound: usize) {
    assert_eq!(bound, 3, "P1-5V2F relocation visit bound");
    loom::model(move || {
        let mut next = [EMPTY, B, C, D, EMPTY];
        let mut visits = Vec::with_capacity(bound);
        let exit = relocate(&mut next, &mut visits, bound);

        let mut position = [None; 5];
        let mut walk = Vec::with_capacity(NODES.len());
        let mut curr = A;
        let mut duplicate = false;
        for index in 0..NODES.len() {
            if curr == EMPTY {
                break;
            }
            duplicate |= position[curr].replace(index).is_some();
            walk.push(curr);
            curr = next[curr];
        }
        let ends_at_tail = walk.last() == Some(&TAIL) && curr == EMPTY;
        let every_node_once = !duplicate && NODES.iter().all(|&n| position[n].is_some());

        let all_selected_present = NODES.iter()
            .filter(|&&n| selected(A, n))
            .all(|&n| position[n].is_some());
        let unselected_order_preserved = match (position[B], position[D]) {
            (Some(b), Some(d)) => b < d,
            _ => true,
        };
        assert!(
            ends_at_tail && every_node_once &&
                (!all_selected_present || unselected_order_preserved),
            "P1-5V2F final list: exit={:?}, visits={:?}, next[0,A,B,C,D]={:?}, walk={:?}, terminator={}, ends_at_tail={}, every_node_once={}, all_selected_present={}, order_implication={}",
            exit, visits, next, walk, curr, ends_at_tail, every_node_once,
            all_selected_present, !all_selected_present || unselected_order_preserved
        );
    });
}
