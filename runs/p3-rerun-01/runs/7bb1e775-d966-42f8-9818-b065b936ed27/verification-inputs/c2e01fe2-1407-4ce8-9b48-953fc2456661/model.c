#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verifier
#endif
#if WMV_BOUND < 1
#error WMV_BOUND must be positive
#endif

enum { EMPTY = 0, A, B, C, D, NODE_COUNT = 4, PHASE_VISITS = 3 };
enum phase_exit { AT_END, AT_TAIL, NO_SUCCESSOR, CUTOFF, EXPLORATION_LIMIT };

struct policy {
    unsigned int classes;
    unsigned int truth_table;
};

#ifdef WMV_POLICY_FAMILY
extern int __VERIFIER_nondet_int(void);
#endif

static int selected(struct policy policy, int anchor, int node)
{
    unsigned int left = (policy.classes >> (anchor - A)) & 1u;
    unsigned int right = (policy.classes >> (node - A)) & 1u;
    return (policy.truth_table >> (2u * left + right)) & 1u;
}

static enum phase_exit rearrange(int next[5], struct policy policy,
                                 unsigned int *moved)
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

        if (!selected(policy, A, curr)) {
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
            *moved |= 1u << curr;
        }
    }

    return visits == PHASE_VISITS ? CUTOFF : EXPLORATION_LIMIT;
}

static void check_result(const int next[5], struct policy policy,
                         unsigned int moved)
{
    int positions[5] = {0};
    unsigned int seen = 0;
    int node = A;
    int last_seen = EMPTY;
    int count = 0;

    for (; count < NODE_COUNT && count + 1 < WMV_BOUND && node != EMPTY; ++count) {
        assert(node >= A && node <= D);
        assert((seen & (1u << node)) == 0);
        seen |= 1u << node;
        positions[node] = count + 1;
        last_seen = node;
        node = next[node];
    }

    assert(node == EMPTY);
    assert(last_seen == D);
    assert(seen == ((1u << A) | (1u << B) | (1u << C) | (1u << D)));

    if ((seen & moved) == moved) {
        for (int earlier = A; earlier < D; ++earlier) {
            for (int later = earlier + 1; later <= D; ++later) {
                if (!selected(policy, A, earlier) && !selected(policy, A, later))
                    assert(positions[earlier] < positions[later]);
            }
        }
    }
}

int main(void)
{
    int next[5] = {EMPTY, B, C, D, EMPTY};
    /* The contract uses class bits (0,1,0,1), distinct from NUMA (0,1,1,1). */
    struct policy policy = { (1u << (B - A)) | (1u << (D - A)), 0x9u };
#ifdef WMV_POLICY_FAMILY
    int classes = __VERIFIER_nondet_int();
    int truth_table = __VERIFIER_nondet_int();
    if (classes < 0 || classes > 15 || truth_table < 0 || truth_table > 15)
        return 0;
    policy.classes = (unsigned int)classes;
    policy.truth_table = (unsigned int)truth_table;
#endif

    assert(next[A] != B);
    unsigned int moved = 0;
    enum phase_exit reason = rearrange(next, policy, &moved);
    assert(reason != EXPLORATION_LIMIT);
    check_result(next, policy, moved);

    return 0;
}
