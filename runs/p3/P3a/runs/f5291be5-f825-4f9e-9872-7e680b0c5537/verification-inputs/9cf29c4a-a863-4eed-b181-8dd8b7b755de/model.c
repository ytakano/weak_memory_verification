#include <assert.h>
#include <stdbool.h>
#include <pthread.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND < 1
#error "WMV_BOUND must be a positive integer"
#endif

enum { A = 1, B = 2, NO_NODE = 0 };
enum outcome { CUTOFF_READY, CUTOFF_LOCK, CUTOFF_CAS, CUTOFF_NEXT, READ_DONE };
struct observation {
    enum outcome outcome;
    int payload;
};

static atomic_int lock_word = 1;
static atomic_int tail = NO_NODE;
static atomic_int next_node[2] = {NO_NODE, NO_NODE};
static atomic_int ready[2] = {0, 0};
static atomic_int payload = 0;
static struct observation observations[2];

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return NULL;
}

static bool await_equal(atomic_int *word, int expected, memory_order order)
{
    for (int load = 0; load < WMV_BOUND; ++load) {
        if (atomic_load_explicit(word, order) == expected)
            return true;
    }
    return false;
}

static struct observation waiter(int id)
{
    int prev = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (prev != NO_NODE) {
        atomic_store_explicit(&next_node[prev - 1], id, memory_order_release);
        if (!await_equal(&ready[id - 1], 1, memory_order_acquire))
            return (struct observation){CUTOFF_READY, 0};
    }

    bool acquired = false;
    for (int attempt = 0; attempt < WMV_BOUND; ++attempt) {
        if (!await_equal(&lock_word, 0, memory_order_relaxed))
            return (struct observation){CUTOFF_LOCK, 0};

        int expected = 0;
        acquired = atomic_compare_exchange_strong_explicit(
            &lock_word, &expected, 1, memory_order_relaxed, memory_order_relaxed);
        if (acquired)
            break;
    }
    if (!acquired)
        return (struct observation){CUTOFF_CAS, 0};

    int n = atomic_load_explicit(&next_node[id - 1], memory_order_acquire);
    if (n == NO_NODE) {
        int expected = id;
        bool reset_tail = atomic_compare_exchange_strong_explicit(
            &tail, &expected, NO_NODE, memory_order_acq_rel, memory_order_acquire);
        if (!reset_tail) {
            for (int load = 0; load < WMV_BOUND; ++load) {
                n = atomic_load_explicit(&next_node[id - 1], memory_order_acquire);
                if (n != NO_NODE)
                    break;
            }
            if (n == NO_NODE)
                return (struct observation){CUTOFF_NEXT, 0};
        }
    }
    if (n != NO_NODE)
        atomic_store_explicit(&ready[n - 1], 1, memory_order_release);

    int observed = atomic_load_explicit(&payload, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return (struct observation){READ_DONE, observed};
}

static void *waiter_a(void *unused)
{
    (void)unused;
    observations[A - 1] = waiter(A);
    return NULL;
}

static void *waiter_b(void *unused)
{
    (void)unused;
    observations[B - 1] = waiter(B);
    return NULL;
}

int main(void)
{
    pthread_t threads[3];
    pthread_create(&threads[0], NULL, owner, NULL);
    pthread_create(&threads[1], NULL, waiter_a, NULL);
    pthread_create(&threads[2], NULL, waiter_b, NULL);
    for (int thread = 0; thread < 3; ++thread)
        pthread_join(threads[thread], NULL);

    assert((observations[A - 1].outcome != READ_DONE ||
            observations[A - 1].payload == 1) &&
           (observations[B - 1].outcome != READ_DONE ||
            observations[B - 1].payload == 1));
    return 0;
}
