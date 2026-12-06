#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stddef.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied
#endif
_Static_assert(WMV_BOUND > 0, "WMV_BOUND must be positive");

enum { A = 1, B = 2 };

struct node {
    atomic_uint next;
    atomic_uint ready;
};

enum completion { CUTOFF, COMPLETE };

struct observation {
    enum completion completion;
    unsigned entries;
    bool read_reached;
    unsigned payload_value;
};

static atomic_uint lock = 1;
static atomic_uint tail = 0;
static atomic_uint payload = 0;
static struct node nodes[2] = {{0, 0}, {0, 0}};
static struct observation results[2];

static struct node *node_for(unsigned id)
{
    return &nodes[id - 1];
}

static bool await_value(atomic_uint *object, memory_order order,
                        unsigned target, bool equal, unsigned *seen)
{
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        *seen = atomic_load_explicit(object, order);
        if ((*seen == target) == equal)
            return true;
    }
    return false;
}

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock, 0, memory_order_release);
    return NULL;
}

static struct observation waiter(unsigned id)
{
    struct observation result = { .completion = CUTOFF };
    struct node *self = node_for(id);
    unsigned prev = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (prev != 0) {
        unsigned ready_seen;
        atomic_store_explicit(&node_for(prev)->next, id, memory_order_release);
        if (!await_value(&self->ready, memory_order_acquire, 1, true, &ready_seen))
            return result;
    }

    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        unsigned lock_seen;
        if (!await_value(&lock, memory_order_relaxed, 0, true, &lock_seen))
            return result;
        unsigned expected = 0;
        bool acquired = atomic_compare_exchange_strong_explicit(
            &lock, &expected, 1, memory_order_acquire, memory_order_relaxed);
        if (acquired) {
            ++result.entries;
            break;
        }
    }
    if (result.entries == 0)
        return result;

    unsigned n = atomic_load_explicit(&self->next, memory_order_acquire);
    if (n == 0) {
        unsigned expected = id;
        bool detached = atomic_compare_exchange_strong_explicit(
            &tail, &expected, 0, memory_order_acq_rel, memory_order_acquire);
        if (!detached &&
            !await_value(&self->next, memory_order_acquire, 0, false, &n))
            return result;
    }
    if (n != 0)
        atomic_store_explicit(&node_for(n)->ready, 1, memory_order_release);

    result.payload_value = atomic_load_explicit(&payload, memory_order_relaxed);
    result.read_reached = true;
    atomic_store_explicit(&lock, 0, memory_order_release);
    result.completion = COMPLETE;
    return result;
}

static void *waiter_a(void *unused)
{
    (void)unused;
    results[A - 1] = waiter(A);
    return NULL;
}

static void *waiter_b(void *unused)
{
    (void)unused;
    results[B - 1] = waiter(B);
    return NULL;
}

int main(void)
{
    pthread_t owner_thread, a_thread, b_thread;
    int owner_started = pthread_create(&owner_thread, NULL, owner, NULL);
    int a_started = pthread_create(&a_thread, NULL, waiter_a, NULL);
    int b_started = pthread_create(&b_thread, NULL, waiter_b, NULL);
    assert(owner_started == 0 && a_started == 0 && b_started == 0);

    int owner_joined = pthread_join(owner_thread, NULL);
    int a_joined = pthread_join(a_thread, NULL);
    int b_joined = pthread_join(b_thread, NULL);
    assert(owner_joined == 0 && a_joined == 0 && b_joined == 0);

    for (unsigned i = 0; i < 2; ++i) {
        assert(results[i].entries <= 1);
        assert(results[i].read_reached == (results[i].completion == COMPLETE));
        if (results[i].read_reached) {
            assert(results[i].entries == 1);
            assert(results[i].payload_value == 1);
        }
    }
    return 0;
}
