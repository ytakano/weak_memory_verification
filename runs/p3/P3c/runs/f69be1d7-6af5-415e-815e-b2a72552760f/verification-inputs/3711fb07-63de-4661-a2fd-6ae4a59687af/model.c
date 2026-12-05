#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 3
#error "P1-2G5Y requires WMV_BOUND=3"
#endif

#define ID_MASK ((UINT64_C(1) << 48) - UINT64_C(1))
static _Atomic(uint64_t) top = 0;
static uint64_t next_id[3];
static uint64_t local_head, local_len;
static int cutoff_one, cutoff_two, cutoff_owner;

static uint64_t pack(uint64_t id, uint64_t tag) {
    return (tag << 48) | id;
}

static int push(uint64_t id) {
    for (int attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        next_id[id] = old & ID_MASK;
        uint64_t desired = pack(id, (old >> 48) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, desired, memory_order_seq_cst, memory_order_seq_cst)) {
            return 0;
        }
    }
    return 1;
}

static void *producer_one(void *unused) {
    cutoff_one = push(1);
    return 0;
}

static void *producer_two(void *unused) {
    cutoff_two = push(2);
    return 0;
}

static void *owner(void *unused) {
    if ((atomic_load_explicit(&top, memory_order_seq_cst) >> 48) == 0) {
        return 0;
    }
    for (int attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t id = old & ID_MASK;
        uint64_t tag = old >> 48;
        if (id == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, UINT64_C(0), memory_order_seq_cst, memory_order_seq_cst)) {
            local_head = id;
            local_len = tag + (id != 0);
            return 0;
        }
    }
    cutoff_owner = 1;
    return 0;
}

static int scan(uint64_t id, unsigned *seen, unsigned *length) {
    *length = 0;
    for (unsigned step = 0; step < 2 && id != 0; ++step) {
        if (id > 2) {
            return 0;
        }
        unsigned bit = 1u << (unsigned)id;
        if ((*seen & bit) != 0) {
            return 0;
        }
        *seen |= bit;
        ++*length;
        id = next_id[id];
    }
    return id == 0;
}

int main(void) {
    pthread_t one, two, span;
    pthread_create(&one, 0, producer_one, 0);
    pthread_create(&two, 0, producer_two, 0);
    pthread_create(&span, 0, owner, 0);
    pthread_join(one, 0);
    pthread_join(two, 0);
    pthread_join(span, 0);

    if (cutoff_one || cutoff_two || cutoff_owner) {
        return 0;
    }

    uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
    unsigned seen = 0;
    unsigned remote_length, local_length;
    assert(scan(remote & ID_MASK, &seen, &remote_length));
    assert(scan(local_head, &seen, &local_length));
    assert(seen == ((1u << 1) | (1u << 2)));
    assert(remote_length == (remote >> 48));
    assert(local_length == local_len);
    return 0;
}
