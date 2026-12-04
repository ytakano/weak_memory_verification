#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>

enum { CONSUMERS = 3, POP_LIMIT = 2, REUSE = 0, RETURN_POLLS = 4 };
enum { SPANS = 2, NODES = 3, NONE = 3, ROUNDS = 2 };
enum pop_result { EMPTY, FAILED, ACQUIRED };

typedef struct {
    atomic_uint next;
    atomic_uint span;
} Node;

typedef struct {
    atomic_uint node;
    atomic_uint serial;
    atomic_uint payload;
} Span;

typedef struct {
    unsigned span;
    unsigned serial;
    unsigned payload;
} Claim;

typedef struct {
    unsigned count;
    Claim claims[POP_LIMIT];
} History;

static Node nodes[NODES];
static Span spans[SPANS];
static _Atomic uint64_t head;
static unsigned tail;
static atomic_uint returned;
static unsigned submissions[ROUNDS];
static unsigned submission_count;
static unsigned cut;
static History histories[CONSUMERS];

static uint64_t head_word(unsigned node, uint64_t version)
{
    return (version << 2) | node;
}

static unsigned head_node(uint64_t word)
{
    return (unsigned)(word & UINT64_C(3));
}

static void publish_tail(unsigned node)
{
    atomic_store_explicit(&nodes[tail].next, node, memory_order_seq_cst);
    tail = node;
}

static void enqueue(unsigned span, unsigned serial)
{
    Span *object = &spans[span];
    atomic_store_explicit(&object->serial, serial, memory_order_relaxed);
    atomic_store_explicit(&object->payload, serial * 3u + 7u, memory_order_relaxed);
    unsigned node = atomic_exchange_explicit(&object->node, NONE, memory_order_relaxed);
    assert(node < NODES);

    atomic_store_explicit(&nodes[node].span, span, memory_order_relaxed);
    atomic_store_explicit(&nodes[node].next, NONE, memory_order_relaxed);
    publish_tail(node);
    submissions[submission_count++] = span;
}

static enum pop_result pop_once(Claim *claim)
{
    uint64_t old = atomic_load_explicit(&head, memory_order_acquire);
    unsigned former_dummy = head_node(old);
    assert(former_dummy < NODES);
    unsigned next = atomic_load_explicit(&nodes[former_dummy].next, memory_order_acquire);
    if (next == NONE) {
        return EMPTY;
    }
    assert(next < NODES);

    uint64_t next_version = (old >> 2) + 1;
    uint64_t replacement = head_word(next, next_version);
    if (!atomic_compare_exchange_strong_explicit(
            &head, &old, replacement, memory_order_acq_rel, memory_order_acquire)) {
        return FAILED;
    }

    unsigned span = atomic_load_explicit(&nodes[next].span, memory_order_relaxed);
    assert(span < SPANS);
    atomic_store_explicit(&spans[span].node, former_dummy, memory_order_relaxed);
    claim->span = span;
    claim->serial = atomic_load_explicit(&spans[span].serial, memory_order_relaxed);
    claim->payload = atomic_load_explicit(&spans[span].payload, memory_order_relaxed);
    return ACQUIRED;
}

static void *producer(void *unused)
{
    (void)unused;
    enqueue(0, 1);
    for (unsigned poll = 0; poll < RETURN_POLLS; ++poll) {
        if (atomic_load_explicit(&returned, memory_order_acquire) == 1) {
            enqueue(REUSE ? 0u : 1u, 2);
            return NULL;
        }
    }
    cut = 1;
    return NULL;
}

static void *consumer(void *argument)
{
    History *history = argument;
    for (unsigned call = 0; call < POP_LIMIT; ++call) {
        Claim claim;
        if (pop_once(&claim) == ACQUIRED) {
            history->claims[history->count++] = claim;
            if (claim.span == 0u && claim.serial == 1u) {
                atomic_store_explicit(&returned, 1, memory_order_release);
            }
        }
    }
    return NULL;
}

static void observe_claim(Claim claim, unsigned counts[ROUNDS + 1])
{
    assert(claim.serial >= 1 && claim.serial <= submission_count);
    assert(claim.span == submissions[claim.serial - 1]);
    assert(claim.payload == claim.serial * 3u + 7u);
    ++counts[claim.serial];
}

static void verify_resources(void)
{
    unsigned counts[ROUNDS + 1] = {0};
    unsigned placement[NODES] = {0};
    for (unsigned thread = 0; thread < CONSUMERS; ++thread) {
        for (unsigned call = 0; call < histories[thread].count; ++call) {
            observe_claim(histories[thread].claims[call], counts);
        }
    }

    unsigned node = head_node(atomic_load_explicit(&head, memory_order_relaxed));
    assert(node < NODES);
    ++placement[node];
    unsigned current = node;
    for (unsigned i = 0; i < NODES; ++i) {
        node = atomic_load_explicit(&nodes[current].next, memory_order_relaxed);
        if (node == NONE) {
            break;
        }
        assert(node < NODES);
        assert(++placement[node] == 1);
        unsigned span = atomic_load_explicit(&nodes[node].span, memory_order_relaxed);
        assert(span < SPANS);
        Claim claim = {
            span,
            atomic_load_explicit(&spans[span].serial, memory_order_relaxed),
            atomic_load_explicit(&spans[span].payload, memory_order_relaxed)
        };
        observe_claim(claim, counts);
        current = node;
    }
    assert(current == tail);
    for (unsigned span = 0; span < SPANS; ++span) {
        node = atomic_load_explicit(&spans[span].node, memory_order_relaxed);
        if (node != NONE) {
            assert(node < NODES);
            ++placement[node];
        }
    }
    for (unsigned i = 0; i < NODES; ++i) {
        assert(placement[i] == 1);
    }
    for (unsigned serial = 1; serial <= submission_count; ++serial) {
        assert(counts[serial] == 1);
    }
}

int main(void)
{
    pthread_t owner, workers[CONSUMERS];
    for (unsigned node = 0; node < NODES; ++node) {
        atomic_init(&nodes[node].span, NONE);
        atomic_init(&nodes[node].next, NONE);
    }
    for (unsigned span = 0; span < SPANS; ++span) {
        atomic_init(&spans[span].node, span + 1u);
        atomic_init(&spans[span].serial, 0);
        atomic_init(&spans[span].payload, 0);
    }
    atomic_init(&head, head_word(0, 0));
    atomic_init(&returned, 0);

    if (pthread_create(&owner, NULL, producer, NULL)) return 2;
    for (unsigned thread = 0; thread < CONSUMERS; ++thread) {
        if (pthread_create(&workers[thread], NULL, consumer, &histories[thread])) return 2;
    }
    if (pthread_join(owner, NULL)) return 2;
    for (unsigned thread = 0; thread < CONSUMERS; ++thread) {
        if (pthread_join(workers[thread], NULL)) return 2;
    }
    verify_resources();
    if (cut) puts("BOUND_REACHED");
    return 0;
}
