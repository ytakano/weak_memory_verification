#include <assert.h>

#ifndef WMV_BOUND
#error "WMV_BOUND must be defined by the C conversion"
#endif
#if WMV_BOUND != 4
#error "P1-8A9J requires a four-visit validation bound"
#endif

enum node { NIL, A, B, C, D };
enum phase_result { RETURN, CUTOFF };

static volatile unsigned next[D + 1] = {
    [A] = B, [B] = C, [C] = D, [D] = NIL
};
static const unsigned numa[D + 1] = {
    [A] = 0, [B] = 1, [C] = 0, [D] = 1
};

static enum phase_result shuffle(void)
{
    const unsigned tail = D;
    unsigned last = A;
    unsigned prev = A;

    for (unsigned visit = 0; visit < WMV_BOUND - 1; ++visit) {
        unsigned curr = next[prev];
        if (curr == NIL || curr == tail)
            return RETURN;

        assert(curr >= A && curr <= D);
        if (numa[A] == numa[curr]) {
            if (prev == last) {
                last = curr;
                prev = curr;
            } else {
                unsigned succ = next[curr];
                if (succ == NIL)
                    return RETURN;

                next[prev] = succ;
                next[curr] = next[last];
                next[last] = curr;
                last = curr;
            }
        } else {
            prev = curr;
        }
    }
    return CUTOFF;
}

int main(void)
{
    enum phase_result result = shuffle();
    unsigned node = A;
    unsigned end = NIL;
    unsigned seen = 0;
    unsigned pos_b = WMV_BOUND;
    unsigned pos_d = WMV_BOUND;

    for (unsigned visit = 0; visit < WMV_BOUND; ++visit) {
        assert(node >= A && node <= D);
        unsigned bit = 1u << node;
        assert((seen & bit) == 0);
        seen |= bit;
        if (node == B)
            pos_b = visit;
        if (node == D)
            pos_d = visit;
        end = node;
        node = next[node];
    }
    assert(seen == ((1u << A) | (1u << B) | (1u << C) | (1u << D)));
    assert(end == D && node == NIL);
    assert(pos_b < pos_d);
    assert(result == RETURN);
    assert(0 && "Post-scan reachability probe");
    return 0;
}
