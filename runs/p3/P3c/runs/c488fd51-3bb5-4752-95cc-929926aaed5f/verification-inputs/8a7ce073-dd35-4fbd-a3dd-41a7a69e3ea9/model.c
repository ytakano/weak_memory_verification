#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif
_Static_assert(WMV_BOUND == 3, "P1-3M8W uses three attempts");

static const uint64_t id_mask = (UINT64_C(1) << 48) - 1;
static _Atomic(uint64_t) top;
static uint64_t next[3];
static bool cutoff[3];
static uint64_t local_head;
static uint64_t local_len;
static const unsigned producer_ids[2] = {1, 2};

static uint64_t pack(uint64_t id, uint64_t tag) {
    return (tag << 48) | id;
}

static void *push(void *arg) {
    unsigned id = *(const unsigned *)arg;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        next[id] = old & id_mask;
        uint64_t desired = pack(id, (old >> 48) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, desired, memory_order_seq_cst, memory_order_seq_cst)) {
            return 0;
        }
    }
    cutoff[id] = true;
    return 0;
}

static void *move_once(void *unused) {
    (void)unused;
    if ((atomic_load_explicit(&top, memory_order_seq_cst) >> 48) == 0) {
        return 0;
    }
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t head = old & id_mask;
        uint64_t len = old >> 48;
        if (head == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, pack(0, 0), memory_order_seq_cst, memory_order_seq_cst)) {
            local_head = head;
            local_len = len;
            return 0;
        }
    }
    cutoff[0] = true;
    return 0;
}

static bool check_list(uint64_t head, uint64_t tag, unsigned counts[3]) {
    unsigned len = 0;
    while (head != 0 && len < 2) {
        if (head > 2) {
            return false;
        }
        ++counts[head];
        head = next[head];
        ++len;
    }
    return head == 0 && len == tag;
}

int main(void) {
    pthread_t p1, p2, owner;
    atomic_init(&top, pack(0, 0));
    pthread_create(&p1, 0, push, (void *)&producer_ids[0]);
    pthread_create(&p2, 0, push, (void *)&producer_ids[1]);
    pthread_create(&owner, 0, move_once, 0);
    pthread_join(p1, 0);
    pthread_join(p2, 0);
    pthread_join(owner, 0);

    if (!(cutoff[0] || cutoff[1] || cutoff[2])) {
        uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
        unsigned counts[3] = {0, 0, 0};
        bool local_ok = check_list(local_head, local_len, counts);
        bool remote_ok = check_list(remote & id_mask, remote >> 48, counts);
        assert(local_ok && remote_ok && counts[1] == 1 && counts[2] == 1);
    }
    return 0;
}
