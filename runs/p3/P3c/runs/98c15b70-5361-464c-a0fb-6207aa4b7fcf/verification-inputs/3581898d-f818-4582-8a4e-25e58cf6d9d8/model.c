#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 3
#error "This case requires WMV_BOUND=3"
#endif

extern int __VERIFIER_nondet_int(void);

enum { ACTIVE = 1, ATTACH_0 = 2, ATTACH_1 = 3, WHOLE_BATCH = 7 };
enum scan_result { SAW_ZERO, ATTACHED, CUTOFF };

struct reader_log {
    bool decremented;
    uint64_t before;
    unsigned returned;
};

struct retire_log {
    enum scan_result first;
    enum scan_result second;
    bool adjusted;
    uint64_t before;
    unsigned returned;
};

static _Atomic(uint32_t) slot_0 = ACTIVE;
static _Atomic(uint32_t) slot_1 = ACTIVE;
static _Atomic(uint64_t) refs = 0;
static struct reader_log left_log, right_log;
static struct retire_log batch_log;

static void leave(_Atomic(uint32_t) *slot, uint32_t attachment,
                  struct reader_log *log) {
    uint32_t prev = atomic_exchange_explicit(slot, 0, memory_order_seq_cst);
    if (prev == attachment) {
        uint64_t before = atomic_fetch_sub_explicit(&refs, UINT64_C(1),
                                                   memory_order_acq_rel);
        log->decremented = true;
        log->before = before;
        if (before == 1) {
            log->returned = WHOLE_BATCH;
        }
    }
}

static void *left(void *unused) {
    leave(&slot_0, ATTACH_0, &left_log);
    return 0;
}

static void *right(void *unused) {
    leave(&slot_1, ATTACH_1, &right_log);
    return 0;
}

static bool weak_attach(_Atomic(uint32_t) *slot, uint32_t *prev,
                        uint32_t attachment) {
    if (__VERIFIER_nondet_int()) {
        *prev = atomic_load_explicit(slot, memory_order_acquire);
        return false;
    }
    return atomic_compare_exchange_strong_explicit(
        slot, prev, attachment, memory_order_acq_rel, memory_order_acquire);
}

static enum scan_result scan(_Atomic(uint32_t) *slot, uint32_t attachment) {
    uint32_t prev = atomic_load_explicit(slot, memory_order_acquire);
    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        if (prev == 0) {
            return SAW_ZERO;
        }
        if (weak_attach(slot, &prev, attachment)) {
            return ATTACHED;
        }
    }
    return CUTOFF;
}

static void *retire(void *unused) {
    enum scan_result first = scan(&slot_0, ATTACH_0);
    batch_log.first = first;
    if (first == CUTOFF) {
        return 0;
    }
    enum scan_result second = scan(&slot_1, ATTACH_1);
    batch_log.second = second;
    if (second == CUTOFF) {
        return 0;
    }

    uint64_t added = (uint64_t)(first == ATTACHED) + (second == ATTACHED);
    uint64_t before = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    batch_log.adjusted = true;
    batch_log.before = before;
    if (before == (uint64_t)0 - added) {
        batch_log.returned = WHOLE_BATCH;
    }
    return 0;
}

int main(void) {
    pthread_t l, r, t;
    pthread_create(&l, 0, left, 0);
    pthread_create(&r, 0, right, 0);
    pthread_create(&t, 0, retire, 0);
    pthread_join(l, 0);
    pthread_join(r, 0);
    pthread_join(t, 0);

    const unsigned a = left_log.returned;
    const unsigned b = right_log.returned;
    const unsigned c = batch_log.returned;
    const unsigned returns = (a != 0) + (b != 0) + (c != 0);
    assert(returns <= 1);
    const bool cutoff = batch_log.first == CUTOFF || batch_log.second == CUTOFF;
    assert(batch_log.adjusted == !cutoff);
    if (cutoff) {
        assert(returns == 0);
        return 0;
    }

    const bool l_attached = batch_log.first == ATTACHED;
    const bool r_attached = batch_log.second == ATTACHED;
    const uint64_t added = (uint64_t)l_attached + r_attached;
    assert(left_log.decremented == l_attached);
    assert(right_log.decremented == r_attached);

    // A slot with SAW_ZERO contributes the exchange-to-scan sw edge.
    // ATTACHED instead requires the reader's decrement in the refs prefix.
    if (c != 0) {
        assert(batch_log.before == (uint64_t)0 - added);
    }
    if (a != 0) {
        assert(l_attached && left_log.before == 1);
    }
    if (b != 0) {
        assert(r_attached && right_log.before == 1);
    }
    assert(returns == 1);
    assert((a | b | c) == WHOLE_BATCH);
    assert(atomic_load_explicit(&refs, memory_order_relaxed) == 0);
    return 0;
}
