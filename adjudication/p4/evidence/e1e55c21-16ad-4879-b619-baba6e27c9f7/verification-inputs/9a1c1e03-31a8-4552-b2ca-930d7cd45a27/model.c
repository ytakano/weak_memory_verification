#include <assert.h>
#include <limits.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 4
#error "EA004 requires WMV_BOUND=4"
#endif

_Static_assert(UINT_MAX == UINT32_MAX, "EA004 uses 32-bit unsigned atomics");

enum { SLOTS = 2, LOCK = 1, INSERTING = 2, SPLITTING = 4, STEP = 8,
       DIRTY = INSERTING | SPLITTING };
static const uint32_t leaf = UINT32_C(1) << 31;

typedef struct {
    unsigned cut;
} Worker;

static _Atomic uint32_t version;
static atomic_uint permutation;
static atomic_uint keys[SLOTS];
static atomic_uint values[SLOTS];
static Worker writer;
static Worker readers[2];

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

static bool insert_attempt(void)
{
    uint32_t prior = atomic_load_explicit(&version, memory_order_relaxed);
    if (prior & LOCK) {
        return false;
    }
    uint32_t locked = prior | LOCK;
    if (!atomic_compare_exchange_strong_explicit(
            &version, &prior, locked, memory_order_acquire, memory_order_relaxed)) {
        return false;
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

static bool lookup_attempt(void)
{
    uint32_t before = atomic_load_explicit(&version, memory_order_acquire);
    if (before & DIRTY) {
        return false;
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
    return false;
}

static void *write_keys(void *argument)
{
    Worker *worker = argument;
    /* Four attempts, stopping at the first success. */
    worker->cut = !(insert_attempt() || insert_attempt() ||
                    insert_attempt() || insert_attempt());
    return NULL;
}

static void *read_keys(void *argument)
{
    Worker *worker = argument;
    /* Four attempts, stopping at the first accepted lookup. */
    worker->cut = !(lookup_attempt() || lookup_attempt() ||
                    lookup_attempt() || lookup_attempt());
    return NULL;
}

int main(void)
{
    pthread_t write_thread;
    pthread_t read_threads[2];
    atomic_init(&version, leaf);
    atomic_init(&permutation, slot_for(0));
    atomic_init(&keys[0], 1u);
    atomic_init(&values[0], value_for(0));
    atomic_init(&keys[1], 0u);
    atomic_init(&values[1], 0u);

    if (pthread_create(&write_thread, NULL, write_keys, &writer)) return 2;
    if (pthread_create(&read_threads[0], NULL, read_keys, &readers[0])) return 2;
    if (pthread_create(&read_threads[1], NULL, read_keys, &readers[1])) return 2;

    if (pthread_join(write_thread, NULL)) return 2;
    if (pthread_join(read_threads[0], NULL)) return 2;
    if (pthread_join(read_threads[1], NULL)) return 2;
    unsigned cut = writer.cut + readers[0].cut + readers[1].cut;
    /* Exit code 1 records the snapshot's BOUND_REACHED diagnostic. */
    return cut != 0;
}
