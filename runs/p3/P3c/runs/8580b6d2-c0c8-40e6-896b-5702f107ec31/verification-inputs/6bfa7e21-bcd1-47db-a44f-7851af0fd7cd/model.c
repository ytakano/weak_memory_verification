#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>
#include <pthread.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must specify the per-operation attempt limit"
#endif
_Static_assert(WMV_BOUND == 3, "P1-3M8W uses three attempts");

static const uint64_t id_mask = (UINT64_C(1) << 48) - 1;
static _Atomic(uint64_t) top;
static uint64_t next[3];
static uint64_t local_head, local_len;
static bool cutoff[3];
static unsigned ids[] = {1, 2};

static uint64_t pack(uint64_t id, uint64_t tag) {
    return (tag << 48) | id;
}

static void *push(void *arg) {
    unsigned id = *(const unsigned *)arg;
    for (unsigned n = 0; n < WMV_BOUND; ++n) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t p = old & id_mask;
        uint64_t tag = old >> 48;
        next[id] = p;
        if (atomic_compare_exchange_strong_explicit(&top, &old,
                pack(id, tag + 1), memory_order_seq_cst, memory_order_seq_cst)) {
            return 0;
        }
    }
    cutoff[id] = true;
    return 0;
}

static void *move_list(void *arg) {
    (void)arg;
    if ((atomic_load_explicit(&top, memory_order_seq_cst) >> 48) == 0) {
        return 0;
    }
    for (unsigned n = 0; n < WMV_BOUND; ++n) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t p = old & id_mask;
        uint64_t tag = old >> 48;
        if (p == 0 || atomic_compare_exchange_strong_explicit(&top, &old, 0,
                           memory_order_seq_cst, memory_order_seq_cst)) {
            local_head = p;
            local_len = tag;
            return 0;
        }
    }
    cutoff[0] = true;
    return 0;
}

static void inspect(uint64_t p, uint64_t len, unsigned counts[3]) {
    uint64_t traversed = 0;
    while (p != 0 && traversed < 2) {
        assert(p == 1 || p == 2);
        ++counts[p];
        p = next[p];
        ++traversed;
    }
    assert(p == 0);
    assert(traversed == len);
}

int main(void) {
    pthread_t threads[3];
    atomic_init(&top, 0);
    assert(pthread_create(&threads[0], 0, push, &ids[0]) == 0);
    assert(pthread_create(&threads[1], 0, push, &ids[1]) == 0);
    assert(pthread_create(&threads[2], 0, move_list, 0) == 0);
    for (unsigned n = 0; n < 3; ++n) {
        assert(pthread_join(threads[n], 0) == 0);
    }
    if (!cutoff[0] && !cutoff[1] && !cutoff[2]) {
        uint64_t remote = atomic_load_explicit(&top, memory_order_relaxed);
        unsigned counts[3] = {0};
        inspect(local_head, local_len, counts);
        inspect(remote & id_mask, remote >> 48, counts);
        assert(counts[1] == 1 && counts[2] == 1);
    }
    return 0;
}
