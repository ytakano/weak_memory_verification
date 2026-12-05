#include <assert.h>
#include <limits.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
#if WMV_BOUND != 3
#error WMV_BOUND must match the snapshot limit of 3
#endif

#define ID_MASK ((UINT64_C(1) << 48) - UINT64_C(1))

static _Atomic(uint64_t) top;
_Static_assert(sizeof(top) * CHAR_BIT == 64, "top must occupy 64 bits");
static uint64_t next1, next2;
static uint64_t local_head, local_len;
static bool cutoff1, cutoff2, cutoff_owner;

static uint64_t pack(uint64_t id, uint64_t tag) {
    return (tag << 48) | id;
}
static uint64_t id_of(uint64_t word) {
    return word & ID_MASK;
}
static uint64_t tag_of(uint64_t word) {
    return word >> 48;
}

static bool try_push(uint64_t id, uint64_t *link) {
    uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
    *link = id_of(old);
    uint64_t replacement = pack(id, tag_of(old) + 1);
    return atomic_compare_exchange_strong_explicit(
        &top, &old, replacement, memory_order_seq_cst, memory_order_seq_cst);
}

static bool push_cutoff(uint64_t id, uint64_t *link) {
    if (try_push(id, link)) return false;
#if WMV_BOUND >= 2
    if (try_push(id, link)) return false;
#endif
#if WMV_BOUND >= 3
    if (try_push(id, link)) return false;
#endif
    return true;
}

static void *push_one(void *unused) {
    cutoff1 = push_cutoff(1, &next1);
    return 0;
}
static void *push_two(void *unused) {
    cutoff2 = push_cutoff(2, &next2);
    return 0;
}

static bool try_move(void) {
    uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
    uint64_t head = id_of(old);
    uint64_t tag = tag_of(old);
    if (head != 0 && !atomic_compare_exchange_strong_explicit(
            &top, &old, pack(0, 0), memory_order_seq_cst, memory_order_seq_cst))
        return false;
    local_head = head;
    local_len = tag;
    return true;
}

static void *move_once(void *unused) {
    if (tag_of(atomic_load_explicit(&top, memory_order_seq_cst)) == 0)
        return 0;
    if (try_move()) return 0;
#if WMV_BOUND >= 2
    if (try_move()) return 0;
#endif
#if WMV_BOUND >= 3
    if (try_move()) return 0;
#endif
    cutoff_owner = true;
    return 0;
}

static bool take_node(uint64_t *head, unsigned *seen, uint64_t *length) {
    if (*head != 1 && *head != 2) return false;
    unsigned bit = 1u << (unsigned)*head;
    if ((*seen & bit) != 0) return false;
    *seen |= bit;
    *head = *head == 1 ? next1 : next2;
    ++*length;
    return true;
}

static bool observe(uint64_t head, uint64_t expected, unsigned *seen) {
    uint64_t length = 0;
    if (head != 0 && !take_node(&head, seen, &length)) return false;
    if (head != 0 && !take_node(&head, seen, &length)) return false;
    return head == 0 && length == expected;
}

int main(void) {
    pthread_t p1, p2, owner;
    pthread_create(&p1, 0, push_one, 0);
    pthread_create(&p2, 0, push_two, 0);
    pthread_create(&owner, 0, move_once, 0);
    pthread_join(p1, 0);
    pthread_join(p2, 0);
    pthread_join(owner, 0);
    if (cutoff1 || cutoff2 || cutoff_owner) return 0;

    uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
    unsigned seen = 0;
    assert(observe(local_head, local_len, &seen) &&
           observe(id_of(remote), tag_of(remote), &seen) &&
           seen == ((1u << 1) | (1u << 2)));
    return 0;
}
