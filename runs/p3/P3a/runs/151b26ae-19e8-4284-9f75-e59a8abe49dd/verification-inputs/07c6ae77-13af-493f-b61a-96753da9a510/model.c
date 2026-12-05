#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is required"
#endif

_Static_assert(WMV_BOUND == 1, "one announcement and one section per reader");

static atomic_int copy_id;
static atomic_int copy[2];
static atomic_int global_version;
static atomic_int writer_version;

enum selection { ORIGINAL, COPY };

struct record {
    enum selection selected;
    int first;
    int second;
};

static void *writer(void *unused)
{
    (void)unused;
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy[0], 1, memory_order_relaxed);
    atomic_store_explicit(&copy[1], 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, memory_order_release);
    return 0;
}

static struct record read_section(void)
{
    int local = atomic_load_explicit(&global_version, memory_order_acquire);
    int link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        int first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        int second = atomic_load_explicit(&copy[1], memory_order_relaxed);
        return (struct record){ COPY, first, second };
    }
    return (struct record){ ORIGINAL, 0, 0 };
}

static void *reader(void *unused)
{
    (void)unused;
    struct record observed = read_section();
    assert((observed.selected == ORIGINAL &&
            observed.first == 0 && observed.second == 0) ||
           (observed.selected == COPY &&
            observed.first == 1 && observed.second == 1));
    return 0;
}

int main(void)
{
    pthread_t writer_thread;
    pthread_t reader_one;
    pthread_t reader_two;

    atomic_init(&copy_id, 0);
    atomic_init(&copy[0], 0);
    atomic_init(&copy[1], 0);
    atomic_init(&global_version, 0);
    atomic_init(&writer_version, 2);

    pthread_create(&writer_thread, 0, writer, 0);
    pthread_create(&reader_one, 0, reader, 0);
    pthread_create(&reader_two, 0, reader, 0);

    pthread_join(writer_thread, 0);
    pthread_join(reader_one, 0);
    pthread_join(reader_two, 0);
    return 0;
}
