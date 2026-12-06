#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied by the verifier"
#endif

enum { ORDER = 2, SLOT_COUNT = 1 << (ORDER + 1), TICKET_STEP = 4 };
enum { CALLS_PER_READER = 1 };
_Static_assert(WMV_BOUND == CALLS_PER_READER,
               "WMV_BOUND must match the case's calls per reader");

#define SLOT_OF(q) ((((q) & (SLOT_COUNT - 1)) >> 1) | \
                    (((q) << ORDER) & (SLOT_COUNT - 1)))

/* Case fixture. The array is in physical slot order. */
static _Atomic uint64_t head = UINT64_C(0);
static _Atomic uint64_t entries[SLOT_COUNT] = {
    [SLOT_OF(0)] = UINT64_C(26),
    [1] = UINT64_MAX,
    [2] = UINT64_MAX,
    [3] = UINT64_MAX,
    [SLOT_OF(1)] = UINT64_C(27),
    [5] = UINT64_MAX,
    [6] = UINT64_MAX,
    [7] = UINT64_MAX,
};

enum outcome { OUTSIDE, ITEM_0_2, ITEM_4_3, UNEXPECTED_ITEM };
static int first_result[WMV_BOUND] = {-17}, second_result[WMV_BOUND] = {-17};

static int dequeue_once(void)
{
    const uint64_t ticket =
        atomic_fetch_add_explicit(&head, TICKET_STEP, memory_order_acq_rel);
    const uint64_t expected_cycle = ticket | UINT64_C(31);
    _Atomic uint64_t *const entry = &entries[SLOT_OF(ticket >> 2)];
    const uint64_t observed = atomic_load_explicit(entry, memory_order_acquire);
    const uint64_t cycle = observed | UINT64_C(31);

    if (cycle != expected_cycle || (observed & UINT64_C(8)) == 0) {
        return OUTSIDE;
    }
    atomic_fetch_or_explicit(entry, UINT64_C(15), memory_order_acq_rel);
    const uint64_t index = (observed ^ UINT64_C(1)) & UINT64_C(7);
    if (ticket == 0 && index == 2) {
        return ITEM_0_2;
    }
    if (ticket == 4 && index == 3) {
        return ITEM_4_3;
    }
    return UNEXPECTED_ITEM;
}

static void *run_first(void *argument)
{
    first_result[0] = dequeue_once();
    return 0;
}

static void *run_second(void *argument)
{
    second_result[0] = dequeue_once();
    return 0;
}

int main(void)
{
    pthread_t first, second;
    if (pthread_create(&first, 0, run_first, 0) != 0) return 0;
    if (pthread_create(&second, 0, run_second, 0) != 0) return 0;
    if (pthread_join(first, 0) != 0) return 0;
    if (pthread_join(second, 0) != 0) return 0;

    const int a = first_result[0];
    const int b = second_result[0];
    const bool expected_items = (a == ITEM_0_2 && b == ITEM_4_3) ||
                                (a == ITEM_4_3 && b == ITEM_0_2);
    const uint64_t entry0 = atomic_load_explicit(&entries[0], memory_order_relaxed);
    const uint64_t entry4 = atomic_load_explicit(&entries[4], memory_order_relaxed);
    assert(a != -17);
    assert(b != -17);
    assert((entry0 & UINT64_C(15)) == UINT64_C(15));
    assert((entry4 & UINT64_C(15)) == UINT64_C(15));
    assert(expected_items);
    return 0;
}