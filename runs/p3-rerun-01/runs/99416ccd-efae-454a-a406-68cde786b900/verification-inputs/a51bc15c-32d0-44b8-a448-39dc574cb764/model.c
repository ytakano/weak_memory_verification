#include <assert.h>
#include <stddef.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be provided by the verifier"
#endif

enum {
    CALLS_PER_CONSUMER = WMV_BOUND,
    CONSUMER_COUNT = 2,
    ORDER = 2,
    SLOT_COUNT = 8,
    TICKET_STEP = 1 << ORDER,
    SLOT_MASK = SLOT_COUNT - 1,
    INDEX_MASK = 7,
    CYCLE_MASK = 31,
    OCCUPIED_BIT = 8,
    RETIRE_MASK = 15
};
_Static_assert(CALLS_PER_CONSUMER == 1, "This snapshot gives each consumer one call");

struct Pair {
    _Alignas(16) _Atomic uint64_t entry;
    uint64_t addon;
};
_Static_assert(sizeof(struct Pair) == 16 && _Alignof(struct Pair) == 16,
               "Snapshot pair layout");
_Static_assert(offsetof(struct Pair, addon) == 8, "Snapshot entry width");

struct Queue {
    struct Pair head;
    struct Pair tail;
    struct Pair slots[SLOT_COUNT];
};

enum Status { OUTSIDE, COMPLETED };
struct Result {
    enum Status status;
    uint64_t ticket;
    uint64_t index;
};

static struct Queue queue = {
    .head = { .entry = 0, .addon = 0 },
    .tail = { .entry = 8, .addon = 0 },
    .slots = {
        { 26, UINT64_MAX - 8 },         /* map(0) */
        { UINT64_MAX, UINT64_MAX - 8 },
        { UINT64_MAX, UINT64_MAX - 8 },
        { UINT64_MAX, UINT64_MAX - 8 },
        { 27, UINT64_MAX - 8 },         /* map(1) */
        { UINT64_MAX, UINT64_MAX - 8 },
        { UINT64_MAX, UINT64_MAX - 8 },
        { UINT64_MAX, UINT64_MAX - 8 }
    }
};

static size_t map_slot(uint64_t logical_slot) {
    return ((logical_slot & SLOT_MASK) >> 1) |
           ((logical_slot << ORDER) & SLOT_MASK);
}

static struct Result dequeue(struct Queue *q) {
    uint64_t ticket = atomic_fetch_add_explicit(
        &q->head.entry, TICKET_STEP, memory_order_acq_rel);
    uint64_t expected_cycle = ticket | CYCLE_MASK;
    size_t i = map_slot(ticket >> ORDER);
    uint64_t observed = atomic_load_explicit(
        &q->slots[i].entry, memory_order_acquire);
    uint64_t cycle = observed | CYCLE_MASK;
    if (cycle != expected_cycle || (observed & OCCUPIED_BIT) == 0) {
        return (struct Result){ .status = OUTSIDE, .ticket = ticket };
    }
    atomic_fetch_or_explicit(&q->slots[i].entry, RETIRE_MASK, memory_order_acq_rel);
    return (struct Result){
        .status = COMPLETED,
        .ticket = ticket,
        .index = (observed ^ UINT64_C(1)) & INDEX_MASK
    };
}

static void *consume(void *argument) {
    struct Result *results = argument;
    for (size_t call = 0; call < CALLS_PER_CONSUMER; ++call) {
        results[call] = dequeue(&queue);
    }
    return NULL;
}

static void check_baseline(struct Result first, struct Result second) {
    assert(first.status == COMPLETED && second.status == COMPLETED);
    assert((first.ticket == 0 && second.ticket == TICKET_STEP) ||
           (second.ticket == 0 && first.ticket == TICKET_STEP));

    for (size_t i = 0; i < CONSUMER_COUNT; ++i) {
        uint64_t entry = atomic_load_explicit(
            &queue.slots[map_slot(i)].entry, memory_order_relaxed);
        assert((entry & RETIRE_MASK) == RETIRE_MASK);
    }
    bool first_has_ticket_zero = first.ticket == 0;
    uint64_t index0 = first_has_ticket_zero ? first.index : second.index;
    uint64_t index1 = first_has_ticket_zero ? second.index : first.index;
    assert(index0 == 2 && index1 == 3);
}

int main(void) {
    pthread_t threads[CONSUMER_COUNT];
    struct Result results[CONSUMER_COUNT][CALLS_PER_CONSUMER];
    for (size_t i = 0; i < CONSUMER_COUNT; ++i) {
        int created = pthread_create(&threads[i], NULL, consume, results[i]);
        assert(created == 0);
    }
    for (size_t i = 0; i < CONSUMER_COUNT; ++i) {
        int joined = pthread_join(threads[i], NULL);
        assert(joined == 0);
    }
    check_baseline(results[0][0], results[1][0]);
    return 0;
}