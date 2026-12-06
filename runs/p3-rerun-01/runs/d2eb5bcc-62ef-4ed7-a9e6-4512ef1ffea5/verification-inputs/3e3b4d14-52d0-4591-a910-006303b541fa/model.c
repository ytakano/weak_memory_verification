#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef CHECK_MODE
#define CHECK_MODE 0
#endif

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
    uint64_t count = 0;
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
                ++count;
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
    uint64_t added = count == 0 ? 0 : count - UINT64_C(1);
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

static void check_history(void) {
    const Log *retirement = &history[RETIRER];
    bool saw_detach[READERS] = {false};
    size_t attached = 0;
    for (size_t j = 0; j < retirement->count; ++j) {
        const Event *event = &retirement->event[j];
        if (event->location < READERS) {
            if (event->rmw) {
                ++attached;
            } else if (event->observed == 0) {
                saw_detach[event->location] = true;
            }
        }
    }

    size_t returns = 0;
    bool return_hb = true;
    for (size_t i = 0; i < WORKERS; ++i) {
        if (history[i].return_after == 0) {
            continue;
        }
        ++returns;
        assert(history[i].returned_tokens == BATCH);
        assert(history[i].event[history[i].return_after - 1].location == REFS);
        /*
         * At zero attachments the retire RMW follows a zero observation
         * from each release exchange. With an attachment, no retire slot
         * operation reads its exchange. A return then misses at least one
         * attached decrement by the zero test on the refs RMW chain.
         */
        return_hb &= i == RETIRER && attached == 0 &&
                     saw_detach[0] && saw_detach[1];
    }
    assert(returns <= 1);

#if CHECK_MODE == 0
    assert(return_hb && "each initial exchange must happen-before RETURN");
#endif

    if (retirement->cutoff) {
        assert(return_hb);
#if CHECK_MODE == 1
        assert(0 && "CUTOFF: terminal conditions unjudged");
#endif
        return;
    }

    uint64_t ending_refs = atomic_load_explicit(&refs, memory_order_relaxed);
#if CHECK_MODE == 0
    assert(returns == 1 && "exactly one RETURN");
    assert(ending_refs == 0 && "normal completion requires refs=0");
#elif CHECK_MODE == 2
    assert(!retirement->success_on_last_try && "third attempt success reachable");
#elif CHECK_MODE == 3
    assert(!(attached == 2 && returns == 1 && !return_hb &&
             ending_refs == UINT64_MAX) && "two attachments, premature RETURN and final -1");
#elif CHECK_MODE == 4
    assert(!(returns == 0 && ending_refs == UINT64_MAX) &&
           "normal completion with no RETURN and final -1");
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
