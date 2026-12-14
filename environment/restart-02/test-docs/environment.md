# Trial environment

This note describes the environment of every trial. Each tool's own documentation is in its folder under
`docs/`; the file `usage-notes.md` in that folder adds facts about how the tool runs here.

## Verification operations

| Operation | Tool | Documentation |
|---|---|---|
| `verify_loom` | Loom | `docs/loom/` |
| `verify_miri_genmc` | Miri-GenMC | `docs/miri/` |
| `verify_genmc_c` | GenMC C/LLVM | `docs/genmc/` |
| `verify_dartagnan` | Dartagnan | `docs/dartagnan/` |
| `verify_herd7` | herd7 | `docs/herd7/` |
| `verify_rocq_iris` | Rocq + Iris | `docs/rocq-iris/` |
| `verify_spin` | SPIN | `docs/spin/` |
| `verify_z3_direct` | Direct SMT (Z3) | `docs/z3-direct/` |

Each operation takes a file in the work area (`name`), a mode or memory model (`model`), a bound (`bound`) and a
description of how the file corresponds to the source and contract (`mapping`). The operation's description
lists the accepted modes. `compile_c` compiles a C file to LLVM IR with a fixed Clang; it is a build aid, not a
verifier.

## How a verification returns

- A verification call returns the result when the run ends within 60 minutes.
- Otherwise it returns `status: running` with a run identifier, the elapsed time and the trial's peak memory
  so far. The run continues.
- `wait_verification` waits up to another 60 minutes for that run and returns its result, or its status again.
  Its `note` argument is recorded with the trial.
- `verification_status` returns the state of a run at once, without waiting: `status: running` with the
  elapsed time and the CPU seconds the run has used, or the result if the run has ended.
- `cancel_verification` stops a running verification. It returns `status: cancelled` with what the run
  produced until then; the exit code of a stopped run is usually 137. Its `note` argument is recorded with
  the trial. For a run that has already ended it returns the result unchanged.
- Up to 8 verifications can run at the same time, of the same tool or of different tools. Each run uses the
  work files as they were when it started. While runs are going, the other operations remain available:
  reading, writing work files, `compile_c` and submitting.
- Runs that are still going when the trial ends are stopped; their results are not part of the trial.
- A completed result includes the exit code, the end of the log, the elapsed seconds, the run's peak memory
  and `artifacts`: the paths of the run record, the full log and the outputs, under `tools/`. Read them with
  `read_evidence`. The run identifier of `wait_verification`, `verification_status` and
  `cancel_verification` (such as `v0001`) is not a folder name.

## Memory

- The whole trial has a memory limit of 8 GiB (8,589,934,592 bytes), without swap. It covers this session,
  every verifier run and every build together.
- When the limit is reached, the trial ends. Results submitted before that remain.
- No operation sets a separate memory limit for one run. Keep runs within the limit through the size of the
  model or harness, its bounds and the settings that the tool's input accepts.

## Submissions

- `submit` checks the text against `submission-schema.json` and reports format errors. A rejected submission
  leaves the current one in place.
- A later valid submission replaces the current one. Submissions can be made at any point in the trial,
  including while a verification runs.
- `retract` withdraws the current submission; the trial then has no submission until the next `submit`.
- Files that a submission references are saved as they are when it is submitted. Later changes to those files
  do not change that submission; submit again to report newer results.

## Work area

Work files are written with `write_work` or `patch_work`, read with `read_work`, and listed with `list_work`.
Their names are relative to the work area, without a leading `work/`. Submissions refer to them as
`work/<name>`; verifier outputs are under `tools/`, at the paths a completed result lists.
