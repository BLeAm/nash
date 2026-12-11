#!/usr/bin/env python3
"""
Docs-only patch: roadmap and 2-round plan for
  (1) Nimony-style unnamed `break` (leaves loops only; a `block` needs a name),
  (2) the special form `when isMainModule:`.
Adds section 22 to ARCHITECTURE.md, a work-board row (14.9), revision 113, and tools/scan_break_in_block.py.
Base seen by the author: branch fixBlockBehave_whenIsMain, 9c80e06 (ARCHITECTURE.md rev 112). Nothing compiled or run.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-break-when-plan",
          title="plan: unnamed break leaves loops only + when isMainModule (ARCHITECTURE.md section 22, rev 113)",
          requires=[])

p.edit("ARCHITECTURE.md", "revision number",
"**Revision 112** (2026-12-11).",
"**Revision 113** (2026-12-12).")

p.edit("ARCHITECTURE.md", "history entry rev 113",
"""`check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows). No source change.
> Audience:""",
"""`check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows). No source change.
rev 113 = docs only, `docs-break-when-plan`: roadmap and 2-round patch plan (new section 22, work board 14.9) for the Nimony-style unnamed `break` (it leaves the innermost loop only; leaving a `block` needs `break <name>`) and for the special form `when isMainModule:`; new helper `tools/scan_break_in_block.py` (lists the scripts whose behaviour the `break` change alters); nothing compiled or run, no source change.
> Audience:""")

p.edit("ARCHITECTURE.md", "work board row",
"""state per round: 21.8.7 |
### 14.10 Switching sessions""",
"""state per round: 21.8.7 |
| Nimony-style unnamed `break` (loops only) and `when isMainModule:` (patches `break-1-loop-only`, `when-1-main-module`; plan in section 22) | Claude (planned; any assistant) | fixBlockBehave_whenIsMain (base `9c80e06`) | R1: 11, 15 (+ 07, 10, 14 if the verification asks for it), 22 manual; R2: 04 (hotspot: one `Stmt` flag), 07, 08, 11, 16, 21, 24, 25, 22 manual | plan delivered (rev 113); R1 and R2 open, R2 starts after R1 is confirmed green (both edit 11); state per round: 22.7 |
### 14.10 Switching sessions""")

