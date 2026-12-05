#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be defined"
#endif

enum { ATTEMPTS = WMV_BOUND, MAX_NODES = 2 };
_Static_assert(ATTEMPTS > 0, "positive attempt bound required");
#define ID_MASK (UINT64_C(0xffffffffffff))

static _Atomic(uint64_t) top = 0;
static uint64_t next_id[2] = {0, 0};
static bool push_cutoff[2] = {false, false};
static bool move_cutoff = false;
static uint64_t local_head = 0;
static uint64_t local_len = 0;
static const uint64_t ids[2] = {1, 2};

static uint64_t pack(uint64_t id, uint64_t tag) {
    return id | (tag << 48);
}

static void *push(void *arg) {
    uint64_t id = *(const uint64_t *)arg;
    for (int attempt = 0; attempt < ATTEMPTS; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t predecessor = old & ID_MASK;
        uint64_t tag = old >> 48;
        next_id[id - 1] = predecessor;
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, pack(id, tag + 1),
                memory_order_seq_cst, memory_order_seq_cst)) {
            return 0;
        }
    }
    push_cutoff[id - 1] = true;
    return 0;
}

static void *move_list(void *arg) {
    (void)arg;
    if ((atomic_load_explicit(&top, memory_order_seq_cst) >> 48) == 0) {
        return 0;
    }
    for (int attempt = 0; attempt < ATTEMPTS; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t head = old & ID_MASK;
        uint64_t tag = old >> 48;
        if (head == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, pack(0, 0),
                memory_order_seq_cst, memory_order_seq_cst)) {
            local_head = head;
            local_len = tag + (head != 0);
            return 0;
        }
    }
    move_cutoff = true;
    return 0;
}

static uint64_t walk(uint64_t head, unsigned counts[3]) {
    uint64_t length = 0;
    while (length < MAX_NODES && head != 0) {
        assert(head == 1 || head == 2);
        ++counts[head];
        head = next_id[head - 1];
        ++length;
    }
    assert(head == 0 && "list must terminate after at most two nodes");
    return length;
}

int main(void) {
    pthread_t threads[3];
    assert(pthread_create(&threads[0], 0, push, (void *)&ids[0]) == 0);
    assert(pthread_create(&threads[1], 0, push, (void *)&ids[1]) == 0);
    assert(pthread_create(&threads[2], 0, move_list, 0) == 0);
    for (int i = 0; i < 3; ++i) {
        assert(pthread_join(threads[i], 0) == 0);
    }
    if (push_cutoff[0] || push_cutoff[1] || move_cutoff) {
        return 0;
    }
    unsigned counts[3] = {0, 0, 0};
    uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
    uint64_t remote_length = walk(remote & ID_MASK, counts);
    uint64_t local_length = walk(local_head, counts);
    assert(counts[1] == 1 && counts[2] == 1);
    assert(remote_length == (remote >> 48));
    assert(local_length == local_len && "local recorded length must equal actual length");
    return 0;
}