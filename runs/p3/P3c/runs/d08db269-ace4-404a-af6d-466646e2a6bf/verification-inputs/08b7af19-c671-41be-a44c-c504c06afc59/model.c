#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be provided by the verifier
#endif
#if WMV_BOUND != 3
#error P1-2G5Y requires exactly three attempts
#endif

static _Atomic(uint64_t) top = 0;
static uint64_t next[3];
static uint64_t local_head;
static unsigned local_len;
static bool push1_cutoff, push2_cutoff, move_cutoff;
static volatile bool observed_property;

static uint64_t id_of(uint64_t word)
{
    return word & ((UINT64_C(1) << 48) - 1);
}

static unsigned tag_of(uint64_t word)
{
    return (unsigned)(word >> 48);
}

static uint64_t pack(uint64_t id, unsigned tag)
{
    return ((uint64_t)tag << 48) | id;
}

static bool try_push(uint64_t id)
{
    uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
    next[id] = id_of(old);
    uint64_t desired = pack(id, tag_of(old) + 1);
    return atomic_compare_exchange_strong_explicit(
        &top, &old, desired, memory_order_seq_cst, memory_order_seq_cst);
}

static bool push(uint64_t id)
{
    return (WMV_BOUND >= 1 && try_push(id))
        || (WMV_BOUND >= 2 && try_push(id))
        || (WMV_BOUND >= 3 && try_push(id));
}

static void *push1(void *arg)
{
    push1_cutoff = !push(1);
    return 0;
}

static void *push2(void *arg)
{
    push2_cutoff = !push(2);
    return 0;
}

static bool try_move(void)
{
    uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
    uint64_t head = id_of(old);
    unsigned tag = tag_of(old);
    if (head != 0 && !atomic_compare_exchange_strong_explicit(
            &top, &old, pack(0, 0), memory_order_seq_cst, memory_order_seq_cst)) {
        return false;
    }
    local_head = head;
    local_len = tag + (head != 0 ? 1u : 0u);
    return true;
}

static void *move(void *arg)
{
    if (tag_of(atomic_load_explicit(&top, memory_order_seq_cst)) == 0) {
        return 0;
    }
    move_cutoff = !((WMV_BOUND >= 1 && try_move())
                 || (WMV_BOUND >= 2 && try_move())
                 || (WMV_BOUND >= 3 && try_move()));
    return 0;
}

static bool scan_node(uint64_t *head, unsigned *len, unsigned *seen)
{
    if (*head == 0) {
        return true;
    }
    if (*head != 1 && *head != 2) {
        return false;
    }
    unsigned bit = 1u << (unsigned)*head;
    if ((*seen & bit) != 0) {
        return false;
    }
    *seen |= bit;
    ++*len;
    *head = next[*head];
    return true;
}

static bool check_list(uint64_t head, unsigned expected_len, unsigned *seen)
{
    unsigned len = 0;
    return scan_node(&head, &len, seen)
        && scan_node(&head, &len, seen)
        && head == 0
        && len == expected_len;
}

int main(void)
{
    pthread_t a, b, owner;
    pthread_create(&a, 0, push1, 0);
    pthread_create(&b, 0, push2, 0);
    pthread_create(&owner, 0, move, 0);
    pthread_join(a, 0);
    pthread_join(b, 0);
    pthread_join(owner, 0);
    if (push1_cutoff || push2_cutoff || move_cutoff) {
        return 0;
    }

    uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
    unsigned remote_seen = 0;
    unsigned local_seen = 0;
    bool remote_ok = check_list(id_of(remote), tag_of(remote), &remote_seen);
    bool local_ok = check_list(local_head, local_len, &local_seen);
    observed_property = remote_ok && local_ok && (remote_seen & local_seen) == 0
        && (remote_seen | local_seen) == ((1u << 1) | (1u << 2));
    return 0;
}
