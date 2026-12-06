#define PROBE_LAST_SUCCESS
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "Pass the finite CAS limit through WMV_BOUND"
#endif
#if WMV_BOUND != 3
#error "P1-5L1X permits exactly three CAS attempts per slot"
#endif

extern int __VERIFIER_nondet_int(void);

enum {
    ACTIVE = 1,
    ATTACHMENT_0 = 2,
    ATTACHMENT_1 = 3,
    TOKEN_X = 1,
    TOKEN_Y = 2,
    TOKEN_Z = 4,
    BATCH_TOKENS = TOKEN_X | TOKEN_Y | TOKEN_Z
};

enum scan_result { UNVISITED, DETACHED, ATTACHED, CUTOFF };

struct return_log {
    unsigned count;
    unsigned tokens;
};

struct reader_log {
    int exchanged;
    bool subtracted;
    uint64_t sub_old;
    struct return_log returned;
};

struct slot_log {
    enum scan_result result;
    unsigned attempts;
    int last_seen;
};

struct retire_log {
    struct slot_log slot[2];
    uint64_t count;
    bool adjusted;
    uint64_t add_old;
    struct return_log returned;
};

static atomic_int slots[2] = { ACTIVE, ACTIVE };
static _Atomic uint64_t refs = 0;
static struct reader_log readers[2];
static struct retire_log retired;

static void record_return(struct return_log *log)
{
    ++log->count;
    log->tokens = BATCH_TOKENS;
}

static void leave(unsigned i, int attachment)
{
    int prev = atomic_exchange_explicit(&slots[i], 0, memory_order_seq_cst);
    readers[i].exchanged = prev;
    if (prev == attachment) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, 1, memory_order_acq_rel);
        readers[i].subtracted = true;
        readers[i].sub_old = old;
        if (old == 1)
            record_return(&readers[i].returned);
    }
}

static void *reader0(void *arg)
{
    leave(0, ATTACHMENT_0);
    return 0;
}

static void *reader1(void *arg)
{
    leave(1, ATTACHMENT_1);
    return 0;
}

/* A failed weak compare-exchange is one acquire read and updates expected. */
static bool weak_cas(atomic_int *slot, int *expected, int attachment)
{
    if (__VERIFIER_nondet_int()) {
        *expected = atomic_load_explicit(slot, memory_order_acquire);
        return false;
    }
    return atomic_compare_exchange_strong_explicit(
        slot, expected, attachment, memory_order_acq_rel, memory_order_acquire);
}

static enum scan_result scan_slot(unsigned i, int attachment)
{
    int prev = atomic_load_explicit(&slots[i], memory_order_acquire);
    for (unsigned attempt = 1; ; ++attempt) {
        if (prev == 0) {
            retired.slot[i].last_seen = prev;
            return DETACHED;
        }
        retired.slot[i].attempts = attempt;
        if (weak_cas(&slots[i], &prev, attachment)) {
            retired.slot[i].last_seen = prev;
            return ATTACHED;
        }
        if (attempt == WMV_BOUND) {
            retired.slot[i].last_seen = prev;
            return CUTOFF;
        }
    }
}

static void *retire(void *arg)
{
    retired.slot[0].result = scan_slot(0, ATTACHMENT_0);
    if (retired.slot[0].result == CUTOFF)
        return 0;
    retired.count += retired.slot[0].result == ATTACHED;

    retired.slot[1].result = scan_slot(1, ATTACHMENT_1);
    if (retired.slot[1].result == CUTOFF)
        return 0;
    retired.count += retired.slot[1].result == ATTACHED;

    uint64_t added = retired.count;
    uint64_t old = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    retired.adjusted = true;
    retired.add_old = old;
    if (old == (uint64_t)0 - added)
        record_return(&retired.returned);
    return 0;
}

/* Zero-based refs modification-order position, omitting initialization. */
static uint64_t subtraction_position(uint64_t old, uint64_t before_add)
{
    if (old > 0 && old <= retired.count - before_add)
        return retired.count - old + 1;

    uint64_t position = (uint64_t)0 - old;
    assert(position < before_add);
    return position;
}

/*
 * After join, certify each pre-RETURN path from original events.
 * DETACHED identifies the unique zero writer and a matching acquire read.
 * ATTACHED identifies a subtraction ordered through AcqRel refs RMWs.
 */
static void check_exchange_before_return(unsigned i, uint64_t before_add,
                                         uint64_t return_position)
{
    if (retired.slot[i].result == DETACHED) {
        assert(retired.slot[i].last_seen == 0);
        assert(before_add <= return_position);
        return;
    }
    assert(retired.slot[i].result == ATTACHED);
    assert(readers[i].subtracted);
    assert(subtraction_position(readers[i].sub_old, before_add) <= return_position);
}

/* A site of -1 refers to the reclaimer, 0 and 1 to the two readers. */
static void check_return(const struct return_log *log, int site)
{
    if (log->count == 0)
        return;
    assert(log->tokens == BATCH_TOKENS);
    assert(retired.adjusted);  /* Without A, even a reader's decrement cannot see 1. */
    uint64_t before_add = (uint64_t)0 - retired.add_old;
    assert(before_add <= retired.count);
    uint64_t return_position = before_add;
    if (site >= 0) {
        assert(readers[site].subtracted && readers[site].sub_old == 1);
        return_position = subtraction_position(readers[site].sub_old, before_add);
    } else {
        assert(before_add == retired.count);
    }
    check_exchange_before_return(0, before_add, return_position);
    check_exchange_before_return(1, before_add, return_position);
}

int main(void)
{
    pthread_t t0, t1, t2;
    pthread_create(&t0, 0, reader0, 0);
    pthread_create(&t1, 0, reader1, 0);
    pthread_create(&t2, 0, retire, 0);
    pthread_join(t0, 0);
    pthread_join(t1, 0);
    pthread_join(t2, 0);

    assert((retired.slot[0].result == ATTACHED) ==
           (readers[0].exchanged == ATTACHMENT_0));
    assert((retired.slot[1].result == ATTACHED) ==
           (readers[1].exchanged == ATTACHMENT_1));

    unsigned returned = readers[0].returned.count +
                        readers[1].returned.count + retired.returned.count;
    assert(returned <= 1);
    check_return(&readers[0].returned, 0);
    check_return(&readers[1].returned, 1);
    check_return(&retired.returned, -1);

    bool cutoff = retired.slot[0].result == CUTOFF ||
                  retired.slot[1].result == CUTOFF;
    assert(retired.adjusted == !cutoff);
    uint64_t final_refs = atomic_load_explicit(&refs, memory_order_relaxed);

#ifdef PROBE_LAST_SUCCESS
    /* Deliberate assertion failure proves the full two-slot maximum reachable. */
    assert(!(retired.slot[0].result == ATTACHED &&
             retired.slot[1].result == ATTACHED &&
             retired.slot[0].attempts == WMV_BOUND &&
             retired.slot[1].attempts == WMV_BOUND));
#endif
#ifdef PROBE_CUTOFF_ZERO
    /* One attachment/decrement survives cutoff even when the last read is zero. */
    assert(!(retired.slot[0].result == ATTACHED &&
             retired.slot[1].result == CUTOFF &&
             retired.slot[1].attempts == WMV_BOUND &&
             retired.slot[1].last_seen == 0 &&
             final_refs == UINT64_MAX));
#endif

    if (cutoff)
        return 0;  /* Final-state obligations are undetermined on CUTOFF. */
    assert(returned == 1);
    assert(final_refs == 0);
    return 0;
}
