#!/usr/bin/env python3
"""Roadmap 27, R1 `perf-vm-1-pgo`: PGO release build script + R0 results in the docs. No change in src/ or nash.nim."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-vm-1-pgo", title="PGO release build script, R0 results", requires=["docs-perf-vm-plan"])

SCRIPT = r'''#!/usr/bin/env bash
# Release build of Nash with gcc PGO (roadmap 27, R1): instrumented build -> test suite as training -> rebuild.
# Run from the repository root:  bash tools/build_release.sh [output]     (default ./nash_release)
# NASH_MARCH=x86-64-v2 bash tools/build_release.sh   for a binary that must run on other machines.
set -euo pipefail
OUT=$(realpath -m "${1:-./nash_release}")
MARCH=${NASH_MARCH:-native}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
FLAGS=(-d:danger --opt:speed --passC:"-O3 -march=$MARCH -flto" --passL:"-flto" --hints:off --nimcache:"$TMP/nc")

echo "== 1/3 instrumented build"
nim c "${FLAGS[@]}" --passC:-fprofile-generate --passL:-fprofile-generate -o:"$TMP/nash" nash.nim
echo "== 2/3 training on the test suite"
if ! python3 run_tests.py --nash "$TMP/nash" >"$TMP/train.log" 2>&1; then
  tail -20 "$TMP/train.log"
  echo "training run failed: no release binary was made" >&2
  exit 1
fi
tail -1 "$TMP/train.log"
if [ -z "$(find "$TMP/nc" -name '*.gcda' -print -quit)" ]; then
  echo "no .gcda profile was written: no release binary was made" >&2
  exit 1
fi
echo "== 3/3 optimized build"
nim c -f "${FLAGS[@]}" --passC:-fprofile-use --passL:-fprofile-use -o:"$TMP/nash" nash.nim
mv "$TMP/nash" "$OUT"
echo "done: $OUT   (verify: python3 run_tests.py --nash $OUT)"
'''
p.new_file("tools/build_release.sh", "PGO release build", SCRIPT)

R = "docs/roadmaps/27-perf-vm.md"
p.edit(R, "F1 status and R0 results", "| HYPOTHESIS; R0 prints the frame sizes |\n",
       "| MEASURED: 640 bytes, moderate (27.9); R2 gets low priority |\n")
p.edit(R, "board", "| R0 | delivered, not run | |\n",
       """| R0 | done except `perf` (blocked by `perf_event_paranoid`) | 27.9 |
| R1 | delivered | `tools/build_release.sh` |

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
""")
p.edit(R, "Q4", "| Q3 | Closure compilation? | no, ask again after R5 |\n",
       "| Q3 | Closure compilation? | no, ask again after R5 |\n| Q4 | A study of ORC cost on `objects` (a patch plan only if cycles stay safe)? | yes, together with R6 |\n")

p.edit("ARCHITECTURE.md", "revision", "**Revision 185** (2026-12-23)", "**Revision 186** (2026-12-23)")
p.edit("docs/HISTORY.md", "history", "  `bench.py --ratio`. No change in `src/`; not run.",
       "  `bench.py --ratio`. No change in `src/`; not run.\n- **Rev 186** (2026-12-23) `perf-vm-1-pgo`: R0 results (27.9); `tools/build_release.sh` (gcc PGO). No change in `src/`.")
p.edit("docs/STATUS.md", "work board", "plan delivered (rev 185); R0 not run", "R0 measured (rev 186, `perf` pending); R1 PGO script delivered")
p.run()
