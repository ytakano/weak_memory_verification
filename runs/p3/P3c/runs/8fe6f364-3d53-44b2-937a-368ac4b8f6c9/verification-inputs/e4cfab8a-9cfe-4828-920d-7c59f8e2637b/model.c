#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#if !defined(WMV_BOUND)
#error "WMV_BOUND is required"
#endif
_Static_assert(WMV_BOUND == 1, "P1-9W3D specifies one attempt per consumer");

enum { ORDER = 2, SLOT_COUNT = 1 << (ORDER + 1) };

static _Atomic(uint64_t) head = 0;
static _Atomic(uint64_t) slots[SLOT_COUNT] = {
    26, UINT64_MAX, UINT64_MAX, UINT64_MAX,
    27, UINT64_MAX, UINT64_MAX, UINT64_MAX
};

struct result {
    uint64_t ticket;
    uint64_t index;
    int success;
};

static struct result first;
static struct result second;

static uint64_t map(uint64_t t) {
    return ((t & UINT64_C(7)) >> 1) | ((t << 2) & UINT64_C(7));
}

static void *dequeue(void *arg) {
    struct result *out = arg;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t ticket = atomic_fetch_add_explicit(&head, UINT64_C(4),
                                                    memory_order_acq_rel);
        uint64_t expected_cycle = ticket | UINT64_C(31);
        uint64_t i = map(ticket >> 2);
        uint64_t observed = atomic_load_explicit(&slots[i], memory_order_acquire);
        uint64_t cycle = observed | UINT64_C(31);
        if (cycle != expected_cycle || (observed & UINT64_C(8)) == 0) {
            return 0;
        }
        atomic_fetch_or_explicit(&slots[i], UINT64_C(15), memory_order_acq_rel);
        out->ticket = ticket;
        out->index = observed & UINT64_C(7);
        out->success = 1;
    }
    return 0;
}

int main(void) {
    pthread_t left;
    pthread_t right;
    pthread_create(&left, 0, dequeue, &first);
    pthread_create(&right, 0, dequeue, &second);
    pthread_join(left, 0);
    pthread_join(right, 0);

    uint64_t slot0 = atomic_load_explicit(&slots[map(0)], memory_order_relaxed);
    uint64_t slot4 = atomic_load_explicit(&slots[map(1)], memory_order_relaxed);
    int ordered =
        (first.ticket == 0 && first.index == 2 &&
         second.ticket == 4 && second.index == 3) ||
        (second.ticket == 0 && second.index == 2 &&
         first.ticket == 4 && first.index == 3);

    assert(first.success && second.success && ordered &&
           (slot0 & UINT64_C(15)) == UINT64_C(15) &&
           (slot4 & UINT64_C(15)) == UINT64_C(15));
    return 0;
}
