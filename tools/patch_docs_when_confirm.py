#!/usr/bin/env python3
"""patch id: docs-when-confirm  (rev 115 -> rev 116, documentation only)

Records the maintainer's green run of section 22, rounds 1 and 2:
    389 passed, 0 failed, 0 skipped
    in sync: 48 lexer words, 322 builtins typed, 328 documented rows
Touches ARCHITECTURE.md only: no build needed, but run --dry-run first.

    python3 tools/patch_docs_when_confirm.py --dry-run
    python3 tools/patch_docs_when_confirm.py
    python3 tools/patch_docs_when_confirm.py --revert

Same rules as tools/patch_engine.py (14.4): every anchor must occur exactly once,
all edits or none, nothing is written on a mismatch.
"""
import sys, os

TARGET = "ARCHITECTURE.md"
REQUIRES = "when-1-main-module"   # rev 115 must be applied

EDITS = []
def edit(old, new):
    EDITS.append((old, new))

# 1. Revision line
edit("**Revision 115** (2026-12-12).", "**Revision 116** (2026-12-12).")

# 2. History entry (after rev 115, before the Audience block)
edit(
    "and the REPL transcript n470 (not counted by `run_tests.py`).\n> Audience:",
    "and the REPL transcript n470 (not counted by `run_tests.py`).\n"
    "rev 116 = docs only, `docs-when-confirm`: rounds `break-1-loop-only` (rev 114) and "
    "`when-1-main-module` (rev 115) confirmed green by the maintainer in one run "
    "(`run_tests.py`: 389 passed, 0 failed, 0 skipped = 368 + 13 + 8, as expected; "
    "`check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); "
    "\"Last verified state\", the test index (12), the work board (14.9), 22.7 and 22.9 updated; "
    "section 22 is finished. `tools/run_repl_tests.py`: 15 tests, 0 failed (n470 included); "
    "`grep -rn grpStmts src/` finds no walker besides 07, 11 and 15. No source change.\n> Audience:",
)

# 3. Last verified state
edit(
    "Last verified state (rev 110, reported by the maintainer; `python3 tools/run_symlink_tests.py` 5 ok): "
    "`python3 run_tests.py --nash <binary>` reports 368 passed,",
    "Last verified state (rev 116, reported by the maintainer; `python3 tools/run_symlink_tests.py` "
    "5 ok at rev 112): `python3 run_tests.py --nash <binary>` reports 389 passed,",
)
edit(
    "command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`).",
    "command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`), "
    "unnamed `break` that leaves loops only, `when isMainModule:`.",
)

edit(
    "`python3 tools/run_repl_tests.py` was last reported at rev 93 (14 tests, 0 failed, n420 included).",
    "`python3 tools/run_repl_tests.py` was last reported at rev 116 (15 tests, 0 failed, n420 and n470 included).",
)

# 4. Test index (12)
edit(
    "(section 22 round 1, rev 114; expected output written by hand, nothing could be run)",
    "(section 22 round 1, rev 114; expected output written by hand, confirmed green in rev 116)",
)
edit(
    "(section 22 round 2, rev 115; expected output written by hand, nothing could be run)",
    "(section 22 round 2, rev 115; expected output written by hand; n460-n465 and the REPL "
    "transcript n470 confirmed green in rev 116)",
)

# 5. Work board (14.9)
edit(
    "plan delivered (rev 113); R1 `break-1-loop-only` delivered (rev 114, not yet run); "
    "R2 `when-1-main-module` delivered (rev 115, not yet run; built on top of R1); state per round: 22.7 |",
    "done: plan (rev 113); R1 `break-1-loop-only` (rev 114) and R2 `when-1-main-module` (rev 115, "
    "built on top of R1) confirmed green in one run (rev 116, 389 tests, 15 REPL tests); "
    "section 22 finished; state per round: 22.7 |",
)

