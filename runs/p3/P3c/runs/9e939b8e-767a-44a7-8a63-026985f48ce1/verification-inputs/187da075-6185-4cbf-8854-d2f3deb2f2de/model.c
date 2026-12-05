#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
#if WMV_BOUND != 3
#error This boundary probe requires WMV_BOUND equal to 3
#endif

#define ID_MASK UINT64_C(0x0000ffffffffffff)

static _Atomic uint64_t top = 0;
static uint64_t next_1 = 0;
static uint64_t next_2 = 0;
static uint64_t local_head = 0;
static uint64_t local_len = 0;
static bool cutoff_1 = false;
static bool cutoff_2 = false;
static bool cutoff_move = false;

static uint64_t id(uint64_t word) {
    return word & ID_MASK;
}

static uint64_t tag(uint64_t word) {
    return word >> 48;
}

static uint64_t pack(uint64_t block, uint64_t length) {
    return (length << 48) | block;
}

static bool push(uint64_t block, uint64_t *link) {
    for (int attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        *link = id(old);
        uint64_t replacement = pack(block, tag(old) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, replacement, memory_order_seq_cst, memory_order_seq_cst)) {
            assert(attempt != WMV_BOUND - 1);
            return true;
        }
    }
    return false;
}

static void *push_1(void *arg) {
    cutoff_1 = !push(1, &next_1);
    return 0;
}

static void *push_2(void *arg) {
    cutoff_2 = !push(2, &next_2);
    return 0;
}

static void *move(void *arg) {
    if (tag(atomic_load_explicit(&top, memory_order_seq_cst)) == 0) {
        return 0;
    }
    for (int attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t head = id(old);
        uint64_t length = tag(old);
        if (head == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, UINT64_C(0), memory_order_seq_cst, memory_order_seq_cst)) {
            local_head = head;
            local_len = length;
            return 0;
        }
    }
    cutoff_move = true;
    return 0;
}

static bool inspect(uint64_t head, uint64_t length, unsigned *ones, unsigned *twos) {
    unsigned visited = 0;
    for (unsigned node = 0; node < 2 && head != 0; ++node) {
        if (head == 1) {
            ++*ones;
            head = next_1;
        } else if (head == 2) {
            ++*twos;
            head = next_2;
        } else {
            return false;
        }
        ++visited;
    }
    return head == 0 && visited == length;
}

int main(void) {
    pthread_t p1, p2, owner;
    pthread_create(&p1, 0, push_1, 0);
    pthread_create(&p2, 0, push_2, 0);
    pthread_create(&owner, 0, move, 0);
    pthread_join(p1, 0);
    pthread_join(p2, 0);
    pthread_join(owner, 0);

    if (!cutoff_1 && !cutoff_2 && !cutoff_move) {
        uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
        unsigned ones = 0;
        unsigned twos = 0;
        bool local_ok = inspect(local_head, local_len, &ones, &twos);
        bool remote_ok = inspect(id(remote), tag(remote), &ones, &twos);
        assert(local_ok && remote_ok && ones == 1 && twos == 1);
    }
    return 0;
}
