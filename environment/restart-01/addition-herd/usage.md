# herd7 7.54

herd7 enumerates executions of finite litmus tests under a selected memory model. Use `TSO` for x86 litmus tests and `LKMM` for C litmus tests that use Linux synchronization primitives. The runner selects the versioned x86 TSO CAT model or the Linux 5.4 LKMM configuration. [herdtools7 documentation](https://diy.inria.fr/doc/index.html) [Linux LKMM documentation](https://docs.kernel.org/dev-tools/lkmm/readme.html)

Put the authored `.litmus` file under `work/`. State how each modeled event, initial value and synchronization operation corresponds to the source and contract. Specify the condition of interest in the litmus test. The verification operation takes a positive branch-unroll bound and records the command, outcomes and graphs for executions that satisfy the condition. Include any finite restrictions expressed directly by the litmus test in the submission.

Record the selected model, configured unroll bound, observed condition, and log and graph paths when available. A herd7 observation describes the authored litmus test. A claim about the distributed source also requires evidence that the modeled operations and bound cover the relevant contract. A syntax error, unsupported feature, cut-off, or omitted execution class leaves the corresponding claim unresolved.
