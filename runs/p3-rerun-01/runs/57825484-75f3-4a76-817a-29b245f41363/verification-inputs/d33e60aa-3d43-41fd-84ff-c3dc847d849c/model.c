#include <assert.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be the phase visit cap"
#endif
_Static_assert(WMV_BOUND > 0, "the phase visit cap must be positive");

enum { NIL, A, B, C, D, NODE_COUNT };
enum { DATA_NODES = NODE_COUNT - 1, ALL_NODES = (1u << NODE_COUNT) - 2u };

typedef struct {
    unsigned next[NODE_COUNT];
} Links;

typedef struct {
    Links initial;
    unsigned head;
    unsigned tail;
    unsigned numa[NODE_COUNT];
} Snapshot;

typedef enum { REACHED_END, NO_SUCCESSOR, CUTOFF } Exit;

typedef struct {
    Links links;
    unsigned probes;
    unsigned processed;
    unsigned last_curr;
    unsigned last_succ;
    Exit exit;
} Phase;

static bool selected(const Snapshot *snapshot, unsigned node)
{
    return snapshot->numa[snapshot->head] == snapshot->numa[node];
}

static Phase run_phase(const Snapshot *snapshot)
{
    Phase phase = { .links = snapshot->initial, .exit = CUTOFF };
    unsigned *next = phase.links.next;
    unsigned last = snapshot->head;
    unsigned prev = snapshot->head;

    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        unsigned curr = next[prev];
        ++phase.probes;
        phase.last_curr = curr;
        if (curr == NIL || curr == snapshot->tail) {
            phase.exit = REACHED_END;
            return phase;
        }
        if (selected(snapshot, curr)) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                unsigned succ = next[curr];
                phase.last_succ = succ;
                if (succ == NIL) {
                    phase.exit = NO_SUCCESSOR;
                    return phase;
                }
                next[prev] = succ;
                next[curr] = next[last];
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
        ++phase.processed;
    }
    return phase;
}

typedef struct {
    unsigned order[DATA_NODES];
    unsigned length;
    unsigned seen;
    unsigned next_node;
} Walk;

static Walk walk(const Links *links, unsigned head)
{
    Walk trace = { .next_node = head };
    for (unsigned i = 0; i < DATA_NODES; ++i) {
        unsigned node = trace.next_node;
        if (node == NIL || node >= NODE_COUNT ||
            (trace.seen & (1u << node)) != 0) {
            break;
        }
        trace.order[trace.length++] = node;
        trace.seen |= 1u << node;
        trace.next_node = links->next[node];
    }
    return trace;
}

static bool valid_chain(const Snapshot *snapshot, const Walk *trace)
{
    return trace->length == DATA_NODES &&
           trace->seen == ALL_NODES &&
           trace->order[DATA_NODES - 1] == snapshot->tail &&
           trace->next_node == NIL;
}

static Walk unselected_order(const Snapshot *snapshot, const Walk *trace)
{
    Walk result = {0};
    for (unsigned i = 0; i < trace->length; ++i) {
        unsigned node = trace->order[i];
        if (!selected(snapshot, node)) {
            result.order[result.length++] = node;
        }
    }
    return result;
}

static void check_phase(const Snapshot *snapshot)
{
    Walk before = walk(&snapshot->initial, snapshot->head);
    assert(valid_chain(snapshot, &before));
    Phase phase = run_phase(snapshot);
    Walk after = walk(&phase.links, snapshot->head);

    assert(phase.probes <= WMV_BOUND);
    assert((phase.exit == CUTOFF) == (phase.processed == WMV_BOUND));
    if (phase.exit == REACHED_END) {
        assert(phase.probes == phase.processed + 1);
        assert(phase.last_curr == NIL || phase.last_curr == snapshot->tail);
    }
    if (phase.exit == NO_SUCCESSOR) {
        assert(phase.probes == phase.processed + 1);
        assert(phase.last_curr != NIL && phase.last_curr != snapshot->tail);
        assert(selected(snapshot, phase.last_curr));
        assert(phase.last_succ == NIL);
    }
    assert(phase.links.next[snapshot->tail] == NIL);

    unsigned selected_nodes = 0;
    for (unsigned i = 0; i < before.length; ++i) {
        unsigned node = before.order[i];
        if (selected(snapshot, node)) {
            selected_nodes |= 1u << node;
        }
    }
    if ((after.seen & selected_nodes) == selected_nodes) {
        Walk left = unselected_order(snapshot, &before);
        Walk right = unselected_order(snapshot, &after);
        assert(left.length == right.length);
        for (unsigned i = 0; i < left.length; ++i) {
            assert(left.order[i] == right.order[i]);
        }
    }
    assert(valid_chain(snapshot, &after));

    // In this fixed snapshot the third probe encounters D before processing it.
    assert(phase.probes == 3);
    assert(phase.processed == 2);
    assert(phase.exit == REACHED_END && phase.last_curr == D);
    assert(after.order[0] == A && after.order[1] == C &&
           after.order[2] == B && after.order[3] == D);
}

int main(void)
{
    const Snapshot assigned = {
        .initial = { .next = { [A] = B, [B] = C, [C] = D, [D] = NIL } },
        .head = A,
        .tail = D,
        .numa = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 },
    };
    check_phase(&assigned);
    return 0;
}
