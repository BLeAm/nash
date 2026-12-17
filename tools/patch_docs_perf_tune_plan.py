#!/usr/bin/env python3
"""
Docs-only patch: roadmap section 24 (performance tune), base commit aab25ed (branch perf-tune-17122026).
Adds docs/roadmaps/24-perf-tune.md, a row in the document map of ARCHITECTURE.md, the revision line (128 -> 129),
the history entry (docs/HISTORY.md) and a work board row (docs/STATUS.md). No build needed.
Run from the repository root:  python3 tools/patch_docs_perf_tune_plan.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-tune-plan",
          title="roadmap section 24: performance tune (rev 129, docs only)",
          requires=[])

p.edit("ARCHITECTURE.md", "revision line 128 -> 129",
       "**Revision 128** (2026-12-17).",
       "**Revision 129** (2026-12-18).")

p.edit("ARCHITECTURE.md", "document map: row for section 24",
"""| 23 | Native `math`, `random`, `stats` modules, float formatting, packed `seq[float]` — roadmap and status | `docs/roadmaps/23-math-random-stats.md` |
""",
"""| 23 | Native `math`, `random`, `stats` modules, float formatting, packed `seq[float]` — roadmap and status | `docs/roadmaps/23-math-random-stats.md` |
| 24 | Performance tune: range boundaries, O(1) `in` range, VM hot-path guards, measured dispatch work — roadmap and status | `docs/roadmaps/24-perf-tune.md` |
""")

p.edit("docs/HISTORY.md", "history entry rev 129",
"""tests n520-n527. No `Rand` object (Q7 stays "not now"). Not built by the author.
""",
"""tests n520-n527. No `Rand` object (Q7 stays "not now"). Not built by the author.
* **Rev 129** (2026-12-18), `docs-perf-tune-plan`: docs only. New roadmap section 24 (`docs/roadmaps/24-perf-tune.md`): performance tune from a review of commit `aab25ed` (branch `perf-tune-17122026`): boundary bugs of integer ranges at `low(int)` / `high(int)`, O(1) `x in a..b`, `skCase` branch loop, `vm.types` lookups in `ekDot` / `ekCall`, then (gated by a profile, gate H) integer dispatch of hot builtins and a one-byte statement signal; rounds P1, P2, gate H, P3, P4; tests n530-n549 reserved; baseline `math_loop` 0.529 s / 5092 KB, `stats_loop` 0.35 s / 80692 KB. Nothing compiled or run.
""")

p.edit("docs/STATUS.md", "work board row for section 24",
"""section 22 finished; state per round: 22.7 |
""",
"""section 22 finished; state per round: 22.7 |
| Performance tune: range boundaries, O(1) `in` range, `skCase` loop, `vm.types` guards, gated dispatch / `ExecSig` work (patches `perf-1-range-in-case`, `perf-2-vm-types-guard`, gate H, `perf-3-call-dispatch`, `perf-4-slim-execsig`; plan in section 24) | Claude (planned; any assistant) | perf-tune-17122026 (base `aab25ed`) | P1: 14, 15; P2: 14 (+ 04 read-only); P3: 04 (hotspot: one `Expr` field), 10, 13, 14; P4: 12, 14, 15 (+ 16, 21 callers) | plan delivered (rev 129); P1, P2 open; P3 and P4 wait for gate H (profile); state per round: 24.7 |
""")

p.new_file("docs/roadmaps/24-perf-tune.md", "roadmap 24 (performance tune)",
"""# Nash — Roadmap 24: performance tune (range boundaries, O(1) `in` range, hot-path guards, measured dispatch work)

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md). Section numbers are the original ones (`14.4`, `section 10`, `24.7` are found by looking the number up in that map).
> Session pack for a round of this roadmap: `ARCHITECTURE.md` + `docs/COLLABORATION.md` + this file (+ `tools/patch_engine.py`, `tools/patch_template.py` or `tools.txt`, and ONLY the sources the round lists in 24.5). "section N of ARCHITECTURE.md" means this file when N is 24.

