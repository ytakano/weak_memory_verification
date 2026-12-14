# Dartagnan in this environment

- C input is compiled with `clang -std=c11 -O0 -g -S -emit-llvm -fno-discard-value-names -DWMV_BOUND=<bound>`
  and then checked with `--method=eager --solver=z3 --property=program_spec,cat_spec,termination`.
  Litmus input is passed to Dartagnan directly.
- Models: `RC11` and `SC` take a C11 file (`.c`, target `c11`); `TSO` takes an x86 litmus file and `LKMM` a C
  litmus file (`.litmus`). Only `rc11.cat` is delivered under `docs/dartagnan/`; the TSO, LKMM and SC
  definitions are the copies bundled with the tool.
- `bound` is the loop-unrolling bound (`--bound`).
- Results and exit codes: `PASS` 0; `FAIL` with a program specification violation 10; `FAIL` with a CAT
  specification violation (`Flag racy`, `Flag data-race`) 11; `UNKNOWN` because loops were not fully
  unrolled 1; `ERROR` (for example a parse error) 30.
- A litmus `exists` clause reads the other way round: a reachable condition gives `PASS` and an unreachable
  one `FAIL`, both with exit code 0, and only `program_spec` is checked (the log shows a warning). `forall`
  and `~exists` check all three properties; success is `PASS` with exit code 0, failure exit code 10 or 11.
- x86 litmus input does not accept branches or `CMPXCHG`; C litmus input does not accept `barrier()`.
- Accesses of different widths to overlapping memory cannot be expressed.
- The witness of a failing check is written as a graph (`--witness=dot`).
