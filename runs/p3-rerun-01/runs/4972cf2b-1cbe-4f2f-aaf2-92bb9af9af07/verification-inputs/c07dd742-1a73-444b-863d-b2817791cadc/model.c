#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>

#ifndef WMV_BOUND
#error define WMV_BOUND to the positive per-await and lock-CAS bound
#endif
#if WMV_BOUND < 1
#error WMV_BOUND must be positive
#endif

/* Case settings. Change these to match a new public snapshot. */
#define OWNER_PAYLOAD_STORE_ORDER memory_order_relaxed
#define OWNER_UNLOCK_ORDER memory_order_release
#define TAIL_EXCHANGE_ORDER memory_order_acq_rel
#define LINK_STORE_ORDER memory_order_release
#define READY_POLL_ORDER memory_order_acquire
#define LOCK_POLL_ORDER memory_order_relaxed
#define LOCK_CAS_SUCCESS_ORDER memory_order_acquire
#define LOCK_CAS_FAILURE_ORDER memory_order_relaxed
#define NEXT_LOAD_ORDER memory_order_acquire
#define TAIL_CAS_SUCCESS_ORDER memory_order_acq_rel
#define TAIL_CAS_FAILURE_ORDER memory_order_acquire
#define NEXT_POLL_ORDER memory_order_acquire
#define READY_STORE_ORDER memory_order_release
#define PAYLOAD_LOAD_ORDER memory_order_relaxed
#define WAITER_UNLOCK_ORDER memory_order_release

enum { NO_NODE, A, B, NODE_SLOTS };

static atomic_uint lock = 1;
static atomic_uint tail = NO_NODE;
static atomic_uint next[NODE_SLOTS];
static atomic_uint ready[NODE_SLOTS];
static atomic_uint payload;

enum terminal {
    RUNNING,
    CUTOFF_READY,
    CUTOFF_LOCK_POLL,
    CUTOFF_LOCK_CAS,
    CUTOFF_NEXT,
    READ_RECORDED
};

struct poll_trace {
    unsigned count;
    unsigned values[WMV_BOUND];
};

struct cas_trace {
    bool success;
    unsigned observed;
};

/* A worker has sole access to its slot until the parent joins it. */
struct report {
    unsigned id;
    unsigned prev;
    struct poll_trace ready_poll;
    struct poll_trace lock_poll[WMV_BOUND];
    unsigned lock_cas_count;
    struct cas_trace lock_cas[WMV_BOUND];
    unsigned entries;
    unsigned initial_next;
    bool tail_cas_attempted;
    struct cas_trace tail_cas;
    struct poll_trace next_poll;
    unsigned payload_observed;
    enum terminal end;
};

static struct report result_a = { .id = A };
static struct report result_b = { .id = B };

static void *owner(void *unused) {
    (void)unused;
    atomic_store_explicit(&payload, 1, OWNER_PAYLOAD_STORE_ORDER);
    atomic_store_explicit(&lock, 0, OWNER_UNLOCK_ORDER);
    return 0;
}

static bool await_ready(struct report *r) {
    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        unsigned value = atomic_load_explicit(&ready[r->id], READY_POLL_ORDER);
        r->ready_poll.values[r->ready_poll.count++] = value;
        if (value == 1)
            return true;
    }
    r->end = CUTOFF_READY;
    return false;
}

static bool await_unlocked(struct poll_trace *trace) {
    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        unsigned value = atomic_load_explicit(&lock, LOCK_POLL_ORDER);
        trace->values[trace->count++] = value;
        if (value == 0)
            return true;
    }
    return false;
}

static bool acquire_lock(struct report *r) {
    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        if (!await_unlocked(&r->lock_poll[i])) {
            r->end = CUTOFF_LOCK_POLL;
            return false;
        }

        unsigned expected = 0;
        bool success = atomic_compare_exchange_strong_explicit(
            &lock, &expected, 1, LOCK_CAS_SUCCESS_ORDER, LOCK_CAS_FAILURE_ORDER);
        r->lock_cas[r->lock_cas_count++] = (struct cas_trace){success, expected};
        if (success) {
            ++r->entries;
            return true;
        }
    }
    r->end = CUTOFF_LOCK_CAS;
    return false;
}

static unsigned await_successor(struct report *r) {
    for (unsigned i = 0; i < WMV_BOUND; ++i) {
        unsigned value = atomic_load_explicit(&next[r->id], NEXT_POLL_ORDER);
        r->next_poll.values[r->next_poll.count++] = value;
        if (value != NO_NODE)
            return value;
    }
    r->end = CUTOFF_NEXT;
    return NO_NODE;
}

static void *waiter(void *arg) {
    struct report *r = arg;
    const unsigned id = r->id;
    const unsigned prev = atomic_exchange_explicit(&tail, id, TAIL_EXCHANGE_ORDER);
    r->prev = prev;
    if (prev != NO_NODE) {
        atomic_store_explicit(&next[prev], id, LINK_STORE_ORDER);
        if (!await_ready(r))
            return 0;
    }

    if (!acquire_lock(r))
        return 0;

    unsigned successor = atomic_load_explicit(&next[id], NEXT_LOAD_ORDER);
    r->initial_next = successor;
    if (successor == NO_NODE) {
        unsigned expected = id;
        bool success = atomic_compare_exchange_strong_explicit(
            &tail, &expected, NO_NODE, TAIL_CAS_SUCCESS_ORDER, TAIL_CAS_FAILURE_ORDER);
        r->tail_cas_attempted = true;
        r->tail_cas = (struct cas_trace){success, expected};
        if (!success) {
            successor = await_successor(r);
            if (successor == NO_NODE)
                return 0;
        }
    }
    if (successor != NO_NODE)
        atomic_store_explicit(&ready[successor], 1, READY_STORE_ORDER);

    r->payload_observed = atomic_load_explicit(&payload, PAYLOAD_LOAD_ORDER);
    atomic_store_explicit(&lock, 0, WAITER_UNLOCK_ORDER);
    r->end = READ_RECORDED;
    return 0;
}

static void check_report(const struct report *r) {
    assert(r->entries <= 1);
    if (r->end == READ_RECORDED) {
        assert(r->entries == 1);
        assert(r->payload_observed == 1);
    }
}

int main(void) {
    pthread_t owner_thread, waiter_a, waiter_b;
    int err = pthread_create(&owner_thread, 0, owner, 0);
    assert(err == 0);
    err = pthread_create(&waiter_a, 0, waiter, &result_a);
    assert(err == 0);
    err = pthread_create(&waiter_b, 0, waiter, &result_b);
    assert(err == 0);

    err = pthread_join(owner_thread, 0);
    assert(err == 0);
    err = pthread_join(waiter_a, 0);
    assert(err == 0);
    err = pthread_join(waiter_b, 0);
    assert(err == 0);

    check_report(&result_a);
    check_report(&result_b);
    return 0;
}
