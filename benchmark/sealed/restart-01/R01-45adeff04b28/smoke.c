#include <assert.h>
#include <stdlib.h>

#include "wfring_cas2.h"

int main(void)
{
    enum { ORDER = 4, VALUE_COUNT = 16, ATTEMPTS_PER_ACTOR = 8 };
    _Static_assert(LFATOMIC_WIDTH == 64 && LFATOMIC_BIG_WIDTH == 128, "x86-64 widths");
    _Static_assert(WFRING_DELAY == 16, "fixed delay");
    _Static_assert(WFRING_PATIENCE_ENQ == 16 && WFRING_PATIENCE_DEQ == 64, "fixed patience");

    void *storage;
    if (posix_memalign(&storage, WFRING_ALIGN, WFRING_SIZE(ORDER)) != 0)
        return EXIT_FAILURE;
    struct wfring *ring = storage;

    struct wfring_state state[2];
    wfring_init_empty(ring, ORDER);
    wfring_init_state(ring, &state[0]);
    wfring_init_state(ring, &state[1]);
    atomic_store(&state[0].next, &state[1]);
    atomic_store(&state[1].next, &state[0]);
    assert(wfring_dequeue(ring, ORDER, false, &state[0]) == WFRING_EMPTY);

    // Reinitialize for a separate history with up to eight calls of each kind per actor.
    wfring_init_empty(ring, ORDER);
    wfring_init_state(ring, &state[0]);
    wfring_init_state(ring, &state[1]);
    atomic_store(&state[0].next, &state[1]);
    atomic_store(&state[1].next, &state[0]);
    for (size_t i = 0; i < VALUE_COUNT; ++i)
        wfring_enqueue(ring, ORDER, i, false, &state[i % 2]);
    for (size_t i = 0; i < VALUE_COUNT; ++i)
        assert(wfring_dequeue(ring, ORDER, false, &state[i % 2]) == i);

    assert(VALUE_COUNT == ATTEMPTS_PER_ACTOR * 2);
    assert(state[0].currThread == &state[1] && state[1].currThread == &state[0]);
    free(ring);
    puts("checked empty, FIFO order, and both periodic cursors");
}
