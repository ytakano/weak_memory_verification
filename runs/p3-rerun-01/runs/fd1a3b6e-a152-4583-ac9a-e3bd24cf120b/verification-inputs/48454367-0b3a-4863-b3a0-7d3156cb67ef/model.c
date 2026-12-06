#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif
_Static_assert(WMV_BOUND > 0, "positive CAS bound required");
_Static_assert(UINT64_MAX == 18446744073709551615ULL, "64-bit modulo counter");

enum { READERS = 2, RETIRE = 2, WORKERS = 3, NODES = 7, ACTIVE = 1, BATCH = 7 };
enum outcome { UNVISITED, OBSERVED_ZERO, ATTACHED, CUTOFF };
static atomic_uint slots[READERS] = {ACTIVE, ACTIVE};
static _Atomic uint64_t refs = 0;
static atomic_uint choice = 0;
static unsigned worker_id[READERS] = {0, 1};

struct log {
    unsigned exchange_old;
    enum outcome slot_outcome[READERS];
    unsigned cutoff_value;
    uint64_t addend;
    bool has_rmw;
    uint64_t refs_old;
    unsigned returned_tokens;
};
static struct log logs[WORKERS];

static unsigned attachment(unsigned i) { return i + 2; }
static unsigned slot_node(unsigned i) { return READERS + i; }
static unsigned refs_node(unsigned i) { return 2 * READERS + i; }

static void *leave(void *arg) {
    unsigned i = *(unsigned *)arg;
    struct log *log = &logs[i];
    if (i == 0) {
        for (unsigned code = 1; code < (WMV_BOUND + 1) * (WMV_BOUND + 1); ++code) {
            atomic_store_explicit(&choice, code, memory_order_relaxed);
        }
    }
    unsigned old = atomic_exchange_explicit(&slots[i], 0, memory_order_seq_cst);
    log->exchange_old = old;
    if (old == attachment(i)) {
        uint64_t old_refs = atomic_fetch_sub_explicit(&refs, UINT64_C(1), memory_order_acq_rel);
        log->has_rmw = true;
        log->refs_old = old_refs;
        if (old_refs == 1) {
            log->returned_tokens = BATCH;
        }
    }
    return 0;
}

static void *retire(void *arg) {
    (void)arg;
    struct log *log = &logs[RETIRE];
    unsigned code = atomic_load_explicit(&choice, memory_order_relaxed);
    unsigned count = 0;
    for (unsigned i = 0; i < READERS; ++i) {
        unsigned forced_failures = code % (WMV_BOUND + 1);
        code /= WMV_BOUND + 1;
        unsigned prev = atomic_load_explicit(&slots[i], memory_order_acquire);
        for (unsigned attempt = 1; attempt <= WMV_BOUND; ++attempt) {
            if (prev == 0) {
                log->slot_outcome[i] = OBSERVED_ZERO;
                break;
            }
            bool success = false;
            if (attempt <= forced_failures) {
                prev = atomic_load_explicit(&slots[i], memory_order_acquire);
            } else {
                success = atomic_compare_exchange_strong_explicit(
                    &slots[i], &prev, attachment(i), memory_order_acq_rel, memory_order_acquire);
            }
            if (success) {
                log->slot_outcome[i] = ATTACHED;
                ++count;
                break;
            }
            if (attempt == WMV_BOUND) {
                log->slot_outcome[i] = CUTOFF;
                log->cutoff_value = prev;
                return 0;
            }
        }
    }
    uint64_t addend = count == 0 ? 0 : count - 1;
    uint64_t old_refs = atomic_fetch_add_explicit(&refs, addend, memory_order_acq_rel);
    log->addend = addend;
    log->has_rmw = true;
    log->refs_old = old_refs;
    if (old_refs == UINT64_C(0) - addend) {
        log->returned_tokens = BATCH;
    }
    return 0;
}

