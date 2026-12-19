#!/usr/bin/env python3
"""Time tests/bench/*.nash. Usage: python3 tools/run_bench.py --nash ./nash [--runs 5]
Prints the best and the median wall time of each script, and its output."""
import argparse
import glob
import os
import subprocess
import sys
import tempfile
import time


def run_once(nash, f):
    """One run of script `f`: (seconds, max RSS in KB or None, exit code, stdout, stderr). RSS needs os.wait4 (Unix)."""
    with tempfile.TemporaryFile("w+") as fo, tempfile.TemporaryFile("w+") as fe:
        t0 = time.perf_counter()
        pr = subprocess.Popen([nash, os.path.basename(f)], cwd=os.path.dirname(f), stdout=fo, stderr=fe)
        rss = None
        if hasattr(os, "wait4"):
            _, status, ru = os.wait4(pr.pid, 0)
            pr.returncode = os.WEXITSTATUS(status) if os.WIFEXITED(status) else 128 + os.WTERMSIG(status)
            rss = ru.ru_maxrss // 1024 if sys.platform == "darwin" else ru.ru_maxrss     # macOS counts bytes, Linux KB
        else:
            pr.wait()
        dt = time.perf_counter() - t0
        fo.seek(0)
        fe.seek(0)
        return dt, rss, pr.returncode, fo.read(), fe.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", default="./nash")
    ap.add_argument("--runs", type=int, default=5)
    a = ap.parse_args()
    nash = os.path.abspath(a.nash)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "bench")
    print("%-18s %9s %9s %8s  %s" % ("script", "best s", "median s", "max MB", "output"))
    for f in sorted(glob.glob(os.path.join(root, "*.nash"))):
        times, rsses, out = [], [], ""
        for _ in range(max(1, a.runs)):
            dt, rss, code, so, se = run_once(nash, f)
            times.append(dt)
            if rss is not None:
                rsses.append(rss)
            if code != 0:
                sys.exit("%s failed:\n%s%s" % (f, so, se))
            out = so.strip()
        times.sort()
        mb = "%8.1f" % (max(rsses) / 1024.0) if rsses else "%8s" % "-"
        print("%-18s %9.3f %9.3f %s  %s" % (os.path.basename(f), times[0], times[len(times) // 2], mb, out))


if __name__ == "__main__":
    main()
