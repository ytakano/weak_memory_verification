#define PROBE 2
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef ATTEMPT_LIMIT
#define ATTEMPT_LIMIT 3
#endif
#ifndef PROBE
#define PROBE 0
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

    uint64_t added = (first == ATTACHED) + (second == ATTACHED);
    uint64_t old = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    retirement.adjust_old = old;
    if (old == UINT64_C(0) - added)
        retirement.returned = BATCH;
    return 0;
}

/* Rank starts at one. Each decrement has a unique old value in this contract. */
static unsigned decrement_rank(uint64_t old, unsigned added, unsigned before)
{
    if (old == 0 || old > added) {
        uint64_t preceding = UINT64_C(0) - old;
        assert(preceding < before);
        return (unsigned)preceding + 1;
    }

    assert(old <= added - before);
    return added - (unsigned)old + 2;
}

static unsigned exchange_carrier_rank(unsigned index, unsigned added,
                                      unsigned before)
{
    bool attached = retirement.result[index] == ATTACHED;
    assert(attached == (readers[index].exchanged == attachment(index)));
    if (attached)
        return decrement_rank(readers[index].decrement_old, added, before);

    /* The acquire observation of zero reads from this reader's SC exchange. */
    assert(retirement.result[index] == OBSERVED_ZERO);
    return before + 1;
}

static void check_return(unsigned tokens, unsigned rank,
                         unsigned left_carrier, unsigned right_carrier)
{
    if (tokens == 0)
        return;

    assert(tokens == BATCH);
    /* The carriers reach the RETURN through the AcqRel refs RMW chain. */
    assert(left_carrier <= rank && right_carrier <= rank);
}

static void audit(void)
{
    unsigned returns = (retirement.returned != 0)
                     + (readers[0].returned != 0)
                     + (readers[1].returned != 0);
    assert(returns <= 1);

    bool cutoff = retirement.result[0] == CUTOFF || retirement.result[1] == CUTOFF;

#if PROBE == 1
    /* Deliberate failure shows a third-attempt success in each scan. */
    assert(!(retirement.result[0] == ATTACHED && retirement.result[1] == ATTACHED
             && retirement.attempts[0] == ATTEMPT_LIMIT
             && retirement.attempts[1] == ATTEMPT_LIMIT));
#elif PROBE == 2
    /* Deliberate failure shows cutoff even when the last failure reads zero. */
    assert(!(retirement.result[0] == ATTACHED && retirement.result[1] == CUTOFF
             && retirement.attempts[1] == ATTEMPT_LIMIT
             && retirement.last_observed[1] == 0));
#endif

    if (cutoff) {
        /* Without an adjust, the at-most-two decrements cannot see old==1. */
        assert(returns == 0);
        return;
    }

    unsigned added = (retirement.result[0] == ATTACHED)
                   + (retirement.result[1] == ATTACHED);
    uint64_t before = UINT64_C(0) - retirement.adjust_old;
    assert(before <= added);

    unsigned adjust_rank = (unsigned)before + 1;
    unsigned left_carrier = exchange_carrier_rank(0, added, (unsigned)before);
    unsigned right_carrier = exchange_carrier_rank(1, added, (unsigned)before);
    assert(left_carrier != right_carrier
           || (left_carrier == adjust_rank && right_carrier == adjust_rank));

    check_return(retirement.returned, adjust_rank, left_carrier, right_carrier);
    check_return(readers[0].returned, left_carrier, left_carrier, right_carrier);
    check_return(readers[1].returned, right_carrier, left_carrier, right_carrier);
    assert(returns == 1);
    assert(atomic_load_explicit(&refs, memory_order_relaxed) == 0);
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
