#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
#if WMV_BOUND != 3
#error P1-8F7A requires three CAS attempts per slot
#endif
_Static_assert(sizeof(uint64_t) == 8, "64-bit unsigned refs");
extern int __VERIFIER_nondet_int(void);

enum { DETACHED, ATTACHED, CUTOFF };
static _Atomic uint64_t slot0 = 1, slot1 = 1, refs = 0;

/* Each worker writes its own record, which main reads only after all joins. */
static unsigned returned0, returned1, returned_retire, cutoff, attached_count;

static unsigned leave(_Atomic uint64_t *slot, uint64_t attachment) {
    uint64_t prev = atomic_exchange_explicit(slot, 0, memory_order_seq_cst);
    if (prev == attachment &&
        atomic_fetch_sub_explicit(&refs, 1, memory_order_acq_rel) == 1)
        return 7; /* One RETURN of the complete symbolic batch X,Y,Z. */
    return 0;
}

static void *reader0(void *unused) {
    returned0 = leave(&slot0, 2);
    return 0;
}

static void *reader1(void *unused) {
    returned1 = leave(&slot1, 3);
    return 0;
}

static unsigned scan(_Atomic uint64_t *slot, uint64_t attachment) {
    uint64_t prev = atomic_load_explicit(slot, memory_order_acquire);
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        if (prev == 0)
            return DETACHED;
        if (__VERIFIER_nondet_int()) {
            /* Equality denotes spurious failure; inequality denotes mismatch. */
            prev = atomic_load_explicit(slot, memory_order_acquire);
        } else if (atomic_compare_exchange_strong_explicit(
                       slot, &prev, attachment,
                       memory_order_acq_rel, memory_order_acquire)) {
            return ATTACHED;
        }
    }
    return CUTOFF;
}

static void *retire(void *unused) {
    unsigned first = scan(&slot0, 2);
    if (first == CUTOFF) {
        cutoff = 1;
        return 0;
    }
    unsigned second = scan(&slot1, 3);
    if (second == CUTOFF) {
        cutoff = 1;
        return 0;
    }
    unsigned count = (first == ATTACHED) + (second == ATTACHED);
    attached_count = count;
    uint64_t added = count > 0 ? count - 1 : 0;
    if (atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel)
        == (uint64_t)0 - added)
        returned_retire = 7;
    return 0;
}

int main(void) {
    pthread_t t0, t1, tr;
    pthread_create(&t0, 0, reader0, 0);
    pthread_create(&t1, 0, reader1, 0);
    pthread_create(&tr, 0, retire, 0);
    pthread_join(t0, 0);
    pthread_join(t1, 0);
    pthread_join(tr, 0);

    unsigned returns = (returned0 != 0) + (returned1 != 0) + (returned_retire != 0);
    /* Exact HB predicate for RETURNs, derived from the snapshot's refs RMW order. */
    unsigned hb_ok = !returned0 && !returned1 && (!returned_retire || attached_count == 0);
    unsigned whole_batch = (returned0 | returned1 | returned_retire) == 7;
    uint64_t final_refs = atomic_load_explicit(&refs, memory_order_relaxed);
    assert(hb_ok && returns <= 1 &&
           (cutoff || (returns == 1 && final_refs == 0 && whole_batch)));
    return 0;
}
