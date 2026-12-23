#!/usr/bin/env bash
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
