#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 1
#error "WMV_BOUND must be 1 (one dequeue per consumer)"
#endif

struct entry {
    _Alignas(16) _Atomic uint64_t value;
};

struct outcome {
    bool completed;
    uint64_t ticket;
    uint64_t index;
};

static struct entry head;
static struct entry slots[8];

static unsigned map(uint64_t t) {
    return (unsigned)(((t & 7) >> 1) | ((t << 2) & 7));
}

static void *dequeue(void *arg) {
    struct outcome *out = arg;
    uint64_t ticket = atomic_fetch_add_explicit(&head.value, 4, memory_order_acq_rel);
    uint64_t expected_cycle = ticket | 31;
    _Atomic uint64_t *entry = &slots[map(ticket >> 2)].value;
    uint64_t observed = atomic_load_explicit(entry, memory_order_acquire);
    uint64_t cycle = observed | 31;
    if (cycle != expected_cycle || (observed & 8) == 0) {
        out->completed = false;
        return 0;
    }
    atomic_fetch_or_explicit(entry, 15, memory_order_acq_rel);
    *out = (struct outcome){ true, ticket, (observed ^ 1) & 7 };
    return 0;
}

int main(void) {
    atomic_init(&head.value, 0);
    for (unsigned i = 0; i < 8; ++i) {
        uint64_t initial = i == map(0) ? 26 : (i == map(1) ? 27 : UINT64_MAX);
        atomic_init(&slots[i].value, initial);
    }

    pthread_t left, right;
    struct outcome left_out, right_out;
    int left_created = pthread_create(&left, 0, dequeue, &left_out);
    int right_created = pthread_create(&right, 0, dequeue, &right_out);
    assert(left_created == 0 && right_created == 0);
    int left_joined = pthread_join(left, 0);
    int right_joined = pthread_join(right, 0);
    assert(left_joined == 0 && right_joined == 0);

    assert(left_out.completed && right_out.completed);
    struct outcome first = left_out;
    struct outcome second = right_out;
    if (right_out.ticket < left_out.ticket) {
        first = right_out;
        second = left_out;
    }
    assert(first.ticket == 0 && second.ticket == 4);
    assert((atomic_load_explicit(&slots[map(0)].value, memory_order_acquire) & 15) == 15);
    assert((atomic_load_explicit(&slots[map(1)].value, memory_order_acquire) & 15) == 15);
    assert(first.index == 2 && second.index == 3);
    return 0;
}