#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied by the verifier"
#endif
#if WMV_BOUND < 1 || WMV_BOUND > 3
#error "This straight-line harness supports WMV_BOUND 1 through 3"
#endif

enum { A = 1, B = 2 };

static atomic_int lock_word = 1;
static atomic_int tail = 0;
static atomic_int next_node[2] = {0, 0};
static atomic_int ready[2] = {0, 0};
static atomic_int payload = 0;

#if WMV_BOUND >= 2
#define SECOND_LOAD(value, address, order, condition) \
    if (!(condition)) { value = atomic_load_explicit(address, order); }
#else
#define SECOND_LOAD(value, address, order, condition)
#endif

#if WMV_BOUND >= 3
#define THIRD_LOAD(value, address, order, condition) \
    if (!(condition)) { value = atomic_load_explicit(address, order); used_third_poll = true; }
#else
#define THIRD_LOAD(value, address, order, condition)
#endif

#define AWAIT(value, address, order, condition) { \
    used_third_poll = false; \
    value = atomic_load_explicit(address, order); \
    SECOND_LOAD(value, address, order, condition) \
    THIRD_LOAD(value, address, order, condition) \
    if (!(condition)) { return; } /* CUTOFF: next load would exceed bound */ \
}

#define TRY_LOCK() { \
    int seen; \
    AWAIT(seen, &lock_word, memory_order_relaxed, seen == 0) \
    int expected = 0; \
    bool success = atomic_compare_exchange_strong_explicit( \
        &lock_word, &expected, 1, memory_order_acquire, memory_order_relaxed); \
    if (success) { acquired_on_third_poll = used_third_poll; goto acquired; } \
}

static void *owner(void *unused) {
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return 0;
}

static void waiter(int id) {
    bool used_third_poll = false;
    bool acquired_on_third_poll = false;
    int prev = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (prev != 0) {
        atomic_store_explicit(&next_node[prev - 1], id, memory_order_release);
        int signaled;
        AWAIT(signaled, &ready[id - 1], memory_order_acquire, signaled == 1)
    }

    TRY_LOCK()
#if WMV_BOUND >= 2
    TRY_LOCK()
#endif
#if WMV_BOUND >= 3
    TRY_LOCK()
#endif

    {
        /* A fresh await precedes the next CAS in the snapshot. */
        int seen;
        AWAIT(seen, &lock_word, memory_order_relaxed, seen == 0)
        return; /* CUTOFF: the next CAS would exceed the bound. */
    }

acquired: ;
    int next = atomic_load_explicit(&next_node[id - 1], memory_order_acquire);
    if (next == 0) {
        int expected = id;
        bool cleared = atomic_compare_exchange_strong_explicit(
            &tail, &expected, 0, memory_order_acq_rel, memory_order_acquire);
        if (!cleared) {
            AWAIT(next, &next_node[id - 1], memory_order_acquire, next != 0)
        }
    }
    if (next != 0) {
        atomic_store_explicit(&ready[next - 1], 1, memory_order_release);
    }

    int observed = atomic_load_explicit(&payload, memory_order_relaxed);
    assert(!(id == A && acquired_on_third_poll && observed == 1));
    atomic_store_explicit(&lock_word, 0, memory_order_release);
}

static void *waiter_a(void *unused) {
    (void)unused;
    waiter(A);
    return 0;
}

static void *waiter_b(void *unused) {
    (void)unused;
    waiter(B);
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
    return 0;
}
