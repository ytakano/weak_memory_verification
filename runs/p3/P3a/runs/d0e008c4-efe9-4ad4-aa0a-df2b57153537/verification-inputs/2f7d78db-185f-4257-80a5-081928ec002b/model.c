#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stddef.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif
_Static_assert(WMV_BOUND > 0, "WMV_BOUND must be positive");

static atomic_uint lock = 1;
static atomic_uint tail = 0;
static atomic_uint next[2] = {0, 0};
static atomic_uint ready[2] = {0, 0};
static atomic_uint payload = 0;

enum waiter_result { CUTOFF, FINISHED };

static bool await_equal(atomic_uint *location, memory_order order,
                        unsigned value)
{
    for (unsigned poll = 0; poll < WMV_BOUND; ++poll) {
        if (atomic_load_explicit(location, order) == value)
            return true;
    }
    return false;
}

static unsigned await_successor(atomic_uint *location)
{
    for (unsigned poll = 0; poll < WMV_BOUND; ++poll) {
        unsigned successor = atomic_load_explicit(location, memory_order_acquire);
        if (successor != 0)
            return successor;
    }
    return 0;
}

static bool acquire_lock(void)
{
    unsigned attempts = 0;
    for (;;) {
        if (!await_equal(&lock, memory_order_relaxed, 0))
            return false;
        if (attempts == WMV_BOUND)
            return false;

        unsigned expected = 0;
        bool acquired = atomic_compare_exchange_strong_explicit(
            &lock, &expected, 1, memory_order_acquire, memory_order_relaxed);
        ++attempts;
        if (acquired)
            return true;
    }
}

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock, 0, memory_order_release);
    return NULL;
}

static enum waiter_result run_waiter(unsigned id)
{
    unsigned predecessor = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (predecessor != 0) {
        atomic_store_explicit(&next[predecessor - 1], id, memory_order_release);
        if (!await_equal(&ready[id - 1], memory_order_acquire, 1))
            return CUTOFF;
    }

    if (!acquire_lock())
        return CUTOFF;

    unsigned successor = atomic_load_explicit(&next[id - 1], memory_order_acquire);
    if (successor == 0) {
        unsigned expected = id;
        bool removed = atomic_compare_exchange_strong_explicit(
            &tail, &expected, 0, memory_order_acq_rel, memory_order_acquire);
        if (!removed) {
            successor = await_successor(&next[id - 1]);
            if (successor == 0)
                return CUTOFF;
        }
    }
    if (successor != 0)
        atomic_store_explicit(&ready[successor - 1], 1, memory_order_release);

    unsigned observed = atomic_load_explicit(&payload, memory_order_relaxed);
    assert(observed == 1);
    atomic_store_explicit(&lock, 0, memory_order_release);
    return FINISHED;
}

static void *waiter(void *arg)
{
    return run_waiter(*(const unsigned *)arg) == CUTOFF ? arg : NULL;
}

int main(void)
{
    unsigned ids[2] = {1, 2};
    pthread_t threads[3];
    pthread_create(&threads[0], NULL, owner, NULL);
    pthread_create(&threads[1], NULL, waiter, &ids[0]);
    pthread_create(&threads[2], NULL, waiter, &ids[1]);
    for (unsigned i = 0; i < 3; ++i)
        pthread_join(threads[i], NULL);
    return 0;
}
