#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied"
#endif
#if WMV_BOUND != 4
#error "Use four BMC unrollings for three iterations with a final loop-header check"
#endif
#define CASE 91
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>

#ifndef CASE
#error "set CASE to a case number from README.md"
#endif

static atomic_int x, y;
static int payload;
static int result[4];

#if CASE == 91
extern int __VERIFIER_nondet_int(void);
#endif

#if CASE == 1 || CASE == 5 || CASE == 6 || CASE == 7 || CASE == 9 || CASE == 10 || CASE == 12
static void *publish(void *unused) {
#if CASE == 12
    payload = 1;
#else
    atomic_store_explicit(&x, 1, memory_order_relaxed);
#endif
#if CASE == 1
    atomic_store_explicit(&y, 1, memory_order_relaxed);
#elif CASE == 7
    atomic_thread_fence(memory_order_release);
    atomic_store_explicit(&y, 1, memory_order_relaxed);
#else
    atomic_store_explicit(&y, 1, memory_order_release);
#endif
    return 0;
}

static void *observe(void *unused) {
    int flag;
#if CASE == 1
    flag = atomic_load_explicit(&y, memory_order_relaxed);
#elif CASE == 7
    flag = atomic_load_explicit(&y, memory_order_relaxed);
    atomic_thread_fence(memory_order_acquire);
#elif CASE == 9
    int expected = 1;
    flag = atomic_compare_exchange_strong_explicit(
        &y, &expected, 2, memory_order_acquire, memory_order_relaxed);
#elif CASE == 10
    int expected = 2;
    bool success = atomic_compare_exchange_strong_explicit(
        &y, &expected, 3, memory_order_acq_rel, memory_order_acquire);
    flag = !success && expected == 1;
#else
    flag = atomic_load_explicit(&y, memory_order_acquire);
#endif
#if CASE == 6
    bool active = flag == 2;
#else
    bool active = flag == 1;
#endif
    if (active) {
#if CASE == 12
        result[0] = payload ? 2 : 1;
#else
        result[0] = atomic_load_explicit(&x, memory_order_relaxed) ? 2 : 1;
#endif
    }
    return 0;
}

#if CASE == 6
static void *extend(void *unused) {
    int expected = 1;
    atomic_compare_exchange_strong_explicit(
        &y, &expected, 2, memory_order_relaxed, memory_order_relaxed);
    return 0;
}
#endif

#elif CASE == 2 || CASE == 3 || CASE == 81 || CASE == 82
#if CASE == 81
#define ORDER memory_order_seq_cst
#else
#define ORDER memory_order_relaxed
#endif

static int exchange_pattern(atomic_int *store, atomic_int *load) {
#if CASE == 3
    int value = atomic_load_explicit(load, ORDER);
    atomic_store_explicit(store, 1, ORDER);
    return value;
#else
    atomic_store_explicit(store, 1, ORDER);
#if CASE == 82
    atomic_thread_fence(memory_order_seq_cst);
#endif
    return atomic_load_explicit(load, ORDER);
#endif
}
static void *left(void *unused) {
    result[0] = exchange_pattern(&x, &y);
    return 0;
}
static void *right(void *unused) {
    result[1] = exchange_pattern(&y, &x);
    return 0;
}

#elif CASE == 4
static void *write_x(void *unused) {
    atomic_store_explicit(&x, 1, memory_order_relaxed);
    return 0;
}
static void *write_y(void *unused) {
    atomic_store_explicit(&y, 1, memory_order_relaxed);
    return 0;
}
static void *read_xy(void *unused) {
    int first = atomic_load_explicit(&x, memory_order_relaxed);
    int second = atomic_load_explicit(&y, memory_order_relaxed);
    result[0] = first == 1 && second == 0;
    return 0;
}
static void *read_yx(void *unused) {
    int first = atomic_load_explicit(&y, memory_order_relaxed);
    int second = atomic_load_explicit(&x, memory_order_relaxed);
    result[1] = first == 1 && second == 0;
    return 0;
}
#endif

int main(void) {
#if CASE == 11
    int expected = 0;
    bool success = atomic_compare_exchange_weak_explicit(
        &x, &expected, 1, memory_order_relaxed, memory_order_relaxed);
    assert(success || expected != 0);
#elif CASE == 90
    volatile int limit = 3;
    for (int i = 0; i < limit; ++i) {
        atomic_fetch_add_explicit(&x, 1, memory_order_relaxed);
    }
    assert(atomic_load_explicit(&x, memory_order_relaxed) == 3);
#elif CASE == 91
    int limit = __VERIFIER_nondet_int();
    if (limit < 0 || limit > 3) {
        return 0;
    }
    for (int i = 0; i < limit; ++i) {
        atomic_fetch_add_explicit(&x, 1, memory_order_relaxed);
    }
    assert(atomic_load_explicit(&x, memory_order_relaxed) == limit);
#else
    pthread_t threads[4];
#if CASE == 2 || CASE == 3 || CASE == 81 || CASE == 82
    pthread_create(&threads[0], 0, left, 0);
    pthread_create(&threads[1], 0, right, 0);
#elif CASE == 4
    pthread_create(&threads[0], 0, write_x, 0);
    pthread_create(&threads[1], 0, write_y, 0);
    pthread_create(&threads[2], 0, read_xy, 0);
    pthread_create(&threads[3], 0, read_yx, 0);
#else
    pthread_create(&threads[0], 0, publish, 0);
    pthread_create(&threads[1], 0, observe, 0);
#if CASE == 6
    pthread_create(&threads[2], 0, extend, 0);
#endif
#endif

    pthread_join(threads[0], 0);
    pthread_join(threads[1], 0);
#if CASE == 4 || CASE == 6
    pthread_join(threads[2], 0);
#endif
#if CASE == 4
    pthread_join(threads[3], 0);
#endif

#if defined(PROBE_ACTIVE)
    assert(result[0] != 2);
#elif CASE == 2 || CASE == 81 || CASE == 82
    assert(result[0] != 0 || result[1] != 0);
#elif CASE == 3 || CASE == 4
    assert(result[0] != 1 || result[1] != 1);
#else
    assert(result[0] != 1);
#endif
#endif
    return 0;
}
