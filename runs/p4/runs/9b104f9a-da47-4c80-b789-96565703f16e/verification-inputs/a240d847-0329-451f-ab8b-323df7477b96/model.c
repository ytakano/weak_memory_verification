#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif
_Static_assert(WMV_BOUND == 4, "EA004 contract requires four attempts");
_Static_assert(sizeof(unsigned) * 8 == 32 && sizeof(uint32_t) * 8 == 32,
               "EA004 model requires a 32-bit unsigned and a 32-bit version");
enum { WRITERS = 1, READERS = 2, OPERATIONS = 1, RETRIES = WMV_BOUND, SLOTS = 2 };
enum { LOCK = 1, INSERTING = 2, SPLITTING = 4, STEP = 8, DIRTY = INSERTING | SPLITTING };
static const uint32_t leaf = UINT32_C(1) << 31;

typedef struct {
    unsigned cut;
} Worker;

static _Atomic uint32_t version;
static atomic_uint permutation;
static atomic_uint keys[SLOTS];
static atomic_uint values[SLOTS];
static Worker writers[WRITERS];
static Worker readers[READERS];

static unsigned generation(uint32_t word)
{
    return (word & ~leaf) / STEP;
}

static unsigned slot_for(unsigned epoch)
{
    return epoch % SLOTS;
}

static unsigned value_for(unsigned epoch)
{
    return epoch * 5u + 2u;
}

static bool insert_key(void)
{
    for (unsigned attempt = 0; attempt < RETRIES; ++attempt) {
        uint32_t prior = atomic_load_explicit(&version, memory_order_relaxed);
        if (prior & LOCK) {
            continue;
        }
        uint32_t locked = prior | LOCK;
        if (!atomic_compare_exchange_strong_explicit(
                &version, &prior, locked, memory_order_acquire, memory_order_relaxed)) {
            continue;
        }
        uint32_t editing = locked | INSERTING;
        atomic_store_explicit(&version, editing, memory_order_relaxed);
        atomic_thread_fence(memory_order_release);

        unsigned epoch = generation(prior) + 1u;
        unsigned slot = slot_for(epoch);
        atomic_store_explicit(&keys[slot], 1u, memory_order_relaxed);
        atomic_store_explicit(&values[slot], value_for(epoch), memory_order_relaxed);
        atomic_store_explicit(&permutation, slot, memory_order_relaxed);
        uint32_t committed = (editing + STEP) & ~(LOCK | DIRTY);
        atomic_store_explicit(&version, committed, memory_order_release);
        return true;
    }
    return false;
}

static bool lookup_key(void)
{
    for (unsigned attempt = 0; attempt < RETRIES; ++attempt) {
        uint32_t before = atomic_load_explicit(&version, memory_order_acquire);
        if (before & DIRTY) {
            continue;
        }

        unsigned slot = atomic_load_explicit(&permutation, memory_order_relaxed);
        assert(slot < SLOTS);
        unsigned key = atomic_load_explicit(&keys[slot], memory_order_relaxed);
        unsigned value = atomic_load_explicit(&values[slot], memory_order_relaxed);
        atomic_thread_fence(memory_order_acquire);
        uint32_t after = atomic_load_explicit(&version, memory_order_relaxed);
        if ((before ^ after) <= LOCK) {
            assert(slot == slot_for(generation(before)));
            assert(key == 1u);
            assert(value == value_for(generation(before)));
            return true;
        }
    }
    return false;
}

static void *write_keys(void *argument)
{
    Worker *worker = argument;
    for (unsigned i = 0; i < OPERATIONS; ++i) {
        if (!insert_key()) {
            ++worker->cut;
            break;
        }
    }
    return NULL;
}

static void *read_keys(void *argument)
{
    Worker *worker = argument;
    for (unsigned i = 0; i < OPERATIONS; ++i) {
        if (!lookup_key()) {
            ++worker->cut;
            break;
        }
    }
    return NULL;
}

int main(void)
{
    pthread_t write_threads[WRITERS], read_threads[READERS];
    atomic_init(&version, leaf);
    atomic_init(&permutation, slot_for(0));
    for (unsigned i = 0; i < SLOTS; ++i) {
        atomic_init(&keys[i], i == slot_for(0) ? 1u : 0u);
        atomic_init(&values[i], i == slot_for(0) ? value_for(0) : 0u);
    }

    for (unsigned i = 0; i < WRITERS; ++i) {
        if (pthread_create(&write_threads[i], NULL, write_keys, &writers[i])) return 2;
    }
    for (unsigned i = 0; i < READERS; ++i) {
        if (pthread_create(&read_threads[i], NULL, read_keys, &readers[i])) return 2;
    }
    unsigned cut = 0;
    for (unsigned i = 0; i < WRITERS; ++i) {
        if (pthread_join(write_threads[i], NULL)) return 2;
        cut += writers[i].cut;
    }
    for (unsigned i = 0; i < READERS; ++i) {
        if (pthread_join(read_threads[i], NULL)) return 2;
        cut += readers[i].cut;
    }
    if (cut) puts("BOUND_REACHED");
    return 0;
}
