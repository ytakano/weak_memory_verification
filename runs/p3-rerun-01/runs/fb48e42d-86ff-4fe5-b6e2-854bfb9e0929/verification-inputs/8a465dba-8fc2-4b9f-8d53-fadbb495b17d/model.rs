use loom::model;

const EMPTY: usize = 0;
const A: usize = 1;
const B: usize = 2;
const C: usize = 3;
const D: usize = 4;

struct Snapshot<'a> {
    order: &'a [usize],
    class: &'a [usize],
    last: usize,
    prev: usize,
}

#[derive(Debug)]
enum Stop {
    Empty,
    Tail,
    MissingSuccessor,
    Cutoff,
}

fn shuffle(
    next: &mut [usize],
    snapshot: &Snapshot<'_>,
    selected: &impl Fn(usize, usize) -> bool,
    bound: usize,
) -> Stop {
    let head = snapshot.order[0];
    let tail = snapshot.order[snapshot.order.len() - 1];
    let mut last = snapshot.last;
    let mut prev = snapshot.prev;
    for _ in 0..bound {
        let curr = next[prev];
        if curr == EMPTY {
            return Stop::Empty;
        }
        if curr == tail {
            return Stop::Tail;
        }
        if !selected(snapshot.class[head], snapshot.class[curr]) {
            prev = curr;
        } else if prev == last {
            last = curr;
            prev = curr;
        } else {
            let succ = next[curr];
            if succ == EMPTY {
                return Stop::MissingSuccessor;
            }
            next[prev] = succ;
            next[curr] = next[last];
            next[last] = succ;
            last = curr;
        }
    }
    Stop::Cutoff
}

fn check_case(
    snapshot: Snapshot<'_>,
    selected: impl Fn(usize, usize) -> bool,
    bound: usize,
) {
    assert!(bound > 0);
    assert!(!snapshot.order.is_empty());
    let mut present = vec![false; snapshot.class.len()];
    let mut next = vec![EMPTY; snapshot.class.len()];
    for &node in snapshot.order {
        assert!(node > EMPTY && node < present.len() && !present[node]);
        present[node] = true;
    }
    assert!(present[snapshot.last] && present[snapshot.prev]);
    for pair in snapshot.order.windows(2) {
        next[pair[0]] = pair[1];
    }

    let head = snapshot.order[0];
    let tail = snapshot.order[snapshot.order.len() - 1];
    let stop = shuffle(&mut next, &snapshot, &selected, bound);

    let mut visited = vec![false; present.len()];
    let mut observed = Vec::with_capacity(snapshot.order.len());
    let mut cursor = head;
    for _ in 0..snapshot.order.len() {
        if cursor == EMPTY || cursor >= present.len() || !present[cursor] || visited[cursor] {
            break;
        }
        observed.push(cursor);
        visited[cursor] = true;
        cursor = next[cursor];
    }
    assert!(
        observed.len() == snapshot.order.len()
            && observed.last() == Some(&tail)
            && cursor == EMPTY,
        "list membership or tail violated: stop={stop:?}, expected members={:?}, observed={observed:?}, following id={cursor}, links={next:?}",
        snapshot.order
    );

    let unselected = |node: &usize| !selected(snapshot.class[head], snapshot.class[*node]);
    let before: Vec<_> = snapshot.order.iter().copied().filter(unselected).collect();
    let after: Vec<_> = observed.iter().copied().filter(unselected).collect();
    assert_eq!(before, after, "unselected order violated: stop={stop:?}, links={next:?}");
}

pub fn check(bound: usize) {
    model(move || {
        check_case(
            Snapshot {
                order: &[A, B, C, D],
                class: &[0, 0, 1, 0, 1],
                last: A,
                prev: A,
            },
            |left, right| left == right,
            bound,
        );
    });
}
