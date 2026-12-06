#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>

#if !defined(WMV_BOUND) || WMV_BOUND < 1
#error WMV_BOUND must be a positive bound
#endif

/* Memory orders for the public baseline. Edit the relevant site for a variant. */
#define PAYLOAD_WRITE_ORDER memory_order_relaxed
#define OWNER_UNLOCK_ORDER memory_order_release
#define ENQUEUE_ORDER memory_order_acq_rel
#define LINK_ORDER memory_order_release
#define READY_POLL_ORDER memory_order_acquire
#define LOCK_POLL_ORDER memory_order_relaxed
#define LOCK_CAS_SUCCESS_ORDER memory_order_relaxed
#define LOCK_CAS_FAILURE_ORDER memory_order_relaxed
#define NEXT_LOAD_ORDER memory_order_acquire
#define TAIL_CAS_SUCCESS_ORDER memory_order_acq_rel
#define TAIL_CAS_FAILURE_ORDER memory_order_acquire
#define NEXT_POLL_ORDER memory_order_acquire
#define HANDOFF_ORDER memory_order_release
#define PAYLOAD_READ_ORDER memory_order_relaxed
#define WAITER_UNLOCK_ORDER memory_order_release

enum { NO_WAITER = 0, A = 1, B = 2, WAITER_COUNT = 2 };
static atomic_int lock_word = 1;
static atomic_int tail = NO_WAITER;
static atomic_int next[WAITER_COUNT];
static atomic_int ready[WAITER_COUNT];
static atomic_int payload;

enum outcome {
    NOT_STARTED,
    CUTOFF_READY,
    CUTOFF_LOCK_POLL,
    CUTOFF_LOCK_CAS,
    CUTOFF_NEXT,
    PAYLOAD_OBSERVED
};

/* Each slot has one worker writer. The parent inspects it after join. */
struct waiter_task {
    int id;
    enum outcome outcome;
    int observed_payload;
};

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, PAYLOAD_WRITE_ORDER);
    atomic_store_explicit(&lock_word, 0, OWNER_UNLOCK_ORDER);
    return NULL;
}

static bool await_equal(atomic_int *location, int expected, memory_order order)
{
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        const int observed = atomic_load_explicit(location, order);
        if (observed == expected)
            return true;
    }
    return false;
}

static enum outcome run_waiter(int id, int *observed_payload)
{
    const int prev = atomic_exchange_explicit(&tail, id, ENQUEUE_ORDER);
    if (prev != NO_WAITER) {
        atomic_store_explicit(&next[prev - 1], id, LINK_ORDER);
        if (!await_equal(&ready[id - 1], 1, READY_POLL_ORDER))
            return CUTOFF_READY;
    }

    for (unsigned cas_count = 0; ; ++cas_count) {
        if (!await_equal(&lock_word, 0, LOCK_POLL_ORDER))
            return CUTOFF_LOCK_POLL;
        if (cas_count == WMV_BOUND)
            return CUTOFF_LOCK_CAS;

        int expected = 0;
        const bool acquired = atomic_compare_exchange_strong_explicit(
            &lock_word, &expected, 1, LOCK_CAS_SUCCESS_ORDER, LOCK_CAS_FAILURE_ORDER);
        if (acquired)
            break;
    }

    int successor = atomic_load_explicit(&next[id - 1], NEXT_LOAD_ORDER);
    if (successor == NO_WAITER) {
        int expected = id;
        const bool detached = atomic_compare_exchange_strong_explicit(
            &tail, &expected, NO_WAITER, TAIL_CAS_SUCCESS_ORDER, TAIL_CAS_FAILURE_ORDER);
        if (!detached) {
            for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
                successor = atomic_load_explicit(&next[id - 1], NEXT_POLL_ORDER);
                if (successor != NO_WAITER)
                    break;
            }
            if (successor == NO_WAITER)
                return CUTOFF_NEXT;
        }
    }

    if (successor != NO_WAITER)
        atomic_store_explicit(&ready[successor - 1], 1, HANDOFF_ORDER);

    *observed_payload = atomic_load_explicit(&payload, PAYLOAD_READ_ORDER);
    atomic_store_explicit(&lock_word, 0, WAITER_UNLOCK_ORDER);
    return PAYLOAD_OBSERVED;
}

static void *waiter(void *argument)
{
    struct waiter_task *task = argument;
    int observed_payload = 0;
    const enum outcome outcome = run_waiter(task->id, &observed_payload);
    task->observed_payload = observed_payload;
    task->outcome = outcome;
    return NULL;
}

int main(void)
{
    pthread_t owner_thread;
    pthread_t waiter_threads[WAITER_COUNT];
    struct waiter_task tasks[WAITER_COUNT] = { { .id = A }, { .id = B } };
    int result = pthread_create(&owner_thread, NULL, owner, NULL);
    assert(result == 0);
    for (int index = 0; index < WAITER_COUNT; ++index) {
        result = pthread_create(&waiter_threads[index], NULL, waiter, &tasks[index]);
        assert(result == 0);
    }

    result = pthread_join(owner_thread, NULL);
    assert(result == 0);
    for (int index = 0; index < WAITER_COUNT; ++index) {
        result = pthread_join(waiter_threads[index], NULL);
        assert(result == 0);
        assert(tasks[index].outcome != NOT_STARTED);
        if (tasks[index].outcome == PAYLOAD_OBSERVED)
            assert(tasks[index].observed_payload == 1);
    }
    return 0;
}
