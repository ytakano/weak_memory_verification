# herd7 in this environment

- `TSO` runs `herd7 -model x86tso.cat` on an X86 litmus file; `LKMM` runs the Linux 5.4 configuration
  (`linux-kernel.cfg`, `.bell`, `.def`, `.cat`) on a C litmus file. `bound` is passed as `-unroll`.
- The log (`output.log`) lists `States n`, the final states, `Positive/Negative`, `Flag data-race` (LKMM),
  and `Observation <name> Never|Sometimes|Always p n`. A `.dot` graph has content only when some execution
  satisfies the condition.
- Exit code 0 without `States` or `Observation` lines (only warnings) means the test was not explored; fix
  the input.
- X86 litmus files use the `X86` header, 32-bit registers and constants that fit in 32 bits. `X86_64`,
  `CMPXCHG` and `LOCK OR` are not accepted.
- Accesses of different widths to overlapping memory cannot be expressed in X86 litmus input.
