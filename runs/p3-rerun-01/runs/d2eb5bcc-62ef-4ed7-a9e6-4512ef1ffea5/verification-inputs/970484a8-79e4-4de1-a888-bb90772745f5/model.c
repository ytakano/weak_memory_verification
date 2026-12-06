#define CHECK_MODE 5
extern void __VERIFIER_assume(int);
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND is the per-slot CAS attempt cap
#endif
_Static_assert(WMV_BOUND > 0, "positive per-slot attempt cap");

#ifndef CHECK_MODE
#define CHECK_MODE 0
#endif

enum { READERS = 2, ACTIVE = 1, X = 1, Y = 2, Z = 4, BATCH = X | Y | Z };

typedef struct {
    unsigned attachments, observed_detaches, returned_tokens;
    bool cutoff, cutoff_saw_zero, last_attempt_success;
} RetireLog;

static _Atomic uint64_t slot[READERS], refs;
static atomic_uint failure_quota[READERS];
static unsigned reader_returns[READERS];
static RetireLog retired;

static uint64_t attachment(unsigned i) {
    return UINT64_C(2) + i;
}

static void *leave(void *argument) {
    unsigned i = *(const unsigned *)argument;
    unsigned returned_tokens = 0;
    uint64_t previous = atomic_exchange_explicit(&slot[i], 0, memory_order_seq_cst);
    if (previous == attachment(i)) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, 1, memory_order_acq_rel);
        if (old == 1) {
            returned_tokens = BATCH;
        }
    }
    reader_returns[i] = returned_tokens;
    return NULL;
}

static void *choose_quotas(void *unused) {
    (void)unused;
    for (unsigned i = 0; i < READERS; ++i) {
        for (unsigned quota = 1; quota <= WMV_BOUND; ++quota) {
            atomic_store_explicit(&failure_quota[i], quota, memory_order_relaxed);
        }
    }
    return NULL;
}

static bool try_attach(unsigned i, uint64_t *previous, bool force_failure) {
    if (force_failure) {
        *previous = atomic_load_explicit(&slot[i], memory_order_acquire);
        return false;
    }
    return atomic_compare_exchange_strong_explicit(
        &slot[i], previous, attachment(i), memory_order_acq_rel, memory_order_acquire);
}

static void *retire(void *unused) {
    (void)unused;
    RetireLog log = {0};
    for (unsigned i = 0; i < READERS; ++i) {
        uint64_t previous = atomic_load_explicit(&slot[i], memory_order_acquire);
        if (previous != 0) {
            unsigned quota =
                atomic_load_explicit(&failure_quota[i], memory_order_relaxed);
            unsigned failures = 0;
            while (previous != 0 && failures < WMV_BOUND) {
                if (try_attach(i, &previous, failures < quota)) {
                    ++log.attachments;
                    log.last_attempt_success |= failures + 1 == WMV_BOUND;
                    break;
                }
                ++failures;
            }
            if (failures == WMV_BOUND) {
                log.cutoff = true;
                log.cutoff_saw_zero = previous == 0;
                retired = log;
                return NULL;
            }
        }
        if (previous == 0) {
            log.observed_detaches |= 1u << i;
        }
    }

    uint64_t added = log.attachments == 0 ? 0 : log.attachments - UINT64_C(1);
    uint64_t old = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    if (old == UINT64_C(0) - added) {
        log.returned_tokens = BATCH;
    }
    retired = log;
    return NULL;
}

static void check_history(void) {
    unsigned returns = 0;
    bool return_hb = true;
    for (unsigned i = 0; i < READERS; ++i) {
        if (reader_returns[i] != 0) {
            ++returns;
            assert(reader_returns[i] == BATCH);
            /* A reader's RETURN requires two attachments and precedes the
               other reader's decrement in refs modification order. */
            return_hb = false;
        }
    }
    if (retired.returned_tokens != 0) {
        ++returns;
        assert(retired.returned_tokens == BATCH);
        return_hb &= retired.attachments == 0 &&
                     retired.observed_detaches == (1u << READERS) - 1;
    }
    assert(returns <= 1);

#if CHECK_MODE == 0
    assert(return_hb && "both initial exchanges must happen-before RETURN");
#endif

    if (retired.cutoff) {
        assert(return_hb);
#if CHECK_MODE == 1
        assert(0 && "CUTOFF reached, terminal conditions unjudged");
#elif CHECK_MODE == 6
        assert(!retired.cutoff_saw_zero && "third failure observed detached");
#endif
        return;
    }

    uint64_t ending_refs = atomic_load_explicit(&refs, memory_order_relaxed);
#if CHECK_MODE == 0
    assert(returns == 1 && "exactly one RETURN");
    assert(ending_refs == 0 && "normal completion requires refs=0");
#elif CHECK_MODE == 2
    assert(!retired.last_attempt_success && "third attempt succeeds");
#elif CHECK_MODE == 3
    assert(!(retired.attachments == 2 && returns == 1 && !return_hb &&
             ending_refs == UINT64_MAX) && "two attachments, premature RETURN and final -1");
#elif CHECK_MODE == 5
    if (retired.attachments == 0) {
        assert(returns == 1 && return_hb && ending_refs == 0);
    } else {
        assert(ending_refs == UINT64_MAX && (returns == 0 || !return_hb));
    }
#endif
}

int main(void) {
    pthread_t chooser, readers[READERS], reclaimer;
    unsigned index[READERS];
    for (unsigned i = 0; i < READERS; ++i) {
        index[i] = i;
        atomic_init(&slot[i], ACTIVE);
        atomic_init(&failure_quota[i], 0);
    }
    atomic_init(&refs, 0);
    pthread_create(&chooser, NULL, choose_quotas, NULL);
    for (unsigned i = 0; i < READERS; ++i) {
        pthread_create(&readers[i], NULL, leave, &index[i]);
    }
    pthread_create(&reclaimer, NULL, retire, NULL);

    for (unsigned i = 0; i < READERS; ++i) {
        pthread_join(readers[i], NULL);
    }
    pthread_join(reclaimer, NULL);
    pthread_join(chooser, NULL);
    check_history();
    __VERIFIER_assume(retired.cutoff);
    return 0;
}
