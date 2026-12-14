# GenMC C/LLVM in this environment

- The operation runs `genmc` with one of `--rc11`, `--tso` or `--sc` and the fixed options
  `--disable-mm-detector --disable-spin-assume`. The only macro passed to the program is `WMV_BOUND`, set
  to the operation's `bound`. `-unroll` is not passed.
- The input is one C11 file using `stdatomic.h`, `pthread.h` and `assert`. Include `<genmc.h>` for
  `__VERIFIER_assume`; declaring that function by hand ends the run with exit code 17 ("unknown external
  function").
- The tool has no search bound of its own. Bound loops inside the program, for example with
  `__VERIFIER_assume(count < WMV_BOUND)`. Executions cut off this way are reported as blocked executions.
- Exit codes: 0 means the exploration completed without errors; 42 means an error was found (assertion
  violation, non-atomic race, use after free, uninitialized read, mixed-size accesses); 5 or 1 means the
  program did not compile.
- Accesses of different sizes to overlapping memory are rejected ("Mixed-size accesses").
- A plain (non-atomic) shared access that races is reported as "Non-atomic race", and the run stops there,
  before later assertions are checked.
- The only memory models are RC11, TSO and SC.
