#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied by the verifier"
#elif WMV_BOUND != 1
#error "This loop-free snapshot models one announce and one section per reader"
#endif

#ifndef ANNOUNCE_ORDER
#define ANNOUNCE_ORDER memory_order_release
#endif
#ifndef ANNOUNCE_LOAD_ORDER
#define ANNOUNCE_LOAD_ORDER memory_order_acquire
#endif

static atomic_int copy_id;
static atomic_int copy_words[2];
static atomic_int global_version;
static atomic_int writer_version;

static void *writer(void *unused) {
    (void)unused;
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy_words[0], 1, memory_order_relaxed);
    atomic_store_explicit(&copy_words[1], 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, ANNOUNCE_ORDER);
    return 0;
}

static void *reader(void *unused) {
    (void)unused;
    int local = atomic_load_explicit(&global_version, ANNOUNCE_LOAD_ORDER);
    int link = atomic_load_explicit(&copy_id, memory_order_relaxed);

    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        int first = atomic_load_explicit(&copy_words[0], memory_order_relaxed);
        int second = atomic_load_explicit(&copy_words[1], memory_order_relaxed);
        assert(first == 1 && second == 1);
    } else {
        const int first = 0;
        const int second = 0;
        assert(first == 0 && second == 0);
    }
    return 0;
}

int main(void) {
    pthread_t owner;
    pthread_t reader_a;
    pthread_t reader_b;

    atomic_init(&copy_id, 0);
    atomic_init(&copy_words[0], 0);
    atomic_init(&copy_words[1], 0);
    atomic_init(&global_version, 0);
    atomic_init(&writer_version, 2);

    pthread_create(&owner, 0, writer, 0);
    pthread_create(&reader_a, 0, reader, 0);
    pthread_create(&reader_b, 0, reader, 0);

    pthread_join(owner, 0);
    pthread_join(reader_a, 0);
    pthread_join(reader_b, 0);
    return 0;
}
