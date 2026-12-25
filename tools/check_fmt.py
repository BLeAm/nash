#!/usr/bin/env python3
"""
Formatter checks (roadmap 28, L7a):  python3 tools/check_fmt.py --nash <binary>

  1. tests/fmt/<name>.input formats to <name>.expected, and formatting <name>.expected changes nothing
     (each pair is also run with CRLF line ends).
  2. corpus: on a COPY of tests/, every *.nash that parses is formatted with no refusal, a second run changes nothing,
     and `nash --check` ends with the same exit code as before.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(nash, args, data=None, cwd=None):
    try:
        return subprocess.run([nash] + args, input=data, cwd=cwd, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, b"", b"timeout")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def check_pairs(nash, problems):
    inputs = sorted(glob.glob(os.path.join(ROOT, "tests", "fmt", "*.input")))
    if not inputs:
        problems.append("no pairs found in tests/fmt")
    for path in inputs:
        src = read(path).replace(b"\r\n", b"\n")
        want = read(path[:-len(".input")] + ".expected").replace(b"\r\n", b"\n")
        for label, eol in (("LF", b"\n"), ("CRLF", b"\r\n")):
            for what, data in (("input", src), ("expected", want)):
                p = run(nash, ["--fmt", "-"], data.replace(b"\n", eol))
                if p.returncode != 0 or p.stdout != want.replace(b"\n", eol):
                    problems.append("%s (%s, %s): exit %d\n%s%s" % (
                        os.path.basename(path), what, label, p.returncode,
                        p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")))
    return len(inputs)


def check_corpus(nash, problems):
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "tests")
        shutil.copytree(os.path.join(ROOT, "tests"), copy, symlinks=True)
        files = [f for f in sorted(glob.glob(os.path.join(copy, "**", "*.nash"), recursive=True))
                 if not os.path.islink(f)]
        # all --check runs before any formatting: tests import each other
        before = {}
        for f in files:
            before[f] = run(nash, ["--check", os.path.basename(f)], cwd=os.path.dirname(f))
        done = changed = 0
        unparsed = []
        for f in files:
            rel = os.path.relpath(f, copy)
            old = read(f)
            p = run(nash, ["--fmt", f])
            if p.returncode != 0:
                said = before[f].stdout + before[f].stderr
                if before[f].returncode != 0 and (b"LexerError" in said or b"ParseError" in said):
                    unparsed.append(rel)
                else:
                    problems.append("%s: refused: %s" % (rel, p.stderr.decode(errors="replace").strip()))
                continue
            done += 1
            changed += read(f) != old
            if run(nash, ["--fmt-check", f]).returncode != 0:
                problems.append("%s: a second run would change it again" % rel)
        for f in files:
            code = run(nash, ["--check", os.path.basename(f)], cwd=os.path.dirname(f)).returncode
            if code != before[f].returncode:
                problems.append("%s: --check exit code %d before formatting, %d after"
                                % (os.path.relpath(f, copy), before[f].returncode, code))
        print("corpus: %d files, %d formatted (%d changed), %d refused because they do not parse"
              % (len(files), done, changed, len(unparsed)))
        for rel in unparsed:
            print("  does not parse:", rel)
        if done == 0:
            problems.append("corpus: nothing was formatted")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", default="./nash")
    a = ap.parse_args()
    nash = os.path.abspath(a.nash)
    if not os.path.isfile(nash):
        sys.exit("Cannot run %r - use --nash to point at the compiled binary" % nash)
    problems = []
    pairs = check_pairs(nash, problems)
    print("pairs: %d" % pairs)
    check_corpus(nash, problems)
    for p in problems:
        print("FAIL", p)
    print("check_fmt: %s" % ("%d problem(s)" % len(problems) if problems else "OK"))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
