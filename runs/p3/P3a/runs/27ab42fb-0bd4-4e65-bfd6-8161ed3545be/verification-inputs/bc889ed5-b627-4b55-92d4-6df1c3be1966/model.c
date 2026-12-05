#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#if !defined(WMV_BOUND) || WMV_BOUND != 1
#error "WMV_BOUND must be 1 for one announce and one section per reader"
#endif

static atomic_int copy_id;
static atomic_int copy_data[2];
static atomic_int writer_version;
static atomic_int global_version;

enum selection { ORIGINAL, COPY };

struct observation {
    atomic_int selection;
    atomic_int first;
    atomic_int second;
};

static struct observation reader_a;
static struct observation reader_b;

static void *writer(void *arg) {
    (void)arg;
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy_data[0], 1, memory_order_relaxed);
    atomic_store_explicit(&copy_data[1], 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, memory_order_release);
    return 0;
}

static void *reader(void *arg) {
    struct observation *out = arg;
    int local = atomic_load_explicit(&global_version, memory_order_acquire);
    int link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        int first = atomic_load_explicit(&copy_data[0], memory_order_relaxed);
        int second = atomic_load_explicit(&copy_data[1], memory_order_relaxed);
        atomic_store_explicit(&out->selection, COPY, memory_order_relaxed);
        atomic_store_explicit(&out->first, first, memory_order_relaxed);
        atomic_store_explicit(&out->second, second, memory_order_relaxed);
    } else {
        atomic_store_explicit(&out->selection, ORIGINAL, memory_order_relaxed);
        atomic_store_explicit(&out->first, 0, memory_order_relaxed);
        atomic_store_explicit(&out->second, 0, memory_order_relaxed);
    }
    return 0;
}

static void check(const struct observation *out) {
    int selection = atomic_load_explicit(&out->selection, memory_order_relaxed);
    int first = atomic_load_explicit(&out->first, memory_order_relaxed);
    int second = atomic_load_explicit(&out->second, memory_order_relaxed);
    assert((selection == ORIGINAL && first == 0 && second == 0) ||
           (selection == COPY && first == 1 && second == 1));
}

int main(void) {
    atomic_init(&copy_id, 0);
    atomic_init(&copy_data[0], 0);
    atomic_init(&copy_data[1], 0);
    atomic_init(&writer_version, 2);
    atomic_init(&global_version, 0);

    pthread_t writer_thread, first_reader, second_reader;
    int created_writer = pthread_create(&writer_thread, 0, writer, 0);
    int created_first = pthread_create(&first_reader, 0, reader, &reader_a);
    int created_second = pthread_create(&second_reader, 0, reader, &reader_b);
    assert(created_writer == 0 && created_first == 0 && created_second == 0);

    pthread_join(writer_thread, 0);
    pthread_join(first_reader, 0);
    pthread_join(second_reader, 0);
    check(&reader_a);
    check(&reader_b);
    return 0;
}
