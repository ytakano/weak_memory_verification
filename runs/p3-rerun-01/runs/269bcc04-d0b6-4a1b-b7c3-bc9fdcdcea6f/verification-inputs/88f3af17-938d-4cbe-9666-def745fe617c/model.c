#include <assert.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error "Set WMV_BOUND to the validation visit limit plus one loop-exit step"
#endif

enum node { NIL, A, B, C, D, NODE_LIMIT };
enum {
    NODE_COUNT = NODE_LIMIT - 1,
    PHASE_VISITS = 3,
    SCAN_VISITS = WMV_BOUND - 1
};
enum phase_end { AT_END, AT_TAIL, NO_SUCCESSOR, CUTOFF };

_Static_assert(SCAN_VISITS == NODE_COUNT,
               "Scan each fixed ID with one additional BMC step for loop exit");

struct snapshot {
    enum node order[NODE_COUNT];
    enum node tail;
    enum node last;
    enum node prev;
    int numa[NODE_COUNT + 1];
    int classification[NODE_COUNT + 1];
};

static const struct snapshot snapshot = {
    .order = {A, B, C, D},
    .tail = D,
    .last = A,
    .prev = A,
    .numa = {[A] = 0, [B] = 1, [C] = 1, [D] = 1},
    .classification = {[A] = 0, [B] = 1, [C] = 0, [D] = 1}
};

static volatile enum node next[NODE_COUNT + 1];
static volatile enum phase_end outcome;

static bool selected(enum node head, enum node candidate)
{
    return snapshot.classification[head] == snapshot.classification[candidate];
}

static void relink(enum node prev, enum node curr, enum node last,
                   enum node succ)
{
    next[prev] = succ;
    next[curr] = next[last];
    next[last] = curr;
}

static enum phase_end shuffle(void)
{
    enum node last = snapshot.last;
    enum node prev = snapshot.prev;

    for (int visit = 0; visit < PHASE_VISITS; ++visit) {
        enum node curr = next[prev];
        if (curr == NIL)
            return AT_END;
        if (curr == snapshot.tail)
            return AT_TAIL;

        if (!selected(A, curr)) {
            prev = curr;
        } else if (prev == last) {
            last = curr;
            prev = curr;
        } else {
            enum node succ = next[curr];
            if (succ == NIL)
                return NO_SUCCESSOR;
            relink(prev, curr, last, succ);
            last = curr;
        }
    }
    return CUTOFF;
}

static void check_final_list(void)
{
    int position[NODE_COUNT + 1] = {0};
    enum node curr = A;
    int visited = 0;
    bool valid_walk = true;

    for (; visited < SCAN_VISITS && curr != NIL; ++visited) {
        if (curr < A || curr >= NODE_LIMIT || position[curr] != 0) {
            valid_walk = false;
            break;
        }
        position[curr] = visited + 1;
        curr = next[curr];
    }
    bool complete = valid_walk && visited == NODE_COUNT && curr == NIL &&
                    position[snapshot.tail] == NODE_COUNT;

    bool selected_present = true;
    bool stable = true;
    int prior_unselected = 0;
    for (int i = 0; i < NODE_COUNT; ++i) {
        enum node node = snapshot.order[i];
        if (node == A || node == snapshot.tail)
            continue;
        if (selected(A, node)) {
            selected_present = selected_present && position[node] != 0;
        } else if (position[node] != 0) {
            stable = stable && prior_unselected < position[node];
            prior_unselected = position[node];
        }
    }

    assert(!selected_present || stable);
    assert(complete);
}

int main(void)
{
    for (int i = 0; i < NODE_COUNT - 1; ++i)
        next[snapshot.order[i]] = snapshot.order[i + 1];
    next[snapshot.order[NODE_COUNT - 1]] = NIL;

    outcome = shuffle();
    check_final_list();
    return 0;
}
