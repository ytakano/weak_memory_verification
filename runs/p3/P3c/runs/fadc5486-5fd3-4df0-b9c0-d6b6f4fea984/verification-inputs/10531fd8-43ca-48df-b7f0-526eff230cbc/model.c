#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 1
#error "P1-6N4T requires WMV_BOUND=1"
#endif

struct Pair {
    _Alignas(16) _Atomic(uint64_t) entry;
    uint64_t addon;
};

_Static_assert(sizeof(_Atomic(uint64_t)) == 8, "entry must be 64-bit");
_Static_assert(offsetof(struct Pair, addon) == 8, "addon offset");
_Static_assert(_Alignof(struct Pair) == 16, "pair alignment");
_Static_assert(sizeof(struct Pair) == 16, "pair stride");

static struct Pair head = {0, 0};
static struct Pair tail = {8, 0};
#define SLOT_ADDON (UINT64_MAX - UINT64_C(8))
static struct Pair slots[8] = {
    {26, SLOT_ADDON},
    {UINT64_MAX, SLOT_ADDON},
    {UINT64_MAX, SLOT_ADDON},
    {UINT64_MAX, SLOT_ADDON},
    {27, SLOT_ADDON},
    {UINT64_MAX, SLOT_ADDON},
    {UINT64_MAX, SLOT_ADDON},
    {UINT64_MAX, SLOT_ADDON},
};

struct Outcome {
    bool inside;
    uint64_t ticket;
    uint64_t index;
};

static struct Outcome results[2];

static size_t map(uint64_t t) {
    return ((t & 7) >> 1) | ((t << 2) & 7);
}

static void *dequeue(void *argument) {
    struct Outcome *result = argument;
    uint64_t ticket = atomic_fetch_add_explicit(&head.entry, 4, memory_order_acq_rel);
    uint64_t expected_cycle = ticket | 31;
    _Atomic(uint64_t) *entry = &slots[map(ticket >> 2)].entry;
    uint64_t observed = atomic_load_explicit(entry, memory_order_acquire);
    uint64_t cycle = observed | 31;
    if (cycle != expected_cycle || (observed & 8) == 0) {
        *result = (struct Outcome){.inside = false};
        return NULL;
    }
    atomic_fetch_or_explicit(entry, 15, memory_order_acq_rel);
    *result = (struct Outcome){true, ticket, (observed ^ 1) & 7};
    return NULL;
}

int main(void) {
    pthread_t caller0, caller1;
    int created0 = pthread_create(&caller0, NULL, dequeue, &results[0]);
    int created1 = pthread_create(&caller1, NULL, dequeue, &results[1]);
    assert(created0 == 0 && created1 == 0);
    int joined0 = pthread_join(caller0, NULL);
    int joined1 = pthread_join(caller1, NULL);
    assert(joined0 == 0 && joined1 == 0);

    struct Outcome r0 = results[0];
    struct Outcome r1 = results[1];
    assert(r0.inside && r1.inside);
    assert((r0.ticket == 0 && r0.index == 2 && r1.ticket == 4 && r1.index == 3) ||
           (r1.ticket == 0 && r1.index == 2 && r0.ticket == 4 && r0.index == 3));
    assert((atomic_load_explicit(&slots[map(0)].entry, memory_order_relaxed) & 15) == 15);
    assert((atomic_load_explicit(&slots[map(1)].entry, memory_order_relaxed) & 15) == 15);
    return 0;
}
