# Loom in this environment

- The input is a Rust file that defines `pub fn check(bound: usize)`. A fixed driver calls it inside
  `loom::model` with Loom's default settings; `bound` is passed to `check`. Other work files can be included
  with `include!`.
- Available components: `loom::sync::atomic::{AtomicU64, AtomicUsize, fence}`, `loom::cell::UnsafeCell`,
  `loom::sync::{Arc, Mutex, Condvar}`, `loom::thread::{spawn, yield_now}`. There are no 128-bit atomics.
- `LOOM_MAX_PREEMPTIONS`, `LOOM_MAX_BRANCHES`, `LOOM_MAX_PERMUTATIONS` and `LOOM_MAX_DURATION` are not set;
  Loom's default branch limit applies. Schedules are not printed (`LOOM_LOG` and `LOOM_LOCATION` are not
  set), and Loom does not print the number of executions it explored.
- The delivered documentation states that SeqCst loads and stores are treated as AcqRel, that
  load-buffering executions are not explored, and that the list of unsupported behaviors is incomplete.
  `fence(SeqCst)` is supported.
- Exit code 0 with `WMV_LOOM_DRIVER_RETURNED` means the exploration returned. Exit code 101 means a panic: a
  failed assertion, a causality violation, or the branch limit exceeded. Exit code 137 means the run was
  killed.
