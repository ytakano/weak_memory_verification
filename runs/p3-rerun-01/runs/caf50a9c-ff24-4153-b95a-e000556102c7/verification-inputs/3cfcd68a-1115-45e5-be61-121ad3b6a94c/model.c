#define CHECK_LOCAL_LENGTH 0
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#if !defined(WMV_BOUND) || WMV_BOUND < 1
#error "WMV_BOUND must be positive"
#endif

#ifndef CHECK_LOCAL_LENGTH
#define CHECK_LOCAL_LENGTH 1
#endif

// Change these orders only to match a new public snapshot.
#define PUSH_LOAD_ORDER memory_order_seq_cst
#define PUSH_SUCCESS_ORDER memory_order_seq_cst
#define PUSH_FAILURE_ORDER memory_order_seq_cst
#define MOVE_GATE_ORDER memory_order_seq_cst
#define MOVE_LOAD_ORDER memory_order_seq_cst
#define MOVE_SUCCESS_ORDER memory_order_seq_cst
#define MOVE_FAILURE_ORDER memory_order_seq_cst

enum { NODE_COUNT = 2 };
static const uint64_t id_mask = (UINT64_C(1) << 48) - 1;

static _Atomic uint64_t top;
static uint64_t next[NODE_COUNT + 1];

struct producer {
    uint64_t id;
    bool cutoff;
};

struct local_list {
    uint64_t head;
    unsigned length;
    bool cutoff;
};

static struct producer producers[NODE_COUNT] = {{.id = 1}, {.id = 2}};
static struct local_list local;

static uint64_t id_of(uint64_t word) {
    return word & id_mask;
}

static unsigned tag_of(uint64_t word) {
    return (unsigned)(word >> 48);
}

static uint64_t pack(uint64_t id, unsigned tag) {
    return ((uint64_t)tag << 48) | id;
}

static void *push(void *arg) {
    struct producer *producer = arg;
    uint64_t id = producer->id;
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, PUSH_LOAD_ORDER);
        next[id] = id_of(old);
        uint64_t desired = pack(id, tag_of(old) + 1);
        if (atomic_compare_exchange_strong_explicit(
                &top, &old, desired, PUSH_SUCCESS_ORDER, PUSH_FAILURE_ORDER)) {
            return 0;
        }
        // The updated expected value is discarded. Retry by loading top again.
    }
    producer->cutoff = true;
    return 0;
}

static void *move(void *arg) {
    struct local_list *list = arg;
    if (tag_of(atomic_load_explicit(&top, MOVE_GATE_ORDER)) == 0) {
        return 0;
    }
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, MOVE_LOAD_ORDER);
        uint64_t head = id_of(old);
        unsigned tag = tag_of(old);
        if (head == 0 || atomic_compare_exchange_strong_explicit(
                &top, &old, pack(0, 0), MOVE_SUCCESS_ORDER, MOVE_FAILURE_ORDER)) {
            list->head = head;
            list->length = tag + (head != 0);
            return 0;
        }
        // As in push, the updated expected value is discarded.
    }
    list->cutoff = true;
    return 0;
}

// Called only after every join. After two nodes the remaining ID must be 0.
static unsigned scan(uint64_t head, unsigned count[NODE_COUNT + 1]) {
    unsigned length = 0;
    while (length < NODE_COUNT && head != 0) {
        assert(head <= NODE_COUNT);
        ++count[head];
        head = next[head];
        ++length;
    }
    assert(head == 0);
    return length;
}

int main(void) {
    atomic_init(&top, pack(0, 0));
    pthread_t first, second, owner;
    int err = pthread_create(&first, 0, push, &producers[0]);
    assert(err == 0);
    err = pthread_create(&second, 0, push, &producers[1]);
    assert(err == 0);
    err = pthread_create(&owner, 0, move, &local);
    assert(err == 0);
    err = pthread_join(first, 0);
    assert(err == 0);
    err = pthread_join(second, 0);
    assert(err == 0);
    err = pthread_join(owner, 0);
    assert(err == 0);

    // The verifier checks shared accesses on all paths, including this return.
    if (producers[0].cutoff || producers[1].cutoff || local.cutoff) {
        return 0;
    }

    uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
    unsigned count[NODE_COUNT + 1] = {0};
    unsigned remote_length = scan(id_of(remote), count);
    unsigned local_length = scan(local.head, count);
    assert(count[1] == 1 && count[2] == 1);
    assert(remote_length == tag_of(remote));
    if (CHECK_LOCAL_LENGTH) {
        assert(local_length == local.length);
    }
    return 0;
}
