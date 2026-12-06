#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#if !defined(WMV_BOUND) || WMV_BOUND < 1
#error WMV_BOUND must be a positive per-slot attempt limit
#endif

enum { READERS = 2, RETIRE = READERS, WORKERS = READERS + 1 };
enum { ACTIVE = 1, BATCH = 7, NODES = 3 * READERS + 1 };
enum slot_event { UNVISITED, ZERO, ATTACH, CUTOFF_ZERO, CUTOFF_ACTIVE };
static _Atomic(uint32_t) slots[READERS], selector;
static _Atomic(uint64_t) refs;

struct log {
    uint32_t exchange_old;
    enum slot_event slots[READERS];
    bool has_refs;
    uint64_t old_refs;
    uint64_t count;
    uint8_t returned;
};
struct task {
    unsigned id;
    struct log log;
};
static struct task tasks[WORKERS];

static uint32_t attachment(unsigned i) {
    return 2u + i;
}

static void leave(unsigned i, struct log *log) {
    log->exchange_old = atomic_exchange_explicit(&slots[i], 0, memory_order_seq_cst);
    if (log->exchange_old == attachment(i)) {
        log->old_refs = atomic_fetch_sub_explicit(&refs, UINT64_C(1), memory_order_acq_rel);
        log->has_refs = true;
        if (log->old_refs == 1)
            log->returned = BATCH;
    }
}

static void retire(struct log *log) {
    uint32_t choice = atomic_load_explicit(&selector, memory_order_relaxed);
    for (unsigned i = 0; i < READERS; ++i) {
        unsigned forced = choice % (WMV_BOUND + 1u);
        choice /= WMV_BOUND + 1u;
        uint32_t prev = atomic_load_explicit(&slots[i], memory_order_acquire);
        for (unsigned attempt = 1; attempt <= WMV_BOUND; ++attempt) {
            if (prev == 0) {
                log->slots[i] = ZERO;
                break;
            }
            if (attempt <= forced) {
                prev = atomic_load_explicit(&slots[i], memory_order_acquire);
            } else if (atomic_compare_exchange_strong_explicit(
                           &slots[i], &prev, attachment(i),
                           memory_order_acq_rel, memory_order_acquire)) {
                log->slots[i] = ATTACH;
                ++log->count;
                break;
            }
            if (attempt == WMV_BOUND) {
                log->slots[i] = prev == 0 ? CUTOFF_ZERO : CUTOFF_ACTIVE;
                return;
            }
        }
    }
    log->old_refs = atomic_fetch_add_explicit(&refs, log->count, memory_order_acq_rel);
    log->has_refs = true;
    if (log->old_refs == UINT64_C(0) - log->count)
        log->returned = BATCH;
}

static void *worker(void *arg) {
    struct task *task = arg;
    if (task->id == RETIRE) {
        retire(&task->log);
    } else {
        if (task->id == 0) {
            uint64_t choices = 1;
            for (unsigned i = 0; i < READERS; ++i) {
                assert(choices <= (UINT64_C(1) + UINT32_MAX) / (WMV_BOUND + 1u));
                choices *= WMV_BOUND + 1u;
            }
            for (uint64_t choice = 1; choice < choices; ++choice)
                atomic_store_explicit(&selector, (uint32_t)choice, memory_order_relaxed);
        }
        leave(task->id, &task->log);
    }
    return 0;
}

static unsigned slot_node(unsigned i) {
    return READERS + i;
}

static unsigned refs_node(unsigned i) {
    return 2 * READERS + i;
}

static void check(void) {
    const struct log *r = &tasks[RETIRE].log;
    bool hb[NODES][NODES] = {{false}};
    bool cutoff = false;
    int previous = -1;
    for (unsigned i = 0; i < READERS; ++i) {
        enum slot_event event = r->slots[i];
        if (event != UNVISITED) {
            if (previous >= 0)
                hb[previous][slot_node(i)] = true;
            previous = (int)slot_node(i);
        }
        if (event == ATTACH) {
            assert(tasks[i].log.exchange_old == attachment(i));
            hb[slot_node(i)][i] = true;
        } else if (event == ZERO || event == CUTOFF_ZERO) {
            assert(tasks[i].log.exchange_old == ACTIVE);
            hb[i][slot_node(i)] = true;
        }
        cutoff |= event == CUTOFF_ZERO || event == CUTOFF_ACTIVE;
        if (tasks[i].log.has_refs)
            hb[i][refs_node(i)] = true;
    }
    assert(cutoff == !r->has_refs);
    if (!cutoff) {
        assert(previous >= 0);
        hb[previous][refs_node(RETIRE)] = true;
    }

    unsigned order[WORKERS] = {0};
    for (unsigned i = 0; i < WORKERS; ++i) {
        const struct log *log = &tasks[i].log;
        if (!log->has_refs)
            continue;
        uint64_t old = log->old_refs;
        uint64_t rank = UINT64_C(0) - old;
        if (i != RETIRE && old > 0 && old <= READERS) {
            assert(!cutoff && old <= r->count);
            rank = r->count + 1 - old;
        }
        assert(rank < WORKERS && order[rank] == 0);
        order[rank] = i + 1;
    }
    uint64_t value = 0;
    previous = -1;
    for (unsigned rank = 0; rank < WORKERS; ++rank) {
        if (!order[rank])
            continue;
        unsigned i = order[rank] - 1;
        assert(tasks[i].log.old_refs == value);
        if (previous >= 0)
            hb[refs_node(previous)][refs_node(i)] = true;
        previous = (int)i;
        if (i == RETIRE)
            value += r->count;
        else
            value -= UINT64_C(1);
    }

    for (unsigned k = 0; k < NODES; ++k)
        for (unsigned i = 0; i < NODES; ++i)
            for (unsigned j = 0; j < NODES; ++j)
                hb[i][j] |= hb[i][k] && hb[k][j];

    unsigned returns = 0;
    for (unsigned i = 0; i < WORKERS; ++i) {
        unsigned tokens = tasks[i].log.returned;
        if (tokens) {
            for (unsigned j = 0; j < READERS; ++j)
                assert(hb[j][refs_node(i)]);
            assert(tokens == BATCH);
            ++returns;
        }
    }
    assert(returns <= 1);
    if (!cutoff) {
        assert(returns == 1);
        assert(atomic_load_explicit(&refs, memory_order_relaxed) == 0);
    }
}

int main(void) {
    pthread_t threads[WORKERS];
    atomic_init(&refs, 0);
    atomic_init(&selector, 0);
    for (unsigned i = 0; i < READERS; ++i)
        atomic_init(&slots[i], ACTIVE);
    for (unsigned i = 0; i < WORKERS; ++i) {
        tasks[i].id = i;
        int status = pthread_create(&threads[i], 0, worker, &tasks[i]);
        assert(status == 0);
    }
    for (unsigned i = 0; i < WORKERS; ++i) {
        int status = pthread_join(threads[i], 0);
        assert(status == 0);
    }
    check();
    return 0;
}
