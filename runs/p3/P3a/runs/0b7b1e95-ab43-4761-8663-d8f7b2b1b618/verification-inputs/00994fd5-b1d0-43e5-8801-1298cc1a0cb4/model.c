#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied"
#elif WMV_BOUND != 2
#error "The baseline has exactly two registered readers"
#endif

#ifndef GLOBAL_ANNOUNCE_ORDER
#define GLOBAL_ANNOUNCE_ORDER memory_order_release
#endif
#ifndef GLOBAL_READ_ORDER
#define GLOBAL_READ_ORDER memory_order_acquire
#endif

static _Atomic(uint32_t) copy_id = 0;
static _Atomic(uint32_t) copy[2] = {0, 0};
static _Atomic(uint32_t) writer_version = 2;
static _Atomic(uint32_t) global_version = 0;

enum branch { ORIGINAL, COPY };

struct observation {
    enum branch selected;
    uint32_t first;
    uint32_t second;
};

static void *writer(void *unused)
{
    (void)unused;
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy[0], 1, memory_order_relaxed);
    atomic_store_explicit(&copy[1], 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, GLOBAL_ANNOUNCE_ORDER);
    return NULL;
}

static struct observation read_section(void)
{
    uint32_t local = atomic_load_explicit(&global_version, GLOBAL_READ_ORDER);
    uint32_t link = atomic_load_explicit(&copy_id, memory_order_relaxed);

    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        uint32_t first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        uint32_t second = atomic_load_explicit(&copy[1], memory_order_relaxed);
        return (struct observation){COPY, first, second};
    }
    return (struct observation){ORIGINAL, 0, 0};
}

static void *reader(void *out)
{
    struct observation *observed = out;
    *observed = read_section();
    return NULL;
}

static void check_observation(struct observation observed)
{
    assert((observed.selected == ORIGINAL && observed.first == 0 && observed.second == 0) ||
           (observed.selected == COPY && observed.first == 1 && observed.second == 1));
}

int main(void)
{
    pthread_t publisher;
    pthread_t readers[WMV_BOUND];
    struct observation observations[WMV_BOUND];

    if (pthread_create(&publisher, NULL, writer, NULL) != 0 ||
        pthread_create(&readers[0], NULL, reader, &observations[0]) != 0 ||
        pthread_create(&readers[1], NULL, reader, &observations[1]) != 0) {
        return 1;
    }
    if (pthread_join(publisher, NULL) != 0 ||
        pthread_join(readers[0], NULL) != 0 ||
        pthread_join(readers[1], NULL) != 0) {
        return 1;
    }

    check_observation(observations[0]);
    check_observation(observations[1]);
    return 0;
}
