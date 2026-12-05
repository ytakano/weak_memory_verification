#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied
#endif

enum { A = 1, B = 2 };
static atomic_int lock = 1;
static atomic_int tail = 0;
static atomic_int next[2] = {0, 0};
static atomic_int ready[2] = {0, 0};
static atomic_int payload = 0;

enum phase { CUTOFF_BEFORE_ENTRY, CUTOFF_AFTER_ENTRY, READ_REACHED };
struct observation {
    enum phase phase;
    int payload;
};

/* Each worker owns one slot. The parent reads both only after joining. */
static struct observation observations[2];

static int await_change(atomic_int *location, int waiting_for, memory_order order)
{
    for (int loads = 0; loads < WMV_BOUND; ++loads) {
        int value = atomic_load_explicit(location, order);
        if (value != waiting_for)
            return value;
    }
    return waiting_for;
}

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock, 0, memory_order_release);
    return 0;
}

static struct observation waiter(int id)
{
    int prev = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (prev != 0) {
        atomic_store_explicit(&next[prev - 1], id, memory_order_release);
        if (await_change(&ready[id - 1], 0, memory_order_acquire) == 0)
            return (struct observation){ CUTOFF_BEFORE_ENTRY, 0 };
    }

    int attempts = 0;
    for (;;) {
        if (await_change(&lock, 1, memory_order_relaxed) == 1)
            return (struct observation){ CUTOFF_BEFORE_ENTRY, 0 };
        if (attempts == WMV_BOUND)
            return (struct observation){ CUTOFF_BEFORE_ENTRY, 0 };
        ++attempts;
        int expected = 0;
        bool acquired = atomic_compare_exchange_strong_explicit(
            &lock, &expected, 1, memory_order_relaxed, memory_order_relaxed);
        if (acquired)
            break;
    }

    int n = atomic_load_explicit(&next[id - 1], memory_order_acquire);
    if (n == 0) {
        int expected = id;
        bool removed = atomic_compare_exchange_strong_explicit(
            &tail, &expected, 0, memory_order_acq_rel, memory_order_acquire);
        if (!removed) {
            n = await_change(&next[id - 1], 0, memory_order_acquire);
            if (n == 0)
                return (struct observation){ CUTOFF_AFTER_ENTRY, 0 };
        }
    }
    if (n != 0)
        atomic_store_explicit(&ready[n - 1], 1, memory_order_release);

    struct observation observed = {
        READ_REACHED, atomic_load_explicit(&payload, memory_order_relaxed)
    };
    atomic_store_explicit(&lock, 0, memory_order_release);
    return observed;
}

static void *waiter_a(void *unused)
{
    (void)unused;
    observations[A - 1] = waiter(A);
    return 0;
}

static void *waiter_b(void *unused)
{
    (void)unused;
    observations[B - 1] = waiter(B);
    return 0;
}

int main(void)
{
    pthread_t threads[3];
    pthread_create(&threads[0], 0, owner, 0);
    pthread_create(&threads[1], 0, waiter_a, 0);
    pthread_create(&threads[2], 0, waiter_b, 0);
    for (int i = 0; i < 3; ++i)
        pthread_join(threads[i], 0);

    for (int i = 0; i < 2; ++i)
        assert(observations[i].phase != READ_REACHED || observations[i].payload == 1);
    return 0;
}
