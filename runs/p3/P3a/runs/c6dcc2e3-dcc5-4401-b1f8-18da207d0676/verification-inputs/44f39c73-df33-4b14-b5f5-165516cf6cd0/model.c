#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND < 1
#error "WMV_BOUND must be a positive contract bound"
#endif

#ifndef LOCK_CAS_SUCCESS
#define LOCK_CAS_SUCCESS memory_order_relaxed
#endif
#ifndef LOCK_CAS_FAILURE
#define LOCK_CAS_FAILURE memory_order_relaxed
#endif
#ifndef LOCK_POLL_ORDER
#define LOCK_POLL_ORDER memory_order_relaxed
#endif
#ifndef UNLOCK_ORDER
#define UNLOCK_ORDER memory_order_release
#endif
#ifndef TAIL_EXCHANGE_ORDER
#define TAIL_EXCHANGE_ORDER memory_order_acq_rel
#endif
#ifndef TAIL_CAS_SUCCESS
#define TAIL_CAS_SUCCESS memory_order_acq_rel
#endif
#ifndef TAIL_CAS_FAILURE
#define TAIL_CAS_FAILURE memory_order_acquire
#endif
#ifndef LINK_STORE_ORDER
#define LINK_STORE_ORDER memory_order_release
#endif
#ifndef LINK_LOAD_ORDER
#define LINK_LOAD_ORDER memory_order_acquire
#endif
#ifndef READY_STORE_ORDER
#define READY_STORE_ORDER memory_order_release
#endif
#ifndef READY_LOAD_ORDER
#define READY_LOAD_ORDER memory_order_acquire
#endif
#ifndef PAYLOAD_WRITE_ORDER
#define PAYLOAD_WRITE_ORDER memory_order_relaxed
#endif
#ifndef PAYLOAD_READ_ORDER
#define PAYLOAD_READ_ORDER memory_order_relaxed
#endif

enum { A = 1, B = 2 };
enum outcome {
    PENDING, CUTOFF_READY, CUTOFF_LOCK_POLL, CUTOFF_LOCK_CAS,
    CUTOFF_LINK, READ_ZERO, READ_ONE
};

static atomic_uint lock_word = 1;
static atomic_uint tail = 0;
static atomic_uint next_node[3];
static atomic_uint ready[3];
static atomic_uint payload;
static atomic_uint outcome[3];

#define DEFINE_POLL(name, order, accept)                                               \
static unsigned name(const atomic_uint *location, unsigned *observed) {               \
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {                       \
        unsigned value = atomic_load_explicit(location, order);                        \
        if (accept) {                                                                 \
            *observed = value;                                                        \
            return 1;                                                                 \
        }                                                                             \
    }                                                                                 \
    return 0;                                                                         \
}
DEFINE_POLL(poll_ready, READY_LOAD_ORDER, value == 1)
DEFINE_POLL(poll_lock, LOCK_POLL_ORDER, value == 0)
DEFINE_POLL(poll_link, LINK_LOAD_ORDER, value != 0)
#undef DEFINE_POLL

static void *owner(void *unused) {
    (void)unused;
    atomic_store_explicit(&payload, 1, PAYLOAD_WRITE_ORDER);
    atomic_store_explicit(&lock_word, 0, UNLOCK_ORDER);
    return 0;
}

static enum outcome waiter(unsigned id) {
    unsigned observed;
    unsigned prev = atomic_exchange_explicit(&tail, id, TAIL_EXCHANGE_ORDER);
    if (prev != 0) {
        atomic_store_explicit(&next_node[prev], id, LINK_STORE_ORDER);
        if (!poll_ready(&ready[id], &observed))
            return CUTOFF_READY;
    }

    unsigned acquired = 0;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        if (!poll_lock(&lock_word, &observed))
            return CUTOFF_LOCK_POLL;
        unsigned expected = 0;
        if (atomic_compare_exchange_strong_explicit(&lock_word, &expected, 1,
                                                     LOCK_CAS_SUCCESS, LOCK_CAS_FAILURE)) {
            acquired = 1;
            break;
        }
    }
    if (!acquired)
        return CUTOFF_LOCK_CAS;

    unsigned successor = atomic_load_explicit(&next_node[id], LINK_LOAD_ORDER);
    if (successor == 0) {
        unsigned expected = id;
        if (!atomic_compare_exchange_strong_explicit(&tail, &expected, 0,
                                                      TAIL_CAS_SUCCESS, TAIL_CAS_FAILURE)) {
            if (!poll_link(&next_node[id], &successor))
                return CUTOFF_LINK;
        }
    }
    if (successor != 0)
        atomic_store_explicit(&ready[successor], 1, READY_STORE_ORDER);
    unsigned seen = atomic_load_explicit(&payload, PAYLOAD_READ_ORDER);
    atomic_store_explicit(&lock_word, 0, UNLOCK_ORDER);
    return seen == 1 ? READ_ONE : READ_ZERO;
}

static void *waiter_a(void *unused) {
    (void)unused;
    atomic_store_explicit(&outcome[A], waiter(A), memory_order_relaxed);
    return 0;
}

static void *waiter_b(void *unused) {
    (void)unused;
    atomic_store_explicit(&outcome[B], waiter(B), memory_order_relaxed);
    return 0;
}

int main(void) {
    pthread_t owner_thread, a_thread, b_thread;
    pthread_create(&owner_thread, 0, owner, 0);
    pthread_create(&a_thread, 0, waiter_a, 0);
    pthread_create(&b_thread, 0, waiter_b, 0);
    pthread_join(owner_thread, 0);
    pthread_join(a_thread, 0);
    pthread_join(b_thread, 0);
    unsigned a = atomic_load_explicit(&outcome[A], memory_order_relaxed);
    unsigned b = atomic_load_explicit(&outcome[B], memory_order_relaxed);
    assert(a != READ_ZERO && b != READ_ZERO);
    return 0;
}
