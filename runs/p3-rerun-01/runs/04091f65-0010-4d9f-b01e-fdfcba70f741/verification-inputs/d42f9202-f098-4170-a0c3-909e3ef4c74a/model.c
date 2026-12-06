#include <assert.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "the verification driver must define WMV_BOUND"
#endif

_Static_assert(WMV_BOUND == 3, "P1-7S6B uses three attempts");
extern int __VERIFIER_nondet_int(void);

static atomic_int observations = 0;

static void poll(void) {
    for (int trial = 1; ; ++trial) {
        atomic_fetch_add_explicit(&observations, 1, memory_order_relaxed);
        if (__VERIFIER_nondet_int() || trial == WMV_BOUND)
            return;
    }
}

int main(void) {
    for (int attempt = 1; ; ++attempt) {
        poll();
        if (__VERIFIER_nondet_int() || attempt == WMV_BOUND)
            break;
    }
    assert(atomic_load_explicit(&observations, memory_order_relaxed) != 9);
    return 0;
}