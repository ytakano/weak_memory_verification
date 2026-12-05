#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verifier
#endif

_Static_assert(WMV_BOUND == 3, "case.md phase bound");

enum Node { NIL, A, B, C, D };
enum { NODE_COUNT = 4 };
enum Exit { REACHED_END, NO_SUCCESSOR, CUTOFF };

struct Result {
    enum Exit exit;
    int visits;
    enum Node observed;
};

static const int numa[NODE_COUNT + 1] = {
    [A] = 0, [B] = 1, [C] = 0, [D] = 1
};

static int selected(enum Node a, enum Node b)
{
    return numa[a] == numa[b];
}

static struct Result shuffle(enum Node next[NODE_COUNT + 1])
{
    const enum Node tail = D;
    enum Node last = A;
    enum Node prev = A;

    for (int visit = 1; visit <= WMV_BOUND; ++visit) {
        enum Node curr = next[prev];
        if (curr == NIL || curr == tail) {
            return (struct Result){REACHED_END, visit, curr};
        }
        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                enum Node succ = next[curr];
                if (succ == NIL) {
                    return (struct Result){NO_SUCCESSOR, visit, succ};
                }
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    return (struct Result){CUTOFF, WMV_BOUND, NIL};
}

static void check_final_list(const enum Node next[NODE_COUNT + 1])
{
    int position[NODE_COUNT + 1] = {0};
    enum Node node = A;
    enum Node final_node = NIL;

    for (int i = 1; i <= NODE_COUNT; ++i) {
        assert(node >= A && node <= D);
        assert(position[node] == 0);
        position[node] = i;
        final_node = node;
        node = next[node];
    }
    assert(final_node == D);
    assert(node == NIL);
    assert(position[A] && position[B] && position[C] && position[D]);

    int all_selected_present = 1;
    for (int i = B; i <= D; ++i) {
        if (selected(A, i) && position[i] == 0) {
            all_selected_present = 0;
        }
    }
    if (all_selected_present) {
        /* Numeric order B < C < D is their order in the initial list. */
        for (int i = B; i <= D; ++i) {
            for (int j = i + 1; j <= D; ++j) {
                if (!selected(A, i) && !selected(A, j)) {
                    assert(position[i] < position[j]);
                }
            }
        }
    }
}

int main(void)
{
    enum Node next[NODE_COUNT + 1] = {
        [NIL] = NIL, [A] = B, [B] = C, [C] = D, [D] = NIL
    };
    struct Result result = shuffle(next);
    check_final_list(next);

    /* For this snapshot, the two non-tail candidates are consumed before
       the third probe sees D. Reaching D on the last probe is an early return. */
    assert(result.visits == WMV_BOUND);
    assert(result.exit == REACHED_END);
    assert(result.observed == D);
    return 0;
}