SECTION = r'''4. **After the maintainer's green run** a docs-only patch `tools/patch_docs_<topic>.py` records the result: the test count in "Last verified state" and the state in 21.8.7 change only then (14.4).

---

## 22. Unnamed `break` leaves loops only, and `when isMainModule:` — roadmap and status

**Read this section first when you start or continue either round below in a fresh chat.** It is the shared memory of this work (rule R8: every round's patch MUST update 22.7 and any finding or decision here that changed). Branch `fixBlockBehave_whenIsMain`, base `9c80e06` at the time of the plan.

### 22.1 Goal

1. **Unnamed `break` follows the Nimony rule.** Today (Nim 2.4 behaviour, reported by the maintainer) an unnamed `break` inside a `block` leaves that block. Nimony, and the spec that is becoming the standard, say: a `break` without a name leaves the innermost LOOP (`for` / `while`) and never a `block`; to leave a block the block must have a name and the statement is `break <name>`. Nash should follow. Example, from the maintainer:

```
proc runner() =
  for i in 0..3:
    block flag:
      echo "in block"
      break
    echo i
runner()
```
Nim 2.4 prints `in block`, `0`, `in block`, `1`, `in block`, `2`, `in block`, `3`; Nimony (and Nash after round 1) prints `in block` once and the loop ends. An unnamed `break` with a `block` around it but no loop is a compile error: ``Error: `break` without a label only leaves a loop; to leave a `block`, name it and use `break <name>` ``.

2. **`when isMainModule:` as a special form.** The body runs only when the file is the main program (like Python's `if __name__ == "__main__":`); when the file is imported it does not run. Nash has no `when` and does not get one: only this exact form is recognised, nothing else.

### 22.2 Origin, trust level and findings

This plan was written from `ARCHITECTURE.md` (rev 112) and `interfaces.txt` only; the sources of 07, 10, 11, 14, 15 were NOT seen and nothing was compiled or run. Statuses: REPORTED = said by the maintainer, not re-run; SEEN = visible in `interfaces.txt` / this file; UNVERIFIED = a guess that the author of the round must check in the sources (R7, R10) before coding.

| # | Finding | Status | Round |
|---|---|---|---|
| 1 | Nim 2.4: an unnamed `break` leaves the innermost `block`; Nimony: loops only; the error text above | REPORTED | 1 |
| 2 | Nash today: does an unnamed `break` inside a block leave the block (like Nim 2.4) or the loop? The checker has `loopDepth`, `blockDepth`, `blockLabels`, `exprBlockStack` (11, `CheckerSnapshot`, `TcSnapshot`), the VM has `ExecSig` with `sigBreak` and a `label` (12, 15). If Nash already leaves the loop, round 1 shrinks to the error message, tests and docs | UNVERIFIED | 1 |
| 3 | Other places that run a body and must treat `break` the same way: loops over inline iterators in the caller's frame (7.2), `mitems` / `mpairs` / `mvalues` loops (`execMutFor`, 7.3), block expressions (`ekBlock`, `exprBlockStack`), `defer` / `try` / `finally` on the way out | UNVERIFIED | 1 |
| 4 | Existing scripts that rely on the old behaviour (tests, `lib/`, `src/ncolor.nash`, the maintainer's own scripts): not scanned yet. `tools/scan_break_in_block.py` (new, rev 113) lists them: CHANGES = silent change of behaviour, ERROR = becomes a compile error. It is a text scan by indentation, so each hit is checked by eye | the tool was run on a small sample only (blocks, one-liners, strings, comments); NOT yet run on the repository | 1 (before) |
| 5 | `when` is not one of the 48 lexer words, so it is an ordinary identifier today (`var when = 1` is legal) | REPORTED ("Nash has no `when`") + SEEN (no `tokWhen` in `interfaces.txt`) | 2 |
| 6 | `registerMainModule(tc, absPath)` exists in 08 and `tc.curModule` is the module being checked; who calls the former (25? 16? the REPL?) and what it records is not known | SEEN (names), behaviour UNVERIFIED | 2 |
| 7 | How the main program is started in each mode: script file, `-e`, stdin, REPL line, `:load`, `include` (`includeFile`, 11), `import` (`skImport`, 11) | UNVERIFIED | 2 |
| 8 | The pre-scan of `*` declarations (19.4 / 19.6) reads the file text, so a `var x*` written inside a `when isMainModule:` body is seen even when the body is dropped | UNVERIFIED, expected to be harmless | 2 |

### 22.3 Design decisions (PROPOSED: they become "do not fix" rules after the maintainer confirms Q1-Q5 below)

* **D1 — R9 holds.** No new `TypeKind`, `ExprKind`, `StmtKind`, `TokKind` or `ValKind` member. A new field or flag is allowed (round 2 needs at most one flag on `Stmt`, 04). Prefer no new `TypeChecker` / `VM` field, so `TcSnapshot` (21) stays unchanged; if one is unavoidable, mirror it there (14.6 item 7).
* **D2 — An unnamed `break` leaves the innermost loop, never a block.** Decided statically in 11 (so the error is a compile error) and at run time: a `block` stops only a `break` whose label equals its own name; an unlabelled `break` passes through every `block`, `if`, `case`, `try` / `finally` up to the loop.
* **D3 — Error text** for an unnamed `break` with a block but no loop around it (inside the same proc): ``` `break` without a label only leaves a loop; to leave a `block`, name it and use `break <name>` ```, same error kind as the existing "break outside a loop" error. With neither a loop nor a block, the existing message stays.
* **D4 — Everything else about blocks is unchanged.** `block:` without a name is still valid (it only scopes); `break <name>` leaves that block (also from inside a loop inside it); `continue` always targets the innermost loop.
* **D5 — No compatibility switch** (consistent with decision A-E in 20.3: no permanent CLI flag). The migration aid is the scanner of finding 4.
* **D6 — `when isMainModule:` is a special form, not a feature.** It is recognised only for the token sequence `when` `isMainModule` `:` at the start of a statement; every other use of the word `when` is exactly as before (so `var when = 1` and `when = 2` keep working). No `elif`, no `else`, no `not isMainModule`, no other condition (Q3). `isMainModule` is not an expression (Q2).
* **D7 — What "main" means.** The program the user started is the main module: the script file, `-e` code, stdin, every line of the REPL, and what `:load` runs in the REPL's own module. An `import`ed module is never main. An `include`d file belongs to the module that includes it (textual inclusion), so it is main exactly when the includer is.
* **D8 — A non-main module drops the body.** The body is parsed (a syntax error is still an error, like Nim) but NOT type-checked and NOT run: the checker replaces the statement in place by an empty group (6.2 technique). So a main-only body may use names that only the main program has, and cannot slow down or break an import.
* **D9 — No new scope.** The body is checked and run like a `skGroup` (as in `var a, b: int`): declarations inside stay visible after it, as in Nim, where `when` opens no scope.
* **D10 — No REPL cosmetics** in round 2: `when` is not added to the highlighter / completion word lists (17, 19; hotspots), and not to the 48 lexer words, so `check_sync.py` is unaffected.
* **Recommended implementation of round 2 (the author may choose another after reading the sources).** A: the parser turns the form into an `skGroup` of the body statements with a flag on `Stmt` (e.g. `whenMain`); `checkStmtInner` (11) keeps the group when the module being checked is the main one and replaces it by an empty group otherwise. B (fallback): the parser is told whether the file it parses is the main program and drops the body itself; it needs a parameter or global at every parse call site (script, `import`, `include`, REPL, `-e`, stdin) and is the one to avoid unless A cannot work.

**Questions for the maintainer** (answer in the task brief of the round; an unanswered question takes the default):

| Q | Question | Default |
|---|---|---|
| Q1 | Unnamed `break` change without a compatibility flag? | yes, no flag (D5) |
| Q2 | Should `isMainModule` also be usable as a plain bool (`if isMainModule:`)? | no (D6); cheap to add later |
| Q3 | Should `when isMainModule:` accept an `else:` branch? | no (D6) |
| Q4 | REPL, `-e`, stdin and `:load` count as main? | yes (D7) |
| Q5 | The body of `when isMainModule:` opens no scope (declarations leak, like Nim)? | yes, no scope (D9) |

### 22.4 Round 1 — `break-1-loop-only` (small to medium; behaviour change, so it goes first and alone)

* **Before the round (maintainer):** run `python3 tools/scan_break_in_block.py tests lib src` (and on the maintainer's own scripts) and paste the output. Every CHANGES / ERROR hit in the repository is fixed IN the patch (a named block: `block flag:` ... `break flag`) and listed in the hand-off note; hits in outside scripts are reported to the maintainer.
* **Scope:**
  1. Re-verify finding 2 and 3 in the sources first; say what Nash does today for: a block in a loop, a block without a loop, a loop in a block, nested loops, a loop over an inline iterator, a `mitems` loop, a block expression.
  2. 11: static check of an unlabelled `break` (D2, D3) using the existing loop / block bookkeeping; a labelled `break` keeps its check.
  3. 15 (and 14 for block expressions, 07 / 10 only if the verification shows a need): a `block` catches a `sigBreak` only when `label` equals its own name; an unlabelled one passes through; the loop forms catch the unlabelled one (also the iterator and `mitems` forms).
  4. Docs (R8): the manual (22, keep lines <= 78 columns, the part about `block` / `break`), sections 6 / 7 / 8 where `break` is described, 15 and 17 (decision log row), 22.7 and 22.9, revision and history.
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/07_parser.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `src/14_vm_eval.nim`, `src/15_vm_exec.nim`; the output of `grep -rn -E "sigBreak|tokBreak|skBreak|skBlock|blockLabels|blockDepth|loopDepth|exprBlockStack" src/ nash.nim` (to see the files not sent: if 21 / 12 matter, the author asks); the scanner output; the version of Nim (`nim --version`); `src/22_pager_manual.nim` only if the author asks for it.
* **Tests reserved (`tests/new/`, hand-computed expected output):** `n450` the maintainer's example (block named `flag` in a `for`, unnamed `break`): output `in block` once; `n450b` the same with `break flag`: `in block`, `0`, `in block`, `1`, `in block`, `2`, `in block`, `3`; `n450c` nested loops with an unnamed block inside the inner loop: only the inner loop ends; `n451` error: unnamed `break` in a block with no loop (`# expect-error: only leaves a loop`); `n451b` error: unnamed `break` with neither (existing text, the author reads it); `n452` unnamed `break` under `if` / `case` / `try` / `finally` inside a block inside a loop; `n453` `continue` inside a block inside a loop (unchanged); `n454` `while` and a loop over an inline iterator and a `mitems` loop, each with a block and an unnamed `break`; `n455` `break outer` from a loop inside a named block. `n456` is free for a block expression, if the verification finds a case worth pinning.
* **Behaviour changes to list in the hand-off:** an unnamed `break` inside a `block` that is inside a loop now leaves the loop (silent); with no loop it is an error; plus every test or lib the scanner found.
* **Risk and mitigation:** low code risk, medium migration risk: scripts that used `break` to leave a block change silently, so the scanner comes first. The VM change must not touch the plain loop case (speed: one string comparison only when a `break` passes a `block`).

### 22.5 Round 2 — `when-1-main-module` (medium; after round 1 is confirmed green)

* **Scope:**
  1. Re-verify findings 5-8: how each start mode registers the main module, what `curModule` is during `include`, how `:load` runs a file.
  2. 07: recognise the exact sequence `when` `isMainModule` `:` at the start of a statement (block body, or one line after the colon) and build the body as in D6 / D9 (recommended: `skGroup` plus a flag on `Stmt`, 04). Any other statement starting with the identifier `when` is parsed exactly as before.
  3. 11 (and 08 for the "is this module main" test): D7 / D8: keep the group in the main module, replace it in place by an empty group in every other module; `include` follows the includer.
  4. 16 / 21 / 24 / 25: only where the verification shows that a start mode does not register a main module (REPL line, `-e`, stdin, `:load`).
  5. Docs (R8): the manual (22) gets a short part on `when isMainModule:` in the module section; section 6.5 / 8, 15 (limits: `when` is only this form; no `else`; not an expression; no highlighting), 17 (decision log), 22.7, revision and history.
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/11_typechecker_stmt.nim`, `src/16_runner_docs.nim`, `src/21_repl_engine.nim`, `src/24_repl_loop.nim`, `src/25_cli_main.nim`, `src/15_vm_exec.nim` (only to confirm how a group runs; the author may ask for it later); the output of `grep -rn -E "registerMainModule|curModule|includeFile" src/ nash.nim`; the listing of `tests/new/lib` and `tests/repl`; the Nim version; `src/06_lexer.nim` and `src/22_pager_manual.nim` only if the author asks.
* **Tests reserved:** `n460` run as main: `when isMainModule:` runs, its declarations are visible after it; `n461` + helper `tests/new/lib/m461_lib.nash`: the imported module's `when isMainModule:` does not run, the importer's output is unchanged; `n461b` the body of a non-main module contains a type error and the import still works (D8); `n462` `include` of a file with the form: runs from a main includer; `n463` the form inside a proc body and inside a block (any statement position); `n464` error: a syntax error inside the body of a non-main module is still reported; `n465` `var when = 1` / `when = 2` still work (D6); `n470` REPL transcript (`tests/repl/`): `when isMainModule:` typed at the prompt runs (Q4).
* **Behaviour changes to list in the hand-off:** a statement that starts with `when isMainModule:` used to be an error; nothing else changes.
* **Risk and mitigation:** low to medium. The uncertain part is which start modes already register a main module (finding 6, 7); `Stmt` is a hotspot (14.2), so no other unmerged branch may touch 04 meanwhile.

### 22.6 Effort and fit for one free-tier chat (an estimate from reading the docs, not from the code)

| Round | Size | Estimate | Fits one free session? |
|---|---|---|---|
| R1 `break-1-loop-only` | small to medium | 4-6 code edits in 2-4 files, 8 tests, the manual part, the scanner (done) | yes, if the sent sources stay about the size of a normal round (9 files) |
| R2 `when-1-main-module` | medium | 8-12 edits in 6-8 files (the main-module plumbing is the unknown), 8 tests, the manual part | probably yes; if the verification shows that several start modes need work, the author stops, splits the round (R2a parser + checker, R2b start modes + REPL) and updates 22.7 first |
| docs confirm | tiny | one docs-only patch after each green run | yes |

Both together in one session are NOT recommended: both edit 11 and both change behaviour that tests may pin, so a failure would be hard to bisect, and `ARCHITECTURE.md` alone is about 337 KB. If the free quota is tight, the maintainer may send only an excerpt of `ARCHITECTURE.md` (the title and revision line, the last two history entries, sections 0, 10, 14.9, 15, the end of 17, and 22): the patch dry-run rejects a stale or missing anchor without changing anything (14.4), and the author says which extra section he needs.

### 22.7 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-break-when-plan` | delivered (rev 113, base `9c80e06`) | — | This section and `tools/scan_break_in_block.py`; nothing compiled or run |
| R1 | `break-1-loop-only` | open | n450, n450b, n450c, n451, n451b, n452, n453, n454, n455 (n456 free) | 22.4; scanner output first |
| R2 | `when-1-main-module` | open (after R1 is green) | n460-n465, n461b, n470 | 22.5 |

### 22.8 How to continue in a fresh chat (hand-off for rounds 1 and 2)

1. **Maintainer gives the AI:** the files listed in 22.4 / 22.5 (ALWAYS including `ARCHITECTURE.md`, `interfaces.txt` and `tools.txt`: `patch_engine.py`, `patch_template.py`, `check_sync.py`, `run_tests.py`), the commit hash of the pack, the answers to Q1-Q5 if they differ from the defaults, and the prompt: *"ทำ Round 1 (`break-1-loop-only`) ของ Section 22 ใน ARCHITECTURE.md"* (likewise Round 2 `when-1-main-module`).
2. **The AI must:** read sections 0, 10, 14 and 22 first; check the base hash and that every listed file is present (if one is missing: stop and ask, R7 / R10); re-verify the findings of its round in the files before coding (the statuses of 22.2 are guesses until then); implement ONLY that round (R4) and obey R9 and D1-D10; run the pre-flight checklist of 14.6; keep the patch within what one answer can hold (if the round does not fit, split it and update 22.7 first).
3. **Deliver** `tools/patch_<id>.py` with the code edits, the new tests (`tests/new/n4XX_*.nash` + `.expected`, or `# expect-error:` files) via `p.new_file(...)`, and the update of `ARCHITECTURE.md` (revision line, history, 14.9 row, 22.7, notes for the next round, every finding / decision that changed), then the standard HAND-OFF NOTE (14.5) listing every existing test the patch edits and anything that could not be verified without a compiler.
4. **After the maintainer's green run** a docs-only patch `tools/patch_docs_<topic>.py` records the result: the test count in "Last verified state" and the state in 22.7 / 14.9 change only then (14.4).

### 22.9 Notes for the next sessions (rounds fill this in)

* (empty: R1 records what Nash did before the change, where the checks live, and the scanner result; R2 records how each start mode registers the main module.)'''

