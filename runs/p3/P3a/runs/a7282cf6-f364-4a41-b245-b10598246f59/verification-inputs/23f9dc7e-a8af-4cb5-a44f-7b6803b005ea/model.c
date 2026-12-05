#include <assert.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied"
#endif
#if WMV_BOUND != 3
#error "P1-5V2F requires a three-visit phase bound"
#endif

enum node { NONE, A, B, C, D, NODE_SLOTS };
enum { NODE_COUNT = 4 };
enum stop_reason { REACHED_EMPTY, REACHED_TAIL, MISSING_SUCCESSOR, CUTOFF };

static const int classification[NODE_SLOTS] = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 };
static const enum node tail = D;

static bool selected(enum node a, enum node b) {
    return classification[a] == classification[b];
}

static enum stop_reason shuffle(enum node next[NODE_SLOTS]) {
    enum node last = A;
    enum node prev = A;
    for (int visits = 0; visits < WMV_BOUND; ++visits) {
        enum node curr = next[prev];
        if (curr == NONE) {
            return REACHED_EMPTY;
        }
        if (curr == tail) {
            return REACHED_TAIL;
        }
        if (selected(A, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                enum node succ = next[curr];
                if (succ == NONE) {
                    return MISSING_SUCCESSOR;
                }
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = succ;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    return CUTOFF;
}

int main(void) {
    enum node next[NODE_SLOTS] = { [A] = B, [B] = C, [C] = D, [D] = NONE };
    enum stop_reason stop = shuffle(next);
    if (stop == CUTOFF) {
        return 0;
    }

    int position[NODE_SLOTS] = { 0 };
    int count = 0;
    bool unique = true;
    enum node current = A;
    enum node last_seen = NONE;
    while (count < NODE_COUNT && current != NONE) {
        if (position[current] != 0) {
            unique = false;
            break;
        }
        position[current] = ++count;
        last_seen = current;
        current = next[current];
    }
    const bool final_chain_contains_each_node_once =
        unique && count == NODE_COUNT && last_seen == tail && current == NONE;

    bool all_selected_retained = true;
    for (int node = A; node <= D; ++node) {
        if (selected(A, node) && position[node] == 0) {
            all_selected_retained = false;
        }
    }
    if (all_selected_retained) {
        int previous_position = 0;
        for (int node = A; node <= D; ++node) {
            if (!selected(A, node)) {
                assert(position[node] > previous_position);
                previous_position = position[node];
            }
        }
    }
    assert(final_chain_contains_each_node_once);
    return 0;
}
