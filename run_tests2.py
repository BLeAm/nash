#!/usr/bin/env python3
"""
Nash test runner.

Layout (everything under tests/):
  tests/baseline/*.nash   existing features. No expected file is shipped: record the
                          current behaviour ONCE, BEFORE patching, with --record.
  tests/new/*.nash        new features. Each has a hand-written <name>.expected (stdout),
                          or a first-line header   # expect-error: <text>
                          meaning "must fail (non-zero exit) and mention <text>".
  tests/**/lib/           helper modules for import tests (never run directly)

A test may carry a header line  # nash-flags: --strict-std  among its first 5 lines (after an optional
# expect-error: line); those flags are inserted right after the binary: `nash --strict-std file.nash`.

Usage:
  python3 run_tests.py --record              # snapshot current behaviour -> <name>.golden
  python3 run_tests.py                       # run everything
  python3 run_tests.py new                   # only paths containing "new"
  python3 run_tests.py --nash ./build/nash   # custom binary
  python3 run_tests.py --cmd "{nash} run {file}"   # if your CLI differs
  python3 run_tests.py -v                    # show diffs
"""
import argparse
import difflib
import glob
import os
import re
import shlex
import subprocess
import sys

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def run_one(cmd_tpl, nash, path, timeout, flags=""):
    if "{flags}" not in cmd_tpl:
        cmd_tpl = cmd_tpl.replace("{nash}", "{nash} {flags}", 1)
    cmd = shlex.split(cmd_tpl.format(nash=nash, file=os.path.basename(path), flags=flags))
    try:
        p = subprocess.run(cmd, cwd=os.path.dirname(os.path.abspath(path)),
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "", "timeout after %ds" % timeout, 124
    except FileNotFoundError:
        sys.exit("Cannot run %r - use --nash to point at the compiled binary" % cmd[0])
    return ANSI.sub("", p.stdout), ANSI.sub("", p.stderr), p.returncode


def snapshot(out, err, code):
    s = out
    if err.strip():
        s += "\n[stderr]\n" + err
    s += "\n[exit %d]\n" % code
    return s


def first_line_expect(path):
    with open(path, encoding="utf-8") as f:
        m = re.match(r"#\s*expect-error:\s*(.+)", f.readline())
    return m.group(1).strip() if m else None


def file_flags(path):
    """Flags of a `# nash-flags: ...` header among the first 5 lines ("" when there is none)."""
    with open(path, encoding="utf-8") as f:
        for _ in range(5):
            m = re.match(r"#\s*nash-flags:\s*(.+)", f.readline())
            if m:
                return m.group(1).strip()
    return ""


def norm(s):
    return "\n".join(l.rstrip() for l in s.strip().splitlines())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("filters", nargs="*", help="only run tests whose path contains one of these")
    ap.add_argument("--nash", default="./nash")
    ap.add_argument("--cmd", default="{nash} {file}")
    ap.add_argument("--record", action="store_true", help="write .golden snapshots for tests without expectations")
    ap.add_argument("--overwrite", action="store_true", help="with --record: replace existing .golden files")
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")
    files = sorted(glob.glob(os.path.join(root, "**", "*.nash"), recursive=True))
    files = [f for f in files if os.sep + "lib" + os.sep not in f]
    if a.filters:
        files = [f for f in files if any(x in f for x in a.filters)]
    if not files:
        sys.exit("No tests found under %s" % root)

    passed = failed = skipped = 0
    for f in files:
        rel = os.path.relpath(f, root)
        base = f[:-len(".nash")]
        expected, golden = base + ".expected", base + ".golden"
        err_text = first_line_expect(f)
        out, err, code = run_one(a.cmd, a.nash, f, a.timeout, file_flags(f))

        if a.record:
            if err_text is None and not os.path.exists(expected):
                if os.path.exists(golden) and not a.overwrite:
                    print("keep   %s (golden exists)" % rel)
                else:
                    with open(golden, "w", encoding="utf-8") as fh:
                        fh.write(snapshot(out, err, code))
                    print("record %s  [exit %d]" % (rel, code))
            continue

        ok, why = True, ""
        if err_text is not None:
            if code == 0:
                ok, why = False, "expected an error mentioning %r but exit code was 0" % err_text
            elif err_text not in out + err:
                ok, why = False, "error does not mention %r\n--- output ---\n%s%s" % (err_text, out, err)
        elif os.path.exists(expected):
            want = open(expected, encoding="utf-8").read()
            if code != 0:
                ok, why = False, "exit code %d\n%s" % (code, err)
            elif norm(out) != norm(want):
                ok = False
                why = "\n".join(difflib.unified_diff(norm(want).splitlines(), norm(out).splitlines(),
                                                      "expected", "actual", lineterm=""))
        elif os.path.exists(golden):
            want = open(golden, encoding="utf-8").read()
            got = snapshot(out, err, code)
            if norm(got) != norm(want):
                ok = False
                why = "\n".join(difflib.unified_diff(norm(want).splitlines(), norm(got).splitlines(),
                                                      "golden", "actual", lineterm=""))
        else:
            skipped += 1
            print("SKIP   %s (no expectation - run --record on the unpatched build first)" % rel)
            continue

        if ok:
            passed += 1
            print("PASS   %s" % rel)
        else:
            failed += 1
            print("FAIL   %s" % rel)
            if a.verbose or True:
                print("       " + why.replace("\n", "\n       "))

    if a.record:
        print("\nSnapshots written. Commit/keep the .golden files: they are your regression baseline.")
        return
    print("\n%d passed, %d failed, %d skipped" % (passed, failed, skipped))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
