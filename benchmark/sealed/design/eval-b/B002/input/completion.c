#include <stddef.h>
#include <stdint.h>

union completion {
    struct {
        uint8_t completed;
        uint8_t locked;
    } fields;
    uint16_t word;
};

struct request {
    union completion state;
    uint32_t result;
};

_Static_assert(sizeof(union completion) == 2, "completion is one 16-bit store");
_Static_assert(offsetof(union completion, fields.completed) == 0, "low byte");
_Static_assert(offsetof(union completion, fields.locked) == 1, "high byte");
_Static_assert(_Alignof(struct request) >= 2, "completion must be naturally aligned");

struct request initial_request(void) {
    return (struct request){ .state.word = 0x0100, .result = 0 };
}

void complete_request(struct request *request) {
    request->result = 17;
    *(volatile uint16_t *)&request->state.word = 1;
}

int poll_request(struct request *request, uint32_t *observation) {
    for (unsigned attempt = 0; attempt < 2; ++attempt) {
        if (*(volatile uint8_t *)&request->state.fields.locked != 0) {
            continue;
        }
        if (request->state.fields.completed == 0) {
            return 0;
        }
        *observation = request->result;
        return 1;
    }
    return 0;
}
