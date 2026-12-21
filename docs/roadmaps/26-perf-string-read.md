# Nash — Roadmap 26: cheap string reads (`perf-string-read`) — roadmap and status

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md).
> **Read this file first when you start or continue a round in a fresh chat.** It is the shared memory of this work (R8).
> Suggested branch: `perf-string-read`, from `master`.

## 26.1 Goal and non-goals

Goal: reading a string (index, slice, `len`, `for`, read-only builtins) must cost the size of what is read, not the size of the
whole string. A script that walks a file character by character must be linear.

Non-goals: no new `ValKind` / `TypeKind` (R9); no change of value semantics; no Unicode change (strings stay bytes);
no general VM speed work (loop, call and object overhead are listed in 26.8 as later candidates).

## 26.2 Origin: measurements (maintainer, 2026-12-21, binary `/repos/nsh/nash_zig`, `bench_kit/bench.py`)

`--scaling --scale 4` (time for 2N divided by time for N, startup subtracted):

| case | Nash | Python | NimScript |
|---|---|---|---|
| `string_read` | 1.069 s, **x4.4** | 0.030 s (too small) | 0.616 s, x2.0 |
| `loop_math` | 0.900 s, x2.0 | 0.561 s, x2.0 | 0.777 s, x2.0 |
| `seq_pass` | 0.038 s (too small) | | |

`string_read` builds a string of 2N bytes and tests `s[i .. i] == "a"` for every `i` in `0 ..< s.len`. x4 per doubling is quadratic.
`startup` (1 ms) and the other cases of the default run showed no such sign; only the three cases above were run with `--scaling`.

## 26.3 Cause (hypothesis; NOT verified in the sources)

The author of this plan has NOT read 04, 05, 12, 13 or 14.

| # | Finding | Status |
|---|---|---|
| F1 | "every read of a `string` variable copies the buffer (`Val` holds a Nim `string`)" (section 15, known performance costs) | CONFIRMED by reading 14 (S1); not profiled. `evalExpr` returns `Val` by value |
| F2 | `s[i .. i]` / `s[i]` evaluates `s` to a whole `Val` (copy of 2N bytes) and then takes the part: N reads x 2N bytes | CONFIRMED (14 `ekIndex` / `ekSlice`: `let t = vm.evalExpr(...)`); FIXED in S2 for a local / global string with pure operands; field / element / parameter targets open (S3) |
| F3 | `s.len` and read-only builtins evaluate their argument the same way; `while i < s.len` pays it on every turn | CONFIRMED for `s.len` (14 `ekDot`); builtins CONFIRMED by timing (`str_find`, x4.4). `s.len` of a variable FIXED in S2; `len(s)` and other builtins open (S3) |
| F4 | `seq` is behind `SeqRef`, so reading `xs[i]` does not copy the seq (`seq_pass` looks normal) | CONFIRMED (`SeqRef` is a ref); reading a string ELEMENT still copies that string |
| F5 | Passing a string to a proc, `return` of a local (`cloneFor`), `for c in s`, `obj.text[i]`, `lines[k][i]` may copy too | CONFIRMED for parameters (12 `callProc`), returned locals, field and element (14); `for` does not copy per step (`str_for`, x2.0). `cloneFor` does not clone strings: the copies are Nim value copies |

S1 confirms or corrects each row before any design is coded.

Findings of S1 that constrain the design:

* Today the target is copied BEFORE the index / bounds run (n674). Borrowing after evaluating them would change the result of
  `s[f()]`. So borrow only when every other operand cannot run user code (literal, variable, built-in int arithmetic);
  otherwise fall back to `evalExpr`. This narrows invariant 1 of 26.4.