p.edit("ARCHITECTURE.md", "append section 22",
'''4. **After the maintainer's green run** a docs-only patch `tools/patch_docs_<topic>.py` records the result: the test count in "Last verified state" and the state in 21.8.7 change only then (14.4).''',
SECTION)

SCAN = r'''#!/usr/bin/env python3
"""
Find `break` statements (without a label) whose innermost enclosing construct is a `block`.

Nash today (like Nim 2.x) lets an unnamed `break` leave the innermost `block`. Section 22 of
ARCHITECTURE.md changes this to the Nimony rule: an unnamed `break` leaves the innermost LOOP
(`for` / `while`) only. This script lists the places in .nash files that behave differently
afterwards, so they can be reviewed BEFORE the behaviour changes. It is a text scan by
indentation (it does not parse Nash), so check each hit by eye.

  CHANGES   the block sits inside a loop: the unnamed `break` used to leave the block, it will
            leave the loop. Silent change of behaviour: fix it with a named block
            (`block flag:` ... `break flag`).
  ERROR     there is no loop around the block (inside the same proc): after the change this is
            a compile error ("`break` without a label only leaves a loop; ...").

Usage (repository root):
    python3 tools/scan_break_in_block.py tests lib src          # directories or files
    python3 tools/scan_break_in_block.py --all tests            # also list the breaks that are fine
"""
import os
import re
import sys

LOOPS = ("for", "while")
BLOCKS = ("block",)
BOUNDARY = ("proc", "func", "iterator", "method", "template", "macro", "converter")
HEADERS = LOOPS + BLOCKS + BOUNDARY

BREAK_RE = re.compile(r"(?<![\w`'\"])break(?![\w`'\"])")


def strip_code(line, in_triple):
    """Blank out string literals and comments (keeps columns). Returns (text, in_triple)."""
    out = []
    i = 0
    n = len(line)
    while i < n:
        if in_triple:
            j = line.find('"""', i)
            if j < 0:
                out.append(" " * (n - i))
                return "".join(out), True
            out.append(" " * (j + 3 - i))
            i = j + 3
            in_triple = False
            continue
        c = line[i]
        if line.startswith('"""', i):
            in_triple = True
            out.append("   ")
            i += 3
            continue
        if c == "#":
            out.append(" " * (n - i))
            break
        if c in "\"'":
            j = i + 1
            while j < n and line[j] != c:
                j += 2 if line[j] == "\\" else 1
            out.append(" " * (min(j, n - 1) + 1 - i))
            i = j + 1
            continue
        out.append(c)
        i += 1
    return "".join(out), in_triple


def first_word(s):
    m = re.match(r"\s*([A-Za-z_]\w*)", s)
    return m.group(1) if m else ""


def header_chain(text):
    """Headers on one line before a `break`, e.g. 'for i in x: block b: break' -> ['for', 'block']."""
    chain = []
    for seg in text.split(":"):
        w = first_word(seg)
        if w in HEADERS:
            chain.append(w)
    return chain


def scan_file(path, show_all):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            raw = f.read().splitlines()
    except OSError as e:
        print("cannot read %s: %s" % (path, e))
        return 0, 0
    lines, in_triple = [], False
    for ln in raw:
        code, in_triple = strip_code(ln, in_triple)
        lines.append(code)
    changes = errors = 0
    for idx, code in enumerate(lines):
        for m in BREAK_RE.finditer(code):
            rest = code[m.end():]
            if re.match(r"\s*[A-Za-z_]\w*", rest) and not rest.lstrip().startswith(";"):
                continue  # `break name`: named, unchanged
            # constructs from the inside out: first the headers on this very line, then by indentation
            before = code[:m.start()]
            stack = list(reversed(header_chain(before)))
            indent = len(code) - len(code.lstrip())
            j = idx - 1
            cur = indent
            while j >= 0 and cur > 0:
                t = lines[j]
                if t.strip():
                    ind = len(t) - len(t.lstrip())
                    if ind < cur:
                        w = first_word(t)
                        if w in HEADERS:
                            stack.append(w)
                            if w in BOUNDARY:
                                break
                        cur = ind
                j -= 1
            innermost = next((w for w in stack if w in LOOPS + BLOCKS), "")
            if innermost in BLOCKS:
                loop_around = False
                for w in stack:
                    if w in BOUNDARY:
                        break
                    if w in LOOPS:
                        loop_around = True
                        break
                if loop_around:
                    changes += 1
                    print("%s:%d: CHANGES  %s" % (path, idx + 1, raw[idx].strip()))
                else:
                    errors += 1
                    print("%s:%d: ERROR    %s" % (path, idx + 1, raw[idx].strip()))
            elif show_all:
                print("%s:%d: fine     %s" % (path, idx + 1, raw[idx].strip()))
    return changes, errors


def main(argv):
    show_all = "--all" in argv
    targets = [a for a in argv if not a.startswith("--")] or ["."]
    files = []
    for t in targets:
        if os.path.isdir(t):
            for dp, dn, fn in os.walk(t):
                dn[:] = [d for d in dn if not d.startswith(".")]
                files += [os.path.join(dp, f) for f in sorted(fn) if f.endswith((".nash", ".nsh"))]
        else:
            files.append(t)
    tc = te = 0
    for p in files:
        c, e = scan_file(p, show_all)
        tc += c
        te += e
    print("\n%d file(s) scanned: %d place(s) change behaviour (CHANGES), %d become an error (ERROR)." % (len(files), tc, te))


if __name__ == "__main__":
    main(sys.argv[1:])
'''

p.new_file("tools/scan_break_in_block.py", "scanner for unnamed `break` whose innermost target is a block", SCAN)

p.run()
