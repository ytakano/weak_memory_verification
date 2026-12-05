#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verification runner
#endif
#if WMV_BOUND != 4
#error This snapshot requires four node visits in the final check
#endif

enum node { EMPTY, A, B, C, D };
enum status { STOP, CUTOFF };
static const int numa[] = {0, 0, 1, 0, 1};

static int selected(int a, int b)
{
    return numa[a] == numa[b];
}

static enum status relocate(int next[D + 1], int *visits)
{
    int last = A;
    int prev = A;
    const int tail = D;

    for (int visit = 0; visit < WMV_BOUND - 1; ++visit) {
        ++*visits;
        int curr = next[prev];
        if (curr == EMPTY || curr == tail)
            return STOP;
        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                int succ = next[curr];
                if (succ == EMPTY)
                    return STOP;
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    return CUTOFF;
}

int main(void)
{
    int next[D + 1] = {EMPTY, B, C, D, EMPTY};
    int visits = 0;
    enum status outcome = relocate(next, &visits);
    assert(visits == WMV_BOUND - 1 && outcome == STOP);

    int node = A;
    int last_node = EMPTY;
    unsigned seen = 0;
    int pos[D + 1] = {0};
    for (int i = 0; i < WMV_BOUND; ++i) {
        if (node < A || node > D) {
            assert(0);
            return 0;
        }
        unsigned bit = 1u << node;
        assert((seen & bit) == 0);
        seen |= bit;
        pos[node] = i;
        last_node = node;
        node = next[node];
    }
    assert(last_node != D || node != EMPTY);
    assert(seen == ((1u << A) | (1u << B) | (1u << C) | (1u << D)));
    /* B and D are the only unselected nodes and B initially precedes D. */
    assert(pos[B] < pos[D]);
    return 0;
}
