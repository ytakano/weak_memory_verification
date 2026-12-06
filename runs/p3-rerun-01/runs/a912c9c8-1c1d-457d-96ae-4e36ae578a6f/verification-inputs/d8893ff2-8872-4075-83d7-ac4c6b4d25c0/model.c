#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verifier
#endif
#if WMV_BOUND < 1
#error WMV_BOUND must be positive
#endif

enum node_id { EMPTY, A, B, C, D };
enum { PHASE_VISITS = 3, NODE_COUNT = 4 };
enum phase_exit { AT_END, AT_TAIL, NO_SUCCESSOR, CUTOFF, EXPLORATION_LIMIT };

static volatile int next[D + 1] = {
    [A] = B, [B] = C, [C] = D, [D] = EMPTY
};
static const int numa[D + 1] = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 };

static int selected(int anchor, int node)
{
    return numa[anchor] == numa[node];
}

static enum phase_exit rearrange(void)
{
    int last = A;
    int prev = A;
    int visits = 0;

    for (; visits < PHASE_VISITS && visits < WMV_BOUND; ++visits) {
        int curr = next[prev];
        if (curr == EMPTY)
            return AT_END;
        if (curr == D)
            return AT_TAIL;

        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                int succ = next[curr];
                if (succ == EMPTY)
                    return NO_SUCCESSOR;
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    return visits == PHASE_VISITS ? CUTOFF : EXPLORATION_LIMIT;
}

static void check_result(void)
{
    static int position[D + 1];
    int node = A;
    int last_seen = EMPTY;
    int visited = 0;

    /* Reserve one unit of WMV_BOUND for the terminal check. */
    for (; visited < NODE_COUNT && visited + 1 < WMV_BOUND && node != EMPTY; ++visited) {
        assert(node >= A && node <= D);
        assert(position[node] == 0);
        position[node] = visited + 1;
        last_seen = node;
        node = next[node];
    }

    assert(node == EMPTY);
    assert(last_seen == D);
    assert(position[A] && position[B] && position[C] && position[D]);

    /* Under the fixed policy, A and C are selected and B and D are not. */
    if (position[A] && position[C])
        assert(position[B] < position[D]);
}

int main(void)
{
    enum phase_exit reason = rearrange();
    assert(reason != EXPLORATION_LIMIT);
    check_result();
    return 0;
}
