type Node = usize;
type Policy = fn(usize, usize) -> bool;
const EMPTY: Node = 0;

#[derive(Clone, Copy)]
struct Snapshot<const N: usize> {
    // Node IDs are 1 through N. Attribute arrays are indexed by ID minus one.
    initial_order: [Node; N],
    classes: [usize; N],
    numa: [usize; N],
    last: Node,
    prev: Node,
}

impl<const N: usize> Snapshot<N> {
    fn initial_links(&self) -> [Node; N] {
        let mut links = [EMPTY; N];
        for pair in self.initial_order.windows(2) {
            links[pair[0] - 1] = pair[1];
        }
        links
    }

    fn selected(&self, node: Node, policy: Policy) -> bool {
        let head = self.initial_order[0];
        policy(self.classes[head - 1], self.classes[node - 1])
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Stop {
    Empty,
    Tail,
    NoSuccessor,
    Cutoff,
}

fn shuffle<const N: usize>(
    snapshot: &Snapshot<N>,
    policy: Policy,
    bound: usize,
    links: &mut [Node; N],
    visits: &mut Vec<Node>,
) -> Stop {
    let tail = snapshot.initial_order[N - 1];
    let mut last = snapshot.last;
    let mut prev = snapshot.prev;

    for _ in 0..bound {
        let curr = links[prev - 1];
        visits.push(curr);
        if curr == EMPTY {
            return Stop::Empty;
        }
        if curr == tail {
            return Stop::Tail;
        }
        if snapshot.selected(curr, policy) {
            if prev == last {
                (last, prev) = (curr, curr);
            } else {
                let succ = links[curr - 1];
                if succ == EMPTY {
                    return Stop::NoSuccessor;
                }
                links[prev - 1] = succ;
                links[curr - 1] = links[last - 1];
                links[last - 1] = succ;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    Stop::Cutoff
}

fn observe<const N: usize>(links: &[Node; N], head: Node) -> (Vec<Node>, Node) {
    let mut order = Vec::new();
    let mut node = head;
    for _ in 0..N {
        if node == EMPTY {
            break;
        }
        order.push(node);
        node = links[node - 1];
    }
    // The returned cursor is the terminal check. No extra node is visited.
    (order, node)
}

fn check_snapshot<const N: usize>(snapshot: Snapshot<N>, policy: Policy, bound: usize) {
    let mut links = snapshot.initial_links();
    let mut visits = Vec::new();
    let stop = shuffle(&snapshot, policy, bound, &mut links, &mut visits);

    let head = snapshot.initial_order[0];
    let tail = snapshot.initial_order[N - 1];
    let (order, terminal) = observe(&links, head);
    let complete = order.len() == N
        && snapshot.initial_order.iter().all(|node| order.contains(node))
        && order.last() == Some(&tail)
        && terminal == EMPTY;

    let selected_retained = snapshot.initial_order.iter().copied()
        .filter(|&node| snapshot.selected(node, policy))
        .all(|node| order.contains(&node));
    let unselected_order = selected_retained.then(|| {
        let initial = snapshot.initial_order.iter().copied()
            .filter(|&node| !snapshot.selected(node, policy));
        let final_order = order.iter().copied()
            .filter(|&node| !snapshot.selected(node, policy));
        initial.eq(final_order)
    });

    assert!(
        complete && unselected_order != Some(false),
        "end-of-phase property: complete={complete}, unselected_order={unselected_order:?}, \
         stop={stop:?}, visits={visits:?}, order={order:?}, terminal={terminal}, \
         links={links:?}, NUMA={:?}",
        snapshot.numa,
    );
}

pub fn check(bound: usize) {
    assert!(bound > 0);
    let snapshot = Snapshot {
        initial_order: [1, 2, 3, 4],
        classes: [0, 1, 0, 1],
        numa: [0, 1, 1, 1],
        last: 1,
        prev: 1,
    };
    loom::model(move || check_snapshot(snapshot, |a, b| a == b, bound));
}