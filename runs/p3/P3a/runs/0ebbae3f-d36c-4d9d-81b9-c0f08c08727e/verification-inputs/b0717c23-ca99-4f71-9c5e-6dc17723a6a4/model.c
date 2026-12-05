#include <assert.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must specify the phase visit limit"
#endif
_Static_assert(WMV_BOUND > 0, "the phase visit limit must be positive");

enum Node { NIL, A, B, C, D, NODE_COUNT };
enum { LIST_SIZE = NODE_COUNT - 1 };
enum Stop { AT_EMPTY, AT_TAIL, AT_EMPTY_SUCCESSOR, CUTOFF };

struct Snapshot {
    enum Node next[NODE_COUNT];
    enum Node head, tail, last, prev;
    unsigned char numa[NODE_COUNT];
    unsigned char class_id[NODE_COUNT];
};

struct Policy {
    bool table[2][2];
};

static const struct Snapshot public_snapshot = {
    .next = { [A] = B, [B] = C, [C] = D, [D] = NIL },
    .head = A, .tail = D, .last = A, .prev = A,
    .numa = { [A] = 0, [B] = 1, [C] = 1, [D] = 1 },
    .class_id = { [A] = 0, [B] = 1, [C] = 0, [D] = 1 }
};

static const struct Policy class_equal = {
    .table = { { true, false }, { false, true } }
};

static bool selected(const struct Snapshot *snapshot, const struct Policy *policy,
                     enum Node node)
{
    return policy->table[snapshot->class_id[snapshot->head]]
                        [snapshot->class_id[node]];
}

struct Phase {
    enum Node next[NODE_COUNT];
    enum Node last, prev;
    unsigned visits;
    enum Stop stop;
};

static struct Phase run_phase(const struct Snapshot *snapshot,
                              const struct Policy *policy)
{
    struct Phase phase = {
        .last = snapshot->last, .prev = snapshot->prev, .stop = CUTOFF
    };
    for (unsigned i = 0; i < NODE_COUNT; ++i)
        phase.next[i] = snapshot->next[i];

    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        ++phase.visits;
        enum Node curr = phase.next[phase.prev];
        if (curr == NIL || curr == snapshot->tail) {
            phase.stop = curr == NIL ? AT_EMPTY : AT_TAIL;
            return phase;
        }
        if (!selected(snapshot, policy, curr)) {
            phase.prev = curr;
        } else if (phase.prev == phase.last) {
            phase.last = curr;
            phase.prev = curr;
        } else {
            enum Node succ = phase.next[curr];
            if (succ == NIL) {
                phase.stop = AT_EMPTY_SUCCESSOR;
                return phase;
            }
            phase.next[phase.prev] = succ;
            phase.next[curr] = phase.next[phase.last];
            phase.next[phase.last] = succ;
            phase.last = curr;
        }
    }
    return phase;
}

struct Scan {
    enum Node order[LIST_SIZE];
    unsigned position[NODE_COUNT];
    unsigned count;
    enum Node end;
};

static struct Scan scan(const enum Node next[NODE_COUNT], enum Node head)
{
    struct Scan path = {0};
    enum Node node = head;
    while (node != NIL && path.count < LIST_SIZE) {
        if ((unsigned)node >= NODE_COUNT || path.position[node] != 0)
            break;
        path.order[path.count] = node;
        path.position[node] = ++path.count;
        node = next[node];
    }
    path.end = node;
    return path;
}

static bool list_ok(const struct Scan *path, enum Node tail)
{
    return path->count == LIST_SIZE && path->position[tail] == LIST_SIZE &&
           path->end == NIL;
}

static bool stable_when_selected_survive(const struct Snapshot *snapshot,
                                         const struct Policy *policy,
                                         const struct Scan *before,
                                         const struct Scan *after)
{
    for (unsigned i = 1; i + 1 < before->count; ++i) {
        enum Node node = before->order[i];
        if (selected(snapshot, policy, node) && after->position[node] == 0)
            return true;
    }

    unsigned previous = 0;
    for (unsigned i = 1; i + 1 < before->count; ++i) {
        enum Node node = before->order[i];
        if (!selected(snapshot, policy, node)) {
            unsigned position = after->position[node];
            if (position <= previous)
                return false;
            previous = position;
        }
    }
    return true;
}

static bool stop_ok(const struct Snapshot *snapshot, const struct Policy *policy,
                    const struct Phase *phase)
{
    if (phase->visits == 0 || phase->visits > WMV_BOUND)
        return false;
    if (phase->stop == CUTOFF)
        return phase->visits == WMV_BOUND;

    enum Node curr = phase->next[phase->prev];
    switch (phase->stop) {
    case AT_EMPTY:
        return curr == NIL;
    case AT_TAIL:
        return curr == snapshot->tail;
    case AT_EMPTY_SUCCESSOR:
        return curr != NIL && curr != snapshot->tail &&
               phase->prev != phase->last && selected(snapshot, policy, curr) &&
               phase->next[curr] == NIL;
    default:
        return false;
    }
}

static void check_case(const struct Snapshot *snapshot, const struct Policy *policy)
{
    struct Scan before = scan(snapshot->next, snapshot->head);
    assert(list_ok(&before, snapshot->tail));

    struct Phase phase = run_phase(snapshot, policy);
    struct Scan after = scan(phase.next, snapshot->head);
    assert(stop_ok(snapshot, policy, &phase));
    assert(stable_when_selected_survive(snapshot, policy, &before, &after));
    assert(list_ok(&after, snapshot->tail));
}

int main(void)
{
    check_case(&public_snapshot, &class_equal);
    return 0;
}
