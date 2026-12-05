#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be set by the finite verifier
#endif
_Static_assert(WMV_BOUND == 1, "P1-6N4T has exactly one attempt per consumer");

typedef struct {
    _Alignas(16) _Atomic uint64_t entry;
    uint64_t addon;
} Pair;

_Static_assert(sizeof(Pair) == 16 && _Alignof(Pair) == 16,
               "pair layout in the snapshot");

static Pair head = {0, 0};
static Pair tail = {8, 0};
static Pair slots[8] = {
    {26, UINT64_MAX - 8}, {UINT64_MAX, UINT64_MAX - 8},
    {UINT64_MAX, UINT64_MAX - 8}, {UINT64_MAX, UINT64_MAX - 8},
    {27, UINT64_MAX - 8}, {UINT64_MAX, UINT64_MAX - 8},
    {UINT64_MAX, UINT64_MAX - 8}, {UINT64_MAX, UINT64_MAX - 8}
};

typedef struct {
    uint64_t ticket;
    unsigned index;
    unsigned accepted;
} Result;

static Result results[2];

static uint64_t map(uint64_t t) {
    return ((t & 7) >> 1) | ((t << 2) & 7);
}

static void *consumer(void *arg) {
    Result *result = arg;
    uint64_t ticket = atomic_fetch_add_explicit(&head.entry, 4, memory_order_acq_rel);
    uint64_t i = map(ticket >> 2);
    uint64_t observed = atomic_load_explicit(&slots[i].entry, memory_order_acquire);
    result->ticket = ticket;
    if ((observed | 31) != (ticket | 31) || (observed & 8) == 0) {
        result->accepted = 0;
        return 0;
    }
    atomic_fetch_or_explicit(&slots[i].entry, 15, memory_order_acq_rel);
    result->index = (unsigned)((observed ^ 1) & 7);
    result->accepted = 1;
    return 0;
}

int main(void) {
    pthread_t a, b;
    pthread_create(&a, 0, consumer, &results[0]);
    pthread_create(&b, 0, consumer, &results[1]);
    pthread_join(a, 0);
    pthread_join(b, 0);

    uint64_t first = atomic_load_explicit(&slots[0].entry, memory_order_relaxed);
    uint64_t second = atomic_load_explicit(&slots[4].entry, memory_order_relaxed);
    unsigned ordered_ab =
        results[0].ticket == 0 && results[0].index == 3 &&
        results[1].ticket == 4 && results[1].index == 2;
    unsigned ordered_ba =
        results[1].ticket == 0 && results[1].index == 3 &&
        results[0].ticket == 4 && results[0].index == 2;
    assert(results[0].accepted && results[1].accepted &&
           (ordered_ab || ordered_ba) && (first & 15) == 15 && (second & 15) == 15);
    return 0;
}
