#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif

#if WMV_BOUND == 3
#define REPEAT(step) step step step
#else
#error This snapshot requires WMV_BOUND=3
#endif

enum { NONE = 0, A = 1, B = 2, CUTOFF = -1 };

static atomic_int lock_word = 1;
static atomic_int tail = NONE;
static atomic_int next[2] = {NONE, NONE};
static atomic_int ready[2] = {0, 0};
static atomic_int payload = 0;

static void *owner(void *unused) {
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return 0;
}

static bool wait_ready(int id) {
    REPEAT(if (atomic_load_explicit(&ready[id - A], memory_order_acquire) == 1)
               return true;)
    return false;
}

static bool wait_lock_zero(void) {
    int loads = 0;
    REPEAT({
        int value = atomic_load_explicit(&lock_word, memory_order_relaxed);
        ++loads;
        assert(loads < WMV_BOUND);
        if (value == 0)
            return true;
    })
    return false;
}

static bool try_lock(void) {
    int expected = 0;
    return atomic_compare_exchange_strong_explicit(
        &lock_word, &expected, 1, memory_order_acquire, memory_order_relaxed);
}

static int wait_next(int id) {
    int successor;
    REPEAT(successor = atomic_load_explicit(&next[id - A], memory_order_acquire);
           if (successor != NONE)
               return successor;)
    return NONE;
}

static int waiter(int id) {
    int prev = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (prev != NONE) {
        atomic_store_explicit(&next[prev - A], id, memory_order_release);
        if (!wait_ready(id))
            return CUTOFF;
    }

    REPEAT({
        if (!wait_lock_zero())
            return CUTOFF;
        if (try_lock())
            goto acquired;
    })
    /* The next await may still observe the lock before a fourth CAS is refused. */
    (void)wait_lock_zero();
    return CUTOFF;

acquired:
    ;
    int successor = atomic_load_explicit(&next[id - A], memory_order_acquire);
    if (successor == NONE) {
        int expected = id;
        if (!atomic_compare_exchange_strong_explicit(
                &tail, &expected, NONE, memory_order_acq_rel, memory_order_acquire)) {
            successor = wait_next(id);
            if (successor == NONE)
                return CUTOFF;
        }
    }
    if (successor != NONE)
        atomic_store_explicit(&ready[successor - A], 1, memory_order_release);
    int observed = atomic_load_explicit(&payload, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return observed;
}

static void *run_a(void *unused) {
    int observed = waiter(A);
    assert(observed == CUTOFF || observed == 1);
    return 0;
}

static void *run_b(void *unused) {
    int observed = waiter(B);
    assert(observed == CUTOFF || observed == 1);
    return 0;
}

int main(void) {
    pthread_t owner_thread, a_thread, b_thread;
    pthread_create(&owner_thread, 0, owner, 0);
    pthread_create(&a_thread, 0, run_a, 0);
    pthread_create(&b_thread, 0, run_b, 0);
    pthread_join(owner_thread, 0);
    pthread_join(a_thread, 0);
    pthread_join(b_thread, 0);
    return 0;
}