// Replay every refs modification order compatible with the private logs.
static void check(void) {
    const struct log *reclaimer = &logs[RETIRE];
    bool slot_edges[NODES][NODES] = {{false}};
    bool cutoff = false;
    int last = -1;
    for (unsigned i = 0; i < READERS; ++i) {
        enum outcome event = reclaimer->slot_outcome[i];
        if (event != UNVISITED) {
            if (last >= 0) {
                slot_edges[last][slot_node(i)] = true;
            }
            last = (int)slot_node(i);
        }
        if (event == ATTACHED) {
            assert(logs[i].exchange_old == attachment(i));
            slot_edges[slot_node(i)][i] = true;
        }
        if (event == OBSERVED_ZERO || (event == CUTOFF && reclaimer->cutoff_value == 0)) {
            assert(logs[i].exchange_old == ACTIVE);
            slot_edges[i][slot_node(i)] = true;
        }
        if (logs[i].has_rmw) {
            slot_edges[i][refs_node(i)] = true;
        }
        cutoff |= event == CUTOFF;
    }
    assert(cutoff == !reclaimer->has_rmw);
    if (!cutoff) {
        assert(last >= 0);
        slot_edges[last][refs_node(RETIRE)] = true;
    }

    static const unsigned permutations[6][WORKERS] = {
        {0, 1, 2}, {0, 2, 1}, {1, 0, 2}, {1, 2, 0}, {2, 0, 1}, {2, 1, 0}
    };
    bool found_order = false;
    bool unsafe_return = false;
    for (unsigned order = 0; order < 6; ++order) {
        bool edges[NODES][NODES];
        for (unsigned from = 0; from < NODES; ++from) {
            for (unsigned to = 0; to < NODES; ++to) {
                edges[from][to] = slot_edges[from][to];
            }
        }
        uint64_t value = 0;
        int prior = -1;
        bool matches = true;
        for (unsigned j = 0; j < WORKERS; ++j) {
            unsigned worker = permutations[order][j];
            if (!logs[worker].has_rmw) {
                continue;
            }
            if (logs[worker].refs_old != value) {
                matches = false;
                break;
            }
            if (prior >= 0) {
                edges[prior][refs_node(worker)] = true;
            }
            prior = (int)refs_node(worker);
            value = worker == RETIRE ? value + reclaimer->addend : value - UINT64_C(1);
        }
        if (!matches) {
            continue;
        }
        for (unsigned via = 0; via < NODES; ++via) {
            for (unsigned from = 0; from < NODES; ++from) {
                for (unsigned to = 0; to < NODES; ++to) {
                    edges[from][to] |= edges[from][via] && edges[via][to];
                }
            }
        }
        bool cycle = false;
        for (unsigned node = 0; node < NODES; ++node) {
            cycle |= edges[node][node];
        }
        if (cycle) {
            continue;
        }
        found_order = true;
        for (unsigned worker = 0; worker < WORKERS; ++worker) {
            if (logs[worker].returned_tokens != 0) {
                for (unsigned reader = 0; reader < READERS; ++reader) {
                    unsafe_return |= !edges[reader][refs_node(worker)];
                }
            }
        }
    }
    assert(found_order);
    unsigned returns = 0;
    for (unsigned worker = 0; worker < WORKERS; ++worker) {
        if (logs[worker].returned_tokens != 0) {
            assert(logs[worker].returned_tokens == BATCH);
            ++returns;
        }
    }
    uint64_t final_refs = cutoff ? 0 : atomic_load_explicit(&refs, memory_order_relaxed);
    assert(!unsafe_return && "RETURN without both exchanges happens-before");
    assert(returns <= 1);
    if (!cutoff) {
        assert(returns == 1);
        assert(final_refs == 0);
    }
}

int main(void) {
    pthread_t threads[WORKERS];
    for (unsigned i = 0; i < READERS; ++i) {
        assert(pthread_create(&threads[i], 0, leave, &worker_id[i]) == 0);
    }
    assert(pthread_create(&threads[RETIRE], 0, retire, 0) == 0);
    for (unsigned i = 0; i < WORKERS; ++i) {
        assert(pthread_join(threads[i], 0) == 0);
    }
    check();
    return 0;
}
