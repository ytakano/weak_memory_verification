#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verifier
#endif
_Static_assert(WMV_BOUND == 3, "P1-5L1X requires three CAS attempts per slot");

enum { READERS = 2, ACTIVE = 1, ALL_READERS = 3, WHOLE_BATCH = 7 };
static _Atomic uint64_t slots[READERS];
static _Atomic uint64_t refs;
static unsigned reader_id[READERS] = {0, 1};

typedef struct {
    bool present;
    uint64_t old;
    uint64_t delta;
    unsigned exchanges_before;
    unsigned returned;
} RefLog;

/* Each worker owns its log. The parent reads logs after all joins. */
static RefLog dec[READERS], adjust;
static bool cutoff;

static uint64_t attachment(unsigned i) {
    return 2 + i;
}

static void *leave(void *arg) {
    unsigned i = *(const unsigned *)arg;
    uint64_t prev = atomic_exchange_explicit(&slots[i], 0, memory_order_seq_cst);
    if (prev == attachment(i)) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, 1, memory_order_acq_rel);
        dec[i] = (RefLog){true, old, UINT64_MAX, 1u << i,
                          old == 1 ? WHOLE_BATCH : 0};
    }
    return 0;
}

static void *retire(void *arg) {
    (void)arg;
    uint64_t count = 0;
    unsigned observed_zero = 0;
    for (unsigned i = 0; i < READERS; ++i) {
        uint64_t prev = atomic_load_explicit(&slots[i], memory_order_acquire);
        unsigned attempt;
        for (attempt = 0; attempt < WMV_BOUND; ++attempt) {
            if (prev == 0) {
                observed_zero |= 1u << i;
                break;
            }
            if (atomic_compare_exchange_weak_explicit(
                    &slots[i], &prev, attachment(i),
                    memory_order_acq_rel, memory_order_acquire)) {
                ++count;
                break;
            }
        }
        if (attempt == WMV_BOUND) {
            cutoff = true;
            return 0;
        }
    }
    uint64_t old = atomic_fetch_add_explicit(&refs, count, memory_order_acq_rel);
    adjust = (RefLog){true, old, count, observed_zero,
                      old == (uint64_t)0 - count ? WHOLE_BATCH : 0};
    return 0;
}

int main(void) {
    pthread_t threads[READERS + 1];
    for (unsigned i = 0; i < READERS; ++i) {
        atomic_init(&slots[i], ACTIVE);
    }
    atomic_init(&refs, 0);
    for (unsigned i = 0; i < READERS; ++i) {
        int rc = pthread_create(&threads[i], 0, leave, &reader_id[i]);
        assert(rc == 0);
    }
    int rc = pthread_create(&threads[READERS], 0, retire, 0);
    assert(rc == 0);
    for (unsigned i = 0; i <= READERS; ++i) {
        rc = pthread_join(threads[i], 0);
        assert(rc == 0);
    }

    RefLog ops[] = {dec[0], dec[1], adjust};
    uint64_t value = 0;
    unsigned seen = 0;
    unsigned before = 0;
    unsigned returns = 0;
    unsigned n = dec[0].present + dec[1].present + adjust.present;
    for (unsigned step = 0; step < n; ++step) {
        unsigned matches = 0;
        unsigned next = 0;
        for (unsigned i = 0; i <= READERS; ++i) {
            if (ops[i].present && !(seen & (1u << i)) && ops[i].old == value) {
                ++matches;
                next = i;
            }
        }
        assert(matches == 1);
        seen |= 1u << next;
        value += ops[next].delta;
        before |= ops[next].exchanges_before;
        if (ops[next].returned) {
            assert(before == ALL_READERS);
            assert(ops[next].returned == WHOLE_BATCH);
            ++returns;
        }
    }
    assert(returns <= 1);
    if (!cutoff) {
        assert(returns == 1);
        assert(atomic_load_explicit(&refs, memory_order_relaxed) == 0);
    }
    return 0;
}