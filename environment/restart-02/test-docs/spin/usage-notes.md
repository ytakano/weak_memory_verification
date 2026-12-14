# SPIN in this environment

- The operation runs `spin -a`, compiles `pan.c` with `clang -O2 -DNOREDUCE`, and runs `./pan -a -m<bound>`.
  Only the Promela model and the depth bound can be chosen. Memory, state compression, bit-state search and
  partial-order reduction are not adjustable; the hash table starts at `-w24` (128 MiB).
- SPIN explores sequentially consistent interleavings. Any weaker memory behavior must be encoded in the
  model.
- `-a` searches for acceptance cycles only when the model has `accept` labels.
- Outputs: `pan.log`, `result.txt` with `wmv_result: complete` or `wmv_result: violation`, and on a violation
  a `.trail` file with `trail-replay.log`.
- The wrapper's exit code is 0 even when a violation is found. Read `wmv_result` and `pan.log` for the outcome.
  Exit code 1 means `spin -a` or the compilation of `pan.c` failed; 137 means the run was killed for memory.
- Memory grows with the number of stored states times the state-vector size, on top of the initial hash
  table.
