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
| R6a | measured, reverted | a position hint from the checker on `ekDot`: `objects` -6% (0.267 s after), RSS 60 MB; below 27.4 rule 3 |
| R6b | design only (27.13) | removes the key from `FieldEntry`; needs the maintainer's yes |
| R6c | closed, kept | 27.15; R6 is closed with it |
| R3 | closed at its gate, no code | 27.17 |
| R7 | closed, kept | 27.18; test n722 |
| R2 | dropped | 27.19: the `evalExpr` frame is still 640 bytes |
| roadmap | CLOSED (rev 199) | 27.19 |

## 27.14 R6c: what the `objects` profile showed, the design, the plan

**Measured** (maintainer, `-g` non-PGO build, about 1K samples, so rough; symbols summed):
`evalExpr` 16%, cycle collector (`rememberCycle`, `rttiTrace`, `scanBlack`, `eqtrace`) 16%, value copy / destroy / sink /
wasMoved 13%, lookup and hashing by name at most 10%, `memcmp` 4% (caller unknown). `sizeof(Val)` = 24.

**Findings.**
* The collector is reached from `assignLVal`, `tryAssignInt` / `evalInt` and `items.add` (call graph).
* Likely cause (from the code, not proven by the profile): `xs[i].field` builds a temporary `Val` that references the object.
* `xs[i].name.len` copied the string: `strOperand` borrowed only `obj.field` of a plain `obj`.
* R6b would save about 5-6 MB of 60 MB on `objects` (calculated): not worth its size now.

**Design.** `objOperand` / `borrowField` (13) return a pointer to the stored field for `obj.field` and `xs[i].field`
(plain variables, pure int index). Used by the field read (14), the field assignment (15) and `strOperand` (13).
Everything else (case object, captured variable, deeper target, missing field, bad index) takes the old path.

**Plan.** 1. Apply, run the tests. 2. `bench.py --compare` against the reference build without R6c. 3. Keep it if
`objects` is at least 10% faster and no case is more than 5% slower; else revert and record it here.
Later, one patch each and only with profile evidence: `add` on a plain variable without the temporary `Val`; object
construction (14) without the temporary `provided` map and the `internField` lookup per field.

## 27.15 R6c results (maintainer, `bench.py --runs 15 --ratio`, against a run without R6c)

| case | after | change | Nash / Python | peak RSS |
|---|---|---|---|---|
| `objects` | 0.197 s | -24% | 2.95 | 60 -> 49 MB |
| `proc_calls` | 0.044 s | +5% (at the limit of 27.4, not over it) | 1.81 | 17 MB |
| `seq_ops` | 0.154 s | -2% | 1.92 | 30 MB |
| `text_words` | 0.057 s | -2% | 2.99 | 17 MB |
| `loop_math` | 0.126 s | 0% | 0.86 | 17 MB |

The other cases are within -4% .. +1% (`startup`, about 1 ms, reads +6%).
Tests: `run_tests.py` 635 passed, `run_repl_tests.py` 34 passed, `check_sync.py` in sync (49 / 384 / 390).
Targets of 27.6: the RSS target of `objects` (50 MB) is met; the time target (2.2) and `text_words` (2.0) are not.
R6b stays a design only: the RSS target that motivated it is met.

## 27.16 R3 plan and handoff (start here in a fresh chat)

**State** (after R6c): `run_tests.py` 635, REPL 34, `check_sync.py` 49 / 384 / 390. Branch `perf-vm`.

| case | Nash / Python | target (27.6) |
|---|---|---|
| `text_words` | 2.99 | 2.0 |
| `objects` | 2.95 | 2.2 |
| `seq_ops` | 1.92 | 1.5 |
| `proc_calls` | 1.81 | 2.0, met |
| `loop_math` | 0.86 | 1.2, met |

**Known.**
* `evalBuiltin` (13): one proc of about 1260 lines, about 190 labels, `case name` on a string, returns `(bool, Val)`
  (F2). Native frame 2152 bytes, code about 309 KB (27.9).
