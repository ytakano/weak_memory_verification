#include <assert.h>
#include <stdatomic.h>
#ifndef WMV_BOUND
#error WMV_BOUND must reach C preprocessing
#endif
_Static_assert(WMV_BOUND == 3, "expected the public bound");
static atomic_int count;
extern int __VERIFIER_nondet_int(void);
int main(void) {
    int limit = __VERIFIER_nondet_int();
    if (limit < 0 || limit > WMV_BOUND)
        return 0;
    if (limit == 0)
        return 0;
    for (int i = 1; ; ++i) {
        atomic_fetch_add_explicit(&count, 1, memory_order_relaxed);
        if (i == limit)
            break;
    }
    assert(atomic_load_explicit(&count, memory_order_relaxed) != WMV_BOUND);
    return 0;
}
