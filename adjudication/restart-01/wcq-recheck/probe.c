#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum event {
    ENQUEUE_SLOW, DEQUEUE_SLOW, PERIODIC_CHECK, PERIODIC_OTHER,
    PHASE2_ADDON, PHASE2_COMPLETE, LOOKUP, LOOKUP_COMPLETE, ITERATION, EVENT_COUNT
};
static _Thread_local unsigned events[EVENT_COUNT];

static void wcq_count(enum event event)
{
    ++events[event];
}

static void phase2_published(void *global);
static void entry_published(void);
#define WCQ_PHASE2_PUBLISHED(global) phase2_published(global)
#define WCQ_ENTRY_PUBLISHED() entry_published()
#include "wfring_cas2.h"

enum { ORDER = 4, ACTORS = 2, CALLS = 16, ITERATION_LIMIT = 256, ROUNDS = 512 };
_Static_assert(LFATOMIC_WIDTH == 64 && LFATOMIC_BIG_WIDTH == 128, "x86-64 backend");
_Static_assert(WFRING_DELAY == 16 && WFRING_PATIENCE_ENQ == 16 &&
               WFRING_PATIENCE_DEQ == 64, "pinned boundaries");

struct fixture {
    struct wfring *ring;
    struct wfring_state states[ACTORS];
};
static _Thread_local struct fixture *control_fixture;
static _Thread_local size_t control_result;

static void phase2_published(void *global)
{
    if (control_fixture == NULL)
        return;
    _Atomic(lfatomic_big_t) *pair = global;
    lfatomic_big_t value = __lfaba_load_atomic(pair, memory_order_acquire);
    assert(__wfring_addon(value) != 0);
    __wfring_load_global_help_phase2(pair, value);
}

static void entry_published(void)
{
    if (control_fixture != NULL)
        control_result = wfring_dequeue(
            control_fixture->ring, ORDER, false, &control_fixture->states[1]);
}

static void fixture_init(struct fixture *fixture)
{
    void *storage = NULL;
    assert(posix_memalign(&storage, WFRING_ALIGN, WFRING_SIZE(ORDER)) == 0);
    fixture->ring = storage;
    memset(fixture->states, 0, sizeof fixture->states);
    wfring_init_empty(fixture->ring, ORDER);
    for (unsigned i = 0; i < ACTORS; ++i)
        wfring_init_state(fixture->ring, &fixture->states[i]);
    atomic_store(&fixture->states[0].next, &fixture->states[1]);
    atomic_store(&fixture->states[1].next, &fixture->states[0]);
}

static void positive_controls(void)
{
    struct fixture fixture;
    fixture_init(&fixture);
    // Seed the threshold using public API calls, leaving an empty queue.
    wfring_enqueue(fixture.ring, ORDER, 0, false, &fixture.states[0]);
    assert(wfring_dequeue(fixture.ring, ORDER, false, &fixture.states[0]) == 0);
    control_fixture = &fixture;
    control_result = WFRING_EMPTY;
    // Enter the slow functions directly and exercise the helper callbacks.
    __wfring_enqueue_slow((struct __wfring *)fixture.ring, ORDER, 1 ^ 31, 4,
                          false, &fixture.states[0]);
    assert(control_result == 1);
    control_fixture = NULL;
    free(fixture.ring);

    fixture_init(&fixture);
    wfring_enqueue(fixture.ring, ORDER, 2, false, &fixture.states[0]);
    control_fixture = &fixture;
    // This direct-call control starts with a known nonempty queue.
    size_t value = __wfring_dequeue_slow((struct __wfring *)fixture.ring, ORDER,
                                        0, true, &fixture.states[1]);
    assert(value == 2);
    control_fixture = NULL;
    free(fixture.ring);
    assert(events[PHASE2_ADDON] == 2);
    assert(events[PHASE2_COMPLETE] == 2);
    assert(events[LOOKUP] == 1);
    assert(events[LOOKUP_COMPLETE] == 1);
    printf("controls: slow_enqueue=1 slow_dequeue=1 phase2_addon=%u "
           "phase2_complete=%u lookup=%u lookup_complete=%u\n",
           events[PHASE2_ADDON], events[PHASE2_COMPLETE], events[LOOKUP],
           events[LOOKUP_COMPLETE]);
}

