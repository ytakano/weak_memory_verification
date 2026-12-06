#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND <= 0
#error "WMV_BOUND must be a positive integer"
#endif

enum { BOUND = WMV_BOUND, A = 1, B = 2 };
static atomic_uint lock = 1;
static atomic_uint tail, next_a, next_b, ready_a, ready_b, payload;

enum outcome { CUTOFF, READ };
struct poll_log {
    unsigned count;
    unsigned value[BOUND];
};
struct cas_log {
    unsigned succeeded;
    unsigned observed;
};
struct observations {
    unsigned prev;
    struct poll_log ready;
    struct poll_log lock[BOUND];
    unsigned lock_cas_count;
    struct cas_log lock_cas[BOUND];
    unsigned next_first;
    struct cas_log tail_cas;
    unsigned tail_cas_attempted;
    struct poll_log next_retry;
    unsigned payload;
    enum outcome outcome;
};
struct waiter_arg {
    unsigned id;
    struct observations result;
};

static atomic_uint *next_of(unsigned id)
{
    return id == A ? &next_a : &next_b;
}

static atomic_uint *ready_of(unsigned id)
{
    return id == A ? &ready_a : &ready_b;
}

static int await_value(atomic_uint *location, memory_order order,
                       unsigned target, int want_equal, unsigned *value,
                       struct poll_log *log)
{
    for (unsigned attempt = 0; attempt < BOUND; ++attempt) {
        *value = atomic_load_explicit(location, order);
        log->value[log->count++] = *value;
        if ((*value == target) == want_equal)
            return 1;
    }
    return 0;
}

static void *owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1u, memory_order_relaxed);
    atomic_store_explicit(&lock, 0u, memory_order_release);
    return 0;
}

static void *waiter(void *opaque)
{
    struct waiter_arg *arg = opaque;
    unsigned i = arg->id;
    struct observations result = {0};
    unsigned observed;
    unsigned n;

    result.prev = atomic_exchange_explicit(&tail, i, memory_order_acq_rel);
    if (result.prev != 0) {
        atomic_store_explicit(next_of(result.prev), i, memory_order_release);
        if (!await_value(ready_of(i), memory_order_acquire, 1, 1, &observed,
                         &result.ready))
            goto done;
    }

    for (unsigned attempt = 0; attempt < BOUND; ++attempt) {
        if (!await_value(&lock, memory_order_relaxed, 0, 1, &observed,
                         &result.lock[attempt]))
            goto done;
        unsigned expected = 0;
        int acquired = atomic_compare_exchange_strong_explicit(
            &lock, &expected, 1u, memory_order_relaxed, memory_order_relaxed);
        result.lock_cas[result.lock_cas_count++] =
            (struct cas_log){acquired, expected};
        if (acquired)
            goto acquired_lock;
    }
    goto done;

acquired_lock:
    n = atomic_load_explicit(next_of(i), memory_order_acquire);
    result.next_first = n;
    if (n == 0) {
        unsigned expected = i;
        int detached = atomic_compare_exchange_strong_explicit(
            &tail, &expected, 0u, memory_order_acq_rel, memory_order_acquire);
        result.tail_cas_attempted = 1;
        result.tail_cas = (struct cas_log){detached, expected};
        if (!detached && !await_value(next_of(i), memory_order_acquire,
                                     0, 0, &n, &result.next_retry))
            goto done;
    }
    if (n != 0)
        atomic_store_explicit(ready_of(n), 1u, memory_order_release);
    result.payload = atomic_load_explicit(&payload, memory_order_relaxed);
    result.outcome = READ;
    atomic_store_explicit(&lock, 0u, memory_order_release);

done:
    arg->result = result;
    return 0;
}

int main(void)
{
    pthread_t owner_thread, a_thread, b_thread;
    struct waiter_arg a = {.id = A};
    struct waiter_arg b = {.id = B};

    if (pthread_create(&owner_thread, 0, owner, 0) != 0)
        return 1;
    if (pthread_create(&a_thread, 0, waiter, &a) != 0)
        return 1;
    if (pthread_create(&b_thread, 0, waiter, &b) != 0)
        return 1;

    if (pthread_join(owner_thread, 0) != 0)
        return 1;
    if (pthread_join(a_thread, 0) != 0)
        return 1;
    if (pthread_join(b_thread, 0) != 0)
        return 1;

    assert(a.result.outcome != READ || a.result.payload == 1u);
    assert(b.result.outcome != READ || b.result.payload == 1u);
    return 0;
}
