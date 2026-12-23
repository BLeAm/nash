#!/usr/bin/env python3
"""Roadmap 28: close round L0 (documents only).
Base: dev-lsp 1aaf4e2 + lsp-0-positions. Run from the repository root (--dry-run first)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-lsp-0-close", title="close roadmap 28 L0", requires=["lsp-0-positions"])

p.edit('docs/roadmaps/28-lsp.md', "hunk 1",
'Report: size in bytes of the release binary (same build command each time, `tools/build_release.sh` if that is the\nusual one), and for L0 also `tools/bench.py` against the base, because L0 makes `Expr` and `Stmt` larger.\nThe assistant raises it when a round adds more than 200 KB, or the binary passes 4.5 MB.\n',
'Report: size in bytes of the release binary (same build command each time, `tools/build_release.sh` if that is the\nusual one), and for L0 also `tools/bench_kit/bench.py` against the base, because L0 makes `Expr` and `Stmt` larger.\nThe assistant raises it when a round adds more than 200 KB, or the binary passes 4.5 MB.\n')

p.edit('docs/roadmaps/28-lsp.md', "hunk 2",
'|---|---|---|---|\n| L0 | implemented (rev 204), NOT yet built or run by the maintainer | | see 28.12 |\n| L1 – L8 | not started | | |\n',
'|---|---|---|---|\n| L0 | done (rev 204, confirmed rev 205) | 3138336 | 28.12; baseline in 28.13 |\n| L1 – L8 | not started | | |\n')

p.edit('docs/roadmaps/28-lsp.md', "hunk 3",
'\n## 28.11 Questions for the maintainer (unanswered = default)\n',
'\n## 28.13 Baseline after L0 (maintainer, rev 205)\n\n`nash_latest` with L0 applied: 3138336 bytes. Compare later rounds with these figures, built the same way.\nL0 itself has no before / after comparison: the binary before it was a PGO build.\n\n`python3 tools/bench_kit/bench.py --nash <binary> --c` (seconds, max RSS):\n\n| Case | Time | RSS | Case | Time | RSS |\n|---|---|---|---|---|---|\n| startup | 0.001 | 16MB | str_slice | 0.021 | 17MB |\n| loop_math | 0.130 | 16MB | str_while_len | 0.013 | 17MB |\n| proc_calls | 0.045 | 16MB | str_for | 0.020 | 17MB |\n| seq_ops | 0.118 | 30MB | str_param | 0.086 | 17MB |\n| seq_pass | 0.012 | 16MB | str_field | 0.021 | 17MB |\n| string_read | 0.019 | 17MB | str_elem | 0.021 | 17MB |\n| text_words | 0.059 | 17MB | str_find | 0.022 | 17MB |\n| objects | 0.202 | 49MB | str_append | 0.015 | 17MB |\n| str_index | 0.020 | 17MB | | | |\n\n## 28.11 Questions for the maintainer (unanswered = default)\n')

p.edit('docs/STATUS.md', "hunk 1",
'\n`perf-vm-7-int-sort` (rev 195, confirmed rev 198), latest verified state: `run_tests.py` 636 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.\n\n',
'\n`lsp-0-positions` (rev 204, confirmed rev 205), latest verified state: `run_tests.py` 638 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.\n\n`perf-vm-7-int-sort` (rev 195, confirmed rev 198), earlier verified state: `run_tests.py` 636 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.\n\n')

p.edit('ARCHITECTURE.md', "hunk 1",
'\n**Revision 204** (2026-12-24). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.\n\n',
'\n**Revision 205** (2026-12-24). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.\n\n')

p.edit('docs/HISTORY.md', "hunk 1",
'  AST nodes, `NashCompileError.span` (28.12); test n724. No behaviour change.\n',
'  AST nodes, `NashCompileError.span` (28.12); test n724. No behaviour change.\n- **Rev 205** (2026-12-24) `docs-lsp-0-close` (docs only): L0 green (638 tests, 34 REPL tests, `check_sync.py` in sync);\n  binary 3138336 bytes and the benchmark baseline recorded (28.13).\n')

p.run()
