#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
_Static_assert(WMV_BOUND == 3, "contract requires three attempts per slot");

enum {
    ACTIVE = 1, ATTACHED_0 = 2, ATTACHED_1 = 3,
    CUTOFF = -1, UNVISITED = -2, ZERO_SEEN = 0, ATTACHED = 1,
    WHOLE_BATCH = 7
};

struct ReaderLog {
    int exchange_value;
    uint64_t sub_old;
    unsigned returned;
};

struct RetireLog {
    int scan0;
    int scan1;
    uint64_t add_old;
    unsigned returned;
};

static _Atomic int slot0 = ACTIVE;
static _Atomic int slot1 = ACTIVE;
static _Atomic uint64_t refs = UINT64_C(0);
static struct ReaderLog log0, log1;
static struct RetireLog retired = {UNVISITED, UNVISITED, 0, 0};

extern int __VERIFIER_nondet_int(void);

static void leave(_Atomic int *slot, int attachment, struct ReaderLog *log) {
    int previous = atomic_exchange_explicit(slot, 0, memory_order_seq_cst);
    log->exchange_value = previous;
    if (previous == attachment) {
        uint64_t old = atomic_fetch_sub_explicit(&refs, UINT64_C(1), memory_order_acq_rel);
        log->sub_old = old;
        if (old == UINT64_C(1))
            log->returned = WHOLE_BATCH;
    }
}

static void *reader0(void *unused) {
    leave(&slot0, ATTACHED_0, &log0);
    return 0;
}

static void *reader1(void *unused) {
    leave(&slot1, ATTACHED_1, &log1);
    return 0;
}

static int scan(_Atomic int *slot, int attachment) {
    int previous = atomic_load_explicit(slot, memory_order_acquire);
    for (int attempts_left = WMV_BOUND; ; --attempts_left) {
        if (previous == 0)
            return ZERO_SEEN;
        if (__VERIFIER_nondet_int()) {
            // A failed weak CAS is an acquire read, including when values match.
            previous = atomic_load_explicit(slot, memory_order_acquire);
        } else if (atomic_compare_exchange_strong_explicit(
                       slot, &previous, attachment, memory_order_acq_rel,
                       memory_order_acquire)) {
            return ATTACHED;
        }
        if (attempts_left == 1)
            return CUTOFF;
    }
}

static void *reclaimer(void *unused) {
    int scan0 = scan(&slot0, ATTACHED_0);
    retired.scan0 = scan0;
    if (scan0 == CUTOFF)
        return 0;
    int scan1 = scan(&slot1, ATTACHED_1);
    retired.scan1 = scan1;
    if (scan1 == CUTOFF)
        return 0;
    uint64_t added = (uint64_t)(scan0 + scan1);
    uint64_t old = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    retired.add_old = old;
    if (old == UINT64_C(0) - added)
        retired.returned = WHOLE_BATCH;
    return 0;
}

// Positions in refs modification order after initialization in normal runs.
static uint64_t sub_position(uint64_t old, uint64_t added) {
    if (old == UINT64_C(0) || old == UINT64_MAX)
        return UINT64_C(0) - old;
    return added - old + UINT64_C(1);
}

static int reaches_refs_op(int scan_result, int did_sub, uint64_t sub_old,
                           uint64_t added, uint64_t add_position,
                           uint64_t destination) {
    if (did_sub)
        return sub_position(sub_old, added) <= destination;
    return scan_result == ZERO_SEEN && add_position <= destination;
}

int main(void) {
    pthread_t left, right, reclaim;
    pthread_create(&left, 0, reader0, 0);
    pthread_create(&right, 0, reader1, 0);
    pthread_create(&reclaim, 0, reclaimer, 0);
    pthread_join(left, 0);
    pthread_join(right, 0);
    pthread_join(reclaim, 0);

    unsigned left_return = log0.returned;
    unsigned right_return = log1.returned;
    unsigned reclaim_return = retired.returned;
    unsigned total = (left_return != 0) + (right_return != 0) + (reclaim_return != 0);
    assert(total <= 1);
    if (retired.scan0 == CUTOFF || retired.scan1 == CUTOFF) {
        // With no add, no decrement can read 1, and no RETURN is possible.
        // A RETURN here would contradict the cutoff-path proof.
        assert(total == 0);
        return 0;
    }

    int left_sub = log0.exchange_value == ATTACHED_0;
    int right_sub = log1.exchange_value == ATTACHED_1;
    uint64_t added = (uint64_t)(retired.scan0 + retired.scan1);
    uint64_t add_position = UINT64_C(0) - retired.add_old;

    if (left_return) {
        uint64_t destination = sub_position(log0.sub_old, added);
        assert(reaches_refs_op(retired.scan1, right_sub, log1.sub_old,
                               added, add_position, destination));
    }
    if (right_return) {
        uint64_t destination = sub_position(log1.sub_old, added);
        assert(reaches_refs_op(retired.scan0, left_sub, log0.sub_old,
                               added, add_position, destination));
    }
    if (reclaim_return) {
        assert(reaches_refs_op(retired.scan0, left_sub, log0.sub_old,
                               added, add_position, add_position));
        assert(reaches_refs_op(retired.scan1, right_sub, log1.sub_old,
                               added, add_position, add_position));
    }

    assert(total == 1);
    assert((left_return | right_return | reclaim_return) == WHOLE_BATCH);
    assert(atomic_load_explicit(&refs, memory_order_relaxed) == UINT64_C(0));
    return 0;
}
