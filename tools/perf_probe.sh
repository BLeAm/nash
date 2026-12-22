#!/usr/bin/env bash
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
  python3 run_tests.py -v --nash "$OUT/nash_pgo" >"$OUT/pgo_tests.log" 2>&1
  grep '^FAIL' "$OUT/pgo_tests.log" | tee -a "$R"
  tail -3 "$OUT/pgo_tests.log" | tee -a "$R"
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
