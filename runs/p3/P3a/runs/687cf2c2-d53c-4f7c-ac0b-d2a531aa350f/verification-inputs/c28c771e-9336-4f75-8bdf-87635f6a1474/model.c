#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must specify the number of read sections per reader"
#endif
#if WMV_BOUND != 1
#error "P1-4Q7R models exactly one read section per reader"
#endif

static atomic_int copy_id = 0;
static atomic_int copy[2] = {0, 0};
static atomic_int writer_version = 2;
static atomic_int global_version = 0;

enum selection { ORIGINAL, COPY };

static void *writer(void *unused) {
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy[0], 1, memory_order_relaxed);
    atomic_store_explicit(&copy[1], 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, memory_order_release);
    return 0;
}

static void *reader(void *unused) {
    int local = atomic_load_explicit(&global_version, memory_order_acquire);
    int link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    enum selection selected = ORIGINAL;
    int first = 0;
    int second = 0;
    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        selected = COPY;
        first = atomic_load_explicit(&copy[0], memory_order_relaxed);
        second = atomic_load_explicit(&copy[1], memory_order_relaxed);
    }
    assert((selected == ORIGINAL && first == 0 && second == 0) ||
           (selected == COPY && first == 1 && second == 1));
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
