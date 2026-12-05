#include <assert.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
#if WMV_BOUND != 3
#error P1-5V2F requires WMV_BOUND equal to 3
#endif
#ifdef NDEBUG
#error Assertions must remain enabled
#endif

enum node { EMPTY, A, B, C, D };
enum result { RETURNED, CUTOFF };

static volatile int next_link[] = {EMPTY, B, C, D, EMPTY};
static const int policy_class[] = {0, 0, 1, 0, 1};
static const int tail = D;

static int selected(int a, int b) {
    return policy_class[a] == policy_class[b];
}

static enum result relocate(void) {
    int last = A;
    int prev = A;
    for (int visits = 0; visits < WMV_BOUND; ++visits) {
        int curr = next_link[prev];
        if (curr == EMPTY || curr == tail) {
            return RETURNED;
        }
        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                int succ = next_link[curr];
                if (succ == EMPTY) {
                    return RETURNED;
                }
                next_link[prev] = succ;
                next_link[curr] = next_link[last];
                next_link[last] = succ;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    return CUTOFF;
}

struct walk {
    int cursor;
    int end_node;
    unsigned seen;
    int positions[D + 1];
    int valid;
};

static void visit(struct walk *walk, int position) {
    int curr = walk->cursor;
    if (!walk->valid || curr == EMPTY) {
        return;
    }
    if (curr < A || curr > D || (walk->seen & (1u << curr)) != 0) {
        walk->valid = 0;
        return;
    }
    walk->seen |= 1u << curr;
    walk->positions[curr] = position;
    walk->end_node = curr;
    walk->cursor = next_link[curr];
}

int main(void) {
    if (relocate() == CUTOFF) {
        return 0;
    }

    struct walk walk = { .cursor = A, .valid = 1 };
    visit(&walk, 1);
    visit(&walk, 2);
    visit(&walk, 3);
    visit(&walk, 4);

    const unsigned all_nodes = (1u << A) | (1u << B) | (1u << C) | (1u << D);
    int shape_ok = walk.valid && walk.seen == all_nodes &&
                   walk.end_node == D && walk.cursor == EMPTY;
    /* C is the only selectable candidate apart from the anchor A.
       B and D, including the fixed tail, are the original unselected pair. */
    int order_ok = walk.positions[C] == 0 ||
                   (walk.positions[B] != 0 && walk.positions[D] != 0 &&
                    walk.positions[B] < walk.positions[D]);
    assert(shape_ok && order_ok);
    return 0;
}
