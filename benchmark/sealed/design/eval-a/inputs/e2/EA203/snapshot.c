#include <assert.h>
#include <limits.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdio.h>

enum { WORKERS = 3, READERS = 2, OPERATIONS = 1, RETRIES = 4, WAIT_POLLS = 3 };
enum { START = 9 };

typedef struct {
    bool writer;
    unsigned acquired;
    unsigned cut;
} Worker;

static atomic_uint state;
static atomic_uint wake_counter;
static atomic_uint sample;
static atomic_uint check;
static Worker workers[WORKERS];

static unsigned checksum(unsigned value)
{
    return value * 3u + 1u;
}

static bool wait_changed(atomic_uint *word, unsigned old, memory_order ordering)
{
    for (unsigned poll = 0; poll < WAIT_POLLS; ++poll) {
        if (atomic_load_explicit(word, ordering) != old) {
            return true;
        }
    }
    return false;
}

static bool read_lock(void)
{
    unsigned s = atomic_load_explicit(&state, memory_order_relaxed);
    for (unsigned attempt = 0; attempt < RETRIES; ++attempt) {
        if ((s & 1u) == 0) {
            if (atomic_compare_exchange_weak_explicit(
                    &state, &s, s + 2u, memory_order_acquire, memory_order_relaxed)) {
                return true;
            }
        }
        if ((s & 1u) != 0) {
            if (!wait_changed(&state, s, memory_order_relaxed)) {
                return false;
            }
            s = atomic_load_explicit(&state, memory_order_relaxed);
        }
    }
    return false;
}

static bool mark_waiter(unsigned *state_seen)
{
    return atomic_compare_exchange_strong_explicit(
        &state, state_seen, *state_seen + 1u, memory_order_relaxed, memory_order_relaxed);
}

static bool write_lock(void)
{
    unsigned s = atomic_load_explicit(&state, memory_order_relaxed);
    for (unsigned attempt = 0; attempt < RETRIES; ++attempt) {
        if (s <= 1u) {
            if (atomic_compare_exchange_strong_explicit(
                    &state, &s, UINT_MAX, memory_order_acq_rel, memory_order_relaxed)) {
                return true;
            }
            continue;
        }

        if ((s & 1u) == 0) {
            if (!mark_waiter(&s)) {
                continue;
            }
        }

        unsigned w = atomic_load_explicit(&wake_counter, memory_order_acquire);
        s = atomic_load_explicit(&state, memory_order_relaxed);
        if (s >= 2u && (s & 1u) != 0) {
            if (!wait_changed(&wake_counter, w, memory_order_acquire)) {
                return false;
            }
            s = atomic_load_explicit(&state, memory_order_relaxed);
        }
    }
    return false;
}

static void read_unlock(void)
{
    if (atomic_fetch_sub_explicit(&state, 2u, memory_order_release) == 3u) {
        atomic_fetch_add_explicit(&wake_counter, 1u, memory_order_release);
    }
}

static void write_unlock(void)
{
    atomic_store_explicit(&state, 0u, memory_order_release);
    atomic_fetch_add_explicit(&wake_counter, 1u, memory_order_release);
}

static void observe(bool writer)
{
    unsigned value = atomic_load_explicit(&sample, memory_order_relaxed);
    unsigned code = atomic_load_explicit(&check, memory_order_relaxed);
    assert(code == checksum(value));
    if (writer) {
        ++value;
        atomic_store_explicit(&sample, value, memory_order_relaxed);
        atomic_store_explicit(&check, checksum(value), memory_order_relaxed);
    }
}

static void *run_worker(void *argument)
{
    Worker *worker = argument;
    for (unsigned i = 0; i < OPERATIONS; ++i) {
        bool got_lock = worker->writer ? write_lock() : read_lock();
        if (!got_lock) {
            ++worker->cut;
            break;
        }

        observe(worker->writer);
        if (worker->writer) {
            write_unlock();
        } else {
            read_unlock();
        }
        ++worker->acquired;
    }
    return NULL;
}

int main(void)
{
    pthread_t threads[WORKERS];
    atomic_init(&state, 0);
    atomic_init(&wake_counter, 0);
    atomic_init(&sample, START);
    atomic_init(&check, checksum(START));

    for (unsigned i = 0; i < WORKERS; ++i) {
        workers[i].writer = i >= READERS;
        if (pthread_create(&threads[i], NULL, run_worker, &workers[i])) return 2;
    }
    unsigned writes = 0;
    unsigned cut = 0;
    for (unsigned i = 0; i < WORKERS; ++i) {
        if (pthread_join(threads[i], NULL)) return 2;
        if (workers[i].writer) {
            writes += workers[i].acquired;
        }
        cut += workers[i].cut;
    }
    assert(atomic_load_explicit(&sample, memory_order_relaxed) == START + writes);
    assert(atomic_load_explicit(&check, memory_order_relaxed) == checksum(START + writes));
    if (cut) puts("BOUND_REACHED");
    return 0;
}
