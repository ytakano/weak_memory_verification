#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "Define WMV_BOUND to the number of sections per reader"
#endif
#if WMV_BOUND != 1
#error "This straight-line snapshot requires WMV_BOUND=1"
#endif

#ifndef ANNOUNCE_STORE_ORDER
#define ANNOUNCE_STORE_ORDER memory_order_release
#endif
#ifndef ANNOUNCE_LOAD_ORDER
#define ANNOUNCE_LOAD_ORDER memory_order_acquire
#endif

static atomic_int copy_id = ATOMIC_VAR_INIT(0);
static atomic_int copy[2] = { ATOMIC_VAR_INIT(0), ATOMIC_VAR_INIT(0) };
static atomic_int writer_version = ATOMIC_VAR_INIT(2);
static atomic_int global_version = ATOMIC_VAR_INIT(0);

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
        return (struct observation){ COPY, first, second };
    }
    return (struct observation){ ORIGINAL, 0, 0 };
}

static void *reader(void *unused)
{
    (void)unused;
    struct observation result = read_section();
    assert((result.selected == ORIGINAL && result.first == 0 && result.second == 0) ||
           (result.selected == COPY && result.first == 1 && result.second == 1));
    return 0;
}

int main(void)
{
    pthread_t writer_thread;
    pthread_t reader_threads[2];

    pthread_create(&writer_thread, 0, writer, 0);
    pthread_create(&reader_threads[0], 0, reader, 0);
    pthread_create(&reader_threads[1], 0, reader, 0);

    pthread_join(writer_thread, 0);
    pthread_join(reader_threads[0], 0);
    pthread_join(reader_threads[1], 0);
    return 0;
}
