#include <stddef.h>

struct interval {
    unsigned long start;
    unsigned long end;
    unsigned long value;
    unsigned long identity;
};

struct fixture {
    struct interval *victim;
    struct interval *predecessor;
};

extern void rcu_read_enter(void);
extern void rcu_read_leave(void);
extern struct interval *load_tail_prev_acquire(struct fixture *fixture);
extern void store_tail_prev_release(struct fixture *fixture, struct interval *node);
extern unsigned fetch_sub_ref_release(struct interval *node, unsigned count);
extern void store_invalid_tag_release(struct interval *node, struct interval *predecessor);
extern void call_after_grace_period(struct interval *node, void (*callback)(struct interval *));
extern void record_retirement(unsigned long identity);
extern void record_read(unsigned long identity, unsigned long value);

static void destructor(struct interval *node) {
    record_retirement(node->identity);
}

static void drop_ref(struct interval *node) {
    if (fetch_sub_ref_release(node, 1) == 1) {
        call_after_grace_period(node, destructor);
    }
}

void unlink_interval(struct fixture *fixture) {
    struct interval *victim = fixture->victim;
    store_tail_prev_release(fixture, fixture->predecessor);
    drop_ref(victim);
    store_invalid_tag_release(victim, fixture->predecessor);
    drop_ref(victim);
}

void read_interval(struct fixture *fixture, unsigned long key) {
    rcu_read_enter();
    struct interval *node = load_tail_prev_acquire(fixture);
    if (node == fixture->victim && node->start <= key && key <= node->end) {
        record_read(node->identity, node->value);
    }
    rcu_read_leave();
}
