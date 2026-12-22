#!/usr/bin/env python3
"""Roadmap 27 (perf-vm): plan, R0 measuring tool, `bench.py --ratio`. No change in src/ or nash.nim.
Base: master cb0dcdf.  Nothing compiled or profiled by the author."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-plan", title="roadmap 27 plan + measuring tools (no source change)")

ROADMAP = r'''# Nash — Roadmap 27: VM speed and memory (`perf-vm`) — roadmap and status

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
| F1 | `evalExpr` (14) is one proc with many branches that hold `Val`, string, seq and `FieldMap` locals. Its native stack frame is probably large, and every node visit pays for it | HYPOTHESIS; R0 prints the frame sizes |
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

`--mm:arc` in R0 is a measurement only: it does not free reference cycles, so it is not a candidate build.

## 27.8 Status board and notes

| Round | State | Notes |
|---|---|---|
| R0 | delivered, not run | |
'''

PROBE = r'''#!/usr/bin/env bash
# Roadmap 27 R0: build variants with gcc, bench them, profile, print stack frame sizes. Changes no source.
# Run from the repository root:  bash tools/perf_probe.sh [outdir]
set -u
OUT=${1:-/tmp/nash_probe}
RUNS=${RUNS:-15}
CASES="startup loop_math proc_calls seq_ops objects text_words str_param"
FLAGS=(-d:danger --opt:speed --passC:"-O3 -march=native -flto" --passL:"-flto" --hints:off)
mkdir -p "$OUT" || exit 1
R="$OUT/report.txt"
: > "$R"
say() { echo "== $*" | tee -a "$R"; }

build() {   # build <name> <extra nim flags...>
  local name=$1; shift
  say "build $name"
  nim c "${FLAGS[@]}" "$@" --nimcache:"$OUT/nc_$name" -o:"$OUT/nash_$name" nash.nim >"$OUT/build_$name.log" 2>&1 ||
    { say "BUILD FAILED: $name"; tail -5 "$OUT/build_$name.log" >>"$R"; return 1; }
}

bench() {   # bench <name> <extra bench flags...>
  local name=$1; shift
  say "bench $name"
  python3 tools/bench_kit/bench.py --nash "$OUT/nash_$name" --nim= --runs "$RUNS" --ratio \
    --save "$OUT/$name.json" "$@" $CASES 2>&1 | tee -a "$R"
}

say "versions"
{ nim --version | head -1; gcc --version | head -1; uname -m; } >>"$R" 2>&1

build base && bench base
build arc --mm:arc && bench arc --compare "$OUT/base.json"

# PGO: instrumented build, train on the test suite (not on the bench cases), rebuild with the profile.
if build pgo --passC:-fprofile-generate --passL:-fprofile-generate; then
  say "pgo training (test failures here matter: note them)"
  python3 run_tests.py --nash "$OUT/nash_pgo" 2>&1 | tail -3 | tee -a "$R"
  say "gcda files: $(find "$OUT/nc_pgo" -name '*.gcda' | wc -l)"
  build pgo -f --passC:-fprofile-use --passL:-fprofile-use && bench pgo --compare "$OUT/base.json"
fi

if build prof --passC:-g; then
  say "stack frame reservations (bytes, hex)"
  objdump -d --no-show-raw-insn "$OUT/nash_prof" | awk '
    /^[0-9a-f]+ <.*>:$/ { f=$2; n=0; want = (f ~ /evalExpr|evalBuiltin|execStmt|callProc|assignLVal|evalWrapped/) }
    want && n < 60 { n++; if ($0 ~ /sub +\$0x[0-9a-f]+,%rsp/) print f, $(NF-1), $NF }' >>"$R"
  say "code size of the same procs"
  nm -S --size-sort "$OUT/nash_prof" | grep -E 'evalExpr|evalBuiltin|execStmt|callProc|assignLVal' >>"$R"
  for c in loop_math proc_calls seq_ops objects text_words; do
    say "perf $c"
    if perf record -F 20000 -o "$OUT/perf_$c.data" "$OUT/nash_prof" "tools/bench_kit/cases/$c.nash" >/dev/null 2>"$OUT/perf.err"; then
      perf report -i "$OUT/perf_$c.data" --no-children --stdio 2>/dev/null | head -40 >>"$R"
    else
      say "perf failed (see $OUT/perf.err; maybe: sudo sysctl kernel.perf_event_paranoid=1)"
      break
    fi
  done
fi
say "done: send $R"
'''

p.new_file("docs/roadmaps/27-perf-vm.md", "roadmap 27", ROADMAP)
p.new_file("tools/perf_probe.sh", "R0 measuring script", PROBE)

B = "tools/bench_kit/bench.py"
p.edit(B, "--ratio option", '    ap.add_argument("--compare")\n',
       '    ap.add_argument("--compare")\n    ap.add_argument("--ratio", action="store_true", help="nash / python, startup subtracted")\n')
p.edit(B, "startup times for --ratio",
       "    if a.scaling:\n        with tempfile.TemporaryDirectory() as tmp:\n",
       "    if a.scaling or a.ratio:\n        with tempfile.TemporaryDirectory() as tmp:\n")
p.edit(B, "ratio header", 'print(head + ("   nash vs saved" if old else ""))',
       'print(head + ("   nash vs saved" if old else "") + ("   nash/py" if a.ratio else ""))')
p.edit(B, "ratio column", "            print(line, flush=True)\n",
       '''            if a.ratio and case != "startup" and all("time" in row[l] for l in ("nash", "python")):
                num = row["nash"]["time"] - base["nash"]
                den = row["python"]["time"] - base["python"]
                line += "   %.2f" % (num / den) if den > 0.01 else "   (small)"
            print(line, flush=True)
''')

A = "ARCHITECTURE.md"
p.edit(A, "revision", "**Revision 184** (2026-12-22)", "**Revision 185** (2026-12-23)")
p.edit(A, "document map", "| `docs/roadmaps/26-perf-string-read.md` |\n",
       "| `docs/roadmaps/26-perf-string-read.md` |\n| 27 | VM speed and memory (`perf-vm`) — roadmap and status | `docs/roadmaps/27-perf-vm.md` |\n")
p.edit("docs/HISTORY.md", "history entry", "A `noinline` experiment was slower and was reverted.",
       "A `noinline` experiment was slower and was reverted.\n- **Rev 185** (2026-12-23) `docs-perf-vm-plan` (base `cb0dcdf`): roadmap 27 `perf-vm` (27), `tools/perf_probe.sh`,\n  `bench.py --ratio`. No change in `src/`; not run.")
p.edit("docs/STATUS.md", "work board row", "state per round: 25.7 |",
       "state per round: 25.7 |\n| VM speed and memory (plan in section 27) | Claude (planned; any assistant) | perf-vm | per round, 27.5 | plan delivered (rev 185); R0 not run |")
p.run()
