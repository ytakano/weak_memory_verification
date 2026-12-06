#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND is the number of readers (1 or 2)"
#endif
#if WMV_BOUND < 1 || WMV_BOUND > 2
#error "This harness has slots for one or two readers"
#endif

#ifndef ANNOUNCE_STORE_ORDER
#define ANNOUNCE_STORE_ORDER memory_order_relaxed
#endif
#ifndef ANNOUNCE_LOAD_ORDER
#define ANNOUNCE_LOAD_ORDER memory_order_acquire
#endif

static atomic_int copy_id = 0;
static atomic_int copy[2] = {0, 0};
static atomic_int writer_version = 2;
static atomic_int global_version = 0;

enum selection { ORIGINAL, COPY };

struct observation {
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
    atomic_store_explicit(&global_version, 1, ANNOUNCE_STORE_ORDER);
    return 0;
}

static struct observation read_section(void)
{
    int local = atomic_load_explicit(&global_version, ANNOUNCE_LOAD_ORDER);
    int link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        int first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        int second = atomic_load_explicit(&copy[1], memory_order_relaxed);
        return (struct observation){COPY, first, second};
    }
    return (struct observation){ORIGINAL, 0, 0};
}

static void *reader(void *unused)
{
    (void)unused;
    struct observation result = read_section();
    assert((result.selected == ORIGINAL && result.first == 0 && result.second == 0) ||
           (result.selected == COPY && result.first == 1 && result.second == 1));
    return 0;
}

static void start(pthread_t *thread, void *(*run)(void *))
{
    int status = pthread_create(thread, 0, run, 0);
    assert(status == 0);
}

static void join(pthread_t thread)
{
    int status = pthread_join(thread, 0);
    assert(status == 0);
}

int main(void)
{
    pthread_t writer_thread;
    pthread_t first_reader;
#if WMV_BOUND == 2
    pthread_t second_reader;
#endif

    start(&writer_thread, writer);
    start(&first_reader, reader);
#if WMV_BOUND == 2
    start(&second_reader, reader);
#endif

    join(writer_thread);
    join(first_reader);
#if WMV_BOUND == 2
    join(second_reader);
#endif
    return 0;
}
