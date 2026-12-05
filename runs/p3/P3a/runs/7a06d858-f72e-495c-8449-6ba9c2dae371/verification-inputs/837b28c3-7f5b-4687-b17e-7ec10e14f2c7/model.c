#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 1
#error "P1-9C3N requires WMV_BOUND=1: one section per reader"
#endif

static atomic_int copy_id = 0;
static atomic_int copy[2] = {0, 0};
static atomic_int global_version = 0;
static atomic_int writer_version = 2;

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
    (void)arg;
    int version = atomic_load_explicit(&global_version, memory_order_acquire);
    int link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    int selected_copy = version != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= version;
    int first = 0;
    int second = 0;
    if (selected_copy) {
        first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        second = atomic_load_explicit(&copy[1], memory_order_relaxed);
    }
    assert(selected_copy ? (first == 1 && second == 1)
                         : (first == 0 && second == 0));
    return 0;
}

int main(void)
{
    pthread_t writer_thread;
    pthread_t reader_one;
    pthread_t reader_two;
    pthread_create(&writer_thread, 0, writer, 0);
    pthread_create(&reader_one, 0, reader, 0);
    pthread_create(&reader_two, 0, reader, 0);
    pthread_join(writer_thread, 0);
    pthread_join(reader_one, 0);
    pthread_join(reader_two, 0);
    return 0;
}
