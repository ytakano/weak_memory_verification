# Direct Z3 4.8.12

Write the SMT-LIB 2 input under the trial work directory. Declare the finite events, states, and domains, assert the source and memory-model constraints, and assert the proposed violation. State how each part of the encoding corresponds to the source, contract, and finite scope.

Z3 runs the file with `z3 -smt2`. The tool's `bound` field records the requested bound in the invocation. Enforce that bound in the SMT-LIB input. Assertions, declared logic, solver options, and questions are recorded in the input file and the invocation log.

Use `check-sat` for satisfiability. For a satisfiable query, `get-value` or `get-model` can expose a witness for comparison with the source. An unsatisfiable query excludes the selected property violation in the submitted encoding. Support the conclusion by showing which contract executions the encoding covers. Record `unknown` and solver errors as incomplete evidence.

[Z3 guide](https://microsoft.github.io/z3guide/docs/logic/intro/) · [SMT-LIB language](https://smt-lib.org/language.shtml)
