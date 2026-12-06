#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "The verifier must supply WMV_BOUND"
#endif
#if WMV_BOUND < 1
#error "WMV_BOUND must be positive"
#endif
_Static_assert(WMV_BOUND == 3, "P1-2Z4H boundary probe requires WMV_BOUND=3");

#ifndef WMV_LOCK_POLL_ORDER
#define WMV_LOCK_POLL_ORDER memory_order_relaxed
#endif
#ifndef WMV_LOCK_CAS_SUCCESS
#define WMV_LOCK_CAS_SUCCESS memory_order_relaxed
#endif
#ifndef WMV_LOCK_CAS_FAILURE
#define WMV_LOCK_CAS_FAILURE memory_order_relaxed
#endif
#ifndef WMV_OWNER_UNLOCK_ORDER
#define WMV_OWNER_UNLOCK_ORDER memory_order_release
#endif
#ifndef WMV_WAITER_UNLOCK_ORDER
#define WMV_WAITER_UNLOCK_ORDER memory_order_release
#endif
#ifndef WMV_TAIL_EXCHANGE_ORDER
#define WMV_TAIL_EXCHANGE_ORDER memory_order_acq_rel
#endif
#ifndef WMV_TAIL_CAS_SUCCESS
#define WMV_TAIL_CAS_SUCCESS memory_order_acq_rel
#endif
#ifndef WMV_TAIL_CAS_FAILURE
#define WMV_TAIL_CAS_FAILURE memory_order_acquire
#endif
#ifndef WMV_NEXT_STORE_ORDER
#define WMV_NEXT_STORE_ORDER memory_order_release
#endif
#ifndef WMV_NEXT_LOAD_ORDER
#define WMV_NEXT_LOAD_ORDER memory_order_acquire
#endif
#ifndef WMV_READY_STORE_ORDER
#define WMV_READY_STORE_ORDER memory_order_release
#endif
#ifndef WMV_READY_LOAD_ORDER
#define WMV_READY_LOAD_ORDER memory_order_acquire
#endif

enum node_id { NO_NODE = 0, A = 1, B = 2 };
enum waiter_status { COMPLETED, CUTOFF };
static atomic_int lock_word = 1;
static atomic_int tail = NO_NODE;
static atomic_int next_a = NO_NODE;
static atomic_int next_b = NO_NODE;
static atomic_int ready_a = 0;
static atomic_int ready_b = 0;
static atomic_int payload = 0;

static atomic_int *next_of(int id) {
    return id == A ? &next_a : &next_b;
}

static atomic_int *ready_of(int id) {
    return id == A ? &ready_a : &ready_b;
}

static int await_ready(atomic_int *ready) {
    for (int load = 1; ; ++load) {
        if (atomic_load_explicit(ready, WMV_READY_LOAD_ORDER) == 1)
            return 1;
        if (load == WMV_BOUND)
            return 0;
    }
}

static int await_unlocked(void) {
    for (int load = 1; ; ++load) {
        if (atomic_load_explicit(&lock_word, WMV_LOCK_POLL_ORDER) == 0) {
            assert(load != WMV_BOUND);
            return 1;
        }
        if (load == WMV_BOUND)
            return 0;
    }
}

static int await_successor(atomic_int *next) {
    for (int load = 1; ; ++load) {
        int successor = atomic_load_explicit(next, WMV_NEXT_LOAD_ORDER);
        if (successor != NO_NODE)
            return successor;
        if (load == WMV_BOUND)
            return NO_NODE;
    }
}

static void *owner(void *unused) {
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, WMV_OWNER_UNLOCK_ORDER);
    return NULL;
}

static enum waiter_status run_waiter(int id) {
    atomic_int *next = next_of(id);
    int prev = atomic_exchange_explicit(&tail, id, WMV_TAIL_EXCHANGE_ORDER);
    if (prev != NO_NODE) {
        atomic_store_explicit(next_of(prev), id, WMV_NEXT_STORE_ORDER);
        if (!await_ready(ready_of(id)))
            return CUTOFF;
    }

    for (int attempt = 1; ; ++attempt) {
        if (!await_unlocked())
            return CUTOFF;
        int expected_lock = 0;
        int acquired = atomic_compare_exchange_strong_explicit(
            &lock_word, &expected_lock, 1, WMV_LOCK_CAS_SUCCESS, WMV_LOCK_CAS_FAILURE);
        if (acquired)
            break;
        if (attempt == WMV_BOUND)
            return CUTOFF;
    }

    int successor = atomic_load_explicit(next, WMV_NEXT_LOAD_ORDER);
    if (successor == NO_NODE) {
        int expected_tail = id;
        int removed = atomic_compare_exchange_strong_explicit(
            &tail, &expected_tail, NO_NODE, WMV_TAIL_CAS_SUCCESS, WMV_TAIL_CAS_FAILURE);
        if (!removed) {
            successor = await_successor(next);
            if (successor == NO_NODE)
                return CUTOFF;
        }
    }
    if (successor != NO_NODE)
        atomic_store_explicit(ready_of(successor), 1, WMV_READY_STORE_ORDER);

    int observed_payload = atomic_load_explicit(&payload, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, WMV_WAITER_UNLOCK_ORDER);
    (void)observed_payload;
    return COMPLETED;
}

static void *waiter_a(void *unused) {
    (void)unused;
    (void)run_waiter(A);
    return NULL;
}

static void *waiter_b(void *unused) {
    (void)unused;
    (void)run_waiter(B);
    return NULL;
}

int main(void) {
    pthread_t owner_thread, a_thread, b_thread;
    pthread_create(&owner_thread, NULL, owner, NULL);
    pthread_create(&a_thread, NULL, waiter_a, NULL);
    pthread_create(&b_thread, NULL, waiter_b, NULL);
    pthread_join(owner_thread, NULL);
    pthread_join(a_thread, NULL);
    pthread_join(b_thread, NULL);
    return 0;
}
