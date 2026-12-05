#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#if !defined(WMV_BOUND) || WMV_BOUND < 1
#error WMV_BOUND must be a positive retry bound
#endif

#ifndef PUSH_LOAD_ORDER
#define PUSH_LOAD_ORDER memory_order_seq_cst
#endif
#ifndef PUSH_CAS_SUCCESS
#define PUSH_CAS_SUCCESS memory_order_seq_cst
#endif
#ifndef PUSH_CAS_FAILURE
#define PUSH_CAS_FAILURE memory_order_seq_cst
#endif
#ifndef MOVE_GATE_ORDER
#define MOVE_GATE_ORDER memory_order_seq_cst
#endif
#ifndef MOVE_LOAD_ORDER
#define MOVE_LOAD_ORDER memory_order_seq_cst
#endif
#ifndef MOVE_CAS_SUCCESS
#define MOVE_CAS_SUCCESS memory_order_seq_cst
#endif
#ifndef MOVE_CAS_FAILURE
#define MOVE_CAS_FAILURE memory_order_seq_cst
#endif
#ifndef OWNER_LENGTH_BIAS
#define OWNER_LENGTH_BIAS 1u
#endif

#define ID_MASK UINT64_C(0x0000ffffffffffff)

static _Atomic uint64_t top = 0;
// Volatile retains each snapshot access in the LLVM input without adding atomicity.
static volatile uint64_t next1 = 0;
static volatile uint64_t next2 = 0;
static unsigned cutoff1, cutoff2, cutoff_move;
static uint64_t local_head, local_len;

static uint64_t id_of(uint64_t word) {
    return word & ID_MASK;
}

static uint64_t tag_of(uint64_t word) {
    return word >> 48;
}

static uint64_t pack(uint64_t id, uint64_t tag) {
    return (tag << 48) | id;
}

static unsigned push(uint64_t id, volatile uint64_t *link) {
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, PUSH_LOAD_ORDER);
        *link = id_of(old);
        uint64_t desired = pack(id, tag_of(old) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, desired, PUSH_CAS_SUCCESS, PUSH_CAS_FAILURE)) {
            return 0;
        }
    }
    return 1;
}

static void *producer1(void *unused) {
    cutoff1 = push(1, &next1);
    return 0;
}

static void *producer2(void *unused) {
    cutoff2 = push(2, &next2);
    return 0;
}

static void *owner(void *unused) {
    if (tag_of(atomic_load_explicit(&top, MOVE_GATE_ORDER)) == 0) {
        return 0;
    }

    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, MOVE_LOAD_ORDER);
        uint64_t head = id_of(old);
        if (head == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, pack(0, 0), MOVE_CAS_SUCCESS, MOVE_CAS_FAILURE)) {
            local_head = head;
            local_len = tag_of(old) + (head != 0 ? OWNER_LENGTH_BIAS : 0u);
            return 0;
        }
    }
    cutoff_move = 1;
    return 0;
}

static uint64_t visit(uint64_t id, unsigned *seen, unsigned *length) {
    if (id == 1 && !(*seen & 1u)) {
        *seen |= 1u;
        ++*length;
        return next1;
    }
    if (id == 2 && !(*seen & 2u)) {
        *seen |= 2u;
        ++*length;
        return next2;
    }
    return UINT64_MAX;
}

static unsigned valid_list(uint64_t head, uint64_t expected, unsigned *seen) {
    unsigned length = 0;
    if (head != 0) {
        head = visit(head, seen, &length);
    }
    if (head != 0) {
        head = visit(head, seen, &length);
    }
    return head == 0 && length == expected;
}

int main(void) {
    pthread_t first, second, mover;
    pthread_create(&first, 0, producer1, 0);
    pthread_create(&second, 0, producer2, 0);
    pthread_create(&mover, 0, owner, 0);
    pthread_join(first, 0);
    pthread_join(second, 0);
    pthread_join(mover, 0);

    if (!(cutoff1 || cutoff2 || cutoff_move)) {
        uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
        unsigned seen = 0;
        unsigned remote_ok = valid_list(id_of(remote), tag_of(remote), &seen);
        unsigned local_ok = valid_list(local_head, local_len, &seen);
        assert(remote_ok && local_ok && seen == 3u);
    }
    return 0;
}
