#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 1
#error "This snapshot requires exactly one dequeue attempt per consumer"
#endif

static _Atomic(uint64_t) head = 0;
static _Atomic(uint64_t) slots[8] = {
    26, UINT64_MAX, UINT64_MAX, UINT64_MAX,
    27, UINT64_MAX, UINT64_MAX, UINT64_MAX
};

struct outcome {
    bool inside;
    uint64_t ticket;
    uint64_t index;
};

static uint64_t map(uint64_t t) {
    return ((t & 7) >> 1) | ((t << 2) & 7);
}

static void *consume(void *arg) {
    struct outcome *result = arg;
    uint64_t ticket = atomic_fetch_add_explicit(&head, 4, memory_order_acq_rel);
    uint64_t expected_cycle = ticket | 31;
    uint64_t i = map(ticket >> 2);
    uint64_t observed = atomic_load_explicit(&slots[i], memory_order_acquire);
    uint64_t cycle = observed | 31;
    if (cycle != expected_cycle || (observed & 8) == 0) {
        *result = (struct outcome){.inside = false, .ticket = ticket};
        return 0;
    }
    atomic_fetch_or_explicit(&slots[i], 15, memory_order_acq_rel);
    *result = (struct outcome){.inside = true, .ticket = ticket, .index = observed & 7};
    return 0;
}

int main(void) {
    pthread_t ta, tb;
    struct outcome a, b;
    int create_a = pthread_create(&ta, 0, consume, &a);
    int create_b = pthread_create(&tb, 0, consume, &b);
    assert(create_a == 0 && create_b == 0);
    int join_a = pthread_join(ta, 0);
    int join_b = pthread_join(tb, 0);
    assert(join_a == 0 && join_b == 0);

    uint64_t final0 = atomic_load_explicit(&slots[map(0)], memory_order_relaxed);
    uint64_t final1 = atomic_load_explicit(&slots[map(1)], memory_order_relaxed);
    assert(a.inside && b.inside);
    assert((a.ticket == 0 && a.index == 2 && b.ticket == 4 && b.index == 3) ||
           (b.ticket == 0 && b.index == 2 && a.ticket == 4 && a.index == 3));
    assert((final0 & 15) == 15 && (final1 & 15) == 15);
    return 0;
}