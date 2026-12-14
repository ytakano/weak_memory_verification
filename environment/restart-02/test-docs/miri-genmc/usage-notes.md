# Miri-GenMC in this environment

- The operation runs Miri in GenMC mode on one Rust file with `fn main`:
  `miri --edition=2021 -Zmiri-disable-stacked-borrows -Zmiri-genmc -Zmiri-genmc-verbose
  -Zmiri-genmc-print-genmc-output -Zmiri-genmc-print-exec-graphs=all`.
- Modes: `RC11` adds nothing; `SC` adds `-Zmiri-disable-weak-memory-emulation`; `RC11-weak-cas` adds
  `-Zmiri-genmc-weak-cas-spurious-failures`. The delivered documentation marks GenMC mode as work in
  progress with known correctness issues.
- The model is GenMC's RC11, which forbids cycles in `po ∪ rf` and therefore excludes load-buffering
  behaviors.
- There is no automatic loop bound. Bound loops with `miri_genmc_assume(condition)` or constant iteration
  counts; cut-off executions are reported as blocked.
- `WMV_BOUND` is not visible to the program as a runtime environment variable. Read it at compile time with
  `option_env!` or use a constant.
- Create threads with `pthread_create`; `std::thread::spawn` ends in an internal error in this mode.
- The execution graph of a failing execution may be missing from the output; print the values a
  counterexample needs from the program itself.
