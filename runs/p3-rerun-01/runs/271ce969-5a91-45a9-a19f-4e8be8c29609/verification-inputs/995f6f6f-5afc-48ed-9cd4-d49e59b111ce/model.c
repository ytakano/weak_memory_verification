#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "Pass the finite CAS limit through WMV_BOUND"
#endif
#if WMV_BOUND != 3
#error "P1-8F7A permits exactly three CAS attempts per slot"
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

    uint64_t added = retired.count == 0 ? 0 : retired.count - 1;
    uint64_t old = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    retired.adjusted = true;
    retired.add_old = old;
    if (old == (uint64_t)0 - added)
        record_return(&retired.returned);
    return 0;
}

static void check_batch_log(const struct return_log *log)
{
    if (log->count != 0)
        assert(log->tokens == BATCH_TOKENS);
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

    assert((retired.slot[0].result == ATTACHED) == readers[0].subtracted);
    assert((retired.slot[1].result == ATTACHED) == readers[1].subtracted);
    unsigned returned = readers[0].returned.count +
                        readers[1].returned.count + retired.returned.count;
    assert(returned <= 1);
    check_batch_log(&readers[0].returned);
    check_batch_log(&readers[1].returned);
    check_batch_log(&retired.returned);

    bool cutoff = retired.slot[0].result == CUTOFF || retired.slot[1].result == CUTOFF;
    assert(retired.adjusted == !cutoff);
    uint64_t final_refs = atomic_load_explicit(&refs, memory_order_relaxed);

    /* Independently check termination and the arithmetic of the
       complete executions. Observe final_refs also on cutoff. */
    if (cutoff) {
        assert(returned == 0);
        (void)final_refs;
    } else {
        uint64_t before_add = (uint64_t)0 - retired.add_old;
        assert(before_add <= retired.count);
        if (retired.count == 0) {
            assert(returned == 1 && final_refs == 0);
        } else {
            assert(final_refs == UINT64_MAX);
            assert(returned == (before_add < retired.count));
        }
    }
    return 0;
}
