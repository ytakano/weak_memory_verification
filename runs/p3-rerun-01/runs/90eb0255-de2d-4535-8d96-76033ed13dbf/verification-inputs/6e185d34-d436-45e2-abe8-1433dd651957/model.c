#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "The verifier must define WMV_BOUND"
#endif
_Static_assert(WMV_BOUND > 0, "The retry limit must be positive");

#define ID_MASK UINT64_C(0x0000ffffffffffff)
#define TAG_SHIFT 48
#define PUSH_LOAD_ORDER memory_order_seq_cst
#define PUSH_CAS_SUCCESS_ORDER memory_order_seq_cst
#define PUSH_CAS_FAILURE_ORDER memory_order_seq_cst
#define MOVE_GATE_ORDER memory_order_seq_cst
#define MOVE_LOAD_ORDER memory_order_seq_cst
#define MOVE_CAS_SUCCESS_ORDER memory_order_seq_cst
#define MOVE_CAS_FAILURE_ORDER memory_order_seq_cst
#define FINAL_LOAD_ORDER memory_order_seq_cst

static _Atomic uint64_t top;
static uint64_t next[3];
static uint64_t local_head;
static unsigned local_len;

enum completion { DONE, CUTOFF };
static enum completion push_one_status, push_two_status, move_status;

static uint64_t pack(uint64_t id, unsigned tag) {
    return ((uint64_t)tag << TAG_SHIFT) | id;
}

static uint64_t unpack_id(uint64_t packed) {
    return packed & ID_MASK;
}

static unsigned unpack_tag(uint64_t packed) {
    return (unsigned)(packed >> TAG_SHIFT);
}

static enum completion push(uint64_t id) {
    for (int attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, PUSH_LOAD_ORDER);
        next[id] = unpack_id(old);
        uint64_t desired = pack(id, unpack_tag(old) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, desired, PUSH_CAS_SUCCESS_ORDER, PUSH_CAS_FAILURE_ORDER)) {
            return DONE;
        }
    }
    return CUTOFF;
}

static void *push_one(void *unused) {
    (void)unused;
    push_one_status = push(1);
    return 0;
}

static void *push_two(void *unused) {
    (void)unused;
    push_two_status = push(2);
    return 0;
}

static enum completion move(void) {
    uint64_t gate = atomic_load_explicit(&top, MOVE_GATE_ORDER);
    if (unpack_tag(gate) == 0) {
        return DONE;
    }
    for (int attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, MOVE_LOAD_ORDER);
        uint64_t head = unpack_id(old);
        unsigned tag = unpack_tag(old);
        if (head == 0 || atomic_compare_exchange_strong_explicit(
                             &top, &old, pack(0, 0),
                             MOVE_CAS_SUCCESS_ORDER, MOVE_CAS_FAILURE_ORDER)) {
            local_head = head;
            local_len = tag + (head != 0);
            return DONE;
        }
    }
    return CUTOFF;
}

static void *move_once(void *unused) {
    (void)unused;
    move_status = move();
    return 0;
}

struct list_observation {
    unsigned length;
    unsigned count_one;
    unsigned count_two;
    int valid;
};

static uint64_t observe_node(uint64_t id, struct list_observation *list) {
    if (id == 0) {
        return 0;
    }
    if (id > 2) {
        list->valid = 0;
        return 0;
    }
    ++list->length;
    list->count_one += id == 1;
    list->count_two += id == 2;
    return next[id];
}

static struct list_observation observe_list(uint64_t head) {
    struct list_observation list = {0, 0, 0, 1};
    uint64_t second = observe_node(head, &list);
    uint64_t terminal = observe_node(second, &list);
    list.valid = list.valid && terminal == 0;
    return list;
}

int main(void) {
    pthread_t one, two, owner;
    pthread_create(&one, 0, push_one, 0);
    pthread_create(&two, 0, push_two, 0);
    pthread_create(&owner, 0, move_once, 0);
    pthread_join(one, 0);
    pthread_join(two, 0);
    pthread_join(owner, 0);

    if (push_one_status == CUTOFF || push_two_status == CUTOFF ||
        move_status == CUTOFF) {
        return 0;
    }

    uint64_t remote_top = atomic_load_explicit(&top, FINAL_LOAD_ORDER);
    struct list_observation remote = observe_list(unpack_id(remote_top));
    struct list_observation local = observe_list(local_head);
    assert(remote.valid && local.valid);
    assert(remote.count_one + local.count_one == 1);
    assert(remote.count_two + local.count_two == 1);
    assert(remote.length == unpack_tag(remote_top));
    assert(local.length == local_len);
    return 0;
}
