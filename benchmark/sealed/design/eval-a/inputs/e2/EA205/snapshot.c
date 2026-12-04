#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>

enum { WRITERS = 1, READERS = 1, OPERATIONS = 1, RETRIES = 4, ALLOW_INTENT = 0 };
enum {
    LOCKED = 1, DELETING = 2, INTENT = 4, MODIFYING = 8, LATEST = 16,
    VERSION_SHIFT = 5, VERSION_STEP = 1u << VERSION_SHIFT
};

typedef struct {
    unsigned cut;
} Worker;

static _Atomic uint32_t header;
static atomic_uint tid;
static atomic_uint left;
static atomic_uint right;
static Worker writers[WRITERS];
static Worker readers[READERS];

static unsigned first(unsigned generation)
{
    return generation * 2u + 6u;
}

static unsigned second(unsigned generation)
{
    return generation * 5u + 14u;
}

static bool value_matches(unsigned generation, unsigned time, unsigned a, unsigned b)
{
    return time == generation + 1u && a == first(generation) && b == second(generation);
}

static void commit_tuple(uint32_t old)
{
    uint32_t committed = (old + VERSION_STEP) & ~(LOCKED | INTENT | MODIFYING);
    atomic_store_explicit(&header, committed, memory_order_release);
}

static bool overwrite(void)
{
    for (unsigned attempt = 0; attempt < RETRIES; ++attempt) {
        uint32_t old = atomic_load_explicit(&header, memory_order_relaxed);
        if (old & LOCKED) {
            continue;
        }
        uint32_t locked = old | LOCKED | INTENT;
        if (!atomic_compare_exchange_strong_explicit(
                &header, &old, locked, memory_order_acquire, memory_order_relaxed)) {
            continue;
        }
        uint32_t changed = locked | MODIFYING;
        atomic_store_explicit(&header, changed, memory_order_relaxed);
        atomic_thread_fence(memory_order_release);

        unsigned generation = (old >> VERSION_SHIFT) + 1u;
        atomic_store_explicit(&left, first(generation), memory_order_relaxed);
        atomic_store_explicit(&right, second(generation), memory_order_relaxed);
        atomic_store_explicit(&tid, generation + 1u, memory_order_relaxed);
        commit_tuple(old);
        return true;
    }
    return false;
}

static bool stable_read(void)
{
    const uint32_t ignored = LOCKED | INTENT | LATEST;
    const uint32_t busy = MODIFYING | (ALLOW_INTENT ? 0u : INTENT);

    for (unsigned attempt = 0; attempt < RETRIES; ++attempt) {
        uint32_t before = atomic_load_explicit(&header, memory_order_acquire);
        if (before & busy) {
            continue;
        }
        unsigned time = atomic_load_explicit(&tid, memory_order_relaxed);
        unsigned a = atomic_load_explicit(&left, memory_order_relaxed);
        unsigned b = atomic_load_explicit(&right, memory_order_relaxed);
        atomic_thread_fence(memory_order_acquire);
        uint32_t after = atomic_load_explicit(&header, memory_order_relaxed);
        if ((before & ~ignored) == (after & ~ignored)) {
            assert(value_matches(before >> VERSION_SHIFT, time, a, b));
            return true;
        }
    }
    return false;
}

static void *write_records(void *argument)
{
    Worker *worker = argument;
    for (unsigned i = 0; i < OPERATIONS; ++i) {
        if (!overwrite()) {
            ++worker->cut;
            break;
        }
    }
    return NULL;
}

static void *read_records(void *argument)
{
    Worker *worker = argument;
    for (unsigned i = 0; i < OPERATIONS; ++i) {
        if (!stable_read()) {
            ++worker->cut;
            break;
        }
    }
    return NULL;
}

int main(void)
{
    pthread_t write_threads[WRITERS], read_threads[READERS];
    atomic_init(&header, LATEST);
    atomic_init(&tid, 1);
    atomic_init(&left, first(0));
    atomic_init(&right, second(0));

    for (unsigned i = 0; i < WRITERS; ++i) {
        if (pthread_create(&write_threads[i], NULL, write_records, &writers[i])) return 2;
    }
    for (unsigned i = 0; i < READERS; ++i) {
        if (pthread_create(&read_threads[i], NULL, read_records, &readers[i])) return 2;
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
