#!/usr/bin/env python3
"""Time tests/bench/*.nash. Usage: python3 tools/run_bench.py --nash ./nash [--runs 5]
Prints the best and the median wall time of each script, and its output."""
import argparse
import glob
import os
import subprocess
import sys
import time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", default="./nash")
    ap.add_argument("--runs", type=int, default=5)
    a = ap.parse_args()
    nash = os.path.abspath(a.nash)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "bench")
    print("%-18s %9s %9s  %s" % ("script", "best s", "median s", "output"))
    for f in sorted(glob.glob(os.path.join(root, "*.nash"))):
        times, out = [], ""
        for _ in range(max(1, a.runs)):
            t0 = time.perf_counter()
            r = subprocess.run([nash, os.path.basename(f)], cwd=os.path.dirname(f), capture_output=True, text=True)
            times.append(time.perf_counter() - t0)
            if r.returncode != 0:
                sys.exit("%s failed:\n%s%s" % (f, r.stdout, r.stderr))
            out = r.stdout.strip()
        times.sort()
        print("%-18s %9.3f %9.3f  %s" % (os.path.basename(f), times[0], times[len(times) // 2], out))


if __name__ == "__main__":
    main()
