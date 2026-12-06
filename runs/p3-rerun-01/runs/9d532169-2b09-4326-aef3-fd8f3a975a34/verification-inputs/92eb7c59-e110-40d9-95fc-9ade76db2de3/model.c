#include <assert.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be defined by the driver"
#endif
_Static_assert(WMV_BOUND == 3, "case P1-2Z4H requires exactly three");

static atomic_int counter = 0;

int main(void) {
    int prior;
    for (int trial = 1; ; ++trial) {
        prior = atomic_fetch_add_explicit(&counter, 1, memory_order_relaxed);
        if (trial == WMV_BOUND)
            break;
    }
    assert(prior != 2);
    return 0;
}
