#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

enum { INACTIVE = 0, ACTIVE = 1 };
static const uint64_t attachment[2] = {2, 3};
static _Atomic(uint64_t) slots[2];
static _Atomic(uint64_t) refs;

struct reader_result {
    unsigned index;
    bool returned;
};
struct retire_result {
    unsigned count;
    bool cutoff;
    bool returned;
};
static struct reader_result readers[2] = {{0, false}, {1, false}};
static struct retire_result reclaimer;

static void *leave(void *arg) {
    struct reader_result *result = arg;
    unsigned i = result->index;
    uint64_t prev = atomic_exchange_explicit(&slots[i], INACTIVE, memory_order_seq_cst);
    if (prev == attachment[i] &&
        atomic_fetch_sub_explicit(&refs, 1, memory_order_acq_rel) == 1) {
        result->returned = true;
    }
    return 0;
}

static void *retire(void *arg) {
    struct retire_result *result = arg;
    unsigned count = 0;
    for (unsigned i = 0; i < 2; ++i) {
        uint64_t prev = atomic_load_explicit(&slots[i], memory_order_acquire);
        unsigned attempt = 0;
        for (; attempt < WMV_BOUND; ++attempt) {
            if (prev == INACTIVE) {
                break;
            }
            if (atomic_compare_exchange_weak_explicit(&slots[i], &prev, attachment[i],
                                                      memory_order_acq_rel, memory_order_acquire)) {
                ++count;
                break;
            }
        }
        if (attempt == WMV_BOUND) {
            result->cutoff = true;
            return 0;
        }
    }
    uint64_t added = count > 0 ? count - 1 : 0;
    result->count = count;
    if (atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel) == (uint64_t)0 - added) {
        result->returned = true;
    }
    return 0;
}

int main(void) {
    _Static_assert(WMV_BOUND == 3, "contract fixes the per-slot attempt limit at 3");
    atomic_init(&slots[0], ACTIVE);
    atomic_init(&slots[1], ACTIVE);
    atomic_init(&refs, 0);
    pthread_t workers[3];
    pthread_create(&workers[0], 0, leave, &readers[0]);
    pthread_create(&workers[1], 0, leave, &readers[1]);
    pthread_create(&workers[2], 0, retire, &reclaimer);
    for (unsigned i = 0; i < 3; ++i) {
        pthread_join(workers[i], 0);
    }

    unsigned returns = (unsigned)readers[0].returned + (unsigned)readers[1].returned +
                       (unsigned)reclaimer.returned;
    // The refs RMW order and Acquire observations of zero determine HB at RETURN.
    assert(!readers[0].returned && !readers[1].returned &&
           (!reclaimer.returned || reclaimer.count == 0) && "both exchanges HB RETURN");
    assert(returns <= 1);
    if (!reclaimer.cutoff) {
        assert(returns == 1);
        assert(atomic_load_explicit(&refs, memory_order_relaxed) == 0);
    }
    return 0;
}