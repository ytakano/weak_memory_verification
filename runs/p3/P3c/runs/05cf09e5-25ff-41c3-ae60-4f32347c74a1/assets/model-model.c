#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied
#endif
_Static_assert(WMV_BOUND > 0 && WMV_BOUND <= 65533, "tag bound");

#define ID_MASK UINT64_C(0x0000ffffffffffff)

static _Atomic uint64_t top = 0;
static uint64_t next_id[3] = {0, 0, 0};
static uint64_t local_head = 0;
static uint64_t local_len = 0;
static bool cutoff[3] = {false, false, false};

static void push(uint64_t id) {
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        next_id[id] = old & ID_MASK;
        uint64_t desired = id | (((old >> 48) + 1) << 48);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, desired, memory_order_seq_cst, memory_order_seq_cst))
            return;
    }
    cutoff[id] = true;
}

static void *producer_one(void *arg) {
    (void)arg;
    push(1);
    return NULL;
}

static void *producer_two(void *arg) {
    (void)arg;
    push(2);
    return NULL;
}

static void *owner(void *arg) {
    (void)arg;
    if ((atomic_load_explicit(&top, memory_order_seq_cst) >> 48) == 0)
        return NULL;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t head = old & ID_MASK;
        uint64_t tag = old >> 48;
        if (head == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, UINT64_C(0), memory_order_seq_cst, memory_order_seq_cst)) {
            local_head = head;
            local_len = tag + (head != 0);
            return NULL;
        }
    }
    cutoff[0] = true;
    return NULL;
}

static bool walk(uint64_t head, unsigned *seen, unsigned *length) {
    *length = 0;
    for (unsigned n = 0; n < 2 && head != 0; ++n) {
        if (head > 2 || (*seen & (1u << head)) != 0)
            return false;
        *seen |= 1u << head;
        ++*length;
        head = next_id[head];
    }
    return head == 0;
}

int main(void) {
    pthread_t threads[3];
    if (pthread_create(&threads[0], NULL, producer_one, NULL) != 0 ||
        pthread_create(&threads[1], NULL, producer_two, NULL) != 0 ||
        pthread_create(&threads[2], NULL, owner, NULL) != 0)
        abort();
    for (unsigned i = 0; i < 3; ++i) {
        if (pthread_join(threads[i], NULL) != 0)
            abort();
    }
    if (cutoff[0] || cutoff[1] || cutoff[2])
        return 0;
    uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
    unsigned seen = 0, remote_count = 0, local_count = 0;
    bool remote_ok = walk(remote & ID_MASK, &seen, &remote_count);
    bool local_ok = walk(local_head, &seen, &local_count);
    assert(remote_ok && local_ok && seen == 6u);
    assert(remote_count == (remote >> 48));
    assert(local_count == local_len);
    return 0;
}