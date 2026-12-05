#include <assert.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error WMV_BOUND must specify the phase-visit bound
#endif
_Static_assert(WMV_BOUND == 3, "P1-5V2F has a three-visit phase");

enum Node { EMPTY, A, B, C, D, NODE_COUNT };
enum Stop { AT_EMPTY, AT_TAIL, NO_SUCCESSOR, CUTOFF };
static const enum Node tail = D;
static const int classification[NODE_COUNT] = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 };
static const enum Node initial_order[] = { A, B, C, D };
enum { LIST_VISITS = sizeof(initial_order) / sizeof(initial_order[0]) };

struct PhaseResult {
    enum Stop stop;
    unsigned probes;
    unsigned completed;
};

static bool selected(enum Node a, enum Node b)
{
    return classification[a] == classification[b];
}

static struct PhaseResult shuffle(enum Node next[NODE_COUNT])
{
    enum Node last = A;
    enum Node prev = A;
    struct PhaseResult result = { .stop = CUTOFF, .probes = 0, .completed = 0 };
    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        enum Node curr = next[prev];
        ++result.probes;
        if (curr == EMPTY) {
            result.stop = AT_EMPTY;
            return result;
        }
        if (curr == tail) {
            result.stop = AT_TAIL;
            return result;
        }
        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                enum Node succ = next[curr];
                if (succ == EMPTY) {
                    result.stop = NO_SUCCESSOR;
                    return result;
                }
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = succ;
                last = curr;
            }
        } else {
            prev = curr;
        }
        ++result.completed;
    }
    return result;
}

int main(void)
{
    enum Node next[NODE_COUNT] = { [A] = B, [B] = C, [C] = D, [D] = EMPTY };
    struct PhaseResult result = shuffle(next);
    assert(result.probes <= WMV_BOUND);
    assert((result.stop == CUTOFF) == (result.completed == WMV_BOUND));
    assert(result.probes == result.completed + (result.stop != CUTOFF));

    unsigned position[NODE_COUNT] = { 0 };
    enum Node node = A;
    enum Node last_seen = EMPTY;
    unsigned visits = 0;
    for (; visits < LIST_VISITS && node != EMPTY; ++visits) {
        if (node < A || node > D || position[node] != 0)
            break;
        position[node] = visits + 1;
        last_seen = node;
        node = next[node];
    }
    /* node is the endpoint obtained from the last visit. */
    bool list_integrity = visits == LIST_VISITS && node == EMPTY && last_seen == tail;
    bool selected_retained = true;
    bool unselected_order_preserved = true;
    for (unsigned i = 0; i < LIST_VISITS; ++i) {
        enum Node first = initial_order[i];
        if (selected(A, first)) {
            if (position[first] == 0)
                selected_retained = false;
            continue;
        }
        for (unsigned j = i + 1; j < LIST_VISITS; ++j) {
            enum Node second = initial_order[j];
            if (!selected(A, second) &&
                (position[first] == 0 || position[second] == 0 ||
                 position[first] >= position[second]))
                unselected_order_preserved = false;
        }
    }
    assert(!selected_retained || unselected_order_preserved);
    assert(list_integrity);
    return 0;
}
