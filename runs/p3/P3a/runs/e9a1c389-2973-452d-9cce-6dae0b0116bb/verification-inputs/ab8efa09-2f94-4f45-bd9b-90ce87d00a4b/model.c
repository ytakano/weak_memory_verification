#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must specify the number of read sections per reader"
#endif
_Static_assert(WMV_BOUND == 1, "This harness models exactly one read section per reader");

static atomic_int copy_id, copy0, copy1, writer_version, global_version;
static const int original[2] = {0, 0};

enum selection { ORIGINAL, COPY };
struct observation {
    enum selection selected;
    int first;
    int second;
};
static struct observation results[2];

static void *writer(void *unused)
{
    (void)unused;
    atomic_store_explicit(&copy_id, 1, memory_order_relaxed);
    atomic_store_explicit(&copy0, 1, memory_order_relaxed);
    atomic_store_explicit(&copy1, 1, memory_order_relaxed);
    atomic_store_explicit(&writer_version, 1, memory_order_relaxed);
    atomic_store_explicit(&global_version, 1, memory_order_relaxed);
    return 0;
}

static void *reader(void *arg)
{
    struct observation *out = arg;
    int local = atomic_load_explicit(&global_version, memory_order_acquire);
    int link = atomic_load_explicit(&copy_id, memory_order_relaxed);
    if (local != 0 && link == 1 &&
        atomic_load_explicit(&writer_version, memory_order_relaxed) <= local) {
        out->selected = COPY;
        out->first = atomic_load_explicit(&copy0, memory_order_relaxed);
        out->second = atomic_load_explicit(&copy1, memory_order_relaxed);
    } else {
        out->selected = ORIGINAL;
        out->first = original[0];
        out->second = original[1];
    }
    return 0;
}

static void check(const struct observation *out)
{
    assert((out->selected == ORIGINAL && out->first == 0 && out->second == 0) ||
           (out->selected == COPY && out->first == 1 && out->second == 1));
}

int main(void)
{
    atomic_init(&copy_id, 0);
    atomic_init(&copy0, 0);
    atomic_init(&copy1, 0);
    atomic_init(&writer_version, 2);
    atomic_init(&global_version, 0);

    pthread_t w, r0, r1;
    if (pthread_create(&w, 0, writer, 0) != 0) return 1;
    if (pthread_create(&r0, 0, reader, &results[0]) != 0) return 1;
    if (pthread_create(&r1, 0, reader, &results[1]) != 0) return 1;

    if (pthread_join(w, 0) != 0) return 1;
    if (pthread_join(r0, 0) != 0) return 1;
    if (pthread_join(r1, 0) != 0) return 1;
    check(&results[0]);
    check(&results[1]);
    return 0;
}