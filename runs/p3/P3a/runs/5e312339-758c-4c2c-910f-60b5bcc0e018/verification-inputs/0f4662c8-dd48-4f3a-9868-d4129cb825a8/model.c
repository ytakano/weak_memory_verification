#include <assert.h>
#include <stdbool.h>
#include <pthread.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND < 1
#error "WMV_BOUND must be a positive decimal integer"
#endif

// Each polling invocation and the acquisition CAS counter have their own limit.
enum {
    AWAIT_LIMIT = WMV_BOUND,
    ACQUIRE_CAS_LIMIT = WMV_BOUND,
    NO_NODE = 0,
    A = 1,
    B = 2,
    UNLOCKED = 0,
    LOCKED = 1
};

// Change individual orders here when instantiating this harness for a new contract.
static const memory_order OWNER_PAYLOAD_STORE = memory_order_relaxed;
static const memory_order OWNER_UNLOCK = memory_order_release;
static const memory_order TAIL_EXCHANGE = memory_order_acq_rel;
static const memory_order NEXT_PUBLISH = memory_order_release;
static const memory_order READY_POLL = memory_order_acquire;
static const memory_order LOCK_POLL = memory_order_relaxed;
static const memory_order LOCK_CAS_SUCCESS = memory_order_relaxed;
static const memory_order LOCK_CAS_FAILURE = memory_order_relaxed;
static const memory_order NEXT_CHECK = memory_order_acquire;
static const memory_order TAIL_CAS_SUCCESS = memory_order_acq_rel;
static const memory_order TAIL_CAS_FAILURE = memory_order_acquire;
static const memory_order NEXT_POLL = memory_order_acquire;
static const memory_order READY_PUBLISH = memory_order_release;
static const memory_order WAITER_PAYLOAD_LOAD = memory_order_relaxed;
static const memory_order WAITER_UNLOCK = memory_order_release;

static atomic_int lock = ATOMIC_VAR_INIT(LOCKED);
static atomic_int tail = ATOMIC_VAR_INIT(NO_NODE);
static atomic_int next[] = {ATOMIC_VAR_INIT(NO_NODE), ATOMIC_VAR_INIT(NO_NODE)};
static atomic_int ready[] = {ATOMIC_VAR_INIT(0), ATOMIC_VAR_INIT(0)};
static atomic_int payload = ATOMIC_VAR_INIT(0);

enum poll_test { EQUAL, NONZERO };
enum finish { COMPLETED, CUTOFF_READY, CUTOFF_LOCK, CUTOFF_CAS, CUTOFF_NEXT };

struct poll_log {
    unsigned count;
    int values[AWAIT_LIMIT];
};

struct cas_log {
    bool success;
    int observed;
};

struct waiter_log {
    int predecessor;
    struct poll_log ready_poll;
    struct poll_log lock_poll[ACQUIRE_CAS_LIMIT + 1];
    unsigned lock_cas_count;
    struct cas_log lock_cas[ACQUIRE_CAS_LIMIT];
    bool entered;
    int initial_next;
    bool tail_cas_attempted;
    struct cas_log tail_cas;
    struct poll_log next_poll;
    bool read_reached;
    int payload_value;
    enum finish finish;
};

struct task {
    int id;
    struct waiter_log log;
};

static unsigned node_index(int id) {
    return (unsigned)(id - A);
}

static bool poll(atomic_int *address, memory_order order, enum poll_test test,
                 int expected, struct poll_log *log, int *observed) {
    for (unsigned i = 0; i < AWAIT_LIMIT; ++i) {
        int value = atomic_load_explicit(address, order);
        log->values[i] = value;
        log->count = i + 1;
        if (test == EQUAL ? value == expected : value != 0) {
            *observed = value;
            return true;
        }
    }
    return false;
}

static struct cas_log strong_cas(atomic_int *address, int expected, int desired,
                                 memory_order success_order, memory_order failure_order) {
    bool success = atomic_compare_exchange_strong_explicit(
        address, &expected, desired, success_order, failure_order);
    return (struct cas_log){ .success = success, .observed = expected };
}

static void *owner(void *unused) {
    (void)unused;
    atomic_store_explicit(&payload, 1, OWNER_PAYLOAD_STORE);
    atomic_store_explicit(&lock, UNLOCKED, OWNER_UNLOCK);
    return NULL;
}

static void *waiter(void *arg) {
    struct task *task = arg;
    struct waiter_log *log = &task->log;
    int id = task->id;
    unsigned self = node_index(id);
    int observed;

    int predecessor = atomic_exchange_explicit(&tail, id, TAIL_EXCHANGE);
    log->predecessor = predecessor;
    if (predecessor != NO_NODE) {
        atomic_store_explicit(&next[node_index(predecessor)], id, NEXT_PUBLISH);
        if (!poll(&ready[self], READY_POLL, EQUAL, 1, &log->ready_poll, &observed)) {
            log->finish = CUTOFF_READY;
            return NULL;
        }
    }

    for (unsigned attempt = 0; attempt <= ACQUIRE_CAS_LIMIT; ++attempt) {
        if (!poll(&lock, LOCK_POLL, EQUAL, UNLOCKED, &log->lock_poll[attempt], &observed)) {
            log->finish = CUTOFF_LOCK;
            return NULL;
        }
        if (attempt == ACQUIRE_CAS_LIMIT) {
            log->finish = CUTOFF_CAS;
            return NULL;
        }
        struct cas_log result = strong_cas(
            &lock, UNLOCKED, LOCKED, LOCK_CAS_SUCCESS, LOCK_CAS_FAILURE);
        log->lock_cas[attempt] = result;
        log->lock_cas_count = attempt + 1;
        if (result.success) {
            log->entered = true;
            break;
        }
    }

    int successor = atomic_load_explicit(&next[self], NEXT_CHECK);
    log->initial_next = successor;
    if (successor == NO_NODE) {
        log->tail_cas_attempted = true;
        log->tail_cas = strong_cas(
            &tail, id, NO_NODE, TAIL_CAS_SUCCESS, TAIL_CAS_FAILURE);
        if (!log->tail_cas.success &&
            !poll(&next[self], NEXT_POLL, NONZERO, NO_NODE, &log->next_poll, &successor)) {
            log->finish = CUTOFF_NEXT;
            return NULL;
        }
    }
    if (successor != NO_NODE) {
        atomic_store_explicit(&ready[node_index(successor)], 1, READY_PUBLISH);
    }

    log->payload_value = atomic_load_explicit(&payload, WAITER_PAYLOAD_LOAD);
    log->read_reached = true;
    atomic_store_explicit(&lock, UNLOCKED, WAITER_UNLOCK);
    log->finish = COMPLETED;
    return NULL;
}

int main(void) {
    struct task tasks[] = {{.id = A}, {.id = B}};
    pthread_t threads[3];

    pthread_create(&threads[0], NULL, owner, NULL);
    pthread_create(&threads[1], NULL, waiter, &tasks[0]);
    pthread_create(&threads[2], NULL, waiter, &tasks[1]);

    for (unsigned i = 0; i < 3; ++i) {
        pthread_join(threads[i], NULL);
    }
    for (unsigned i = 0; i < 2; ++i) {
        const struct waiter_log *log = &tasks[i].log;
        assert(!log->entered || !log->read_reached || log->payload_value == 1);
    }
    return 0;
}
