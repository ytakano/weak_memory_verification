#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be set by the verification pipeline
#endif
#if WMV_BOUND < 1 || WMV_BOUND > 3
#error this harness supports bounds 1 through 3
#endif

enum { A = 1, B = 2, CUTOFF = -1 };
enum attempt { POLL_LIMIT, RETRY, ACQUIRED };

static atomic_int lock_word = 1;
static atomic_int tail = 0;
static atomic_int next_node[2] = {0, 0};
static atomic_int ready[2] = {0, 0};
static atomic_int payload = 0;
static atomic_int result[2] = {CUTOFF, CUTOFF};

static int await_nonzero_acquire(atomic_int *location) {
    int value = atomic_load_explicit(location, memory_order_acquire);
#if WMV_BOUND >= 2
    if (value == 0) {
        value = atomic_load_explicit(location, memory_order_acquire);
    }
#endif
#if WMV_BOUND >= 3
    if (value == 0) {
        value = atomic_load_explicit(location, memory_order_acquire);
    }
#endif
    return value;
}

static bool await_lock_zero(void) {
    return atomic_load_explicit(&lock_word, memory_order_relaxed) == 0
#if WMV_BOUND >= 2
        || atomic_load_explicit(&lock_word, memory_order_relaxed) == 0
#endif
#if WMV_BOUND >= 3
        || atomic_load_explicit(&lock_word, memory_order_relaxed) == 0
#endif
        ;
}

static enum attempt try_acquire(void) {
    if (!await_lock_zero()) {
        return POLL_LIMIT;
    }

    int expected = 0;
    if (atomic_compare_exchange_strong_explicit(
            &lock_word, &expected, 1, memory_order_relaxed,
            memory_order_relaxed)) {
        return ACQUIRED;
    }
    return RETRY;
}

static void *owner(void *unused) {
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return 0;
}

static int waiter(int id) {
    int previous = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (previous != 0) {
        atomic_store_explicit(&next_node[previous - 1], id, memory_order_release);
        if (await_nonzero_acquire(&ready[id - 1]) != 1) {
            return CUTOFF;
        }
    }

    enum attempt attempt = try_acquire();
#if WMV_BOUND >= 2
    if (attempt == RETRY) {
        attempt = try_acquire();
    }
#endif
#if WMV_BOUND >= 3
    if (attempt == RETRY) {
        attempt = try_acquire();
    }
#endif
    if (attempt != ACQUIRED) {
        return CUTOFF;
    }

    int successor = atomic_load_explicit(&next_node[id - 1], memory_order_acquire);
    if (successor == 0) {
        int expected = id;
        if (!atomic_compare_exchange_strong_explicit(
                &tail, &expected, 0, memory_order_acq_rel,
                memory_order_acquire)) {
            successor = await_nonzero_acquire(&next_node[id - 1]);
            if (successor == 0) {
                return CUTOFF;
            }
        }
    }
    if (successor != 0) {
        atomic_store_explicit(&ready[successor - 1], 1, memory_order_release);
    }

    int observed = atomic_load_explicit(&payload, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return observed;
}

static void *waiter_a(void *unused) {
    (void)unused;
    int observed = waiter(A);
    atomic_store_explicit(&result[A - 1], observed, memory_order_relaxed);
    return 0;
}

static void *waiter_b(void *unused) {
    (void)unused;
    int observed = waiter(B);
    atomic_store_explicit(&result[B - 1], observed, memory_order_relaxed);
    return 0;
}

int main(void) {
    pthread_t initial_owner, a, b;
    pthread_create(&initial_owner, 0, owner, 0);
    pthread_create(&a, 0, waiter_a, 0);
    pthread_create(&b, 0, waiter_b, 0);

    pthread_join(initial_owner, 0);
    pthread_join(a, 0);
    pthread_join(b, 0);

    int observed_a = atomic_load_explicit(&result[A - 1], memory_order_relaxed);
    int observed_b = atomic_load_explicit(&result[B - 1], memory_order_relaxed);
    assert(observed_a != 0 && observed_b != 0);
    return 0;
}