* R0 profile of `text_words` (27.10, before R4 / R5 / R6c, so stale): `evalBuiltin` 10%, `evalExpr` 17%, value hooks
  18%, memset 10%. It does not yet justify R3.
* Roadmap 24 dropped integer dispatch of hot builtins (P3) at its gate H. Read it before writing R3 code.
* HYPOTHESES, not measured: part of the memset is the large frame of `evalBuiltin`; value copies of arguments and
  receivers cost more in `text_words` than the dispatch by name.

**Steps.**

| Step | Work | Go on when |
|---|---|---|
| R3-0 | Profile `text_words` and `seq_ops` with the current build. No source change | always |
| R3a | One technique for the largest cost the profile shows | the cost can give 10% on a target case |
| R3b | If dispatch or the frame is that cost: resolve the builtin once on the node, hot ones (`len`, `add`) first, then split `evalBuiltin` | same |

If the largest cost is value copies, borrow in place (like 27.14) instead of R3b. If nothing can give 10%, close R3
with no code. Each patch is kept by rule 3 of 27.4. Tests from n722.

**Other candidates** (one patch each, profile first): `add` on a plain variable without the temporary `Val`; object
construction (14) without the temporary `provided` map and the `internField` lookup per field. R6b: design only (27.13).

**Profile** (repository root, `W` = the script of the case in `tools/bench_kit`):

```
nim c -d:danger --opt:speed --passC:"-O3 -march=native -flto -g" --passL:"-flto" -o:/tmp/nash_perf nash.nim
perf record -F 20000 -o /tmp/w.data --call-graph=dwarf -- /tmp/nash_perf $W
perf report -i /tmp/w.data --stdio --no-children -g none | head -60 > w_flat.txt
perf report -i /tmp/w.data --stdio --no-children -G -S <top symbols> > w_callers.txt
```

