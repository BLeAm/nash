#!/usr/bin/env python3
"""Docs only: round `bin-1-types-literals` (rev 88) confirmed green by the maintainer. Run from the repo root (dry run first)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin-1-green", title="docs: round bin-1-types-literals confirmed green (rev 89)", requires=[])

p.edit("ARCHITECTURE.md", "revision number", "**Revision 88** (2026-12-08).", "**Revision 89** (2026-12-09).")

p.edit("ARCHITECTURE.md", "history entry rev 89",
"249 + 12 = 261 builtins typed, 255 + 12 = 267 documented rows, 48 lexer words).\n",
"249 + 12 = 261 builtins typed, 255 + 12 = 267 documented rows, 48 lexer words).\n"
"rev 89 = docs only: round `bin-1-types-literals` (rev 88) confirmed green by the maintainer (317 passed, 0 failed, 0 skipped; "
"`check_sync.py` in sync: 48 lexer words, 261 builtins typed, 267 documented rows), \"Last verified state\", the work board (14.9), "
"the status board (21.6) and the test index (12) updated; no source change.\n")

p.edit("ARCHITECTURE.md", "Last verified state",
"Last verified state (rev 86, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 308 passed,",
"Last verified state (rev 88, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 317 passed,")
p.edit("ARCHITECTURE.md", "Last verified state: check_sync numbers",
"is in sync (48 lexer words, 249 builtins typed, 255 documented rows); `python3 tools/run_repl_tests.py`",
"is in sync (48 lexer words, 261 builtins typed, 267 documented rows); `python3 tools/run_repl_tests.py`")

p.edit("ARCHITECTURE.md", "test index (12): n400-n405c",
"* A test that uses `times`, `json` or `html` imports it",
"* n400-n405c (sized numeric types, section 21 round 1): n400 `byte` / `uint8` declarations, same type, `seq[byte]` from an int literal seq; "
"n401 wrap-around arithmetic (`+=`, `-`, `and`, `not`, `shl`), explicit conversions masking to the width, `float32` rounding; "
"n402 `\\xHH` escapes in double-quoted, single-quoted and `&\"...\"` strings; n402b `\\x` without two hex digits is an error; "
"n403 literal suffixes with and without the apostrophe (`0xFF'u8`, `0xFFu8`, `-5'i8`, `1.5'f32`, `3'f64`, `0b1010'u16`); "
"n404 overloads on `int` / `byte` / `int16` / `float32` / `float`, literal arguments, default values, object fields; "
"n405 / n405b / n405c errors: literal out of range, `byte + int`, `int` assigned to `byte`.\n"
"* A test that uses `times`, `json` or `html` imports it")

p.edit("ARCHITECTURE.md", "work board row (14.9)",
"round 1 `bin-1-types-literals` delivered (rev 88, not yet run); rounds 2-4 planned (section 21)",
"round 1 `bin-1-types-literals` done (rev 89, 317 tests green); round 2 next, rounds 3-4 planned (section 21)")

p.edit("ARCHITECTURE.md", "status board (21.6)",
"delivered (rev 88, base `cae66d0`), not yet run by the maintainer",
"done (rev 88 source, confirmed green in rev 89: 317 passed, check_sync in sync; base `cae66d0`)")

p.run()
