#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be supplied by the verifier"
#endif

_Static_assert(WMV_BOUND == 1,
               "One announce and one section per reader in this snapshot");

/* Set these per event from the case contract before model checking. */
#define WRITE_COPY_ID_ORDER memory_order_relaxed
#define WRITE_COPY_0_ORDER memory_order_relaxed
#define WRITE_COPY_1_ORDER memory_order_relaxed
#define WRITE_WRITER_VERSION_ORDER memory_order_relaxed
#define WRITE_GLOBAL_VERSION_ORDER memory_order_release
#define READ_GLOBAL_VERSION_ORDER memory_order_acquire
#define READ_COPY_ID_ORDER memory_order_relaxed
#define READ_WRITER_VERSION_ORDER memory_order_relaxed
#define READ_COPY_0_ORDER memory_order_relaxed
#define READ_COPY_1_ORDER memory_order_relaxed

enum { NO_ANNOUNCE = 0, PUBLISHED_VERSION = 1, UNPUBLISHED_VERSION = 2 };
enum { NO_COPY = 0, COPY_LINK = 1 };
enum selection { ORIGINAL, COPY };

static atomic_int copy_id = NO_COPY;
static atomic_int copy[2] = { 0, 0 };
static atomic_int global_version = NO_ANNOUNCE;
static atomic_int writer_version = UNPUBLISHED_VERSION;

static void *writer(void *unused)
{
    (void)unused;
    atomic_store_explicit(&copy_id, COPY_LINK, WRITE_COPY_ID_ORDER);
    atomic_store_explicit(&copy[0], 1, WRITE_COPY_0_ORDER);
    atomic_store_explicit(&copy[1], 1, WRITE_COPY_1_ORDER);
    atomic_store_explicit(&writer_version, PUBLISHED_VERSION,
                          WRITE_WRITER_VERSION_ORDER);
    atomic_store_explicit(&global_version, PUBLISHED_VERSION,
                          WRITE_GLOBAL_VERSION_ORDER);
    return 0;
}

static void *reader(void *unused)
{
    (void)unused;
    int local = atomic_load_explicit(&global_version, READ_GLOBAL_VERSION_ORDER);
    int link = atomic_load_explicit(&copy_id, READ_COPY_ID_ORDER);

    enum selection selected;
    int first;
    int second;
    if (local != NO_ANNOUNCE && link == COPY_LINK &&
        atomic_load_explicit(&writer_version, READ_WRITER_VERSION_ORDER) <= local) {
        selected = COPY;
        first = atomic_load_explicit(&copy[0], READ_COPY_0_ORDER);
        second = atomic_load_explicit(&copy[1], READ_COPY_1_ORDER);
    } else {
        selected = ORIGINAL;
        first = 0;
        second = 0;
    }

    assert((selected == ORIGINAL && first == 0 && second == 0) ||
           (selected == COPY && first == 1 && second == 1));
    return 0;
}

int main(void)
{
    pthread_t announce;
    pthread_t reader_a;
    pthread_t reader_b;
    pthread_create(&announce, 0, writer, 0);
    pthread_create(&reader_a, 0, reader, 0);
    pthread_create(&reader_b, 0, reader, 0);

    pthread_join(announce, 0);
    pthread_join(reader_a, 0);
    pthread_join(reader_b, 0);
    return 0;
}