## 24. Performance tune — roadmap and status

**Read this section first when you start or continue a round below in a fresh chat.** It is the shared memory of this work (rule R8: every round's patch MUST update 24.7 and any finding or decision here that changed).

### 24.1 Goal and non-goals

Goal: remove the few costs that are *measured or clearly wasteful* in the VM hot paths, fix three integer-boundary bugs found on the way, and stop. The maintainer's rule of thumb: a change that gains only about 20% on a benchmark is probably not worth its risk and its tokens. So the rounds are ordered by (benefit / risk), and the two expensive ones (P3, P4) are **gated by a measurement** (gate H).

1. **Correctness (no speed claim):** `for i in a ..< low(int)`, `for i in x .. high(int)`, the expressions `a .. b` / `a ..< b` and the slice `s[a ..< low(int)]` break at `low(int)` / `high(int)` (24.2 F1-F3).
2. **Big win for one idiom:** `x in a..b` and `x notin a..b` build the whole `seq[int]` of the range and search it linearly (F4). `if code in 200..299` becomes O(1) with no allocation.
3. **Cheap, safe guards:** two hash lookups in `vm.types` on every call and every field read (F6); a copy of the branch list in `skCase` (F7).
4. **Gated:** integer dispatch for the hottest builtins (P3, F8) and a one-byte statement signal instead of `ExecSig` (P4, F9).

Non-goals (decided, do not reopen without new data): packed `seq[float]` / `seq[int]` (dropped at gate G of section 23: the 80 MB of `stats_loop` is the growth of the element seq, not a range); skipping `cloneFor` on `return <local>` (unsafe: `var` parameters, locals captured by a closure in `savedFrames`, a `finally` that changes the local after `return`; value semantics wins); a two-variable range loop `for i, x in a..b` (not valid Nim, F5); a profiler inside Nash.

### 24.2 Origin, trust level and findings

Written from the sources of commit `aab25ed` (branch `perf-tune-17122026`: files 04, 05, 09, 10, 11, 12, 13, 14, 15 and the docs) by reading, **nothing was compiled or run by the author**. Two assistants reviewed the same code (Gemini and a second Claude session); the maintainer pasted two measurements and two command outputs. Status words: SEEN = visible in a file named here; REPORTED = said or measured by the maintainer; UNVERIFIED = a cost or fact the author of the round must check (R7, R10) or measure.

| # | Finding | Status | Round |
|---|---|---|---|
| F1 | `skFor` integer-range loop (15): `if not s.forRangeIncl: dec hi` wraps for `hi == low(int)` (the loop becomes about 2^63 iterations instead of none) and `inc idx` after the body wraps for `hi == high(int)` (`idx <= hi` is then true forever). `countup` / `countdown` in the same file already guard this (`cidx > high(int) - step`), so it is an inconsistency, not a design. Builds use wrapping arithmetic (no overflow check; section 15), so the symptom is a hang, not a crash | SEEN | P1 |
| F2 | The range expression `a .. b` / `a ..< b` (14, `of fboGeneric`, `of "..", "..<"`): `r.vInt - 1` wraps for `b == low(int)`; `max(0, hi - l.vInt + 1)` keeps the capacity hint at 0 for an ordinary empty range and `for n in l.vInt .. hi` is empty, so an EMPTY range does **not** allocate (the claim of the first review that `(high(int) div 2) .. (low(int) div 2)` exhausts memory is wrong). Real: the `b == low(int)` wrap, and a capacity `hi - l + 1` that wraps for a huge span (such a range cannot be built anyway) | SEEN | P1 |
| F3 | `ekSlice` (14): `if e.slExcl: dec hi` wraps for `s[0 ..< low(int)]` (the result is the whole string / seq instead of empty); `totalLen - eRaw` for a `^` bound can wrap the same way. Very rare, same one-line fix | SEEN | P1 |
| F4 | `x in a..b` / `x notin a..b`: `fboGeneric` evaluates `e.binRight` first, so `0..<1000000` becomes a `seq[int]` of 1000000 `Val` (about 24 MB) and `in` searches it linearly, on every evaluation. `tryUserBinary` skips `..` / `..<` and a user `contains` is rewritten to `ekCall` before the VM, so a pattern match on `ekBinary` inside `fboGeneric` is safe (the checker types `..` as `(int, int) -> seq[int]`: re-verify in 10, `in` / `notin` branch) | SEEN (14) + UNVERIFIED (10) | P1 |
| F5 | `for idx, val in a..b` (two variables over a range): the maintainer ran `for i, x in 1..3:` in INim 1.0.0 (Nim 2.4.3): `Error: wrong number of variables`. Nim has no `pairs` for `Slice`. DROPPED: no fast path, no extension. (Today Nash builds the seq and accepts it; that stays as it is, R5) | REPORTED | — |
| F6 | `ekDot` and `ekCall` (14) start with `e.dotTarget.identName in vm.types` / `e.callTarget.identName in vm.types`: a string hash and a table probe on EVERY field read of a variable (`xs.len`, `p.x`) and on EVERY call (`float(i)`, `fib(n)`), to find enum members (`Color.red`) and object constructors (`Point(x: 1)`). A variable access has `vaKind` of `vaLocal` / `vaGlobal` / `vaOuterLocal`; a type name is expected to stay `vaUnresolved` (the VM raises "Unresolved symbol" when it evaluates such an ident, 14). A call with `callUser == true` is a user proc, never a constructor | SEEN (the lookups) + UNVERIFIED (what the checker leaves in `vaKind` of a type name and of a constructor target) | P2 |
| F7 | `skCase` (15): `for br in s.caseBranches:` over `seq[tuple[pats, body]]`. `skIf` had the same pattern and was fixed in rev 11 *from a real profile*. Whether the loop copies the tuple (two seqs, reference counts) depends on the Nim version's `items`; not measured here | SEEN (pattern) + UNVERIFIED (cost) | P1 |
| F8 | Builtin dispatch: `ekCall` -> `evalBuiltin(name: string)` -> one big `case name` inside a `try`, and for the unary math family a second `case name` in `nmApply1` (and `nmApply2`). Before that, F6. My understanding (NOT checked): Nim turns a `case` on a string with many labels into a hash computation plus a switch plus one string compare, not a linear walk of the labels, so an integer id removes two hashes and two compares, not dozens of compares; the first review overstated it. Expected gain only on loops dominated by builtin calls (`math_loop`) | SEEN (structure) + UNVERIFIED (cost) | P3 |
| F9 | `execStmt` returns `ExecSig` (12): `kind`, a label `string`, a `Val` and flags, about 48 bytes with managed fields, constructed and destroyed for EVERY statement. A one-byte `SigKind` would remove that, with the payload kept on `VM` only while a `return` / `break` travels up. Callers outside 12-15 (REPORTED by the maintainer's grep): `src/21_repl_engine.nim:751` and `src/16_runner_docs.nim:610`, both `let sig = vm.execStmt(0, nil, st)`; whether they read `sig` is not seen. Risk: re-entrancy through `try ... finally`, `yield`, `execMutFor`, `runIterator`, `runExceptBody` | SEEN (type) + UNVERIFIED (cost, callers) | P4 |
| F10 | Baseline (REPORTED, `/usr/bin/time -v`, binary `nash_latest`): `tests/bench/math_loop.nash` 0.529 s, max RSS 5092 KB; `tests/bench/stats_loop.nash` 0.35 s user + 0.03 s system, max RSS 80692 KB. These are the numbers every round is compared with | REPORTED | all |

Claims of the first review that this plan does NOT take over: the empty-range OOM (F2); "string compare walks every `of` label" (F8); the two-variable range loop (F5); the `cloneFor` skip on `return <local>` (rejected by the same review after reading the code, 24.1); the order `e.binOp in ["in", "notin"]` before `e.binRight.kind == ekBinary` (the enum test is cheaper and goes first).

### 24.3 Design decisions (D1-D9 are rules once the maintainer has answered Q1-Q5 or accepted the defaults)

* **D1 — R9 holds.** No new member of `TypeKind`, `ExprKind`, `StmtKind`, `TokKind`, `ValKind`, `FastBinOp`. New *fields* are allowed (`callBid: int16`). A NEW Nim enum type (`BuiltinId`) is not one of those and is allowed.
* **D2 — Boundary rules (P1).** An integer range is empty when `lo > hi` (`..`) or `lo >= hi` (`..<`); only a non-empty range computes `hi`, so `hi - 1` happens only when `lo < b` (hence `b > low(int)`). The loop stops with `if idx == hi: break` BEFORE `inc idx`, so `idx` never passes `hi`. `continue` still reaches that check (it only leaves the `for st in s.forBody` loop). The same shape in `a .. b` and in the slice. Behaviour changes to list (R5): `for i in a ..< low(int)` and `s[a ..< low(int)]` become empty; `for i in x .. high(int)` ends after `high(int)` instead of hanging.
* **D3 — `in` / `notin` over a range is a VM pattern (P1), nothing else changes.** In `of fboGeneric` (14), BEFORE the existing `let l = ...`: `if e.binRight.kind == ekBinary and (e.binOp == "in" or e.binOp == "notin") and (e.binRight.binOp == ".." or e.binRight.binOp == "..<")` and the static types of the left side and both bounds are `tkInt` (checked from `.typ`, so nothing is ever evaluated twice; otherwise the old path runs unchanged). Then evaluate `x`, `lo`, `hi` once each, in this order, and compare: `x >= lo and (x <= hi or x < hi)`. No overflow possible (no arithmetic on the bounds). No AST, typechecker or `TcSnapshot` change.
* **D4 — No range-size ceiling (Q2).** The expression `a .. b` keeps building a seq; P1 only makes the arithmetic wrap-free (`uint64` span) and clamps the capacity HINT (an exact preallocation of a gigantic span only moves the failure earlier). No new error message.
* **D5 — Guards, not caches, first (P2).** Replace the table lookups by tests that cost one load: in `ekDot` skip the lookup unless the target ident is `vaUnresolved`; in `ekCall` skip it when `e.callUser` is true or the target ident is bound to a variable. The author must first read how 10 leaves `vaKind` for a type name (an `ekIdent` that names an enum type or an object type) and prove the guard keeps `Color.red` and `Point(x: 1)` working, including a local variable that has the same name as a type (the lookup used to win; say what the guard does and add a test either way).
* **D6 — `callBid` is set by the checker, never lazily by the VM (P3).** A runtime cache would see a REPL re-check, a user proc defined later that shadows a builtin, and a generic instance; `callUser` is already decided by the checker (10), so `callBid` is decided at the same place. `0` means "not in the table": the old string path runs, so a partial table is always correct. Only the hottest builtins (about 20-30, chosen from the profile of gate H, probably `float int len abs min max sqrt sin cos floor ceil round pow ln exp add`) get an id; the other 300 stay as they are (a full enum would be a third list to keep in sync with `evalBuiltin` and `BuiltinDocs`, which `tools/check_sync.py` does not know). The id lives in a `BuiltinId` enum defined next to `evalBuiltin`, with a `CONTRACT(callBid->evalBuiltin)` comment, and a `check_sync.py` check or at least a test that walks the table (the author proposes it).
* **D7 — `ExecSig` slimming is a design with a safety checklist (P4), only after gate H.** Either A (one-byte `SigKind` returned everywhere, payload `sigVal` / `sigLabel` / `sigHasRet` on `VM`, cleared by the consumer like `releaseFrame`) or B (keep a small struct with a label id and no `Val`). The author chooses after reading 12, 14, 15 and states the rule that makes `try ... finally`, `yield`, an iterator body and a nested call inside a `finally` safe (the payload of an outer `return` must survive the inner calls). Every `execStmt` caller (the two found by grep and any the author finds) is listed.
* **D8 — Every round measures.** The patch adds or reuses a bench under `tests/bench/` (`tools/run_bench.py` exists since rev 99, `run_tests.py` skips that folder) and the hand-off says which command the maintainer runs before (old binary `nash_latest`) and after. Claims in the notes use the words "expected" or "measured by the maintainer", never "faster" alone.
* **D9 — Tests.** Numbers `n530`-`n549` are reserved (`n528`-`n529` were never used; `n900`+ are special). P1 `n530`-`n537`, P2 `n538`-`n541`, P3 `n542`-`n545`, P4 `n546`-`n549`. Hand-computed `.expected` files (R2); `high(int)` is 9223372036854775807 and `low(int)` is -9223372036854775808.

**Questions for the maintainer** (answer in the task brief of a round; an unanswered question takes the default):

| Q | Question | Default |
|---|---|---|
| Q1 | Do the `in` / `notin` range fast path in the VM only (D3)? | yes |
| Q2 | Add a size ceiling that makes a huge `a .. b` an error? | no (D4) |
| Q3 | `callBid` for about 30 hot builtins only, not a full enum? | yes (D6) |
| Q4 | Do P4 (`ExecSig`) at all? | decided at gate H by the profile (24.5) |
| Q5 | Fix the `skCase` branch loop by an index loop like `skIf` (rev 11)? | yes |

### 24.4 Expected benefit (an estimate from reading the code, NOT a measurement; gate H replaces it with numbers)

| Round | Where it helps | Rough expectation | Risk |
|---|---|---|---|
| P1 | boundary bugs: correctness only. `x in a..b`: the idiom gets 10-100 times faster and stops allocating (a 100-element range is about 2.4 KB and one linear search per test today). `case`: 0-10% on `case`-heavy loops, if the copy is real | large for one idiom, nothing for the rest | low |
| P2 | every call and every field read of a variable loses a string hash and a probe, perhaps 10-25 ns of a 100-300 ns operation: about 5-15% on call or field heavy loops | small, everywhere | low |
| P3 | builtin-call-heavy loops (`math_loop`): two hash switches and a `try` entry fewer per call, perhaps 10-25%; about 0 for scripts that run shell commands or build strings | medium, narrow | medium (hotspot 04, new list) |
| P4 | every statement loses an `ExecSig` construct / destroy, perhaps 5-10% overall | small, wide | medium to high (re-entrancy) |

Honest summary: a typical Nash script (file and shell work, ms of run time) will not notice any of this. Only tight numeric loops do. P1 and P2 are worth doing because they are small and safe (the first also fixes real bugs and removes a memory spike); P3 and P4 only if gate H shows at least the 20% the maintainer asked for on some benchmark.

### 24.5 Work plan: rounds (one patch and one fresh chat per round; `14` is in P1, P2, P3 and P4, so no two rounds may be open at once)

**Before P1 (maintainer, no patch):** keep the current binary as `nash_latest` (it is the "before" of every round) and note `nim --version`. Nothing else.

* **P1 — `perf-1-range-in-case` (small to medium).** F1, F2, F3, F4, F7. In 15: the `skFor` range loop (D2: `lo`, `rawHi`, `hasItems`, `hi`, `while true:` ... `if idx == hi: break`; `inc idx`), `skCase` index loop (copy the way `skIf` iterates since rev 11). In 14: `of "..", "..<"` (D2, D4), the `ekSlice` bound arithmetic, the `in` / `notin` fast path (D3). Before coding re-verify in 10 that `in` / `notin` with a `..` right side is typed `(int, int)` and that `tryUserBinary` cannot rewrite it (F4). Tests `n530`-`n537`: loop boundaries (`0 ..< low(int)` prints nothing; `(high(int) - 2) .. high(int)` prints 9223372036854775805, 9223372036854775806, 9223372036854775807; `low(int) ..< (low(int) + 2)` prints the two lowest values; `5 ..< 5` and `5 .. 4` empty; `break`, `continue`, nested loops, `return` from inside, a global and a local loop variable); the range expression at the same edges (`@[]` for `0 ..< low(int)`); the slice `s[0 ..< low(int)]` of a string and of a seq (empty); `in` / `notin` edges (`in 0 ..< 0`, `in 5 .. 5`, `in low(int) .. high(int)`, a negative `x`), evaluation order and count (a proc that prints its name used for `x`, `lo`, `hi` prints exactly `x lo hi` once), a user `proc contains` still wins; `case` with several branches, ranges `of 1..3`, strings, enums, and a case inside a loop (regression); bench `tests/bench/range_in.nash` (a loop of 1000000 `if i in 0 ..< 1000` tests; report seconds and max RSS before and after).
  * **Files the maintainer sends:** `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, `tools/patch_engine.py` and `tools/patch_template.py` (or `tools.txt`), `src/14_vm_eval.nim` (22 KB), `src/15_vm_exec.nim` (24 KB), `tests/bench/math_loop.nash` and `tools/run_bench.py` (to copy the bench style), the output of `ls tests/new | tail -n 12`, and the output of `grep -n -B3 -A25 "notin" src/10_typechecker_expr.nim | head -150`. About 50 KB of sources. `interfaces.txt` is not needed.
* **P2 — `perf-2-vm-types-guard` (small).** F6, D5. Replace the two `in vm.types` lookups by the guards of D5, after reading 10. Tests `n538`-`n541`: `Color.red`, an enum used in a `case`, `Point(x: 1, y: 2)` and a variant object constructor, a local variable called like a type, a call of a user proc and of a builtin in a loop, field reads of a seq (`xs.len`), an object, a tuple and a Table; bench `tests/bench/call_user.nash` (recursive `fib(27)` or a loop of 1000000 user calls) and `tests/bench/dot_len.nash` (`xs.len` and `p.x` in a loop).
  * **Files:** `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, patch tools, `src/14_vm_eval.nim`, `src/04_types_ast.nim` (22 KB, `vaKind`, `callUser`), the output of `grep -n -B2 -A14 "vaEnumConst\\|vaUnresolved\\|callUser = true" src/10_typechecker_expr.nim | head -250` (the author asks for a longer excerpt if needed), `ls tests/new | tail -n 12`. About 50 KB of sources. May share the session of P1 if the quota allows, but it is a separate patch (separate green run).
* **Gate H (maintainer, after P2).** With the binary of P2 (and `nash_latest` as the reference) run the benches (`math_loop`, `stats_loop`, `range_in`, `call_user`, `dot_len`) with `/usr/bin/time -v` and send seconds and max RSS. Then profile the two that matter, with the normal release build plus `--debugger:native` (keep the other flags of your build): `perf record -g ./nash_prof tests/bench/math_loop.nash` and `perf report --no-children --stdio | head -60`; or `valgrind --tool=callgrind ./nash_prof <bench>` (50 times slower: lower the loop count of the bench first) and `callgrind_annotate callgrind.out.* | head -60`. Send the top 30 lines for `math_loop` and for `call_user`. Rule: **P3 only if** the symbols of builtin dispatch (`evalBuiltin`, `nmApply1`, `nmApply2`, string hashing / `eqStrings`, the `try` frame) together are at least 20% of `math_loop`; **P4 only if** the construction and destruction of `ExecSig` (`=destroy`, `=copy`, `=sink`, `memcpy` inside `execStmt`) are at least 10% of two different benches. If neither holds, write "P3 and P4 dropped" in 24.7 and 24.9 (as gate G did in section 23) and the roadmap is finished.
* **P3 — `perf-3-call-dispatch` (medium; only after gate H).** F8, D6. `callBid: int16` on `ekCall` (04, hotspot: this is the only field), set by the checker (10) where `callUser` is set (three places in 10); `BuiltinId` enum and a table next to `evalBuiltin` in 13; `evalBuiltin` gets the id and jumps to the branch; the unary math family calls the C wrapper without the second `case name`; `callBid == 0` is the old path. The checker rewrite for qualified native calls (`callStd`) and UFCS calls (`x.f(...)`, which go through `callUfcsArgs`) must be covered or left on the old path, and the author says which. Tests `n542`-`n545`: every id of the table gives the same result as the string path (a script that calls each hot builtin once), a user proc with the name of a hot builtin wins, `--strict-std` gate still reports the missing import, a REPL transcript (`tests/repl`) that redefines a user proc named like a builtin; bench `math_loop` and `call_user` again. Update 15 of `docs/LIMITATIONS.md` ("Known performance costs").
  * **Files:** `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, patch tools, `src/04_types_ast.nim`, `src/14_vm_eval.nim`, `tools/check_sync.py`, `docs/LIMITATIONS.md` (to update the performance-cost paragraph), from `src/13_vm_builtins.nim` only `sed -n '1,420p'` (the `nm*` wrappers, `nmApply1`, `nmApply2` and the first part of `evalBuiltin`; the author asks for more), and from 10 the excerpt `grep -n -B6 -A6 "callUser = true\\|callStd = true" src/10_typechecker_expr.nim`, plus the profile of gate H. About 90 KB of sources.
* **P4 — `perf-4-slim-execsig` (medium to large; only after gate H; may need two sessions).** F9, D7. Files 12, 14, 15 and the two outside callers; the author lists every consumer of `ExecSig` fields (`grep -rn "sigReturn\\|sigBreak\\|sigContinue\\|sigVal\\|sigLabel\\|sigHasRet\\|ExecSig" src/`). Tests `n546`-`n549`: `return` and `break` (labelled and plain) through nested loops, `try`, `try ... finally` and `defer`, a `return` inside a `finally`, a nested user call that itself returns inside the `finally` of an outer `return` (the outer value must survive), `yield` and iterator bodies, `execMutFor` loops, a `return` at top level in the REPL and in a script (the two outside callers); bench `tests/bench/stmt_loop.nash` (a loop with 8 trivial statements).
  * **Files:** `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, patch tools, `src/12_vm_core.nim` (10 KB), `src/14_vm_eval.nim`, `src/15_vm_exec.nim`, `sed -n '595,625p' src/16_runner_docs.nim`, `sed -n '735,770p' src/21_repl_engine.nim`, the grep above, `docs/LIMITATIONS.md`. About 60 KB of sources.
* **After every green run:** a tiny docs-only patch `tools/patch_docs_<topic>.py` records the result (test count, bench numbers, state in 24.7).

### 24.6 Effort and fit for one free-tier chat (an estimate from reading the docs, not from the code)

| Round | Size | Estimate | One session? |
|---|---|---|---|
| plan | tiny | this document | done |
| P1 | small to medium | 2 files, 5 edits, 8 tests, 1 bench | yes |
| P2 | small | 1 file, 2 guards (+ reading 10), 4 tests, 2 benches | yes, together with P1 if the quota allows |
| gate H | maintainer only | runs and a profile | no AI session |
| P3 | medium | 04 + 10 + 13 + 14, a table, a check, 4 tests | yes if the excerpts above are used; if not, split P3a (table in 13 + the `nm*` family) / P3b (`callBid` field and the checker) |
| P4 | medium to large | 12 + 14 + 15, a safety argument, 4 tests | probably two sessions (P4a payload on `VM` with the old `ExecSig` kept, P4b removal) |
| docs confirm | tiny | one docs-only patch after each green run | yes |

Do not open two rounds at once (hotspots: 14 in all four rounds, 04 in P3, the shared status files). Order: P1, P2, gate H, then P3 and P4 only as the gate decides.

### 24.7 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-perf-tune-plan` | delivered (rev 129, base `aab25ed`, branch `perf-tune-17122026`); nothing compiled or run | n530-n549 reserved | this section; baseline in F10 |
| P1 | `perf-1-range-in-case` | open | n530-n537 | bench `range_in` |
| P2 | `perf-2-vm-types-guard` | open | n538-n541 | benches `call_user`, `dot_len` |
| H | gate | open (maintainer) | — | 24.5 |
| P3 | `perf-3-call-dispatch` | waiting for gate H | n542-n545 | |
| P4 | `perf-4-slim-execsig` | waiting for gate H | n546-n549 | bench `stmt_loop` |

### 24.8 How to continue in a fresh chat (hand-off)

1. **Maintainer gives the AI:** the files listed for the round in 24.5 (ALWAYS `ARCHITECTURE.md`, `docs/COLLABORATION.md` and this file), the branch and the commit hash of the pack (first lines of the pack file), the answers to Q1-Q5 if they differ from the defaults, the baseline numbers of F10 and, for P3 / P4, the profile of gate H, and the prompt: *"ทำ Round P1 (`perf-1-range-in-case`) ของ Section 24 ใน ARCHITECTURE.md"* (likewise P2, P3, P4).
2. **The AI must:** read sections 0, 10, 14 and 24 first; check the base hash and that every listed file or excerpt is present (if one is missing: stop and ask, R7 / R10); re-verify the findings of its round in the files before coding; implement ONLY that round (R4) and obey R9 and D1-D9; run the pre-flight checklist of 14.6; keep the patch within what one answer can hold (if it does not fit, split the round and update 24.7 first); say in the hand-off which command and which numbers the maintainer should compare (D8).
3. **Deliver** `tools/patch_<id>.py` with the code edits, the tests via `p.new_file(...)` (`tests/new/n5XX_*.nash` + `.expected`), the bench file, and the docs update (revision line, history, 24.7, notes for the next round, every finding or decision that changed; for P3 / P4 also the performance-cost paragraph of `docs/LIMITATIONS.md`), then the standard HAND-OFF NOTE (14.5).
4. **After the maintainer's green run** a docs-only patch records the result (test count in "Last verified state" of `docs/STATUS.md`, bench numbers in 24.9, state in 24.7).

### 24.9 Notes for the next sessions (rounds fill this in)

* **Plan (rev 129).** Nothing was compiled or run. Boundary fix to use in P1 for the integer range loop (15), written from the code of `aab25ed`; the author re-checks it against the file:

  ```nim
  let lo = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binLeft).vInt
  let rawHi = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binRight).vInt
  let hasItems = if s.forRangeIncl: lo <= rawHi else: lo < rawHi
  if hasItems:
    let hi = if s.forRangeIncl: rawHi else: rawHi - 1   # lo < rawHi, so rawHi > low(int)
    var idx = lo
    while true:
      # store idx in the slot, run the body exactly as today
      if idx == hi: break                               # never increments past hi
      inc idx
  return ExecSig(kind: sigNone)
  ```

  The range expression and the slice follow the same two rules (D2). The `in` fast path (D3) is about eight lines at the top of `of fboGeneric`.
* **Baseline (F10, maintainer, `nash_latest`, before any round):** `math_loop` 0.529 s, 5092 KB; `stats_loop` 0.35 s user, 80692 KB. The memory of `stats_loop` comes from the growth of the element seq (section 23, gate G), not from ranges; no round of this section tries to change it.
* **Unknown on purpose:** what `math_loop.nash` and `stats_loop.nash` contain (P1 copies their style), which flags the maintainer's release build uses, and whether `perf` or `valgrind` is installed (gate H says which is used; any other profiler that shows symbols is fine).
""")

p.run()
