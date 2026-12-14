# Rocq + Iris in this environment

- The operation copies the named `.v` file, checks it with `coqc` (Rocq 8.18.0) and then `coqchk`. One file is
  checked per run.
- Readable libraries: stdpp, Iris, ORC11 (`orc11`) and GPFSL (`gpfsl`). `iris.heap_lang` is not available.
- The `model` (`ORC11` or `IRIS`) and `bound` arguments are only recorded with the run; they do not change what
  is checked. Bounds belong in the definitions and theorem statements.
- The tool performs no search; it checks the proofs in the file.
- Exit codes: 0 with `WMV_ROCQ_KERNEL_CHECK_OK`; 1 when `coqc` or `coqchk` fails (syntax error, unfinished
  proof, missing library); 2 when the file declares an unproved constant (`WMV_ROCQ_TRIAL_ASSUMPTION`) or uses
  an unsafe kernel setting; 137 when the run was killed for memory.
- Large `nat` values and deep recursion under `vm_compute` can use a lot of memory. Time measured with
  `Time Eval` covers only that evaluation, not the whole run; the run record has the whole run's time.
