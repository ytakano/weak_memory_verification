#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
_Static_assert(WMV_BOUND > 0, "WMV_BOUND must be positive");

enum { A = 1, B = 2 };
static atomic_uint lock_word = 1;
static atomic_uint tail = 0;
static atomic_uint next_node[2] = {0, 0};
static atomic_uint ready[2] = {0, 0};
static atomic_uint payload = 0;

enum stop_reason { CUTOFF, REACHED_READ };

struct waiter_task {
    unsigned id;
    enum stop_reason reason;
    unsigned entries;
    unsigned payload_read;
};

static bool await_value(atomic_uint *word, memory_order order,
                        unsigned target, bool equal, unsigned *observed)
{
    for (unsigned load_count = 0; load_count < WMV_BOUND; ++load_count) {
        *observed = atomic_load_explicit(word, order);
        if ((*observed == target) == equal)
            return true;
    }
    return false;
}

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return 0;
}

static void *waiter(void *arg)
{
    struct waiter_task *task = arg;
    const unsigned i = task->id;
    unsigned observed;
    unsigned entries = 0;
    unsigned payload_read = 0;
    enum stop_reason reason = CUTOFF;
    unsigned prev = atomic_exchange_explicit(&tail, i, memory_order_acq_rel);
    if (prev != 0) {
        atomic_store_explicit(&next_node[prev - 1], i, memory_order_release);
        if (!await_value(&ready[i - 1], memory_order_acquire, 1, true, &observed))
            goto finish;
    }

    for (unsigned cas_count = 0; ; ++cas_count) {
        if (!await_value(&lock_word, memory_order_relaxed, 0, true, &observed))
            goto finish;
        if (cas_count == WMV_BOUND)
            goto finish;
        unsigned expected = 0;
        const bool acquired = atomic_compare_exchange_strong_explicit(
            &lock_word, &expected, 1, memory_order_acquire, memory_order_relaxed);
        if (acquired) {
            ++entries;
            break;
        }
    }

    unsigned n = atomic_load_explicit(&next_node[i - 1], memory_order_acquire);
    if (n == 0) {
        unsigned expected = i;
        const bool removed = atomic_compare_exchange_strong_explicit(
            &tail, &expected, 0, memory_order_acq_rel, memory_order_acquire);
        if (!removed &&
            !await_value(&next_node[i - 1], memory_order_acquire, 0, false, &n))
            goto finish;
    }
    if (n != 0)
        atomic_store_explicit(&ready[n - 1], 1, memory_order_release);
    payload_read = atomic_load_explicit(&payload, memory_order_relaxed);
    reason = REACHED_READ;
    atomic_store_explicit(&lock_word, 0, memory_order_release);

finish:
    task->reason = reason;
    task->entries = entries;
    task->payload_read = payload_read;
    return 0;
}

int main(void)
{
    struct waiter_task tasks[2];
    tasks[0].id = A;
    tasks[1].id = B;
    pthread_t threads[3];
    int err = pthread_create(&threads[0], 0, owner, 0);
    assert(err == 0);
    err = pthread_create(&threads[1], 0, waiter, &tasks[0]);
    assert(err == 0);
    err = pthread_create(&threads[2], 0, waiter, &tasks[1]);
    assert(err == 0);
    for (unsigned i = 0; i < 3; ++i) {
        err = pthread_join(threads[i], 0);
        assert(err == 0);
    }
    for (unsigned i = 0; i < 2; ++i) {
        assert(tasks[i].entries <= 1);
        if (tasks[i].reason == REACHED_READ) {
            assert(tasks[i].entries == 1);
            assert(tasks[i].payload_read == 1);
        }
    }
    return 0;
}
