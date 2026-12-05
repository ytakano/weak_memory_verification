#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 3
#error P1-5L1X requires WMV_BOUND=3
#endif

enum { ACTIVE = 1, BOTH_READERS = 3, BATCH = 7 };

typedef struct {
    bool present;
    uint64_t old;
    uint64_t change;
    unsigned detach_origins;
    unsigned returned_tokens;
} RefEvent;

static _Atomic uint64_t slots[2] = { ACTIVE, ACTIVE };
static _Atomic uint64_t refs = 0;
static RefEvent log_events[3];

static uint64_t attachment(unsigned i) { return 2 + i; }

static void record_return(RefEvent *event) { event->returned_tokens = BATCH; }

static void leave(unsigned i) {
    uint64_t prev = atomic_exchange_explicit(&slots[i], 0, memory_order_seq_cst);
    if (prev == attachment(i)) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, UINT64_C(1), memory_order_acq_rel);
        RefEvent event = { true, old, UINT64_MAX, 1U << i, 0 };
        if (old == 1)
            record_return(&event);
        log_events[i] = event;
    }
}

static void *reader(void *arg) {
    leave(*(const unsigned *)arg);
    return NULL;
}

static void *retire(void *arg) {
    (void)arg;
    uint64_t added = 0;
    unsigned skipped = 0;
    for (unsigned i = 0; i < 2; ++i) {
        uint64_t prev = atomic_load_explicit(&slots[i], memory_order_acquire);
        unsigned failures = 0;
        for (; failures < WMV_BOUND; ++failures) {
            if (prev == 0) {
                skipped |= 1U << i;
                break;
            }
            if (atomic_compare_exchange_weak_explicit(
                    &slots[i], &prev, attachment(i), memory_order_acq_rel,
                    memory_order_acquire)) {
                ++added;
                break;
            }
        }
        if (failures == WMV_BOUND)
            return NULL;
    }
    uint64_t old = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    RefEvent event = { true, old, added, skipped, 0 };
    if (old == UINT64_C(0) - added)
        record_return(&event);
    log_events[2] = event;
    return NULL;
}

static void check_history(uint64_t final_refs) {
    static const unsigned orders[6][3] = {
        {0, 1, 2}, {0, 2, 1}, {1, 0, 2},
        {1, 2, 0}, {2, 0, 1}, {2, 1, 0},
    };
    const bool cutoff = !log_events[2].present;
    bool matched = false;
    unsigned returns = 0;
    for (unsigned i = 0; i < 3; ++i) {
        unsigned tokens = log_events[i].returned_tokens;
        assert(tokens == 0 || tokens == BATCH);
        returns += tokens != 0;
    }
    assert(returns <= 1);
    if (!cutoff)
        assert(returns == 1 && final_refs == 0);

    for (unsigned j = 0; j < 6; ++j) {
        uint64_t value = 0;
        unsigned origins = 0;
        bool safe = true;
        bool match = true;
        for (unsigned k = 0; k < 3; ++k) {
            RefEvent event = log_events[orders[j][k]];
            if (!event.present)
                continue;
            if (event.old != value) {
                match = false;
                break;
            }
            value += event.change;
            origins |= event.detach_origins;
            if (event.returned_tokens != 0 && origins != BOTH_READERS)
                safe = false;
        }
        if (match) {
            matched = true;
            assert(safe);
        }
    }
    assert(matched);
}

int main(void) {
    unsigned ids[2] = {0, 1};
    pthread_t threads[3];
    for (unsigned i = 0; i < 2; ++i) {
        int rc = pthread_create(&threads[i], NULL, reader, &ids[i]);
        assert(rc == 0);
    }
    int rc = pthread_create(&threads[2], NULL, retire, NULL);
    assert(rc == 0);
    for (unsigned i = 0; i < 3; ++i) {
        rc = pthread_join(threads[i], NULL);
        assert(rc == 0);
    }
    check_history(atomic_load_explicit(&refs, memory_order_relaxed));
    return 0;
}
