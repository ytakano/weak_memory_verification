#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "the verification driver must define WMV_BOUND"
#endif
_Static_assert(WMV_BOUND == 3, "case P1-2Z4H requires exactly three");
_Static_assert(WMV_BOUND >= 1 && WMV_BOUND <= INT32_MAX,
               "WMV_BOUND must be a positive C loop counter limit");

#ifndef ACQUIRE_LOCK_SUCCESS_ORDER
#define ACQUIRE_LOCK_SUCCESS_ORDER memory_order_relaxed
#endif
#ifndef ACQUIRE_LOCK_FAILURE_ORDER
#define ACQUIRE_LOCK_FAILURE_ORDER memory_order_relaxed
#endif

enum { A = 1, B = 2 };
enum waiter_result { CUTOFF, COMPLETED };

static atomic_int lock = 1;
static atomic_int tail = 0;
static atomic_int next[2] = {0, 0};
static atomic_int ready[2] = {0, 0};
static atomic_int payload = 0;

static bool await_ready(int id) {
    for (int trial = 1; ; ++trial) {
        if (atomic_load_explicit(&ready[id - 1], memory_order_acquire) == 1)
            return true;
        if (trial == WMV_BOUND)
            return false;
    }
}

static bool await_unlocked(void) {
    for (int trial = 1; ; ++trial) {
        if (atomic_load_explicit(&lock, memory_order_relaxed) == 0)
            return true;
        if (trial == WMV_BOUND)
            return false;
    }
}

static int await_successor(int id) {
    for (int trial = 1; ; ++trial) {
        int observed = atomic_load_explicit(&next[id - 1], memory_order_acquire);
        if (observed != 0)
            return observed;
        if (trial == WMV_BOUND)
            return 0;
    }
}

static bool acquire_lock(void) {
    for (int trial = 1; ; ++trial) {
        if (!await_unlocked())
            return false;
        int expected = 0;
        bool acquired = atomic_compare_exchange_strong_explicit(
            &lock, &expected, 1,
            ACQUIRE_LOCK_SUCCESS_ORDER, ACQUIRE_LOCK_FAILURE_ORDER);
        if (acquired)
            return true;
        if (trial == WMV_BOUND)
            return false;
    }
}

static enum waiter_result waiter(int id) {
    int prev = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (prev != 0) {
        atomic_store_explicit(&next[prev - 1], id, memory_order_release);
        if (!await_ready(id))
            return CUTOFF;
    }

    if (!acquire_lock())
        return CUTOFF;

    int successor = atomic_load_explicit(&next[id - 1], memory_order_acquire);
    if (successor == 0) {
        int expected = id;
        bool detached = atomic_compare_exchange_strong_explicit(
            &tail, &expected, 0, memory_order_acq_rel, memory_order_acquire);
        if (!detached) {
            successor = await_successor(id);
            if (successor == 0)
                return CUTOFF;
        }
    }
    if (successor != 0)
        atomic_store_explicit(&ready[successor - 1], 1, memory_order_release);

    int observed_payload = atomic_load_explicit(&payload, memory_order_relaxed);
    atomic_store_explicit(&lock, 0, memory_order_release);
    assert(observed_payload == 0 || observed_payload == 1);
    return COMPLETED;
}

static void *owner(void *unused) {
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock, 0, memory_order_release);
    return 0;
}

static void *waiter_a(void *unused) {
    (void)unused;
    return (void *)(uintptr_t)waiter(A);
}

static void *waiter_b(void *unused) {
    (void)unused;
    return (void *)(uintptr_t)waiter(B);
}

int main(void) {
    pthread_t owner_thread, a_thread, b_thread;
    pthread_create(&owner_thread, 0, owner, 0);
    pthread_create(&a_thread, 0, waiter_a, 0);
    pthread_create(&b_thread, 0, waiter_b, 0);
    pthread_join(owner_thread, 0);
    pthread_join(a_thread, 0);
    pthread_join(b_thread, 0);
    return 0;
}
