# Direct SMT (Z3) in this environment

- The operation runs `z3 -smt2 <file>` (Z3 4.8.12) with no other options. The `bound` argument is only
  recorded; express the bound in the SMT-LIB file.
- Z3 has no memory model; every rule must be written as constraints.
- The output of a run can be read only after the run ends. When one file holds several `check-sat` queries,
  a query that does not finish holds back the results of all of them.
- `set-option` lines in the file are passed to Z3 as written.
