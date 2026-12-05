#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verifier
#endif
#if WMV_BOUND != 3
#error P1-5V2F requires exactly three phase visits
#endif

enum node { END, A, B, C, D };
enum stop { REACHED_END, REACHED_TAIL, NO_SUCCESSOR, CUTOFF };

static const int policy_class[] = { 0, 0, 1, 0, 1 };
static int next[] = { END, B, C, D, END };
static const int tail = D;

static int selected(int a, int b)
{
    return policy_class[a] == policy_class[b];
}

static enum stop shuffle(int *remaining)
{
    int last = A;
    int prev = A;
    volatile int visit_limit = WMV_BOUND;

    for (int visit = 0; visit < visit_limit; ++visit) {
        int curr = next[prev];
        if (curr == END)
            return REACHED_END;
        if (curr == tail)
            return REACHED_TAIL;
        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                int succ = next[curr];
                if (succ == END)
                    return NO_SUCCESSOR;
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = succ;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    *remaining = next[prev];
    return CUTOFF;
}

struct scan {
    int cursor;
    int last;
    unsigned seen;
    int distinct;
    int unselected_order;
};

static void visit_node(struct scan *scan)
{
    int node = scan->cursor;
    if (node == END)
        return;
    if (node < A || node > D) {
        scan->distinct = 0;
        return;
    }
    unsigned bit = 1u << node;
    if (scan->seen & bit)
        scan->distinct = 0;
    if (node == D && !(scan->seen & (1u << B)))
        scan->unselected_order = 0;
    scan->seen |= bit;
    scan->last = node;
    scan->cursor = next[node];
}

int main(void)
{
    int remaining = END;
    enum stop reason = shuffle(&remaining);

    struct scan scan = { A, END, 0u, 1, 1 };
    visit_node(&scan);
    visit_node(&scan);
    visit_node(&scan);
    visit_node(&scan);

    unsigned all_nodes = (1u << A) | (1u << B) | (1u << C) | (1u << D);
    unsigned selected_nodes = (1u << A) | (1u << C);
    int list_ok = scan.distinct && scan.seen == all_nodes &&
                  scan.last == D && scan.cursor == END;
    int order_ok = (scan.seen & selected_nodes) != selected_nodes ||
                   scan.unselected_order;
    int stop_ok = reason == REACHED_END || reason == REACHED_TAIL ||
                  reason == NO_SUCCESSOR ||
                  (reason == CUTOFF && remaining != END && remaining != tail);
    assert(list_ok && order_ok && stop_ok);
    return 0;
}