**Give the new chat:** `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, `docs/roadmaps/24-perf-tune.md`,
`interfaces.txt`, `tools.txt`, `src/04`, `05`, `09`, `10`, `12`, `13`, `14`, `15` (pack with the commit hash), the
two scripts, `w_flat.txt`, `w_callers.txt`. First message: "Do R3 of roadmap 27, start at 27.16."

## 27.17 R3-0 results and R7

**Profiles** (maintainer, build after R6c; self time, rounded).

| symbols | `text_words` (1K samples) | `seq_ops` (3K samples) |
|---|---|---|
| `sort` + `cmpVals` | - | 21%, plus part of `=sink` 12% |
| `evalExpr` / `evalInt` / `execStmt` | 15 / 3 / 6% | 11 / 8 / 8% |
| `evalBuiltin` | 10% | 6% |
| `hashString` | 2% | below 1% |
| memset (all symbols) | 7% | 6% |

* R3 closed: all of `evalBuiltin` plus string hashing is about 12% of `text_words`, and resolving the builtin once
  removes only the dispatch part of it. The zeroing seen inside `evalBuiltin` is about 1%. No single technique is
  visible that gives 10% on `text_words`. Do not reopen without a new profile (this agrees with gate H of roadmap 24).
* R7: `seq_ops` spends about a quarter to a third of its time in the default sort (`mergeAlt`, `cmpVals`, moving
  `Val`s). Plain ints are now sorted as an int array (`sortDefault`, 13). ASSUMPTION: the script of `seq_ops` was not
  seen; the gain needs its sort to be on ints.
* Keep R7 if `seq_ops` is at least 10% faster and no case is more than 5% slower (27.4).
* After R7 nothing else is planned: `text_words` and `objects` stay above their targets until a profile shows a
  single cost worth a patch.

## 27.18 R7 results (maintainer, `bench.py --runs 15 --ratio`)

| case | R7 | against after-R6c | against before-R6c | Nash / Python | target |
|---|---|---|---|---|---|
| `seq_ops` | 0.115 s | -25% | -26% | 1.28 | 1.5, met |
| `proc_calls` | 0.047 s | **+7%** | **+12%** | 1.91 | 2.0, met |
| `objects` | 0.204 s | +5% | -21% | 3.03 | 2.2, not met |
| `text_words` | 0.057 s | 0% | 0% | 2.99 | 2.0, not met |
| `loop_math` | 0.127 s | +2% | +1% | 0.91 | 1.2, met |

`seq_pass` (11-12 ms, "small") reads +6% against after-R6c. R7 build: `run_tests.py` 636 passed, 0 failed, 0 skipped; `run_repl_tests.py` 34 passed; `check_sync.py` in sync
(49 / 384 / 390).

**Open: `proc_calls`.** 0.042 s before R6c, 0.044 s with R6c, 0.047 s with R7. R7 changes only the default sort, so noise
or code layout is possible (NOT checked); R6c added code to `evalExpr`, so a real cost is possible too. Check with
`perf stat -r 50` on the three binaries: compare `instructions` (stable) and `cycles`. Same instructions, other cycles =
layout or noise: keep. More instructions from a patch: find that code before closing.

**Checked** (maintainer, `perf stat -r 50`, `proc_calls`):

| binary | instructions | cycles | time |
|---|---|---|---|
| R6c | 686,535,700 | 182,774,951 | 42.1 ms |
| R7 | 686,534,169 | 205,017,110 | 46.9 ms |

Same instructions, about 12% more cycles: R7 adds no work here; code layout is the likely reason (NOT proven). R6c itself
is at the 0.042 s from before R6c. R7 is kept as an exception to the 5% limit of 27.4, for `seq_ops` -27%. If a later
build still shows it, compare `perf stat` front-end and branch events first.

## 27.19 Final state (roadmap closed)

`tools/perf_probe.sh` after R7 (maintainer, Nim 2.4.5, gcc 15.2.0); Nash / Python in brackets.

| case | base s | PGO s | target (27.6) |
|---|---|---|---|
| `loop_math` | 0.125 (0.86) | 0.097 (0.68) | 1.2, met |
| `proc_calls` | 0.047 (1.90) | 0.038 (1.58) | 2.0, met |
| `seq_ops` | 0.113 (1.51) | 0.098 (1.30) | 1.5, met with PGO; base varies 1.28 - 1.51 with the Python time |
| `objects` | 0.201 (2.89) | 0.189 (2.78) | 2.2, not met; RSS 48-49 MB meets 50 MB |
| `text_words` | 0.057 (2.98) | 0.052 (2.72) | 2.0, not met |

PGO training run: 636 passed, 0 failed (the unnamed failure of 27.11 / 27.12 did not show up; cause never found).
Frames (bytes): `evalBuiltin` 2152, `execStmt` 704, `evalExpr` 640, `assignLVal` 472, `callProc` 368.

**If someone reopens it.** One candidate is visible: on `objects`, name lookup and object construction (`memcmp`,
`[]=`, `[]`, `internField`, `hashFarm`, `contains`) sum to about 15% self time. The report has no call graph, so how
much of it belongs to construction (14: temporary `provided` map, `internField` per field) is NOT known: take a call
graph first. It would not reach 2.2 alone. `text_words` shows no single cost.

## 27.13 R6b design: entries without a key (not implemented)

Goal: a smaller `FieldEntry` (RSS of `objects`). Do not retry the hint of R6a alone: it saves no memory.

* Layout: every instance holds one slot per field of `typ.objFields`, in that order. Names are read from the type.
  `FieldMap` then is a `seq[Val]`, and an index set by the checker is exact.
* Case objects: inactive fields keep their slot as `vkVoid`. `$`, `==`, JSON output, clone and field access decide
  visibility from the discriminant (`isStaticFieldActive`). A switch resets slots.
* Inheritance: parent fields are flattened first, so an index of the parent type is valid for a child.
* Exceptions: `msg` always has its slot (empty string when not given).
* To verify first: every `ObjRef` has a `typ` whose `objFields` lists all of its fields (`FileStream` in 08, the `times`
  types in 04b, exception values made in 12).
* Cost: a case object with large variants gets bigger; every user of `pairs` / `rawPairs` / `del` changes.
* Size: each entry loses the 8 byte key. With `sizeof(Val)` = 24 (computed, not measured) that is 32 -> 24 bytes per
  field. Measure `sizeof(Val)` (`-d:nashSizeofVal`) before deciding.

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
