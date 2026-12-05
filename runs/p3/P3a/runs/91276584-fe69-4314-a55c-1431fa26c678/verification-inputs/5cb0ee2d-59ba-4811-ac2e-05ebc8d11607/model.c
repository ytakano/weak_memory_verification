#include <assert.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied by the verification driver"
#endif
#if WMV_BOUND < 1
#error "WMV_BOUND must be positive"
#endif

enum Node { EMPTY, A, B, C, D, NODE_COUNT };
enum PhaseExit { AT_EMPTY, AT_TAIL, NO_SUCCESSOR, CUTOFF };
enum { REAL_NODES = NODE_COUNT - 1, REQUIRED_MASK = (1u << NODE_COUNT) - 2u };

struct Snapshot {
    int next[NODE_COUNT];
    int numa[NODE_COUNT];
    int classification[NODE_COUNT];
    unsigned policy_table;
    int anchor;
    int tail;
    int initial_last;
    int initial_prev;
    int phase_visits;
};

struct Walk {
    unsigned seen;
    int rank[NODE_COUNT];
    int length;
    int end;
};

static int selected(const struct Snapshot *snapshot, int left, int right)
{
    int index = 2 * snapshot->classification[left] + snapshot->classification[right];
    return (snapshot->policy_table >> index) & 1u;
}

static enum PhaseExit shuffle(const struct Snapshot *snapshot, int next[NODE_COUNT])
{
    int last = snapshot->initial_last;
    int prev = snapshot->initial_prev;
    for (int visit = 0; visit < WMV_BOUND && visit < snapshot->phase_visits; ++visit) {
        int curr = next[prev];
        if (curr == EMPTY)
            return AT_EMPTY;
        if (curr == snapshot->tail)
            return AT_TAIL;
        if (!selected(snapshot, snapshot->anchor, curr)) {
            prev = curr;
        } else if (prev == last) {
            last = curr;
            prev = curr;
        } else {
            int succ = next[curr];
            if (succ == EMPTY)
                return NO_SUCCESSOR;
            next[prev] = succ;
            next[curr] = next[last];
            next[last] = succ;
            last = curr;
        }
    }
    return CUTOFF;
}

static struct Walk walk(const struct Snapshot *snapshot, const int next[NODE_COUNT])
{
    struct Walk result = {0};
    int curr = snapshot->anchor;
    for (int visit = 0; visit + 1 < WMV_BOUND && visit < REAL_NODES; ++visit) {
        if (curr <= EMPTY || curr >= NODE_COUNT || (result.seen & (1u << curr)))
            break;
        result.seen |= 1u << curr;
        result.rank[curr] = ++result.length;
        curr = next[curr];
    }
    result.end = curr;
    return result;
}

static int valid_chain(const struct Snapshot *snapshot, const struct Walk *result)
{
    return result->seen == REQUIRED_MASK &&
           result->rank[snapshot->tail] == REAL_NODES &&
           result->end == EMPTY;
}

static int stable_unselected(const struct Snapshot *snapshot,
                             const struct Walk *before, const struct Walk *after)
{
    for (int node = A; node <= D; ++node) {
        if (node == snapshot->anchor || node == snapshot->tail)
            continue;
        if (selected(snapshot, snapshot->anchor, node) && after->rank[node] == 0)
            return 1;
    }

    for (int left = A; left <= D; ++left) {
        if (left == snapshot->anchor || left == snapshot->tail ||
            selected(snapshot, snapshot->anchor, left))
            continue;
        for (int right = A; right <= D; ++right) {
            if (right == snapshot->anchor || right == snapshot->tail ||
                selected(snapshot, snapshot->anchor, right) ||
                before->rank[left] >= before->rank[right])
                continue;
            if (after->rank[left] == 0 || after->rank[left] >= after->rank[right])
                return 0;
        }
    }
    return 1;
}

int main(void)
{
    const struct Snapshot snapshot = {
        .next = { [A] = B, [B] = C, [C] = D, [D] = EMPTY },
        .numa = { [A] = 0, [B] = 1, [C] = 1, [D] = 1 },
        .classification = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 },
        .policy_table = 0x9u,
        .anchor = A,
        .tail = D,
        .initial_last = A,
        .initial_prev = A,
        .phase_visits = 3
    };
    _Static_assert(WMV_BOUND >= REAL_NODES + 1, "four visits and terminal observation required");
    int next[NODE_COUNT] = { [A] = snapshot.next[A], [B] = snapshot.next[B],
                            [C] = snapshot.next[C], [D] = snapshot.next[D] };
    assert(snapshot.phase_visits <= WMV_BOUND);
    struct Walk before = walk(&snapshot, snapshot.next);
    assert(valid_chain(&snapshot, &before));
    shuffle(&snapshot, next);
    struct Walk after = walk(&snapshot, next);
    assert(stable_unselected(&snapshot, &before, &after));
    assert(valid_chain(&snapshot, &after));
    return 0;
}
