#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verifier
#endif
#if WMV_BOUND < 1
#error WMV_BOUND must be positive
#endif

enum { EMPTY, A, B, C, D };
enum { PHASE_VISITS = 3, NODE_COUNT = 4 };
enum phase_exit { AT_END, AT_TAIL, NO_SUCCESSOR, CUTOFF, EXPLORATION_LIMIT };

static volatile int next[D + 1] = {
    [A] = B, [B] = C, [C] = D, [D] = EMPTY
};
/* NUMA values are (0,1,1,1); only the policy classes below are used. */
static int classes[D + 1] = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 };
static int policy[2][2] = { { 0, 0 }, { 0, 0 } };
static int moved[D + 1];

#ifdef WMV_POLICY_FAMILY
extern int __VERIFIER_nondet_int(void);

static void choose_policy(void)
{
    classes[A] = __VERIFIER_nondet_int() != 0;
    classes[B] = __VERIFIER_nondet_int() != 0;
    classes[C] = __VERIFIER_nondet_int() != 0;
    classes[D] = __VERIFIER_nondet_int() != 0;
    policy[0][0] = __VERIFIER_nondet_int() != 0;
    policy[0][1] = __VERIFIER_nondet_int() != 0;
    policy[1][0] = __VERIFIER_nondet_int() != 0;
    policy[1][1] = __VERIFIER_nondet_int() != 0;
}
#endif

static int selected(int anchor, int node)
{
    return policy[classes[anchor]][classes[node]];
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

        if (!selected(A, curr)) {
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
            moved[curr] = 1;
        }
    }

    return visits == PHASE_VISITS ? CUTOFF : EXPLORATION_LIMIT;
}

static void check_result(void)
{
    static int positions[D + 1];
    int node = A;
    int last_seen = EMPTY;
    int count = 0;

    for (; count < NODE_COUNT && count + 1 < WMV_BOUND && node != EMPTY; ++count) {
        assert(node >= A && node <= D);
        assert(positions[node] == 0);
        positions[node] = count + 1;
        last_seen = node;
        node = next[node];
    }

    assert(node == EMPTY);
    if ((!moved[B] || positions[B]) && (!moved[C] || positions[C])) {
        for (int earlier = A; earlier < D; ++earlier) {
            for (int later = earlier + 1; later <= D; ++later) {
                if (!selected(A, earlier) && !selected(A, later))
                    assert(positions[earlier] > 0 && positions[earlier] < positions[later]);
            }
        }
    }

    assert(last_seen == D);
    assert(positions[A] && positions[B] && positions[C] && positions[D]);
}

int main(void)
{
#ifdef WMV_POLICY_FAMILY
    choose_policy();
#endif
    enum phase_exit reason = rearrange();
    assert(reason != EXPLORATION_LIMIT);
    assert(reason == AT_TAIL);
    check_result();
    return 0;
}
