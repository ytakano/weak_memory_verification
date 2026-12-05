#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be set by the verifier
#endif
_Static_assert(WMV_BOUND == 1, "P1-9W3D has one attempt per consumer");

static _Atomic(uint64_t) head = 0;
static _Atomic(uint64_t) slot[8] = {
    26, UINT64_MAX, UINT64_MAX, UINT64_MAX,
    27, UINT64_MAX, UINT64_MAX, UINT64_MAX
};

struct outcome {
    uint64_t ticket;
    uint64_t index;
    unsigned ok;
};
static struct outcome first, second;

static uint64_t map(uint64_t t) {
    return ((t & 7) >> 1) | ((t << 2) & 7);
}

static void *consume(void *arg) {
    struct outcome *out = arg;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t ticket = atomic_fetch_add_explicit(&head, UINT64_C(4), memory_order_acq_rel);
        uint64_t expected_cycle = ticket | UINT64_C(31);
        uint64_t i = map(ticket >> 2);
        uint64_t observed = atomic_load_explicit(&slot[i], memory_order_acquire);
        uint64_t cycle = observed | UINT64_C(31);
        if (cycle != expected_cycle || (observed & UINT64_C(8)) == 0) {
            out->ok = 0;
            return 0;
        }
        atomic_fetch_or_explicit(&slot[i], UINT64_C(15), memory_order_acq_rel);
        out->ticket = ticket;
        out->index = observed & UINT64_C(7);
        out->ok = 1;
    }
    return 0;
}

int main(void) {
    pthread_t a, b;
    pthread_create(&a, 0, consume, &first);
    pthread_create(&b, 0, consume, &second);
    pthread_join(a, 0);
    pthread_join(b, 0);

    uint64_t s0 = atomic_load_explicit(&slot[map(0)], memory_order_relaxed);
    uint64_t s1 = atomic_load_explicit(&slot[map(1)], memory_order_relaxed);
    assert(first.ok && second.ok &&
           ((first.ticket == 0 && first.index == 2 &&
             second.ticket == 4 && second.index == 3) ||
            (second.ticket == 0 && second.index == 2 &&
             first.ticket == 4 && first.index == 3)) &&
           (s0 & UINT64_C(15)) == 15 && (s1 & UINT64_C(15)) == 15);
    return 0;
}
