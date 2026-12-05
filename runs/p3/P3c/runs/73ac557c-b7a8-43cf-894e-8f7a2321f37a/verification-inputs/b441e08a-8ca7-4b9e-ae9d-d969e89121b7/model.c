#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the verification operation
#endif
_Static_assert(WMV_BOUND == 3, "case.md allows three CAS attempts per slot");

extern int __VERIFIER_nondet_int(void);

enum { ACTIVE = 1, ATTACH0 = 2, ATTACH1 = 3, ALL_TOKENS = 7 };
static _Atomic uint64_t slots[2] = { ACTIVE, ACTIVE };
static _Atomic uint64_t refs = 0;
static int return_mask[3];
static int attachments;
static int cutoff;

static void leave(unsigned i, uint64_t attachment)
{
    uint64_t prev = atomic_exchange_explicit(&slots[i], 0, memory_order_seq_cst);
    if (prev == attachment &&
        atomic_fetch_sub_explicit(&refs, UINT64_C(1), memory_order_acq_rel) == 1) {
        return_mask[i] = ALL_TOKENS;
    }
}

static void *reader0(void *unused)
{
    leave(0, ATTACH0);
    return 0;
}

static void *reader1(void *unused)
{
    leave(1, ATTACH1);
    return 0;
}

static int attach_slot(_Atomic uint64_t *slot, uint64_t attachment)
{
    uint64_t prev = atomic_load_explicit(slot, memory_order_acquire);
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        if (prev == 0) {
            return 0;
        }
        if (__VERIFIER_nondet_int() != 0) {
            /* A failed weak CAS is one acquire read, even on a value match. */
            prev = atomic_load_explicit(slot, memory_order_acquire);
        } else if (atomic_compare_exchange_strong_explicit(
                       slot, &prev, attachment, memory_order_acq_rel,
                       memory_order_acquire)) {
            return 1;
        }
    }
    return -1;
}

static void *reclaimer(void *unused)
{
    int first = attach_slot(&slots[0], ATTACH0);
    if (first < 0) {
        cutoff = 1;
        return 0;
    }
    int second = attach_slot(&slots[1], ATTACH1);
    if (second < 0) {
        attachments = first;
        cutoff = 1;
        return 0;
    }
    int count = first + second;
    attachments = count;
    uint64_t added = count > 1 ? (uint64_t)(count - 1) : UINT64_C(0);
    if (atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel) ==
        UINT64_C(0) - added) {
        return_mask[2] = ALL_TOKENS;
    }
    return 0;
}

int main(void)
{
    pthread_t t0, t1, tr;
    pthread_create(&t0, 0, reader0, 0);
    pthread_create(&t1, 0, reader1, 0);
    pthread_create(&tr, 0, reclaimer, 0);
    pthread_join(t0, 0);
    pthread_join(t1, 0);
    pthread_join(tr, 0);

    int returns = (return_mask[0] != 0) + (return_mask[1] != 0) +
                  (return_mask[2] != 0);
    assert(returns <= 1);
    /* By the case's rf/co structure, any RETURN with an attachment
       lacks hb from an attached reader. Zero attachments is safe. */
    assert(attachments == 0 || returns == 0);
    if (!cutoff) {
        assert(returns == 1);
        assert(atomic_load_explicit(&refs, memory_order_relaxed) == 0);
        assert((return_mask[0] | return_mask[1] | return_mask[2]) == ALL_TOKENS);
    }
    return 0;
}
