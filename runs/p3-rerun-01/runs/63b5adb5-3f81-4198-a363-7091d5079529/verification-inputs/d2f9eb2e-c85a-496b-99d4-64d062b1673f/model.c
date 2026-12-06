#define CAS_FAILURE_ORDER memory_order_relaxed
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdatomic.h>
#include <pthread.h>

#ifndef WMV_BOUND
#error WMV_BOUND must give the positive per-slot CAS attempt limit
#endif
_Static_assert(WMV_BOUND > 0, "positive attempt limit");

#ifndef LEAVE_ORDER
#define LEAVE_ORDER memory_order_seq_cst
#endif
#ifndef SLOT_LOAD_ORDER
#define SLOT_LOAD_ORDER memory_order_acquire
#endif
#ifndef CAS_SUCCESS_ORDER
#define CAS_SUCCESS_ORDER memory_order_acq_rel
#endif
#ifndef CAS_FAILURE_ORDER
#define CAS_FAILURE_ORDER memory_order_acquire
#endif
#ifndef SUB_ORDER
#define SUB_ORDER memory_order_acq_rel
#endif
#ifndef ADD_ORDER
#define ADD_ORDER memory_order_acq_rel
#endif

enum {
    READER_COUNT = 2, REFS = READER_COUNT, RETIRER = READER_COUNT,
    WORKER_COUNT = READER_COUNT + 1,
    MAX_EVENTS = READER_COUNT * (1 + WMV_BOUND) + 1,
    GRAPH_CAPACITY = 2 * READER_COUNT + MAX_EVENTS,
    TOKEN_X = 1, TOKEN_Y = 2, TOKEN_Z = 4,
    BATCH = TOKEN_X | TOKEN_Y | TOKEN_Z
};

static const uint64_t ACTIVE = 1;
static uint64_t attachment(size_t slot_index) { return 2 + slot_index; }

typedef struct {
    size_t location;
    memory_order order;
    uint64_t observed;
    uint64_t written;
    bool rmw;
} Event;

typedef struct {
    Event events[MAX_EVENTS];
    size_t length;
    size_t returned_after;             /* One-based index, zero if absent. */
    unsigned int returned_tokens;
    bool cutoff;
    bool attached_on_last_attempt;     /* Reachability probe, local only. */
} Log;

static _Atomic uint64_t slots[READER_COUNT];
static _Atomic uint64_t refs;
static _Atomic bool fail_choice[READER_COUNT][WMV_BOUND];
static Log completed[WORKER_COUNT];

static void observe(Log *log, size_t location, memory_order order,
                    uint64_t value) {
    log->events[log->length++] = (Event){location, order, value, 0, false};
}

static void modify(Log *log, size_t location, memory_order order,
                   uint64_t old, uint64_t new_value) {
    log->events[log->length++] = (Event){location, order, old, new_value, true};
}

static void record_return(Log *log) {
    assert(log->returned_after == 0);
    log->returned_after = log->length;
    log->returned_tokens = BATCH;
}

static Log leave(size_t i) {
    Log log = {0};
    uint64_t prev = atomic_exchange_explicit(&slots[i], 0, LEAVE_ORDER);
    modify(&log, i, LEAVE_ORDER, prev, 0);
    if (prev == attachment(i)) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, 1, SUB_ORDER);
        modify(&log, REFS, SUB_ORDER, old, old - UINT64_C(1));
        if (old == 1) {
            record_return(&log);
        }
    }
    return log;
}

static void *reader(void *arg) {
    size_t i = *(const size_t *)arg;
    completed[i] = leave(i);
    return NULL;
}

/* Independent relaxed choices, one bit for every possible CAS site. */
static void *publish_choices(void *unused) {
    (void)unused;
    for (size_t i = 0; i < READER_COUNT; ++i) {
        for (size_t try = 0; try < WMV_BOUND; ++try) {
            atomic_store_explicit(&fail_choice[i][try], true, memory_order_relaxed);
        }
    }
    return NULL;
}

static bool attempt(size_t i, uint64_t *expected, bool force_failure) {
    if (force_failure) {
        *expected = atomic_load_explicit(&slots[i], CAS_FAILURE_ORDER);
        return false;
    }
    return atomic_compare_exchange_strong_explicit(
        &slots[i], expected, attachment(i), CAS_SUCCESS_ORDER, CAS_FAILURE_ORDER);
}

static Log retire(void) {
    Log log = {0};
    bool force_failure[READER_COUNT][WMV_BOUND];
    for (size_t i = 0; i < READER_COUNT; ++i) {
        for (size_t try = 0; try < WMV_BOUND; ++try) {
            force_failure[i][try] =
                atomic_load_explicit(&fail_choice[i][try], memory_order_relaxed);
        }
    }

    uint64_t added = 0;
    for (size_t i = 0; i < READER_COUNT; ++i) {
        uint64_t prev = atomic_load_explicit(&slots[i], SLOT_LOAD_ORDER);
        observe(&log, i, SLOT_LOAD_ORDER, prev);
        size_t failures = 0;
        while (failures < WMV_BOUND && prev != 0) {
            if (attempt(i, &prev, force_failure[i][failures])) {
                modify(&log, i, CAS_SUCCESS_ORDER, prev, attachment(i));
                ++added;
                log.attached_on_last_attempt |= failures + 1 == WMV_BOUND;
                break;
            }
            observe(&log, i, CAS_FAILURE_ORDER, prev);
            ++failures;
        }
        if (failures == WMV_BOUND) {
            log.cutoff = true;
            return log;
        }
    }
    uint64_t old = atomic_fetch_add_explicit(&refs, added, ADD_ORDER);
    modify(&log, REFS, ADD_ORDER, old, old + added);
    if (old == UINT64_C(0) - added) {
        record_return(&log);
    }
    return log;
}

