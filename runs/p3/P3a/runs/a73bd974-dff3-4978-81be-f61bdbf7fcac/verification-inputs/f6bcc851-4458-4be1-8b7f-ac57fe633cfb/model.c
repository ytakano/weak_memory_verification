#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the bounded verifier
#endif

enum { NIL, A, B, C, D, NODE_LIMIT };
enum { SHUFFLE_VISITS = 3, LIST_VISITS = WMV_BOUND - 1 };
_Static_assert(LIST_VISITS == 4, "four list visits plus the final null check");

enum stop_reason { AT_NULL, AT_TAIL, NO_SUCCESSOR, CUTOFF };
enum { EQUALITY_POLICY = 0x9 };
static const unsigned node_class[NODE_LIMIT] = {0, 0, 1, 0, 1};

/* Entry 2*class[a]+class[b] in the immutable Boolean truth table. */
static int selected(unsigned policy, int a, int b)
{
    unsigned index = 2 * node_class[a] + node_class[b];
    return (policy >> index) & 1u;
}

static enum stop_reason shuffle(int next[NODE_LIMIT], unsigned policy)
{
    int last = A;
    int prev = A;
    const int tail = D;

    for (int visit = 0; visit < SHUFFLE_VISITS; ++visit) {
        int curr = next[prev];
        if (curr == NIL)
            return AT_NULL;
        if (curr == tail)
            return AT_TAIL;
        if (!selected(policy, A, curr)) {
            prev = curr;
        } else if (prev == last) {
            last = curr;
            prev = curr;
        } else {
            int succ = next[curr];
            if (succ == NIL)
                return NO_SUCCESSOR;
            next[prev] = succ;
            next[curr] = next[last];
            next[last] = succ;
            last = curr;
        }
    }
    return CUTOFF;
}

static int pair_in_order(unsigned policy, const int rank[NODE_LIMIT],
                         int first, int second)
{
    return selected(policy, A, first) || selected(policy, A, second) ||
           (rank[first] != 0 && rank[second] != 0 && rank[first] < rank[second]);
}

static void check_list(const int next[NODE_LIMIT], unsigned policy)
{
    int rank[NODE_LIMIT] = {0};
    int curr = A;
    int last_seen = NIL;

    for (int visit = 1; visit <= LIST_VISITS && curr != NIL; ++visit) {
        assert(curr >= A && curr <= D);
        assert(rank[curr] == 0);
        rank[curr] = visit;
        last_seen = curr;
        curr = next[curr];
    }

    int selected_preserved =
        (!selected(policy, A, A) || rank[A] != 0) &&
        (!selected(policy, A, B) || rank[B] != 0) &&
        (!selected(policy, A, C) || rank[C] != 0) &&
        (!selected(policy, A, D) || rank[D] != 0);
    if (selected_preserved) {
        assert(pair_in_order(policy, rank, A, B));
        assert(pair_in_order(policy, rank, A, C));
        assert(pair_in_order(policy, rank, A, D));
        assert(pair_in_order(policy, rank, B, C));
        assert(pair_in_order(policy, rank, B, D));
        assert(pair_in_order(policy, rank, C, D));
    }

    assert(curr == NIL);
    assert(last_seen == D && next[D] == NIL);
    assert(rank[A] != 0 && rank[B] != 0 && rank[C] != 0 && rank[D] != 0);
}

int main(void)
{
    /* Indexed by NIL, A, B, C, D. */
    int next[NODE_LIMIT] = {NIL, B, C, D, NIL};
    const unsigned policy = EQUALITY_POLICY;
    (void)shuffle(next, policy);
    check_list(next, policy);
    return 0;
}
