#include <assert.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error "Pass the phase visit bound as WMV_BOUND"
#endif
_Static_assert(WMV_BOUND > 0, "The phase needs a positive visit bound");

enum Node { NIL, A, B, C, D, NODE_SLOTS };
enum { NODE_COUNT = NODE_SLOTS - 1 };

struct Snapshot {
    unsigned next[NODE_SLOTS];
    unsigned head;
    unsigned tail;
    unsigned last;
    unsigned prev;
};

static const struct Snapshot initial = {
    .next = { [A] = B, [B] = C, [C] = D, [D] = NIL },
    .head = A,
    .tail = D,
    .last = A,
    .prev = A,
};

static const unsigned numa[NODE_SLOTS] = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 };

static bool selected(unsigned owner, unsigned node)
{
    return numa[owner] == numa[node];
}

enum Stop { END_OF_LIST, AT_TAIL, NO_SUCCESSOR, CUTOFF };

static enum Stop run_phase(struct Snapshot *state)
{
    for (unsigned visit = 0; visit < WMV_BOUND; ++visit) {
        const unsigned curr = state->next[state->prev];
        if (curr == NIL)
            return END_OF_LIST;
        if (curr == state->tail)
            return AT_TAIL;
        if (!selected(A, curr)) {
            state->prev = curr;
            continue;
        }
        if (state->prev == state->last) {
            state->last = curr;
            state->prev = curr;
            continue;
        }
        const unsigned succ = state->next[curr];
        if (succ == NIL)
            return NO_SUCCESSOR;
        state->next[state->prev] = succ;
        state->next[curr] = state->next[state->last];
        state->next[state->last] = curr;
        state->last = curr;
    }
    return CUTOFF;
}

struct Walk {
    unsigned order[NODE_COUNT];
    unsigned position[NODE_SLOTS]; /* zero means absent */
    unsigned count;
    unsigned endpoint;
};

static struct Walk walk_from_head(const struct Snapshot *state)
{
    struct Walk walk = {0};
    unsigned node = state->head;
    while (walk.count < NODE_COUNT && node != NIL) {
        if (node >= NODE_SLOTS || walk.position[node] != 0)
            break;
        walk.order[walk.count] = node;
        ++walk.count;
        walk.position[node] = walk.count;
        node = state->next[node];
    }
    walk.endpoint = node;
    return walk;
}

static bool complete_list(const struct Snapshot *state, const struct Walk *walk)
{
    return walk->count == NODE_COUNT &&
           walk->order[NODE_COUNT - 1] == state->tail &&
           walk->endpoint == NIL;
}

static bool preserves_unselected_order(const struct Walk *before,
                                       const struct Walk *after)
{
    bool all_selected_present = true;
    bool in_order = true;
    unsigned previous_position = 0;
    for (unsigned i = 0; i < before->count; ++i) {
        const unsigned node = before->order[i];
        const unsigned position = after->position[node];
        if (selected(A, node)) {
            all_selected_present = all_selected_present && position != 0;
        } else {
            in_order = in_order && position > previous_position;
            previous_position = position;
        }
    }
    return !all_selected_present || in_order;
}

int main(void)
{
    const struct Walk before = walk_from_head(&initial);
    assert(complete_list(&initial, &before));
    struct Snapshot state = initial;
    const enum Stop stop = run_phase(&state);
    /* Check that the assigned snapshot reaches its terminal property checks. */
    assert(stop == AT_TAIL);

    const struct Walk after = walk_from_head(&state);
    assert(complete_list(&state, &after));
    assert(preserves_unselected_order(&before, &after));
    return 0;
}
