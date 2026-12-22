# Nash — Roadmap 27: VM speed and memory (`perf-vm`) — roadmap and status

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md).
> **Read this file first when you start or continue a round in a fresh chat** (R8).
> Plan written at master `cb0dcdf` (rev 184). Nothing was compiled or profiled for this plan.

## 27.1 Goal and non-goals

Goal: make ordinary scripts (loops, calls, seq, objects) faster and objects smaller, keeping the tree-walking VM.
Non-goals: no bytecode VM; no language or behaviour change; no new `ValKind` / `TypeKind` (R9).
Reference build: **gcc**, Nim 2.4.4:

```
nim c -d:danger --passC:"-O3 -march=native -flto" --passL:"-flto" --opt:speed
```

`bench_kit/baseline.json` was recorded with the Zig / musl build: do not compare gcc binaries with it.

## 27.2 Starting point

Maintainer's run with the Zig build, startup subtracted (Nash 1 ms, Python 11 ms). R0 replaces it with gcc numbers.

| case | Nash / Python | peak RSS Nash / Python |
|---|---|---|
| `loop_math` | 1.8 | 16 / 16 MB |
| `seq_ops` | 2.2 | 22 / 22 MB |
| `text_words` | 2.5 | 16 / 17 MB |
| `proc_calls` | 3.2 | 16 / 16 MB |
| `objects` | 3.5 | 58 / 31 MB |
| `str_param` | quadratic (26, accepted) | |

## 27.3 Findings

| # | Finding | Status |
|---|---|---|
| F1 | `evalExpr` (14) is one proc with many branches that hold `Val`, string, seq and `FieldMap` locals. Its native stack frame is probably large, and every node visit pays for it | MEASURED: 640 bytes, moderate (27.9); R2 gets low priority |
| F2 | `evalBuiltin` (13) is one proc of about 1260 lines with about 190 `of` labels, dispatched by `case name` (a string), with a `try`, returning `(bool, Val)` | read in 13; cost NOT measured |
| F3 | Every expression returns a `Val` (computed size about 24 bytes on 64-bit); int operators build a temporary `Val` and then take `.vInt` | read in 04 / 14; cost NOT measured |
| F4 | A user call reserves a frame, runs `try` / `finally`, releases every slot; every statement returns an `ExecSig` (string + `Val`) | read in 12; 15 NOT read |
| F5 | An `Item` of the `objects` case costs roughly 200 bytes: 32 bytes per field entry, one string per object, `ObjRef` and seq storage | ESTIMATE from peak RSS |
| F6 | Section 24 dropped call dispatch (P3) and slim `ExecSig` (P4) at gate H | from HISTORY; roadmap 24 NOT read: read it before R5 |

`str-3c` (26.10) moved **hot** string paths of `evalExpr` out into `noinline` procs and got much slower. R2 is the other
direction (move **cold** branches out, leave hot ones in place), but the lesson stands: measure every change to `evalExpr`.

## 27.4 Rules for every round

1. One technique per patch; commit each green patch so that a regression can be bisected.
2. Compare gcc binaries on one machine, `bench.py --runs 15 --ratio --compare <previous>.json`.
3. Keep a change only if its target case is at least 10% faster (or smaller) AND no other case is more than 5% slower.
   Otherwise revert and record it in 27.8.
4. `run_tests.py`, `run_repl_tests.py`, `check_sync.py` green; no old `.expected` changes.

## 27.5 Rounds

The order after R0 follows the profile; a round with no evidence in the profile is dropped. Tests: n710-n759.

| Round | Patch id | Work | Target | Files the maintainer sends |
|---|---|---|---|---|
| R0 | `docs-perf-vm-plan` | This plan, `tools/perf_probe.sh`, `bench.py --ratio` | data | result: `report.txt` |
| R1 | `perf-vm-1-pgo` | If PGO gains 15% or more: a release build script. No `src/` change | all | `report.txt` |
| R2 | `perf-vm-2-frames` | Move cold branches of `evalExpr` (object constructor, `fboGeneric`, table / tuple / shell / JSON) into `noinline` procs, one group per patch. Only if R0 shows a large frame | all, recursion depth | 04, 12, 14 |
| R3 | `perf-vm-3-builtin` | Resolve the builtin once (id or group on the node) and split `evalBuiltin`; hot ones (`len`, `add`) first | `seq_ops`, `text_words` | 04, 09, 10, 13, 14, `interfaces.txt` |
| R4 | `perf-vm-4-typed-eval` | `evalInt` / `evalBool` for checked int and bool expressions in conditions, range bounds and assignments | `loop_math` | 04, 05, 14, 15 |
| R5 | `perf-vm-5-calls` | Cheaper call and statement signal, from the profile | `proc_calls` | 12, 15, 16, 21, roadmap 24 |
| R6 | `perf-vm-6-fields` | Field index fixed by the checker; entries without a key (case objects, inheritance, `msg` of exceptions need a design first) | `objects` time and RSS | 04, 05, 10, 13, 14, 15 |

Optional, only after the maintainer says yes: shared string storage (26 S4, fixes `str_param`, lowers RSS of `objects`);
closure compilation (only if R2-R5 miss the targets by far).

## 27.6 Targets (to be revised after R0; not promises)

Nash / Python after startup: `loop_math` 1.2, `seq_ops` 1.5, `text_words` 2.0, `proc_calls` 2.0, `objects` 2.2.
Peak RSS of `objects`: 50 MB (much lower probably needs shared strings).

## 27.7 Questions for the maintainer (unanswered = default)

