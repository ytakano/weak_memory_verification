#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <pthread.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be defined by the verifier"
#endif

enum {
    QUEUE_ORDER = 2,
    SLOT_COUNT = 8,
    CALLER_COUNT = 2,
    ATTEMPTS_PER_CALLER = WMV_BOUND
};

_Static_assert(ATTEMPTS_PER_CALLER == 1, "P1-6N4T permits one attempt per caller");

typedef struct {
    _Alignas(16) _Atomic(uint64_t) entry;
    uint64_t addon;
} Pair;

_Static_assert(_Alignof(Pair) == 16 && sizeof(Pair) == 16,
               "snapshot pairs are 128 bits and 128-bit aligned");
_Static_assert(sizeof(((Pair *)0)->entry) == 8 && offsetof(Pair, addon) == 8,
               "the halves occupy distinct 64-bit locations");

#define SLOT(entry_value) { .entry = (entry_value), .addon = UINT64_MAX - UINT64_C(8) }

/* The completed enqueues are represented by this pre-spawn snapshot. */
static struct {
    Pair head;
    Pair tail;
    Pair slots[SLOT_COUNT];
} queue = {
    .head = { .entry = 0, .addon = 0 },
    .tail = { .entry = 8, .addon = 0 },
    .slots = {
        SLOT(26), SLOT(UINT64_MAX), SLOT(UINT64_MAX), SLOT(UINT64_MAX),
        SLOT(27), SLOT(UINT64_MAX), SLOT(UINT64_MAX), SLOT(UINT64_MAX)
    }
};

typedef struct {
    uint64_t ticket;
    uint64_t observed;
    uint64_t index;
    bool completed;
} Result;

static Result results[CALLER_COUNT][ATTEMPTS_PER_CALLER];

/* The property table uses physical slots and expected outputs from the contract. */
static const struct {
    uint64_t ticket;
    uint64_t index;
    size_t slot;
    uint64_t final_low_bits;
} expected[] = {
    { .ticket = 0, .index = 2, .slot = 0, .final_low_bits = 15 },
    { .ticket = 4, .index = 3, .slot = 4, .final_low_bits = 15 }
};

enum { EXPECTED_COUNT = sizeof(expected) / sizeof(expected[0]) };
_Static_assert(EXPECTED_COUNT == CALLER_COUNT * ATTEMPTS_PER_CALLER,
               "one expected ticket per required completion");

static size_t map_ticket_number(uint64_t ticket_number) {
    const uint64_t mask = SLOT_COUNT - 1;
    return ((ticket_number & mask) >> 1) | ((ticket_number << QUEUE_ORDER) & mask);
}

static Result dequeue_fast(void) {
    const uint64_t cycle_mask = UINT64_C(4) * SLOT_COUNT - 1;
    const uint64_t ticket = atomic_fetch_add_explicit(&queue.head.entry, 4, memory_order_acq_rel);
    const uint64_t expected_cycle = ticket | cycle_mask;
    Pair *slot = &queue.slots[map_ticket_number(ticket >> 2)];
    const uint64_t observed = atomic_load_explicit(&slot->entry, memory_order_acquire);
    const uint64_t cycle = observed | cycle_mask;

    if (cycle != expected_cycle || (observed & UINT64_C(8)) == 0) {
        return (Result){ .ticket = ticket, .observed = observed, .completed = false };
    }
    atomic_fetch_or_explicit(&slot->entry, 15, memory_order_acq_rel);
    return (Result){
        .ticket = ticket,
        .observed = observed,
        .index = (observed ^ UINT64_C(1)) & (SLOT_COUNT - 1),
        .completed = true
    };
}

static void *consume(void *argument) {
    Result *caller_results = argument;
    for (size_t attempt = 0; attempt < ATTEMPTS_PER_CALLER; ++attempt) {
        caller_results[attempt] = dequeue_fast();
    }
    return NULL;
}

static void check_property(void) {
    for (size_t i = 0; i < EXPECTED_COUNT; ++i) {
        const uint64_t final = atomic_load_explicit(
            &queue.slots[expected[i].slot].entry, memory_order_relaxed);
        assert((final & UINT64_C(15)) == expected[i].final_low_bits);
    }
    bool seen[EXPECTED_COUNT] = { false };
    for (size_t caller = 0; caller < CALLER_COUNT; ++caller) {
        for (size_t attempt = 0; attempt < ATTEMPTS_PER_CALLER; ++attempt) {
            const Result result = results[caller][attempt];
            assert(result.completed);
            size_t match = 0;
            while (match < EXPECTED_COUNT && expected[match].ticket != result.ticket) {
                ++match;
            }
            assert(match < EXPECTED_COUNT);
            assert(!seen[match]);
            assert(result.index == expected[match].index);
            seen[match] = true;
        }
    }
    for (size_t i = 0; i < EXPECTED_COUNT; ++i) {
        assert(seen[i]);
    }
}

int main(void) {
    pthread_t threads[CALLER_COUNT];
    for (size_t i = 0; i < CALLER_COUNT; ++i) {
        if (pthread_create(&threads[i], NULL, consume, results[i]) != 0) {
            abort();
        }
    }
    for (size_t i = 0; i < CALLER_COUNT; ++i) {
        if (pthread_join(threads[i], NULL) != 0) {
            abort();
        }
    }
    check_property();
    return 0;
}
