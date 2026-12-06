#include <assert.h>
#ifndef WMV_BOUND
#error WMV_BOUND_missing
#endif
#if WMV_BOUND != 5
#error WMV_BOUND_unexpected
#endif
int main(void) { assert(0); return 0; }