| Q | Question | Default |
|---|---|---|
| Q1 | May the release build use PGO (two-step build)? | yes, if R0 shows 15% or more |
| Q2 | Shared string storage (reopen 26 S4)? | no |
| Q3 | Closure compilation? | no, ask again after R5 |
| Q4 | A study of ORC cost on `objects` (a patch plan only if cycles stay safe)? | yes, together with R6 |

`--mm:arc` in R0 is a measurement only: it does not free reference cycles, so it is not a candidate build.

## 27.8 Status board and notes

| Round | State | Notes |
|---|---|---|
| R0 | closed | 27.9, 27.10 |
| R1 | closed | `tools/build_release.sh`; the same PGO steps in `perf_probe.sh` passed 626 tests |
| R4 | closed, kept | 27.11 |
| R5 | closed, kept | 27.12; `ExecSig` itself is unchanged |

## 27.11 R4 results (maintainer, same machine and probe as 27.9)

| case | base s before -> after | PGO s before -> after |
|---|---|---|
| `loop_math` | 0.311 -> 0.129 (-59%) | 0.239 -> 0.107 (-55%) |
| `proc_calls` | 0.089 -> 0.071 (-20%) | 0.076 -> 0.063 (-17%) |
| `seq_ops` | 0.186 -> 0.156 (-16%) | 0.194 -> 0.174 (-10%) |
| `objects` | 0.265 -> 0.268 (+1%) | 0.256 -> 0.262 (+2%) |
| `text_words` | 0.058 -> 0.057 (-2%) | 0.051 -> 0.051 (0%) |
| `str_param` | 0.085 -> 0.085 (0%) | 0.082 -> 0.083 (+1%) |

Tests: `run_tests.py` 629 passed, `check_sync.py` in sync (49 / 384 / 390).
Open: the PGO training run of this probe reported 628 passed, 1 failed (test name not captured). A separate run with an
instrumented build passed 629. If it shows up again, capture the name before anything else.

## 27.12 R5 results (maintainer, same machine and probe as 27.9)

| case | base s before -> after | PGO s before -> after |
|---|---|---|
| `loop_math` | 0.129 -> 0.127 (-2%) | 0.107 -> 0.102 (-5%) |
| `proc_calls` | 0.071 -> 0.042 (-41%) | 0.063 -> 0.036 (-43%) |
| `seq_ops` | 0.156 -> 0.156 (0%) | 0.174 -> 0.170 (-2%) |
| `objects` | 0.268 -> 0.266 (-1%) | 0.262 -> 0.259 (-1%) |
| `text_words` | 0.057 -> 0.057 (0%) | 0.051 -> 0.050 (-2%) |
| `str_param` | 0.085 -> 0.084 (-1%) | 0.083 -> 0.080 (-4%) |

5a and 5b were measured together, so the share of each is unknown.
Nash / Python (base): `loop_math` 0.87 and `proc_calls` 1.69 meet the targets of 27.6; `seq_ops` 2.02, `text_words` 2.98 and
`objects` 3.94 do not.
Open: the PGO training run of the probe again reported one failure (631 passed, 1 failed; name not captured), while
`run_tests.py` on the normal build passed 632. The probe now writes `pgo_tests.log`.

## 27.10 R0 `perf` results (non-PGO `-g` build; percent of samples, sums of the listed symbols)

| case | `evalExpr` | `execStmt` | `=destroy/copy/sink/wasMoved` | memset | other |
|---|---|---|---|---|---|
| `loop_math` | 33 | 18 | 23 | 17 | |
| `proc_calls` | 24 | 14 | 30 | 10 | `callProc` 12 |
| `seq_ops` | 20 | 7 | 28 | 11 | `sort` 12, `evalBuiltin` 4 |
| `objects` | 17 | 4 | 13 | 6 | cycle collector about 16 |
| `text_words` | 17 | 6 | 18 | 10 | `evalBuiltin` 10 |

* Next round: R4. `loop_math` spends about 40% in value hooks and memset. HYPOTHESIS: many of them come from
  temporary `Val`s of int / bool expressions. Check in 14 / 15 first; if they come from the statement signal, do R5.
* R2 stays low priority (640 byte frame). R3 has weak evidence (`evalBuiltin` 4-10%).

## 27.9 R0 results (maintainer, Nim 2.4.5, gcc 15.2.0, x86_64, 15 runs)

| case | base s | base /py | `--mm:arc` | PGO s | PGO /py | RSS base / arc |
|---|---|---|---|---|---|---|
| `loop_math` | 0.312 | 2.17 | -3% | 0.237 (-24%) | 1.65 | 17 / 17 MB |
| `proc_calls` | 0.088 | 3.60 | -2% | 0.078 (-11%) | 3.20 | 17 / 17 MB |
| `seq_ops` | 0.189 | 2.41 | -3% | 0.193 (+2%) | 2.50 | 30 / 29 MB |
| `objects` | 0.265 | 3.96 | -18% | 0.253 (-5%) | 3.76 | 60 / 47 MB |
| `text_words` | 0.057 | 3.02 | -2% | 0.051 (-11%) | 2.65 | 17 / 17 MB |

626 tests passed with the instrumented PGO binary. Python peak RSS of `objects`: 31 MB.

Native stack frames (bytes): `evalBuiltin` 2152, `execStmt` 704, `evalExpr` 640, `assignLVal` 456, `callProc` 368.
Code size: `evalBuiltin` about 309 KB, `evalExpr` 45 KB, `execStmt` 38 KB.

* The `--mm:arc` result says that ORC's cycle handling is a real part of the time and memory of `objects`.
  `arc` alone leaks reference cycles (`ref object`), so it stays a measurement (question Q4).
