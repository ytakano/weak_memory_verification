#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error "Set WMV_BOUND to the finite per-operation budget"
#elif WMV_BOUND == 1
#define TRY_UP_TO_BOUND(test) (test)
#elif WMV_BOUND == 2
#define TRY_UP_TO_BOUND(test) ((test) || (test))
#elif WMV_BOUND == 3
#define TRY_UP_TO_BOUND(test) ((test) || (test) || (test))
#else
#error "This acyclic model supports WMV_BOUND values 1 through 3"
#endif

#ifndef OWNER_UNLOCK_ORDER
#define OWNER_UNLOCK_ORDER memory_order_release
#endif
#ifndef WAITER_UNLOCK_ORDER
#define WAITER_UNLOCK_ORDER memory_order_release
#endif
#ifndef LOCK_POLL_ORDER
#define LOCK_POLL_ORDER memory_order_relaxed
#endif
#ifndef LOCK_CAS_SUCCESS_ORDER
#define LOCK_CAS_SUCCESS_ORDER memory_order_relaxed
#endif
#ifndef LOCK_CAS_FAILURE_ORDER
#define LOCK_CAS_FAILURE_ORDER memory_order_relaxed
#endif
#ifndef TAIL_EXCHANGE_ORDER
#define TAIL_EXCHANGE_ORDER memory_order_acq_rel
#endif
#ifndef TAIL_CAS_SUCCESS_ORDER
#define TAIL_CAS_SUCCESS_ORDER memory_order_acq_rel
#endif
#ifndef TAIL_CAS_FAILURE_ORDER
#define TAIL_CAS_FAILURE_ORDER memory_order_acquire
#endif
#ifndef NEXT_LINK_ORDER
#define NEXT_LINK_ORDER memory_order_release
#endif
#ifndef NEXT_LOAD_ORDER
#define NEXT_LOAD_ORDER memory_order_acquire
#endif
#ifndef NEXT_POLL_ORDER
#define NEXT_POLL_ORDER memory_order_acquire
#endif
#ifndef READY_STORE_ORDER
#define READY_STORE_ORDER memory_order_release
#endif
#ifndef READY_POLL_ORDER
#define READY_POLL_ORDER memory_order_acquire
#endif
#ifndef PAYLOAD_STORE_ORDER
#define PAYLOAD_STORE_ORDER memory_order_relaxed
#endif
#ifndef PAYLOAD_LOAD_ORDER
#define PAYLOAD_LOAD_ORDER memory_order_relaxed
#endif
#ifndef CHECK_PAYLOAD
#define CHECK_PAYLOAD(value) assert((value) == 1)
#endif

enum waiter_id { NONE, A, B };
enum lock_attempt { LOCK_RETRY, LOCK_ACQUIRED, LOCK_POLL_CUTOFF };

static atomic_int lock = 1;
static atomic_int tail = NONE;
static atomic_int next[2];
static atomic_int ready[2];
static atomic_int payload;

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, PAYLOAD_STORE_ORDER);
    atomic_store_explicit(&lock, 0, OWNER_UNLOCK_ORDER);
    return 0;
}

static enum lock_attempt attempt_lock(void)
{
    if (!TRY_UP_TO_BOUND(atomic_load_explicit(&lock, LOCK_POLL_ORDER) == 0))
        return LOCK_POLL_CUTOFF;

    int expected = 0;
    bool acquired = atomic_compare_exchange_strong_explicit(
        &lock, &expected, 1, LOCK_CAS_SUCCESS_ORDER, LOCK_CAS_FAILURE_ORDER);
    return acquired ? LOCK_ACQUIRED : LOCK_RETRY;
}

static void *waiter(enum waiter_id id)
{
    int prev = atomic_exchange_explicit(&tail, id, TAIL_EXCHANGE_ORDER);
    if (prev != NONE) {
        atomic_store_explicit(&next[prev - A], id, NEXT_LINK_ORDER);
        if (!TRY_UP_TO_BOUND(
                atomic_load_explicit(&ready[id - A], READY_POLL_ORDER) == 1))
            goto cutoff;
    }

    enum lock_attempt attempt;
    (void)TRY_UP_TO_BOUND((attempt = attempt_lock()) != LOCK_RETRY);
    if (attempt != LOCK_ACQUIRED)
        goto cutoff;

    int successor = atomic_load_explicit(&next[id - A], NEXT_LOAD_ORDER);
    if (successor == NONE) {
        int expected = id;
        bool detached = atomic_compare_exchange_strong_explicit(
            &tail, &expected, NONE, TAIL_CAS_SUCCESS_ORDER,
            TAIL_CAS_FAILURE_ORDER);
        if (!detached &&
            !TRY_UP_TO_BOUND((successor = atomic_load_explicit(
                &next[id - A], NEXT_POLL_ORDER)) != NONE))
            goto cutoff;
    }
    if (successor != NONE)
        atomic_store_explicit(&ready[successor - A], 1, READY_STORE_ORDER);

    int observed_payload = atomic_load_explicit(&payload, PAYLOAD_LOAD_ORDER);
    atomic_store_explicit(&lock, 0, WAITER_UNLOCK_ORDER);
    CHECK_PAYLOAD(observed_payload);
    return 0;

cutoff:
    // End this thread's finite prefix without extra shared accesses.
    return 0;
}

static void *waiter_a(void *unused)
{
    (void)unused;
    return waiter(A);
}

static void *waiter_b(void *unused)
{
    (void)unused;
    return waiter(B);
}

int main(void)
{
    pthread_t owner_thread;
    pthread_t a_thread;
    pthread_t b_thread;

    pthread_create(&owner_thread, 0, owner, 0);
    pthread_create(&a_thread, 0, waiter_a, 0);
    pthread_create(&b_thread, 0, waiter_b, 0);

    pthread_join(owner_thread, 0);
    pthread_join(a_thread, 0);
    pthread_join(b_thread, 0);
    return 0;
}
