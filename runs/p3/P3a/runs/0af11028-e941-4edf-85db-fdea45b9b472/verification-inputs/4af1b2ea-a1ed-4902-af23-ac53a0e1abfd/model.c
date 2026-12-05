#include <assert.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied by the verifier"
#endif

_Static_assert(WMV_BOUND == 3, "P1-8A9J bounds the phase to three visits");

enum node { EMPTY, A, B, C, D, NODE_COUNT };
enum outcome { RETURNED, CUTOFF };

struct phase_result {
    enum outcome outcome;
    unsigned visits;
    unsigned completed_visits;
};

static const enum node tail = D;
static const int numa[NODE_COUNT] = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 };

static int selected(enum node left, enum node right)
{
    return numa[left] == numa[right];
}

static struct phase_result shuffle(enum node next[NODE_COUNT])
{
    enum node last = A;
    enum node prev = A;
    struct phase_result result = { RETURNED, 0, 0 };

    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        enum node curr = next[prev];
        ++result.visits;
        if (curr == EMPTY || curr == tail)
            return result;

        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                enum node succ = next[curr];
                if (succ == EMPTY)
                    return result;
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
        ++result.completed_visits;
    }
    result.outcome = CUTOFF;
    return result;
}

static void check_final_list(const enum node next[NODE_COUNT])
{
    enum node current = A;
    enum node previous = EMPTY;
    unsigned position[NODE_COUNT] = { 0 };

    for (unsigned visit = 1; visit <= 4; ++visit) {
        assert(current >= A && current <= D);
        assert(position[current] == 0);
        position[current] = visit;
        previous = current;
        current = next[current];
    }
    assert(previous == tail);
    assert(current == EMPTY);

    /* The policy rejects B and D, in that order in the initial list. */
    assert(position[B] < position[D]);
}

int main(void)
{
    enum node next[NODE_COUNT] = { [A] = B, [B] = C, [C] = D, [D] = EMPTY };
    struct phase_result result = shuffle(next);

    assert(result.visits > 0 && result.visits <= WMV_BOUND);
    assert((result.outcome == CUTOFF) == (result.completed_visits == WMV_BOUND));
    assert(result.visits == result.completed_visits + (result.outcome == RETURNED));
    check_final_list(next);
    return 0;
}
