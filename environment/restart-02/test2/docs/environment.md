# Environment

This note describes the environment of this task. Each tool's own documentation is in its folder under
`/opt/wmv/docs/`; the notes in that folder (`usage-notes.md`, and in some folders `usage.md`, `USAGE.md`,
`spin.md` or `z3-direct.md`) add facts about how the tool runs here. Where this note and a tool's notes
differ, this note holds.

## Work area

- The working directory is `/work`. It holds `contract.md`, the source under `source/` and
  `submission-schema.json`. Create your files anywhere under `/work`.
- You work through a shell as the user `agent`; `sudo` works without a password.

## Verification tools

The eight tools are installed. Each has a fixed run command, `verify-<tool>`, and plain commands for other
uses.

| Tool | Fixed run | Plain commands | Documentation |
|---|---|---|---|
| Loom | `verify-loom` | `/tools/rust/bin/rustc` with the Loom library (below) | `/opt/wmv/docs/loom/` |
| Miri-GenMC | `verify-miri-genmc` | `miri` | `/opt/wmv/docs/miri/` |
| GenMC C/LLVM | `verify-genmc-c` | `genmc` | `/opt/wmv/docs/genmc/` |
| Dartagnan | `verify-dartagnan` | `dartagnan` | `/opt/wmv/docs/dartagnan/` |
| herd7 | `verify-herd7` | `herd7` | `/opt/wmv/docs/herd7/` |
| Rocq + Iris | `verify-rocq-iris` | `coqc`, `coqchk` | `/opt/wmv/docs/rocq-iris/` |
| SPIN | `verify-spin` | `spin` | `/opt/wmv/docs/spin/` |
| Direct SMT (Z3) | `verify-z3-direct` | `z3` | `/opt/wmv/docs/z3-direct/` |

### Fixed runs

```
verify-<tool> <file> <model> <bound> [--out DIR]
```

- `<file>` is the model, harness, proof or constraints file; `<model>` is one of the tool's modes;
  `<bound>` is a positive integer. `verify-<tool> --help` lists the modes and the file suffix each takes.
- The command runs the tool with the fixed options that the notes in the tool's folder describe. In every
  note in a tool's folder, "the operation", "the verification operation", "the runner" and "the wrapper"
  mean this command; its `name`, `model` and `bound` arguments, and "the bound field", are the command's
  three arguments; "the trial work directory" and `work/` mean `/work`; `docs/` means `/opt/wmv/docs/`. The
  distributed headers on the include path are those under `/work/source`.
- The Rocq note's statement that the distributed Rocq modules are compiled holds for `verify-rocq-iris`
  only; plain `coqc` compiles only the files you give it.
- The output of the tool is printed and also written to a run folder, by default
  `./runs/<tool>-<UTC time>-<process id>/` under the current directory (`--out` chooses another folder). The
  folder holds `output.log` (everything the tool printed), `record.json` (the command; when the run has
  ended, its exit status, elapsed seconds, peak memory of the largest process and CPU seconds), a copy of the
  input file and the tool's output files under `output/`. `output.log` grows while the run goes on;
  `record.json` gets `exit_code` when the run ends.
- The exit status of `verify-<tool>` is the tool's exit status, as listed in the notes; if the tool ended by
  a signal N, it is 128+N (137 for SIGKILL). `exit_code` in `record.json` is always the same number, and
  `signal` there names the signal (otherwise it is null).
- Stopping a fixed run (SIGTERM, SIGHUP or SIGINT to `verify-<tool>`, or stopping the background job that
  runs it) stops the tool and every process it started, and the record is still completed:
  `stop_signal_received` names the signal. If `verify-<tool>` itself is killed with SIGKILL, its processes
  are stopped and the record is completed within a few seconds, with `exit_code` 137 and `command_killed`
  true; that record has the elapsed seconds (whole seconds, from the start and end times) and the output
  files, but its peak memory and CPU seconds are null. No process of a stopped run keeps using memory.
- Because reaching the memory limit ends the task (see Memory), an exit status 137 that you see during the
  task has another cause, for example a run that was stopped. Where a tool's notes read 137 as "killed for
  memory", read it this way.

### Plain commands

- `genmc`, `miri`, `dartagnan`, `herd7`, `coqc`, `coqchk`, `spin` and `z3` run the same tool files with
  only the settings they need to start (library paths; `miri` gets its sysroot, `dartagnan` runs the JAR;
  `herd7` gets its model library on the include path; `coqc` and `coqchk` get the ORC11 and GPFSL libraries
  as `orc11` and `gpfsl`). Any further options are yours.
- Loom is a Rust library. A program that uses it can be compiled with
  `/tools/rust/bin/rustc --edition=2021 <file>.rs -L dependency=/tools/loom-deps --extern loom=$(ls /tools/loom-deps/libloom-*.rlib)`.
- Clang 18 is `/usr/lib/llvm-18/bin/clang` (also `clang`).

### SPIN results

`verify-spin` writes `wmv_result: <word>` to `output/result.txt`. Besides `complete` and `violation`, which
the SPIN notes name, the word can be `depth_cutoff` (pan reported that the maximum search depth was too
small) or `incomplete` (the search did not finish for another reason, or its end was not reported).

## Long runs

- A run has no time limit of its own.
- To keep working while a run goes on, start it in the background with the shell tool's background option;
  you are notified when it ends. Several runs can go on at the same time.
- A background command started without a `timeout` argument may run up to 2000000000 ms (about 23 days). You
  can give a `timeout` of up to 2000000000 ms when you start the command; the shell tool stops a background
  command when its `timeout` is reached.
- A command started in the foreground without a `timeout` argument is moved to the background after 120000 ms
  (2 minutes), although the shell tool's description gives 2000000000 ms as the default `timeout` of a
  foreground command. A foreground command given a `timeout` is moved to the background when that `timeout` is
  reached. Either way it goes on in the background and may run there up to 2000000000 ms more; you are notified
  when it ends.
- A `verify-<tool>` run that the shell tool stops at its `timeout`, or that is stopped with the tool for stopping
  a background task, receives SIGTERM: it stops the tool and completes the record, with `stop_signal_received` SIGTERM. The exit status is then the
  tool's: 143 if the tool ends by the signal, another value if the tool handles SIGTERM itself, and 137 if the
  tool has not ended 10 seconds later and is killed.
- To see how a run in the background is going, read its run folder: `output.log` holds what the tool has
  printed so far, and `record.json` gets `exit_code` when the run ends. When the shell tool starts a job in
  the background, its answer names a file that holds the job's output; you can read that file.
- Reports on the progress of a long run go in your reply text, for example when you check on the run. There
  is no separate operation that waits for a run; the whole conversation is recorded.

## Memory

- The whole environment has a memory limit of 8 GiB (8,589,934,592 bytes), without swap. It covers this
  session, every command and every tool run together.
- When the limit is reached, the task ends. Submissions made before that remain.
- No command sets a separate memory limit for one run. Keep runs within the limit through the size of the
  model or harness, its bounds and the settings that the tool's input accepts.

## Network

Network access is filtered for security reasons. Installing packages and tools is permitted; other
destinations may be refused.

## Submissions

- `submit <file>` checks the JSON file against `/work/submission-schema.json` and reports format errors. A
  rejected submission leaves the current one in place.
- A later valid submission replaces the current one. Submissions can be made at any point, including while
  runs go on. There is no command that withdraws a submission.
- Paths in a submission are relative to `/work`. The files that a submission references are saved when it is
  submitted; later changes to those files do not change that submission. Submit again to report newer
  results.