* Option A does not remove the copy made when a string is passed to a proc (it is stored in the callee's register slot).
  `str_param` is therefore expected to stay quadratic after S2 / S3; decide then about option B (Q2).
* A `var` string parameter is always written back (`sameInstance` is false for strings): extra copies, same result.
* S2 paths: `ekIndex`, `ekSlice`, `ekDot` `len` of a `vaLocal` / `vaGlobal` string (14). S3: field / element operands,
  builtins (13), `for` (15). S2 also needs `15_vm_exec.nim` to close F5.

## 26.4 Design options

* **A — borrowed read (default).** A helper reads a string operand that is a plain variable (later: field / element) without
  copying its `Val`: a `lent` / pointer access to the slot, used by index, slice, `len` and read-only builtins. Every other
  expression is evaluated as today. Local change, easy to revert.
* **B — shared string storage** (a ref with copy on write, like `SeqRef`). Fixes all paths at once but touches every user of the
  string field of `Val` and every producer. Only if A misses the gate of 26.5, and only after the maintainer agrees (Q2).
* Rejected: compiler switches. They hide the cost or change semantics, and do not remove the copy by design.

Invariants for A (write them as `INVARIANT` comments in the code):

1. Evaluate every other operand (index, bounds, other arguments) BEFORE borrowing. `s[f()]` where `f` assigns `s` must behave as today
   (first record today's behaviour in a test).
2. A borrow lives only inside one builtin step: nothing that can run user code or grow the slot storage happens while it is held.
3. A borrowed value is never stored or returned; what leaves the helper is a fresh value.
4. If in doubt (captured variable, converter, user `[]` / `len` overload), fall back to `evalExpr`.

## 26.5 Acceptance gate

1. Every string case of 26.6 S1 scales at about x2 (at most x2.5) with runs long enough to judge (over 0.2 s above startup).
2. `run_tests.py`, `run_repl_tests.py`, `check_sync.py` green; no `.expected` of an old test changes.
3. `loop_math`, `proc_calls`, `seq_ops` not slower than the baseline by more than 5% (`bench.py --compare baseline.json`,
   same machine, same build command, median of 5).

## 26.6 Rounds (one patch and one fresh chat each)

Every round sends: `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, `tools.txt` (or `patch_engine.py` + `patch_template.py`),
branch and hash (R10), `interfaces.txt` (regenerated), and the previous hand-off note.

| Round | Patch id | Work | Files the maintainer sends |
|---|---|---|---|
| S1 | `str-1-measure` | Add bench cases `str_index` (`s[i]`), `str_slice`, `str_while_len`, `str_for`, `str_param`, `str_field`, `str_elem`, `str_find` (a builtin called in a loop on a long string), `str_append`. Add semantics guard tests n670-n679, expected output taken from TODAY's build. Verify F2-F5 in the sources, fill 26.7 and choose the paths for S2 / S3. No change in `src/`. | `src/04_types_ast.nim`, `05_values_json.nim`, `12_vm_core.nim`, `14_vm_eval.nim`; `bench_kit/bench.py`, `bench_kit/cases/string_read.*`; the build command and `nim --version` |
| S2 | `str-2-borrow-index` | The borrow helper; index, slice and `len` of a string variable. Tests n680-n684. | 04, 05, 12, 13, 14 (current); `10_typechecker_expr.nim` only if S1 found that index / `len` are rewritten there (`fastOp`, UFCS) |
| S3 | `str-3-borrow-rest` | The other paths S1 proved: read-only string builtins, `for`, parameters, field / element operands. Split into 3a / 3b if too big. Tests n685-n689. | 05, 12, 13, 14, 15 (current); what S1 listed |
| S4 | `str-4-shared` (optional) | Option B, only if the gate fails after S3. Starts with its own plan. | decided then: `grep -n "<string field of Val>" src/*.nim` first |
| confirm | `docs-str-confirm` | After each green run: docs only (STATUS, HISTORY, 26.7); at the end update the "Known performance costs" text of section 15. | none beyond the docs |

Semantics guard tests of S1 (each must pass before AND after): assign a string then change the copy; change a string parameter
passed `var` and not `var`; a closure that captured a string that changes later; `add` to a string inside a loop that reads it;
`s[f()]` where `f` assigns `s`; a proc that returns a local string then the caller changes it; a string field of an object copied
by assignment. Use only string operations that exist today; if one does not exist (for example `s[i] = c`), note it, do not add it.

## 26.7 Status board (update in the patch of every round)

| Round | State | Tests | Notes |
|---|---|---|---|
| plan | delivered (docs only, not run) | n670-n699 reserved | this file |
| S1 | green (611 tests) | n670-n679 | findings in 26.3 |
| add | in place: green (616 tests, `&=` too) | n700-n704 | `add(var string, string)` (green at 614 before the in-place change); `str_append` scales x2.0 (confirmed after S1 + in place) |
| S2 | green (621 tests) | n680-n684 | 14: `strReadVar` / `strReadSlot` / `strReadPureInt`; `s[i]`, `s[a .. b]`, `s.len` of a local / global string |
| S3 | open | n685-n689 | |
| S4 | not planned unless the gate fails | n690-n699 | |

## 26.8 Later candidates (NOT part of this roadmap)

First run, time minus startup, Nash / Python / NimScript in seconds: loop_math 0.23 / 0.14 / 0.10; proc_calls 0.08 / 0.02 / 0.05;
objects 0.23 / 0.07 / 0.11 (and 58 MB against Python's 31 MB); seq_ops 0.16 / 0.08 / 3.01. These are constant factors, not
growth problems. Decide after this roadmap and a period of real use.

## 26.9 Hand-off

Maintainer's prompt for the next chat: *"ทำ Round S1 (`str-1-measure`) ของ Section 26 ตาม docs/roadmaps/26-perf-string-read.md"*
(likewise S2, S3).

The assistant: reads sections 0, 10, 14 and this file; checks hash and files and asks for what is missing (R7, R10); does only
that round (R4); delivers `tools/patch_<id>.py` with tests and docs; ends with the hand-off note of 14.5 and the file list of the
next round, updated to what was learned. It states clearly what was not compiled or run.

Questions for the maintainer (unanswered = default):

| Q | Question | Default |
|---|---|---|
| Q1 | Option A first? | yes |
| Q2 | May option B be started without asking? | no |
| Q3 | Put `bench_kit/` in the repository (at `tools/bench_kit/`)? | yes, in S1 |

## 26.10 Notes for the next sessions

* (plan) `seq_pass` is too short at `--scale 4` to prove F4; use `--scale 40` in S1.
* (S2) Before S2 (`nash_latest`, `--scaling --scale 4 --runs 3`): string_read x4.5, str_index x4.5, str_slice x4.6,
  str_while_len x4.4, str_param x4.1, str_field x4.4, str_elem x4.6, str_find x4.7; str_for x2.0 and str_append x1.9 are linear.
  616 tests green = S1 (611) + n700-n703 + n704, so `add` / `&=` in place are confirmed.
* (S2) The fast path is taken only for a pure index / bound (int literal, variable, `+ - * div mod` on int without `wrapBits`).
  `s[s.len - 1]`, `s[f()]`, `s[obj.i]` still copy (general path). Widening `strReadPureInt` to `x.len` of a string variable needs
  the NType kind of `string` (not in the S2 files): S3 candidate.
* (S2) `len(s)` in call form goes through `evalBuiltin` (13) and still copies: S3 (read-only builtins).
* (S2) 15 is not touched: its string reads (`for` over a string, `assignLVal` targets) are S3 paths.
* (S2 result) 621 green; repl tests and check_sync green. After S2 (`--scaling --scale 4 --runs 3`): string_read x2.0
  (1.035 s -> 0.071 s), str_index x2.0, str_slice x2.0, str_while_len x2.0, str_for x2.0, str_append x2.0.
  Still quadratic: str_param x4.3 (3.611 s -> 2.189 s: reads inside the body are borrowed now, the copy at the call
  is left, 12 `callProc`), str_field x4.4, str_elem x4.5, str_find x4.4.
* (S2 result) Gate 1 NOT met (4 cases at about x4): S3 is required. The S2 cases now run 0.05-0.08 s, below the 0.2 s
  gate 1 asks for: re-check them with `--scale 40` in S3. Gate 3 (`--compare baseline.json --runs 5`) not reported for S2;
  send it with the S3 input.
* (S2 result) `for` over a string does not copy per step (str_for x2.0 before and after): S3 only needs a guard test for it.
* (decision) After S3, run gates 1-3. All green -> a docs round closes 26 and S4 stays "not planned".
  A case still above x2.5 -> the maintainer answers Q2 (default: no). Yes -> S4 starts with its own plan round
  (`grep` of the string field of `Val` first), no code in that round. No -> the case is written in LIMITATIONS as a
  known cost and 26 closes.
* (S2, for S3) Likely S4 candidate: parameters. A parameter slot lives for the whole call and user code runs while it
  lives, so a borrow (INVARIANT 2) cannot cover it; option A may only remove copies around the call, not the slot copy.
