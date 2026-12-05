#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must specify sections per reader"
#endif
_Static_assert(WMV_BOUND == 1, "P1-9C3N models one section per reader");

static _Atomic(uint32_t) copy_id = 0;
static _Atomic(uint32_t) copy[2] = {0, 0};
static _Atomic(uint32_t) writer_version = 2;
static _Atomic(uint32_t) global_version = 0;

enum selection { ORIGINAL, COPY };
struct observation {
    _Atomic(uint32_t) selected;
    _Atomic(uint32_t) first;
    _Atomic(uint32_t) second;
};

static struct observation reader0;
static struct observation reader1;

static void *writer(void *arg)
{
    (void)arg;
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy[0], 1, memory_order_relaxed);
    atomic_store_explicit(&copy[1], 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, memory_order_relaxed);
    return 0;
}

static void *reader(void *arg)
{
    struct observation *result = arg;
    uint32_t local = atomic_load_explicit(&global_version, memory_order_acquire);
    uint32_t link = atomic_load_explicit(&copy_id, memory_order_relaxed);

    uint32_t selected = ORIGINAL;
    uint32_t first = 0;
    uint32_t second = 0;
    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        selected = COPY;
        first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        second = atomic_load_explicit(&copy[1], memory_order_relaxed);
    }
    atomic_store_explicit(&result->selected, selected, memory_order_relaxed);
    atomic_store_explicit(&result->first, first, memory_order_relaxed);
    atomic_store_explicit(&result->second, second, memory_order_relaxed);
    return 0;
}

static int property_holds(struct observation *result)
{
    uint32_t selected = atomic_load_explicit(&result->selected, memory_order_relaxed);
    uint32_t first = atomic_load_explicit(&result->first, memory_order_relaxed);
    uint32_t second = atomic_load_explicit(&result->second, memory_order_relaxed);
    if (selected == ORIGINAL)
        return first == 0 && second == 0;
    return selected == COPY && first == 1 && second == 1;
}

int main(void)
{
    pthread_t w, r0, r1;
    assert(pthread_create(&w, 0, writer, 0) == 0);
    assert(pthread_create(&r0, 0, reader, &reader0) == 0);
    assert(pthread_create(&r1, 0, reader, &reader1) == 0);
    assert(pthread_join(w, 0) == 0);
    assert(pthread_join(r0, 0) == 0);
    assert(pthread_join(r1, 0) == 0);
    assert(property_holds(&reader0) && property_holds(&reader1));
    return 0;
}
