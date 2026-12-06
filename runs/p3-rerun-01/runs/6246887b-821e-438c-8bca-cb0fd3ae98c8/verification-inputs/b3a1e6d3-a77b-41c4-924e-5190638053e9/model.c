#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
_Static_assert(WMV_BOUND > 0, "positive verifier bound");

enum { PUSH_TRIES = 3, MOVE_TRIES = 3 };
_Static_assert(WMV_BOUND >= 4, "three attempts plus loop exit");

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
    for (unsigned attempt = 0; attempt < PUSH_TRIES; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        next_id[id] = id_of(old);
        uint64_t replacement = pack(id, tag_of(old) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, replacement, memory_order_seq_cst, memory_order_seq_cst)) {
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
    if (tag_of(atomic_load_explicit(&top, memory_order_seq_cst)) == 0) {
        return 0;
    }
    for (unsigned attempt = 0; attempt < MOVE_TRIES; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t id = id_of(old);
        unsigned tag = tag_of(old);
        if (id == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, UINT64_C(0), memory_order_seq_cst, memory_order_seq_cst)) {
            local_head = id;
            local_len = tag;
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

static void walk(uint64_t head, struct observation *out) {
    unsigned ones = 0, twos = 0, length = 0;
    uint64_t id = head;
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
    out->ones = ones;
    out->twos = twos;
    out->length = length;
    out->terminated = id == 0;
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
    struct observation remote, local;
    walk(id_of(remote_top), &remote);
    walk(local_head, &local);
    assert(remote.terminated && local.terminated &&
           remote.ones + local.ones == 1 && remote.twos + local.twos == 1);
    assert(remote.length == tag_of(remote_top));
    assert(local.length == local_len);
    return 0;
}
