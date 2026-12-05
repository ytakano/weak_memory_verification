#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be passed by the verifier
#elif WMV_BOUND < 1 || WMV_BOUND > 3
#error This explicitly expanded harness supports WMV_BOUND from 1 to 3
#endif

enum { NONE = 0, A = 1, B = 2 };
enum attempt { RETRY, ACQUIRED, CUTOFF };
enum outcome { NO_READ = 0, BAD_READ = 1, GOOD_READ = 2, CUT_OFF = 3 };

static atomic_int lock_word = 1;
static atomic_int tail;
static atomic_int next[3];
static atomic_int ready[3];
static atomic_int payload;
static atomic_int outcome_a;
static atomic_int outcome_b;

static int await_nonzero(atomic_int *location)
{
    int observed = atomic_load_explicit(location, memory_order_acquire);
#if WMV_BOUND >= 2
    if (observed == 0)
        observed = atomic_load_explicit(location, memory_order_acquire);
#endif
#if WMV_BOUND >= 3
    if (observed == 0)
        observed = atomic_load_explicit(location, memory_order_acquire);
#endif
    return observed;
}

static int await_unlocked(void)
{
    int observed = atomic_load_explicit(&lock_word, memory_order_relaxed);
#if WMV_BOUND >= 2
    if (observed != 0)
        observed = atomic_load_explicit(&lock_word, memory_order_relaxed);
#endif
#if WMV_BOUND >= 3
    if (observed != 0)
        observed = atomic_load_explicit(&lock_word, memory_order_relaxed);
#endif
    return observed == 0;
}

static enum attempt try_lock(void)
{
    if (!await_unlocked())
        return CUTOFF;
    int expected = 0;
    return atomic_compare_exchange_strong_explicit(
        &lock_word, &expected, 1, memory_order_relaxed, memory_order_relaxed)
        ? ACQUIRED : RETRY;
}

static enum attempt acquire_lock(void)
{
    enum attempt result = try_lock();
#if WMV_BOUND >= 2
    if (result == RETRY)
        result = try_lock();
#endif
#if WMV_BOUND >= 3
    if (result == RETRY)
        result = try_lock();
#endif
    return result == ACQUIRED ? ACQUIRED : CUTOFF;
}

static enum outcome waiter(int id)
{
    int prev = atomic_exchange_explicit(&tail, id, memory_order_acq_rel);
    if (prev != NONE) {
        atomic_store_explicit(&next[prev], id, memory_order_release);
        if (await_nonzero(&ready[id]) == 0)
            return CUT_OFF;
    }
    if (acquire_lock() == CUTOFF)
        return CUT_OFF;

    int successor = atomic_load_explicit(&next[id], memory_order_acquire);
    if (successor == NONE) {
        int expected = id;
        if (!atomic_compare_exchange_strong_explicit(
                &tail, &expected, NONE, memory_order_acq_rel, memory_order_acquire)) {
            successor = await_nonzero(&next[id]);
            if (successor == NONE)
                return CUT_OFF;
        }
    }
    if (successor != NONE)
        atomic_store_explicit(&ready[successor], 1, memory_order_release);

    int observed = atomic_load_explicit(&payload, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return observed == 1 ? GOOD_READ : BAD_READ;
}

static void *run_owner(void *unused)
{
    (void)unused;
    atomic_store_explicit(&payload, 1, memory_order_relaxed);
    atomic_store_explicit(&lock_word, 0, memory_order_release);
    return 0;
}

static void *run_a(void *unused)
{
    (void)unused;
    enum outcome result = waiter(A);
    atomic_store_explicit(&outcome_a, result, memory_order_relaxed);
    return 0;
}

static void *run_b(void *unused)
{
    (void)unused;
    enum outcome result = waiter(B);
    atomic_store_explicit(&outcome_b, result, memory_order_relaxed);
    return 0;
}

int main(void)
{
    pthread_t owner_thread, a_thread, b_thread;
    pthread_create(&owner_thread, 0, run_owner, 0);
    pthread_create(&a_thread, 0, run_a, 0);
    pthread_create(&b_thread, 0, run_b, 0);

    pthread_join(owner_thread, 0);
    pthread_join(a_thread, 0);
    pthread_join(b_thread, 0);
    int observed_a = atomic_load_explicit(&outcome_a, memory_order_relaxed);
    int observed_b = atomic_load_explicit(&outcome_b, memory_order_relaxed);
    assert(observed_a != BAD_READ && observed_b != BAD_READ);
    return 0;
}