# 6. Status board (22.7)
edit(
    "| R1 | `break-1-loop-only` | delivered (rev 114, base `9c80e06`), NOT yet run by the maintainer | "
    "n450, n450b, n450c, n451, n451b, n452, n453, n454, n455, n456, n456b, n457, n457b | "
    "22.4, notes in 22.9; then a docs-only patch records the green run (count in \"Last verified state\") |",
    "| R1 | `break-1-loop-only` | done (rev 114, base `9c80e06`), confirmed green in rev 116 (run together with R2) | "
    "n450, n450b, n450c, n451, n451b, n452, n453, n454, n455, n456, n456b, n457, n457b | "
    "22.4, notes in 22.9; `run_tests.py`: 389 passed, 0 failed, 0 skipped |",
)
edit(
    "| R2 | `when-1-main-module` | delivered (rev 115, base `9c80e06` + R1), NOT yet run by the maintainer | "
    "n460, n461, n461b, n462, n462b, n463, n464, n465 (+ REPL transcript n470) | "
    "22.5, notes in 22.9; then a docs-only patch records the green run (count in \"Last verified state\") |",
    "| R2 | `when-1-main-module` | done (rev 115, base `9c80e06` + R1), confirmed green in rev 116 | "
    "n460, n461, n461b, n462, n462b, n463, n464, n465 (+ REPL transcript n470) | "
    "22.5, notes in 22.9; `run_tests.py`: 389 passed, 0 failed, 0 skipped; `run_repl_tests.py`: 15 ok; `check_sync.py` in sync "
    "(48 lexer words, 322 builtins typed, 328 documented rows) |\n"
    "| docs | `docs-when-confirm` | delivered (rev 116) | — | Records the green run in \"Last verified state\", "
    "12, 14.9, 22.7 and 22.9; section 22 is finished |",
)

# 7. Notes (22.9): the "next session" bullet becomes the record of the green run
edit(
    "* **Next session (after the green run):** a docs-only patch `docs-when-confirm` records the counts in "
    "\"Last verified state\", 22.7 and 14.9; section 22 is then finished. A later extension, if wanted:",
    "* **Green run (rev 116, `docs-when-confirm`).** One run of both rounds on the maintainer's build: "
    "`run_tests.py` 389 passed, 0 failed, 0 skipped (368 + 13 + 8, as expected above); `check_sync.py` in sync "
    "(48 lexer words, 322 builtins typed, 328 documented rows); `tools/run_repl_tests.py`: 15 tests, 0 failed "
    "(n470 included). That settles the counts (round 1 (e), round 2 (c)), round 1 (b) (no older test expects the "
    "old message), round 2 (a) (`grep -rn grpStmts src/` lists only 07 (builders), 04 (field), 15 (runs a group) "
    "and 11 (the checker and the two `*` pre-scans): no other walker sees the dropped body), round 2 (b) (`when` "
    "lexes as `tokIdent`: n465 passes), round 2 (d) (the error text of n464) and round 2 (e) (n470 passes). Still "
    "open, because the report did not cover them: the scanner and the other checks of round 1 (a), (c), (d) on "
    "scripts outside the tests, and the untested cases of round 2 (f). Section 22 is finished. A later extension, "
    "if wanted:",
)


def main():
    argv = sys.argv[1:]
    dry, revert = "--dry-run" in argv, "--revert" in argv
    if not os.path.exists(TARGET):
        sys.exit(f"ERROR: {TARGET} not found (run from the repository root)")
    with open(TARGET, encoding="utf-8", newline="") as f:
        text = f.read()
    for old, new in EDITS:
        a, b = (new, old) if revert else (old, new)
        n = text.count(a)
        if n != 1:
            sys.exit(f"ERROR: anchor occurs {n} times (need exactly 1); nothing written.\n"
                     f"  anchor: {a[:110]!r}\n"
                     f"  The file differs from the one this patch was written for (14.4): "
                     f"send the current {TARGET} to the author.")
    for old, new in EDITS:
        a, b = (new, old) if revert else (old, new)
        text = text.replace(a, b, 1)
    verb = "reverted" if revert else "applied"
    if dry:
        print(f"dry run OK: {len(EDITS)} edits would be {verb} to {TARGET}")
        return
    with open(TARGET, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print(f"{len(EDITS)} edits {verb} to {TARGET}")

if __name__ == "__main__":
    main()