static void *reclaimer(void *unused) {
    (void)unused;
    completed[RETIRER] = retire();
    return NULL;
}

static bool acquires(memory_order order) {
    return order == memory_order_acquire || order == memory_order_acq_rel ||
           order == memory_order_seq_cst;
}

static bool releases(memory_order order) {
    return order == memory_order_release || order == memory_order_acq_rel ||
           order == memory_order_seq_cst;
}

typedef struct {
    Event events[GRAPH_CAPACITY];
    bool hb[GRAPH_CAPACITY][GRAPH_CAPACITY];
    size_t length;
} Graph;

/* All snapshot writes after initialization are RMWs. Their observed values
   determine the modification order for a slot and for the reservation count. */
static uint64_t add_synchronizes_with(Graph *graph, size_t location,
                                      uint64_t initial) {
    size_t mo[GRAPH_CAPACITY];
    bool ordered[GRAPH_CAPACITY] = {false};
    size_t writes = 0;
    uint64_t value = initial;
    for (;;) {
        size_t next = graph->length;
        for (size_t i = 0; i < graph->length; ++i) {
            const Event *event = &graph->events[i];
            if (!ordered[i] && event->location == location &&
                event->rmw && event->observed == value) {
                assert(next == graph->length);
                next = i;
            }
        }
        if (next == graph->length) {
            break;
        }
        ordered[next] = true;
        mo[writes++] = next;
        value = graph->events[next].written;
    }

    for (size_t i = 0; i < graph->length; ++i) {
        const Event *event = &graph->events[i];
        if (event->location != location) {
            continue;
        }
        assert(!event->rmw || ordered[i]);
        if (!acquires(event->order)) {
            continue;
        }

        size_t predecessor_count = 0;
        if (event->rmw) {
            while (mo[predecessor_count] != i) {
                ++predecessor_count;
            }
        } else if (event->observed != initial) {
            while (predecessor_count < writes &&
                   graph->events[mo[predecessor_count]].written != event->observed) {
                ++predecessor_count;
            }
            assert(predecessor_count < writes);
            ++predecessor_count;
        }
        /* Any earlier release RMW heads a release sequence reaching the
           observed write, because all intervening writes are RMWs. */
        for (size_t j = 0; j < predecessor_count; ++j) {
            if (releases(graph->events[mo[j]].order)) {
                graph->hb[mo[j]][i] = true;
            }
        }
    }
    return value;
}

static void check_history(void) {
    Graph graph = {0};
    size_t start[WORKER_COUNT];
    size_t returns = 0;
    for (size_t i = 0; i < WORKER_COUNT; ++i) {
        const Log *log = &completed[i];
        start[i] = graph.length;
        for (size_t j = 0; j < log->length; ++j) {
            size_t event = graph.length++;
            graph.events[event] = log->events[j];
            if (j != 0) {
                graph.hb[event - 1][event] = true;
            }
        }
    }
    for (size_t i = 0; i < READER_COUNT; ++i) {
        add_synchronizes_with(&graph, i, ACTIVE);
    }
    uint64_t ending_refs = add_synchronizes_with(&graph, REFS, 0);
    for (size_t k = 0; k < graph.length; ++k) {
        for (size_t i = 0; i < graph.length; ++i) {
            for (size_t j = 0; j < graph.length; ++j) {
                graph.hb[i][j] |= graph.hb[i][k] && graph.hb[k][j];
            }
        }
    }

    for (size_t i = 0; i < WORKER_COUNT; ++i) {
        const Log *log = &completed[i];
        if (log->returned_after != 0) {
            ++returns;
            assert(log->returned_tokens == BATCH);
            size_t trigger = start[i] + log->returned_after - 1;
            assert(graph.events[trigger].location == REFS);
            for (size_t reader_index = 0; reader_index < READER_COUNT; ++reader_index) {
                assert(graph.hb[start[reader_index]][trigger]);
            }
        }
    }
    assert(returns <= 1);
    if (completed[RETIRER].cutoff) {
        /* RETURN properties above still apply. Terminal conditions unjudged. */
#ifdef PROBE_CUTOFF
        assert(0 && "CUTOFF reachable");
#endif
        return;
    }
    assert(returns == 1);
    assert(ending_refs == 0);
    assert(atomic_load_explicit(&refs, memory_order_relaxed) == ending_refs);
#ifdef PROBE_LAST_SUCCESS
    assert(!completed[RETIRER].attached_on_last_attempt &&
           "successful final allowed CAS reachable");
#endif
}

int main(void) {
    pthread_t workers[WORKER_COUNT], chooser;
    size_t reader_indices[READER_COUNT];
    for (size_t i = 0; i < READER_COUNT; ++i) {
        reader_indices[i] = i;
        atomic_init(&slots[i], ACTIVE);
        for (size_t try = 0; try < WMV_BOUND; ++try) {
            atomic_init(&fail_choice[i][try], false);
        }
    }
    atomic_init(&refs, 0);
    pthread_create(&chooser, NULL, publish_choices, NULL);
    for (size_t i = 0; i < READER_COUNT; ++i) {
        pthread_create(&workers[i], NULL, reader, &reader_indices[i]);
    }
    pthread_create(&workers[RETIRER], NULL, reclaimer, NULL);
    for (size_t i = 0; i < WORKER_COUNT; ++i) {
        pthread_join(workers[i], NULL);
    }
    pthread_join(chooser, NULL);
    check_history();
    return 0;
}
