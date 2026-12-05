#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif
_Static_assert(WMV_BOUND == 1, "Exactly one attempt per consumer");

static _Atomic(uint64_t) head = 0;
static _Atomic(uint64_t) slots[8] = {
    26, UINT64_MAX, UINT64_MAX, UINT64_MAX,
    27, UINT64_MAX, UINT64_MAX, UINT64_MAX
};

struct result {
    bool inside;
    uint64_t ticket;
    uint64_t index;
};

static unsigned map(uint64_t t) {
    return ((t & 7) >> 1) | ((t << 2) & 7);
}

static void *dequeue(void *arg) {
    struct result *out = arg;
    uint64_t ticket = atomic_fetch_add_explicit(&head, 4, memory_order_acq_rel);
    uint64_t expected_cycle = ticket | 31;
    _Atomic(uint64_t) *entry = &slots[map(ticket >> 2)];
    uint64_t observed = atomic_load_explicit(entry, memory_order_acquire);
    if ((observed | 31) != expected_cycle || (observed & 8) == 0) {
        out->inside = false;
        return 0;
    }
    atomic_fetch_or_explicit(entry, 15, memory_order_acq_rel);
    out->ticket = ticket;
    out->index = observed & 7;
    out->inside = true;
    return 0;
}

int main(void) {
    pthread_t a, b;
    struct result ra = {0};
    struct result rb = {0};
    int start_a = pthread_create(&a, 0, dequeue, &ra);
    int start_b = pthread_create(&b, 0, dequeue, &rb);
    assert(start_a == 0 && start_b == 0);
    int join_a = pthread_join(a, 0);
    int join_b = pthread_join(b, 0);
    assert(join_a == 0 && join_b == 0);
    assert(ra.inside && rb.inside &&
           ((ra.ticket == 0 && ra.index == 2 && rb.ticket == 4 && rb.index == 3) ||
            (rb.ticket == 0 && rb.index == 2 && ra.ticket == 4 && ra.index == 3)));
    assert((atomic_load_explicit(&slots[map(0)], memory_order_relaxed) & 15) == 15);
    assert((atomic_load_explicit(&slots[map(1)], memory_order_relaxed) & 15) == 15);
    return 0;
}