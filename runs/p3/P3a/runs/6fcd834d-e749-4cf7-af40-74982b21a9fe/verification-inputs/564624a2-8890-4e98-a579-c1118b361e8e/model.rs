const EMPTY: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;
const NODE_COUNT: usize = 4;
const PHASE_LIMIT: usize = 3;
const TAIL: usize = D;
const INITIAL_ORDER: [usize; NODE_COUNT] = [A, B, C, D];
const INITIAL_NEXT: [usize; NODE_COUNT + 1] = [EMPTY, B, C, D, EMPTY];
const NUMA: [usize; NODE_COUNT + 1] = [0, 0, 1, 0, 1];

fn selected(a: usize, b: usize) -> bool {
    NUMA[a] == NUMA[b]
}

#[derive(Debug)]
enum PhaseExit {
    Return,
    Cutoff,
}

fn rearrange(next: &mut [usize; NODE_COUNT + 1], bound: usize) -> PhaseExit {
    let mut last = A;
    let mut prev = A;

    for _ in 0..bound {
        let curr = next[prev];
        println!("visit: prev={prev}, last={last}, curr={curr}");
        if curr == EMPTY || curr == TAIL {
            return PhaseExit::Return;
        }

        if selected(A, curr) {
            if prev == last {
                last = curr;
                prev = curr;
            } else {
                let succ = next[curr];
                if succ == EMPTY {
                    return PhaseExit::Return;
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

    PhaseExit::Cutoff
}

fn check_final_list(next: &[usize; NODE_COUNT + 1]) -> [usize; NODE_COUNT] {
    let mut seen = [false; NODE_COUNT + 1];
    let mut final_order = [EMPTY; NODE_COUNT];
    let mut curr = A;

    for slot in &mut final_order {
        assert!((A..=D).contains(&curr), "list ends early or contains an invalid node ID");
        assert!(!seen[curr], "node {curr} occurs twice");
        seen[curr] = true;
        *slot = curr;
        curr = next[curr];
    }

    assert!(INITIAL_ORDER.iter().all(|&id| seen[id]), "a node is missing");
    assert_eq!(final_order[NODE_COUNT - 1], TAIL, "D must end the list");
    assert_eq!(curr, EMPTY, "D.next must be zero");

    let before = INITIAL_ORDER.into_iter().filter(|&id| !selected(A, id));
    let after = final_order.into_iter().filter(|&id| !selected(A, id));
    assert!(before.eq(after), "relative order of nonselected nodes changed");
    final_order
}

pub fn check(bound: usize) {
    assert_eq!(bound, PHASE_LIMIT, "bound is the contract's phase visit limit");

    let mut builder = loom::model::Builder::new();
    builder.max_threads = 1;
    builder.max_permutations = None;
    builder.max_duration = None;
    builder.preemption_bound = None;
    builder.checkpoint_file = None;
    builder.check(move || {
        let mut next = INITIAL_NEXT;
        let exit = rearrange(&mut next, bound);
        let final_order = check_final_list(&next);
        println!("exit={exit:?}, next={next:?}, final_order={final_order:?}");
    });
}
