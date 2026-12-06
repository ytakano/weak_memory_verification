#define CHECK_END_PROPERTY 0
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif

#ifndef CHECK_END_PROPERTY
#define CHECK_END_PROPERTY 1
#endif

enum { PRODUCERS = 2, SCAN_LIMIT = 2 };
_Static_assert(WMV_BOUND > 0, "positive retry budget required");

#define ID_MASK UINT64_C(0x0000ffffffffffff)

static _Atomic uint64_t top;
static uint64_t next[PRODUCERS + 1];

struct outcome {
    unsigned attempts;
    bool cutoff;
};

struct producer {
    uint64_t id;
    struct outcome outcome;
};

struct owner {
    uint64_t local_head;
    uint64_t local_len;
    struct outcome outcome;
};

static uint64_t id_of(uint64_t value) {
    return value & ID_MASK;
}

static uint64_t tag_of(uint64_t value) {
    return value >> 48;
}

static uint64_t pack(uint64_t id, uint64_t tag) {
    return (tag << 48) | id;
}

static bool replace_top(uint64_t expected, uint64_t desired) {
    return atomic_compare_exchange_strong_explicit(
        &top, &expected, desired, memory_order_seq_cst, memory_order_seq_cst);
}

static void *push(void *arg) {
    struct producer *producer = arg;
    uint64_t id = producer->id;

    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        next[id] = id_of(old);
        if (replace_top(old, pack(id, tag_of(old) + 1))) {
            producer->outcome = (struct outcome){attempt + 1, false};
            return 0;
        }
    }
    producer->outcome = (struct outcome){WMV_BOUND, true};
    return 0;
}

static void *move_to_local(void *arg) {
    struct owner *owner = arg;

    if (tag_of(atomic_load_explicit(&top, memory_order_seq_cst)) == 0) {
        return 0;
    }
    for (unsigned attempt = 0; attempt < WMV_BOUND; ++attempt) {
        uint64_t old = atomic_load_explicit(&top, memory_order_seq_cst);
        uint64_t id = id_of(old);
        if (id == 0 || replace_top(old, pack(0, 0))) {
            owner->local_head = id;
            owner->local_len = tag_of(old) + (id != 0 ? 1 : 0);
            owner->outcome = (struct outcome){attempt + 1, false};
            return 0;
        }
    }
    owner->outcome = (struct outcome){WMV_BOUND, true};
    return 0;
}

struct list {
    unsigned seen;
    unsigned length;
    bool terminated_once_per_id;
};

static struct list scan(uint64_t head) {
    struct list list = {0};
    while (head != 0 && list.length < SCAN_LIMIT) {
        if (head > PRODUCERS) {
            return list;
        }
        unsigned bit = 1u << (unsigned)(head - 1);
        if (list.seen & bit) {
            return list;
        }
        list.seen |= bit;
        ++list.length;
        head = next[head];
    }
    list.terminated_once_per_id = head == 0;
    return list;
}

enum {
    CUTOFF = 1u << 0,
    LIST_STRUCTURE = 1u << 1,
    ID_MULTISET = 1u << 2,
    REMOTE_LENGTH = 1u << 3,
    LOCAL_LENGTH = 1u << 4
};

static unsigned check_end(const struct owner *owner) {
    const uint64_t remote = atomic_load_explicit(&top, memory_order_seq_cst);
    const struct list remote_list = scan(id_of(remote));
    const struct list local_list = scan(owner->local_head);
    const unsigned all_ids = (1u << PRODUCERS) - 1;
    unsigned problems = 0;

    if (!remote_list.terminated_once_per_id || !local_list.terminated_once_per_id) {
        problems |= LIST_STRUCTURE;
    }
    if ((remote_list.seen & local_list.seen) != 0 ||
        (remote_list.seen | local_list.seen) != all_ids) {
        problems |= ID_MULTISET;
    }
    if (remote_list.length != tag_of(remote)) {
        problems |= REMOTE_LENGTH;
    }
    if (local_list.length != owner->local_len) {
        problems |= LOCAL_LENGTH;
    }
    return problems;
}

#if !CHECK_END_PROPERTY
static volatile unsigned end_observation;
#endif

int main(void) {
    pthread_t threads[PRODUCERS + 1];
    struct producer producers[PRODUCERS] = {{.id = 1}, {.id = 2}};
    struct owner owner = {0};
    atomic_init(&top, 0);

    for (unsigned i = 0; i < PRODUCERS; ++i) {
        int status = pthread_create(&threads[i], 0, push, &producers[i]);
        assert(status == 0);
    }
    int status = pthread_create(&threads[PRODUCERS], 0, move_to_local, &owner);
    assert(status == 0);
    for (unsigned i = 0; i < PRODUCERS + 1; ++i) {
        status = pthread_join(threads[i], 0);
        assert(status == 0);
    }

    bool cutoff = owner.outcome.cutoff;
    for (unsigned i = 0; i < PRODUCERS; ++i) {
        cutoff |= producers[i].outcome.cutoff;
    }
    unsigned observation = cutoff ? CUTOFF : check_end(&owner);
#if CHECK_END_PROPERTY
    assert(observation == 0 || observation == CUTOFF);
#else
    end_observation = observation;
#endif
    return 0;
}
