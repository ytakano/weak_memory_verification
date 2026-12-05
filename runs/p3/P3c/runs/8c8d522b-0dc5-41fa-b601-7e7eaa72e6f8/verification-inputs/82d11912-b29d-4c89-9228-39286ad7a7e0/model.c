#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 3
#error "P1-8F7A requires a bound of 3"
#endif

enum { BATCH = 7 };
static const uint64_t attachment[2] = { 2, 3 };
static _Atomic uint64_t slots[2];
static _Atomic uint64_t refs;

struct reader_result {
    uint64_t previous_slot;
    uint64_t previous_refs;
    unsigned returned_tokens;
};
struct reclaimer_result {
    unsigned attempts[2];
    unsigned attached;
    bool cutoff;
    uint64_t previous_refs;
    unsigned returned_tokens;
};
static struct reader_result readers[2];
static struct reclaimer_result reclaimer;

static void *leave(void *arg) {
    unsigned i = *(const unsigned *)arg;
    struct reader_result r = {0};
    r.previous_slot = atomic_exchange_explicit(&slots[i], 0, memory_order_seq_cst);
    if (r.previous_slot == attachment[i]) {
        r.previous_refs = atomic_fetch_sub_explicit(&refs, (uint64_t)1, memory_order_acq_rel);
        if (r.previous_refs == 1)
            r.returned_tokens = BATCH;
    }
    readers[i] = r;
    return 0;
}

static void *retire(void *arg) {
    (void)arg;
    struct reclaimer_result r = {0};
    for (unsigned i = 0; i < 2; ++i) {
        uint64_t prev = atomic_load_explicit(&slots[i], memory_order_acquire);
        while (prev != 0) {
            ++r.attempts[i];
            if (atomic_compare_exchange_weak_explicit(
                    &slots[i], &prev, attachment[i], memory_order_acq_rel, memory_order_acquire)) {
                ++r.attached;
                break;
            }
            if (r.attempts[i] == WMV_BOUND) {
                r.cutoff = true;
                reclaimer = r;
                return 0;
            }
        }
    }
    uint64_t added = r.attached > 0 ? (uint64_t)(r.attached - 1) : 0;
    r.previous_refs = atomic_fetch_add_explicit(&refs, added, memory_order_acq_rel);
    if (r.previous_refs == (uint64_t)0 - added)
        r.returned_tokens = BATCH;
    reclaimer = r;
    return 0;
}

int main(void) {
    static const unsigned ids[2] = {0, 1};
    pthread_t r[2], w;
    atomic_init(&slots[0], 1);
    atomic_init(&slots[1], 1);
    atomic_init(&refs, 0);
    pthread_create(&w, 0, retire, 0);
    pthread_create(&r[0], 0, leave, (void *)&ids[0]);
    pthread_create(&r[1], 0, leave, (void *)&ids[1]);
    pthread_join(w, 0);
    pthread_join(r[0], 0);
    pthread_join(r[1], 0);

    uint64_t final_refs = atomic_load_explicit(&refs, memory_order_relaxed);
    bool witness =
        !reclaimer.cutoff && reclaimer.attached == 2 &&
        reclaimer.attempts[0] == 1 && reclaimer.attempts[1] == 1 &&
        reclaimer.previous_refs == 0 && reclaimer.returned_tokens == 0 &&
        readers[0].previous_slot == attachment[0] &&
        readers[1].previous_slot == attachment[1] &&
        readers[0].previous_refs == 1 && readers[0].returned_tokens == BATCH &&
        readers[1].previous_refs == 0 && readers[1].returned_tokens == 0 &&
        final_refs == UINT64_MAX;
    assert(!witness);
    return 0;
}
