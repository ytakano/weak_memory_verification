#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error WMV_BOUND must be supplied by the C conversion pipeline
#endif
#if WMV_BOUND != 1
#error P1-9C3N requires exactly one read section per reader
#endif

static atomic_uint copy_id = 0;
static atomic_uint copy[2] = {0, 0};
static atomic_uint writer_version = 2;
static atomic_uint global_version = 0;

static void *writer(void *unused) {
    atomic_store_explicit(&copy_id, 1u, memory_order_relaxed);
    atomic_store_explicit(&copy[0], 1u, memory_order_relaxed);
    atomic_store_explicit(&copy[1], 1u, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1u, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1u, memory_order_relaxed);
    return 0;
}

static void *reader(void *unused) {
    unsigned local = atomic_load_explicit(&global_version, memory_order_acquire);
    unsigned link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    unsigned first = 0u;
    unsigned second = 0u;
    int chose_copy = 0;

    if (local != 0u && link == 1u &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        chose_copy = 1;
        first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        second = atomic_load_explicit(&copy[1], memory_order_relaxed);
    }

    assert(chose_copy ? (first == 1u && second == 1u)
                      : (first == 0u && second == 0u));
    return 0;
}

int main(void) {
    pthread_t writer_thread;
    pthread_t first_reader;
    pthread_t second_reader;

    pthread_create(&writer_thread, 0, writer, 0);
    pthread_create(&first_reader, 0, reader, 0);
    pthread_create(&second_reader, 0, reader, 0);

    pthread_join(writer_thread, 0);
    pthread_join(first_reader, 0);
    pthread_join(second_reader, 0);
    return 0;
}
