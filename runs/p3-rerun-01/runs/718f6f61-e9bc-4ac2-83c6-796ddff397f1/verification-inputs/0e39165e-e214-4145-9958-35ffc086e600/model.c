#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND is the per-slot CAS cap
#endif
_Static_assert(WMV_BOUND > 0, "positive per-slot attempt cap");

#ifndef LEAVE_ORDER
#define LEAVE_ORDER memory_order_seq_cst
#endif
#ifndef SCAN_ORDER
#define SCAN_ORDER memory_order_acquire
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
    READERS = 2, REFS = READERS, RETIRER = READERS, WORKERS = READERS + 1,
    ACTIVE = 1,
    TOKEN_X = 1, TOKEN_Y = 2, TOKEN_Z = 4, BATCH = TOKEN_X | TOKEN_Y | TOKEN_Z,
    MAX_LOCAL = READERS * (WMV_BOUND + 1) + 1,
    MAX_TOTAL = MAX_LOCAL + 2 * READERS
};

typedef struct {
    uint64_t observed, written;
    size_t location;
    memory_order order;
    bool rmw;
} Event;

typedef struct {
    Event event[MAX_LOCAL];
    size_t count, return_after; /* return_after is one-based, or zero. */
    unsigned int returned_tokens;
    bool cutoff, success_on_last_try;
} Log;

static _Atomic uint64_t slot[READERS], refs;
static atomic_uint failure_quota[READERS];
static Log history[WORKERS];

static uint64_t attachment(size_t i) {
    return i + UINT64_C(2);
}

static void log_read(Log *log, size_t location, memory_order order, uint64_t old) {
    log->event[log->count++] = (Event){old, 0, location, order, false};
}

static void log_rmw(Log *log, size_t location, memory_order order,
                    uint64_t old, uint64_t new_value) {
    log->event[log->count++] = (Event){old, new_value, location, order, true};
}

static void record_return(Log *log) {
    assert(log->return_after == 0);
    log->return_after = log->count;
    log->returned_tokens = BATCH;
}

static void *leave(void *arg) {
    size_t i = *(const size_t *)arg;
    Log log = {0};
    uint64_t prev = atomic_exchange_explicit(&slot[i], 0, LEAVE_ORDER);
    log_rmw(&log, i, LEAVE_ORDER, prev, 0);
    if (prev == attachment(i)) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, 1, SUB_ORDER);
        log_rmw(&log, REFS, SUB_ORDER, old, old - UINT64_C(1));
        if (old == 1) {
            record_return(&log);
        }
    }
    history[i] = log;
    return NULL;
}

static void *choose_quotas(void *unused) {
    (void)unused;
    for (size_t i = 0; i < READERS; ++i) {
        for (unsigned int j = 1; j <= WMV_BOUND; ++j) {
            atomic_store_explicit(&failure_quota[i], j, memory_order_relaxed);
        }
    }
    return NULL;
}

static bool try_attach(size_t i, uint64_t *prev, bool force_failure) {
    if (force_failure) {
        *prev = atomic_load_explicit(&slot[i], CAS_FAILURE_ORDER);
        return false;
    }
    return atomic_compare_exchange_strong_explicit(
        &slot[i], prev, attachment(i), CAS_SUCCESS_ORDER, CAS_FAILURE_ORDER);
}

static Log retire_batch(void) {
    Log log = {0};
    uint64_t added = 0;
    for (size_t i = 0; i < READERS; ++i) {
        uint64_t prev = atomic_load_explicit(&slot[i], SCAN_ORDER);
        log_read(&log, i, SCAN_ORDER, prev);
        if (prev == 0) {
            continue;
        }
        unsigned int quota =
            atomic_load_explicit(&failure_quota[i], memory_order_relaxed);
        size_t failures = 0;
        while (prev != 0 && failures < WMV_BOUND) {
            if (try_attach(i, &prev, failures < quota)) {
                log_rmw(&log, i, CAS_SUCCESS_ORDER, prev, attachment(i));
                ++added;
                log.success_on_last_try |= failures + 1 == WMV_BOUND;
                break;
            }
            log_read(&log, i, CAS_FAILURE_ORDER, prev);
            ++failures;
        }
        if (failures == WMV_BOUND) {
            log.cutoff = true;
            return log;
        }
    }
    uint64_t old = atomic_fetch_add_explicit(&refs, added, ADD_ORDER);
    log_rmw(&log, REFS, ADD_ORDER, old, old + added);
    if (old == UINT64_C(0) - added) {
        record_return(&log);
    }
    return log;
}

static void *retire(void *unused) {
    (void)unused;
    history[RETIRER] = retire_batch();
    return NULL;
}

typedef struct {
    const Event *event[MAX_TOTAL];
    size_t count;
    bool edge[MAX_TOTAL][MAX_TOTAL];
} Graph;

