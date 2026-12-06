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

enum outcome { OUTSIDE, ITEM };
struct observation {
    enum outcome outcome;
    uint64_t ticket;
    uint64_t index;
};
struct reader {
    struct observation calls[WMV_BOUND];
};

static struct reader first_reader, second_reader;

static void dequeue_once(struct observation *result)
{
    const uint64_t ticket =
        atomic_fetch_add_explicit(&head, TICKET_STEP, memory_order_acq_rel);
    const uint64_t expected_cycle = ticket | UINT64_C(31);
    _Atomic uint64_t *const entry = &entries[SLOT_OF(ticket >> 2)];
    const uint64_t observed = atomic_load_explicit(entry, memory_order_acquire);
    const uint64_t cycle = observed | UINT64_C(31);

    assert(ticket == 0 || ticket == 4); /* head RMW */
    assert(observed == (ticket == 0 ? 26 : 27)); /* slot load */
    result->ticket = ticket;
    if (cycle != expected_cycle || (observed & UINT64_C(8)) == 0) {
        result->outcome = OUTSIDE;
        return;
    }
    atomic_fetch_or_explicit(entry, UINT64_C(15), memory_order_acq_rel);
    result->index = (observed ^ UINT64_C(1)) & UINT64_C(7);
    result->outcome = ITEM;
}

static void *run_reader(void *argument)
{
    struct reader *const reader = argument;
    dequeue_once(&reader->calls[0]);
    return 0;
}

static bool returned(const struct observation *result,
                     uint64_t ticket, uint64_t index)
{
    return result->outcome == ITEM && result->ticket == ticket &&
           result->index == index;
}

int main(void)
{
    pthread_t first, second;
    pthread_create(&first, 0, run_reader, &first_reader);
    pthread_create(&second, 0, run_reader, &second_reader);
    pthread_join(first, 0);
    pthread_join(second, 0);

    const struct observation *const a = &first_reader.calls[0];
    const struct observation *const b = &second_reader.calls[0];
    /* Check the public expected tickets and payloads in both reader orders. */
    const bool expected_items = (returned(a, 0, 2) && returned(b, 4, 3)) ||
                                (returned(a, 4, 3) && returned(b, 0, 2));
    const uint64_t entry0 = atomic_load_explicit(&entries[0], memory_order_relaxed);
    const uint64_t entry4 = atomic_load_explicit(&entries[4], memory_order_relaxed);
    assert(expected_items); /* result pair */
    assert((entry0 & UINT64_C(15)) == UINT64_C(15)); /* slot 0 final */
    assert((entry4 & UINT64_C(15)) == UINT64_C(15)); /* slot 4 final */
    return 0;
}