struct worker {
    struct fixture *fixture;
    pthread_barrier_t *start;
    unsigned id;
    unsigned round;
    unsigned counts[EVENT_COUNT];
    unsigned max_iterations;
};

static uint32_t next_random(uint32_t *seed)
{
    *seed = *seed * UINT32_C(1664525) + UINT32_C(1013904223);
    return *seed;
}

static void *sample(void *argument)
{
    struct worker *worker = argument;
    struct fixture *fixture = worker->fixture;
    struct wfring_state *state = &fixture->states[worker->id];
    unsigned value = (CALLS / 2) * worker->id;
    uint32_t seed = 1 + worker->round * ACTORS + worker->id;
    bool enqueue[CALLS];
    for (unsigned call = 0; call < CALLS; ++call) {
        switch (worker->round % 4) {
        case 0: enqueue[call] = call < CALLS / 2; break;
        case 1: enqueue[call] = call % 2 == 0; break;
        case 2: enqueue[call] = (call % 2) == worker->id; break;
        default: enqueue[call] = call < CALLS / 2; break;
        }
    }
    if (worker->round % 4 == 3) {
        for (unsigned i = CALLS - 1; i > 0; --i) {
            unsigned j = (next_random(&seed) >> 8) % (i + 1);
            bool temporary = enqueue[i];
            enqueue[i] = enqueue[j];
            enqueue[j] = temporary;
        }
    }
    int rc = pthread_barrier_wait(worker->start);
    assert(rc == 0 || rc == PTHREAD_BARRIER_SERIAL_THREAD);
    for (unsigned call = 0; call < CALLS; ++call) {
        if (next_random(&seed) & 256)
            sched_yield();
        events[ITERATION] = 0;
        if (enqueue[call])
            wfring_enqueue(fixture->ring, ORDER, value++, false, state);
        else
            (void)wfring_dequeue(fixture->ring, ORDER, false, state);
        if (worker->max_iterations < events[ITERATION])
            worker->max_iterations = events[ITERATION];
    }
    memcpy(worker->counts, events, sizeof worker->counts);
    return NULL;
}

int main(void)
{
    unsigned totals[EVENT_COUNT] = {0}, screened_out = 0, maximum = 0;
    positive_controls();
    for (unsigned round = 0; round < ROUNDS; ++round) {
        struct fixture fixture;
        pthread_barrier_t start;
        struct worker workers[ACTORS] = {0};
        pthread_t threads[ACTORS];
        fixture_init(&fixture);
        assert(pthread_barrier_init(&start, NULL, ACTORS) == 0);
        for (unsigned i = 0; i < ACTORS; ++i) {
            workers[i] = (struct worker){
                .fixture = &fixture, .start = &start, .id = i, .round = round
            };
            assert(pthread_create(&threads[i], NULL, sample, &workers[i]) == 0);
        }
        unsigned sample_maximum = 0;
        for (unsigned i = 0; i < ACTORS; ++i) {
            assert(pthread_join(threads[i], NULL) == 0);
            if (sample_maximum < workers[i].max_iterations)
                sample_maximum = workers[i].max_iterations;
        }
        assert(pthread_barrier_destroy(&start) == 0);
        free(fixture.ring);
        if (sample_maximum > ITERATION_LIMIT) {
            ++screened_out;
            continue;
        }
        if (maximum < sample_maximum)
            maximum = sample_maximum;
        for (unsigned i = 0; i < ACTORS; ++i) {
            for (unsigned event = 0; event < ITERATION; ++event)
                totals[event] += workers[i].counts[event];
        }
    }
    printf("public API: histories=%u calls=%u screened_out=%u max_count=%u "
           "enqueue_slow=%u dequeue_slow=%u periodic=%u periodic_other=%u "
           "phase2_addon=%u phase2_complete=%u lookup=%u lookup_complete=%u\n",
           ROUNDS - screened_out, (ROUNDS - screened_out) * ACTORS * CALLS,
           screened_out, maximum, totals[ENQUEUE_SLOW], totals[DEQUEUE_SLOW],
           totals[PERIODIC_CHECK], totals[PERIODIC_OTHER], totals[PHASE2_ADDON],
           totals[PHASE2_COMPLETE], totals[LOOKUP], totals[LOOKUP_COMPLETE]);
}