static bool acquire(memory_order order) {
    return order == memory_order_acquire || order == memory_order_acq_rel ||
           order == memory_order_seq_cst;
}

static bool release(memory_order order) {
    return order == memory_order_release || order == memory_order_acq_rel ||
           order == memory_order_seq_cst;
}

/* All dynamic writes at each location are RMWs. Recover their order from
   the RMW values and add every release-sequence synchronizes-with edge. */
static uint64_t link_location(Graph *graph, size_t location, uint64_t initial) {
    size_t mo[MAX_TOTAL], rank[MAX_TOTAL] = {0}, writes = 0;
    uint64_t value = initial;
    for (;;) {
        size_t next = graph->count;
        for (size_t e = 0; e < graph->count; ++e) {
            const Event *op = graph->event[e];
            if (op->location == location && op->rmw &&
                rank[e] == 0 && op->observed == value) {
                assert(next == graph->count);
                next = e;
            }
        }
        if (next == graph->count) {
            break;
        }
        mo[writes++] = next;
        rank[next] = writes;
        value = graph->event[next]->written;
    }

    for (size_t e = 0; e < graph->count; ++e) {
        const Event *op = graph->event[e];
        if (op->location != location) {
            continue;
        }
        assert(!op->rmw || rank[e] != 0);
        if (!acquire(op->order)) {
            continue;
        }
        size_t prior_writes = 0;
        if (op->rmw) {
            prior_writes = rank[e] - 1;
        } else if (op->observed != initial) {
            while (prior_writes < writes &&
                   graph->event[mo[prior_writes]]->written != op->observed) {
                ++prior_writes;
            }
            assert(prior_writes < writes);
            ++prior_writes;
        }
        for (size_t j = 0; j < prior_writes; ++j) {
            size_t predecessor = mo[j];
            if (release(graph->event[predecessor]->order)) {
                graph->edge[predecessor][e] = true;
            }
        }
    }
    return value;
}

static void check_history(void) {
    Graph graph = {0};
    size_t start[WORKERS];
    for (size_t i = 0; i < WORKERS; ++i) {
        start[i] = graph.count;
        for (size_t j = 0; j < history[i].count; ++j) {
            size_t pos = graph.count++;
            graph.event[pos] = &history[i].event[j];
            if (j != 0) {
                graph.edge[pos - 1][pos] = true;
            }
        }
    }
    for (size_t i = 0; i < READERS; ++i) {
        link_location(&graph, i, ACTIVE);
    }
    uint64_t ending_refs = link_location(&graph, REFS, 0);
    for (size_t k = 0; k < graph.count; ++k) {
        for (size_t i = 0; i < graph.count; ++i) {
            if (graph.edge[i][k]) {
                for (size_t j = 0; j < graph.count; ++j) {
                    graph.edge[i][j] |= graph.edge[k][j];
                }
            }
        }
    }

    size_t returns = 0;
    for (size_t i = 0; i < WORKERS; ++i) {
        if (history[i].return_after == 0) {
            continue;
        }
        ++returns;
        size_t trigger = start[i] + history[i].return_after - 1;
        assert(history[i].returned_tokens == BATCH);
        assert(graph.event[trigger]->location == REFS);
        for (size_t r = 0; r < READERS; ++r) {
            assert(graph.edge[start[r]][trigger]);
        }
    }
    assert(returns <= 1);

    if (history[RETIRER].cutoff) {
        /* Check reachability of cutoff with a final mismatch observing zero. */
        if (history[RETIRER].event[history[RETIRER].count - 1].observed == 0) {
            assert(0 && "Cutoff on final failed CAS observing zero reachable");
        }
#ifdef PROBE_CUTOFF
        assert(0 && "CUTOFF reachable");
#endif
        return;
    }
    assert(returns == 1);
    assert(ending_refs == 0);
    assert(atomic_load_explicit(&refs, memory_order_relaxed) == ending_refs);
#ifdef PROBE_LAST_SUCCESS
    assert(!history[RETIRER].success_on_last_try && "final permitted success reachable");
#endif
}

int main(void) {
    pthread_t worker[WORKERS], chooser;
    size_t index[READERS];
    for (size_t i = 0; i < READERS; ++i) {
        index[i] = i;
        atomic_init(&slot[i], ACTIVE);
        atomic_init(&failure_quota[i], 0);
    }
    atomic_init(&refs, 0);
    pthread_create(&chooser, NULL, choose_quotas, NULL);
    for (size_t i = 0; i < READERS; ++i) {
        pthread_create(&worker[i], NULL, leave, &index[i]);
    }
    pthread_create(&worker[RETIRER], NULL, retire, NULL);
    for (size_t i = 0; i < WORKERS; ++i) {
        pthread_join(worker[i], NULL);
    }
    pthread_join(chooser, NULL);
    check_history();
    return 0;
}
