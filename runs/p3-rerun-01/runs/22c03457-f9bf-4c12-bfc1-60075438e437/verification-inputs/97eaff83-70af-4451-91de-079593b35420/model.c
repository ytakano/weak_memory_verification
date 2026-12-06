#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
_Static_assert(WMV_BOUND > 0, "positive verifier bound");
extern void __VERIFIER_loop_bound(int);

#ifndef PUSH_TRIES
#define PUSH_TRIES 3
#endif
#ifndef MOVE_TRIES
#define MOVE_TRIES 3
#endif
#ifndef PUSH_LOAD_ORDER
#define PUSH_LOAD_ORDER memory_order_seq_cst
#endif
#ifndef PUSH_SUCCESS_ORDER
#define PUSH_SUCCESS_ORDER memory_order_seq_cst
#endif
#ifndef PUSH_FAILURE_ORDER
#define PUSH_FAILURE_ORDER memory_order_seq_cst
#endif
#ifndef MOVE_GATE_ORDER
#define MOVE_GATE_ORDER memory_order_seq_cst
#endif
#ifndef MOVE_LOAD_ORDER
#define MOVE_LOAD_ORDER memory_order_seq_cst
#endif
#ifndef MOVE_SUCCESS_ORDER
#define MOVE_SUCCESS_ORDER memory_order_seq_cst
#endif
#ifndef MOVE_FAILURE_ORDER
#define MOVE_FAILURE_ORDER memory_order_seq_cst
#endif
#ifndef LOCAL_NONEMPTY_BONUS
#define LOCAL_NONEMPTY_BONUS 1
#endif
#ifndef CHECK_LAYOUT
#define CHECK_LAYOUT 1
#endif
#ifndef CHECK_REMOTE_LENGTH
#define CHECK_REMOTE_LENGTH 1
#endif
#ifndef CHECK_LOCAL_LENGTH
#define CHECK_LOCAL_LENGTH 1
#endif
_Static_assert(PUSH_TRIES > 0 && MOVE_TRIES > 0, "positive contract limits");

enum { ID_BITS = 48, NODE_LIMIT = 2 };
#define ID_MASK ((UINT64_C(1) << ID_BITS) - UINT64_C(1))

static _Atomic(uint64_t) top;
static uint64_t next_id[3];
static bool push_cutoff[3], move_cutoff;
static uint64_t local_head;
static unsigned local_len;

static uint64_t id_of(uint64_t word) {
    return word & ID_MASK;
}

static unsigned tag_of(uint64_t word) {
    return (unsigned)(word >> ID_BITS);
}

static uint64_t pack(uint64_t id, unsigned tag) {
    return ((uint64_t)tag << ID_BITS) | id;
}

static bool push(unsigned id) {
    __VERIFIER_loop_bound(WMV_BOUND);
    for (unsigned attempt = 0; attempt < PUSH_TRIES; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, PUSH_LOAD_ORDER);
        next_id[id] = id_of(old);
        uint64_t replacement = pack(id, tag_of(old) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, replacement, PUSH_SUCCESS_ORDER, PUSH_FAILURE_ORDER)) {
            return false;
        }
    }
    return true;
}

static void *produce1(void *unused) {
    push_cutoff[1] = push(1);
    return 0;
}

static void *produce2(void *unused) {
    push_cutoff[2] = push(2);
    return 0;
}

static void *move_to_local(void *unused) {
    if (tag_of(atomic_load_explicit(&top, MOVE_GATE_ORDER)) == 0) {
        return 0;
    }
    __VERIFIER_loop_bound(WMV_BOUND);
    for (unsigned attempt = 0; attempt < MOVE_TRIES; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, MOVE_LOAD_ORDER);
        uint64_t id = id_of(old);
        if (id == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, UINT64_C(0), MOVE_SUCCESS_ORDER, MOVE_FAILURE_ORDER)) {
            local_head = id;
            local_len = tag_of(old) + (id != 0 ? LOCAL_NONEMPTY_BONUS : 0);
            return 0;
        }
    }
    move_cutoff = true;
    return 0;
}

struct observation {
    unsigned ones, twos, length;
    bool terminated;
};

static struct observation walk(uint64_t head) {
    unsigned ones = 0, twos = 0, length = 0;
    uint64_t id = head;
    __VERIFIER_loop_bound(WMV_BOUND);
    for (unsigned step = 0; step < NODE_LIMIT && id != 0; ++step) {
        if (id == 1) {
            ++ones;
            id = next_id[1];
        } else if (id == 2) {
            ++twos;
            id = next_id[2];
        } else {
            break;
        }
        ++length;
    }
    return (struct observation){ones, twos, length, id == 0};
}

int main(void) {
    pthread_t producer1, producer2, owner;
    pthread_create(&producer1, 0, produce1, 0);
    pthread_create(&producer2, 0, produce2, 0);
    pthread_create(&owner, 0, move_to_local, 0);
    pthread_join(producer1, 0);
    pthread_join(producer2, 0);
    pthread_join(owner, 0);

    if (push_cutoff[1] || push_cutoff[2] || move_cutoff) {
        return 0;
    }

    uint64_t remote_top = atomic_load_explicit(&top, memory_order_seq_cst);
    struct observation remote = walk(id_of(remote_top));
    struct observation local = walk(local_head);
#if CHECK_LAYOUT
    assert(remote.terminated && local.terminated &&
           remote.ones + local.ones == 1 && remote.twos + local.twos == 1);
#endif
#if CHECK_REMOTE_LENGTH
    assert(remote.length == tag_of(remote_top));
#endif
#if CHECK_LOCAL_LENGTH
    assert(local.length == local_len);
#endif
    return 0;
}
