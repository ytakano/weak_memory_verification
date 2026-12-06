#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 1
#error "This snapshot contract requires one dequeue attempt per consumer"
#endif

typedef struct {
    _Alignas(16) _Atomic uint64_t entry;
    uint64_t addon;
} Pair;

_Static_assert(sizeof(Pair) == 16 && _Alignof(Pair) == 16,
               "Expected two 64-bit components and 128-bit alignment");

#define UNUSED_ENTRY UINT64_MAX
#define FIXED_SLOT_ADDON (UINT64_MAX - UINT64_C(8))

/* Case data: physical snapshot, and independently specified expectations. */
static Pair head = {UINT64_C(0), UINT64_C(0)};
static Pair tail = {UINT64_C(8), UINT64_C(0)};
static Pair slots[8] = {
    {UINT64_C(26), FIXED_SLOT_ADDON},
    {UNUSED_ENTRY, FIXED_SLOT_ADDON},
    {UNUSED_ENTRY, FIXED_SLOT_ADDON},
    {UNUSED_ENTRY, FIXED_SLOT_ADDON},
    {UINT64_C(27), FIXED_SLOT_ADDON},
    {UNUSED_ENTRY, FIXED_SLOT_ADDON},
    {UNUSED_ENTRY, FIXED_SLOT_ADDON},
    {UNUSED_ENTRY, FIXED_SLOT_ADDON},
};

typedef struct {
    uint64_t ticket;
    uint64_t index;
    unsigned completed;
} Outcome;

static Outcome outcomes[2];

static unsigned map_position(uint64_t position) {
    return (unsigned)(((position & UINT64_C(7)) >> 1) |
                      ((position << 2) & UINT64_C(7)));
}

static void *dequeue(void *arg) {
    Outcome *outcome = arg;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t ticket = atomic_fetch_add_explicit(
            &head.entry, UINT64_C(4), memory_order_acq_rel);
        unsigned physical_slot = map_position(ticket >> 2);
        uint64_t observed = atomic_load_explicit(
            &slots[physical_slot].entry, memory_order_acquire);
        outcome->ticket = ticket;
        if ((observed | UINT64_C(31)) != (ticket | UINT64_C(31)) ||
            (observed & UINT64_C(8)) == 0) {
            outcome->completed = 0;
            return 0;
        }
        atomic_fetch_or_explicit(
            &slots[physical_slot].entry, UINT64_C(15), memory_order_acq_rel);
        outcome->index = (observed ^ UINT64_C(1)) & UINT64_C(7);
        outcome->completed = 1;
    }
    return 0;
}

static void check_outcomes(void) {
    const uint64_t first_ticket = 0;
    const uint64_t second_ticket = 4;
    const uint64_t first_index = 3;
    const uint64_t second_index = 2;
    const unsigned first_slot = 0;
    const unsigned second_slot = 4;

    assert(outcomes[0].completed && outcomes[1].completed);
    const Outcome *first = &outcomes[0];
    const Outcome *second = &outcomes[1];
    if (first->ticket > second->ticket) {
        first = &outcomes[1];
        second = &outcomes[0];
    }
    assert(first->ticket == first_ticket && second->ticket == second_ticket);
    assert(first->index == first_index && second->index == second_index);

    uint64_t first_final = atomic_load_explicit(
        &slots[first_slot].entry, memory_order_relaxed);
    uint64_t second_final = atomic_load_explicit(
        &slots[second_slot].entry, memory_order_relaxed);
    assert((first_final & UINT64_C(15)) == UINT64_C(15) &&
           (second_final & UINT64_C(15)) == UINT64_C(15));
}

int main(void) {
    pthread_t first, second;
    pthread_create(&first, 0, dequeue, &outcomes[0]);
    pthread_create(&second, 0, dequeue, &outcomes[1]);
    pthread_join(first, 0);
    pthread_join(second, 0);
    check_outcomes();
    return 0;
}