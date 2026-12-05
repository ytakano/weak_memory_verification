#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif
_Static_assert(WMV_BOUND == 1, "P1-6N4T has one attempt per consumer");
_Static_assert(sizeof(uint64_t) == 8, "P1-6N4T requires 64-bit entries");

static _Atomic(uint64_t) head_entry = 0;
static _Atomic(uint64_t) slot_entry[8] = {
    26, UINT64_MAX, UINT64_MAX, UINT64_MAX,
    27, UINT64_MAX, UINT64_MAX, UINT64_MAX
};

struct result {
    bool completed;
    uint64_t ticket;
    uint64_t index;
};
static struct result first_result;
static struct result second_result;

static unsigned map_slot(uint64_t t)
{
    return (unsigned)(((t & UINT64_C(7)) >> 1) |
                      ((t << 2) & UINT64_C(7)));
}

static void *consume(void *arg)
{
    struct result *out = arg;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t ticket =
            atomic_fetch_add_explicit(&head_entry, UINT64_C(4), memory_order_acq_rel);
        uint64_t expected_cycle = ticket | UINT64_C(31);
        unsigned i = map_slot(ticket >> 2);
        uint64_t observed = atomic_load_explicit(&slot_entry[i], memory_order_acquire);
        uint64_t cycle = observed | UINT64_C(31);
        if (cycle != expected_cycle || (observed & UINT64_C(8)) == 0)
            return 0;

        (void)atomic_fetch_or_explicit(&slot_entry[i], UINT64_C(15), memory_order_acq_rel);
        out->ticket = ticket;
        out->index = (observed ^ UINT64_C(1)) & UINT64_C(7);
        out->completed = true;
    }
    return 0;
}

int main(void)
{
    pthread_t first;
    pthread_t second;
    pthread_create(&first, 0, consume, &first_result);
    pthread_create(&second, 0, consume, &second_result);
    pthread_join(first, 0);
    pthread_join(second, 0);

    uint64_t final_zero = atomic_load_explicit(&slot_entry[map_slot(0)], memory_order_relaxed);
    uint64_t final_four = atomic_load_explicit(&slot_entry[map_slot(1)], memory_order_relaxed);
    bool in_ticket_order =
        first_result.ticket == 0 && first_result.index == 2 &&
        second_result.ticket == 4 && second_result.index == 3;
    bool in_reverse_worker_order =
        second_result.ticket == 0 && second_result.index == 2 &&
        first_result.ticket == 4 && first_result.index == 3;

    assert(first_result.completed && second_result.completed &&
           (in_ticket_order || in_reverse_worker_order) &&
           (final_zero & UINT64_C(15)) == UINT64_C(15) &&
           (final_four & UINT64_C(15)) == UINT64_C(15));
    return 0;
}
