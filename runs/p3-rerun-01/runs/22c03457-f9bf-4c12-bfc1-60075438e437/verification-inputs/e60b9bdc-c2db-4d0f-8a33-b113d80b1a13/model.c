#include <assert.h>
#include <stdatomic.h>
#ifndef WMV_BOUND
#error WMV_BOUND is required
#endif
_Static_assert(WMV_BOUND > 0, "positive verifier bound");

extern int __VERIFIER_nondet_int(void);
static atomic_int x;

int main(void) {
    int limit = __VERIFIER_nondet_int();
    if (limit < 0 || limit > 3) {
        return 0;
    }
    for (int i = 0; i < limit; ++i) {
        atomic_fetch_add_explicit(&x, 1, memory_order_relaxed);
    }
    assert(atomic_load_explicit(&x, memory_order_relaxed) == limit);
    return 0;
}