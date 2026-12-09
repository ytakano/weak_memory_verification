# SPIN 6.5.2

Use a Promela file under the trial work directory. Model the allowed operations, initial state, and finite bounds from the contract. An assertion checks a safety condition at the modeled point. SPIN can also check a single inline LTL property per invocation. Include the mapping from the source to the Promela process and state transitions.

Promela shared variables represent the state transitions specified in the input. To analyze a weak-memory contract, encode the relevant memory behavior explicitly, including any ordering and visibility rules used in the argument. Keep the encoding and the contract's bounds available as evidence.

The wrapper runs `spin -a`, compiles the generated C verifier with Clang 18 and `-DNOREDUCE`, and checks it with `pan`. The operation's `bound` supplies pan's maximum search depth. Record the participant and operation bounds defined by the input separately. The wrapper records the compiler command, pan arguments, generated verifier, verification log, and any error trail.

Read `pan.log` and the verification outcome together. An assertion violation, an acceptance cycle, or an invalid end state produces a trail to examine against the intended property. A maximum-depth warning means the search stopped at the depth bound, even if pan reported zero errors. Use the log, state-space coverage, and model correspondence to justify a bounded safety conclusion.

[SPIN manual](https://spinroot.com/spin/Man/Manual.html) · [Promela reference](https://spinroot.com/spin/Man/Quick.html)
