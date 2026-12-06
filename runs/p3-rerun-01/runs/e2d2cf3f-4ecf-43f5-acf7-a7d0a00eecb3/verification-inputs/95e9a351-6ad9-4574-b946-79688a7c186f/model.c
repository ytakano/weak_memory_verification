#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>

enum { ATTEMPT_LIMIT = 3 };
#ifndef CHECK
#define CHECK 2
#endif

enum { ACTIVE = 1, TOKEN_X = 1, TOKEN_Y = 2, TOKEN_Z = 4 };
enum { BATCH = TOKEN_X | TOKEN_Y | TOKEN_Z };
enum scan_result { UNVISITED, OBSERVED_ZERO, ATTACHED, CUTOFF };

static atomic_uint slots[2] = {ACTIVE, ACTIVE};
static _Atomic uint64_t refs = 0;

struct reader_log {
    unsigned exchanged;
    uint64_t decrement_old;
    unsigned returned;
};

struct retire_log {
    enum scan_result result[2];
    unsigned attempts[2];
    unsigned last_observed[2];
    uint64_t adjust_old;
    unsigned returned;
};

/* Each log has one worker owner. Only the joined main thread reads it. */
static struct reader_log readers[2];
static struct retire_log retirement;

static unsigned attachment(unsigned index)
{
    return 2 + index;
}

static void leave(unsigned index)
{
    unsigned previous = atomic_exchange_explicit(&slots[index], 0,
                                                  memory_order_seq_cst);
    readers[index].exchanged = previous;
    if (previous == attachment(index)) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, UINT64_C(1),
                                                 memory_order_acq_rel);
        readers[index].decrement_old = old;
        if (old == UINT64_C(1))
            readers[index].returned = BATCH;
    }
}

static void *leave_left(void *unused)
{
    leave(0);
    return 0;
}

static void *leave_right(void *unused)
{
    leave(1);
    return 0;
}

static enum scan_result scan_slot(unsigned index)
{
    unsigned expected = atomic_load_explicit(&slots[index], memory_order_acquire);
    for (unsigned attempts = 0; attempts < ATTEMPT_LIMIT; ++attempts) {
        if (expected == 0)
            return OBSERVED_ZERO;
        retirement.attempts[index] = attempts + 1;
        if (atomic_compare_exchange_weak_explicit(&slots[index], &expected,
                attachment(index), memory_order_acq_rel, memory_order_acquire))
            return ATTACHED;
    }
    retirement.last_observed[index] = expected;
    return CUTOFF;
}

static void *retire(void *unused)
{
    enum scan_result first = scan_slot(0);
    retirement.result[0] = first;
    if (first == CUTOFF)
        return 0;
    enum scan_result second = scan_slot(1);
    retirement.result[1] = second;
    if (second == CUTOFF)
        return 0;

    unsigned count = (first == ATTACHED) + (second == ATTACHED);
    uint64_t added = count == 0 ? 0 : count - 1;
    uint64_t old = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    retirement.adjust_old = old;
    if (old == UINT64_C(0) - added)
        retirement.returned = BATCH;
    return 0;
}


static void audit(void)
{
    unsigned returns = (retirement.returned != 0)
                     + (readers[0].returned != 0)
                     + (readers[1].returned != 0);
    bool cutoff = retirement.result[0] == CUTOFF || retirement.result[1] == CUTOFF;

#if CHECK == 0 || CHECK == 4
    assert(returns <= 1);
    assert(retirement.returned == 0 || retirement.returned == BATCH);
    assert(readers[0].returned == 0 || readers[0].returned == BATCH);
    assert(readers[1].returned == 0 || readers[1].returned == BATCH);
#endif

#if CHECK == 5
    assert(!(retirement.result[0] == ATTACHED && retirement.result[1] == ATTACHED
             && retirement.attempts[0] == ATTEMPT_LIMIT
             && retirement.attempts[1] == ATTEMPT_LIMIT));
#elif CHECK == 6
    assert(!(retirement.result[0] == ATTACHED && retirement.result[1] == CUTOFF
             && retirement.attempts[1] == ATTEMPT_LIMIT
             && retirement.last_observed[1] == 0));
#elif CHECK == 7
    assert(!(retirement.result[0] == CUTOFF
             && retirement.attempts[0] == ATTEMPT_LIMIT
             && retirement.last_observed[0] == 0
             && retirement.result[1] == UNVISITED && retirement.attempts[1] == 0));
#endif

    if (cutoff) {
#if CHECK == 0 || CHECK == 1 || CHECK == 4
        /* With no adjust, neither of the at most two decrements returns. */
        assert(returns == 0);
#endif
        return;
    }

#if CHECK == 0 || CHECK == 1
    unsigned count = (retirement.result[0] == ATTACHED)
                   + (retirement.result[1] == ATTACHED);
    uint64_t added = count == 0 ? 0 : count - 1;
    uint64_t before = UINT64_C(0) - retirement.adjust_old;
    assert(before <= count);
    assert((retirement.result[0] == ATTACHED)
           == (readers[0].exchanged == attachment(0)));
    assert((retirement.result[1] == ATTACHED)
           == (readers[1].exchanged == attachment(1)));

    /* Zero observations carry their exchanges through adjust. Attached
       exchanges reach the trigger through decrements in the refs RMW chain.
       The adjust covers 'before' decrements. A decrement returning old==1
       is after adjust and covers exactly 'added' decrements in total. */
    if (retirement.returned != 0)
        assert(before == count);
    if (readers[0].returned != 0 || readers[1].returned != 0)
        assert(added == count);
#endif
#if CHECK == 0 || CHECK == 2
    assert(returns == 1);
#endif
#if CHECK == 0 || CHECK == 3
    assert(atomic_load_explicit(&refs, memory_order_relaxed) == UINT64_C(0));
#endif
}

int main(void)
{
    pthread_t left, right, reclaim;
    pthread_create(&left, 0, leave_left, 0);
    pthread_create(&right, 0, leave_right, 0);
    pthread_create(&reclaim, 0, retire, 0);
    pthread_join(left, 0);
    pthread_join(right, 0);
    pthread_join(reclaim, 0);
    audit();
    return 0;
}
