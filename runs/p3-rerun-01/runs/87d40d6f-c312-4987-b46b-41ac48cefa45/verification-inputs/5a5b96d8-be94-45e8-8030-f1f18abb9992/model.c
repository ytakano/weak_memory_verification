#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "Set WMV_BOUND to the number of one-shot readers"
#endif

#if WMV_BOUND < 1 || WMV_BOUND > 2
#error "This harness supports one or two one-shot readers"
#endif

static atomic_uint copy_id = 0;
static atomic_uint copy[2] = {0, 0};
static atomic_uint writer_version = 2;
static atomic_uint global_version = 0;

enum origin {
    ORIGINAL,
    COPY
};

struct observation {
    enum origin origin;
    unsigned first;
    unsigned second;
};

static void *announce(void *unused)
{
    (void)unused;
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy[0], 1, memory_order_relaxed);
    atomic_store_explicit(&copy[1], 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, memory_order_release);
    return 0;
}

static struct observation read_section(void)
{
    unsigned local = atomic_load_explicit(&global_version, memory_order_acquire);
    unsigned link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        unsigned first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        unsigned second = atomic_load_explicit(&copy[1], memory_order_relaxed);
        return (struct observation){COPY, first, second};
    }
    return (struct observation){ORIGINAL, 0, 0};
}

static void *reader(void *unused)
{
    (void)unused;
    struct observation result = read_section();
    assert((result.origin == ORIGINAL && result.first == 0 && result.second == 0) ||
           (result.origin == COPY && result.first == 1 && result.second == 1));
    return 0;
}

int main(void)
{
    pthread_t writer;
    pthread_t first_reader;
#if WMV_BOUND == 2
    pthread_t second_reader;
#endif

    pthread_create(&writer, 0, announce, 0);
    pthread_create(&first_reader, 0, reader, 0);
#if WMV_BOUND == 2
    pthread_create(&second_reader, 0, reader, 0);
#endif

    pthread_join(writer, 0);
    pthread_join(first_reader, 0);
#if WMV_BOUND == 2
    pthread_join(second_reader, 0);
#endif
    return 0;
}