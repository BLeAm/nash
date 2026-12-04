#!/usr/bin/env python3
"""
Runs the REPL transcript tests in tests/repl (they cannot go through run_tests.py: the REPL reads its input from stdin).

    python3 tools/run_repl_tests.py --nash <binary> [--only n298] [--arg=<flag> ...]

For each tests/repl/<name>.repl the binary is started as `nash -i _start.nash` (a plain `nash` with a piped stdin runs stdin
as a SCRIPT, only `-i` enters the REPL without a terminal) with the file as stdin and tests/repl as working directory.
Output handling: ANSI colours are removed, prompts (`In [1]: `, `...: `) are removed, the absolute test directory is
replaced by <DIR>, blank lines are dropped.
<name>.expected  (stdout; blank lines and lines starting with # are ignored), checked IN ORDER:
    plain line       must equal an output line
    ~a && b          an output line that contains every part
    NOT: text        `text` must not occur anywhere in stdout
<name>.stderr    (optional) every non-empty line must occur in stderr
A Nim crash trace in stderr fails the test.
A `.repl` file may carry the header line `# nash-flags: --strict-std` among its first 5 lines: the flags are put before the
default arguments (a leading switch of the binary) and the line is removed from the input.
"""
import argparse
import glob
import os
import re
import subprocess
import sys

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
PROMPT = re.compile(r"In \[\d+\]: |\s*\.\.\.: ")
CRASH = ("Traceback (most recent call last)", "SIGSEGV", "SIGABRT")
FLAGS = re.compile(r"#\s*nash-flags:\s*(.*)$")


def clean(text, test_dir):
    text = ANSI.sub("", text)
    for d in {os.path.abspath(test_dir), os.path.realpath(test_dir)}:
        text = text.replace(d, "<DIR>")
    out = []
    for ln in text.splitlines():
        ln = PROMPT.sub("", ln).rstrip()
        if ln:
            out.append(ln)
    return out


def read_spec(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [ln.rstrip("\n") for ln in f if ln.strip() and not ln.startswith("#")]


def line_matches(want, line):
    if want.startswith("~"):
        return all(part in line for part in want[1:].split(" && "))
    return line == want


def run_one(nash, extra, repl_file, timeout):
    test_dir = os.path.dirname(repl_file)
    base = os.path.splitext(repl_file)[0]
    with open(repl_file, encoding="utf-8") as f:
        src = f.read()
    flags = []
    lines = src.split("\n")
    for i in range(min(5, len(lines))):
        m = FLAGS.match(lines[i])
        if m:
            flags += m.group(1).split()
            lines[i] = ""
    src = "\n".join(lines)
    env = dict(os.environ)
    env.pop("NASH_PATH", None)
    proc = subprocess.run([nash] + flags + extra, input=src, cwd=test_dir, capture_output=True, text=True,
                          timeout=timeout, env=env, errors="replace")
    out = clean(proc.stdout, test_dir)
    err = "\n".join(clean(proc.stderr, test_dir))
    out_text = "\n".join(out)
    problems = []
    pos = 0
    for want in read_spec(base + ".expected"):
        if want.startswith("NOT: "):
            if want[5:] in out_text:
                problems.append("unexpected in stdout: %r" % want[5:])
            continue
        for i in range(pos, len(out)):
            if line_matches(want, out[i]):
                pos = i + 1
                break
        else:
            problems.append("missing (in order): %r" % want)
    for want in read_spec(base + ".stderr"):
        if want.strip() not in err:
            problems.append("missing in stderr: %r" % want.strip())
    for c in CRASH:
        if c in err:
            problems.append("crash marker in stderr: %r" % c)
    return problems, out_text, err


def main():
    ap = argparse.ArgumentParser(description="REPL transcript tests")
    ap.add_argument("--nash", required=True, help="path of the nash binary")
    ap.add_argument("--only", default="", help="run only tests whose file name contains this text")
    ap.add_argument("--arg", action="append", default=[],
                    help="command-line argument(s) for the binary instead of the default `-i _start.nash` (repeatable)")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    nash = os.path.abspath(args.nash)
    files = sorted(glob.glob(os.path.join(root, "tests", "repl", "*.repl")))
    files = [f for f in files if args.only in os.path.basename(f)]
    failed = 0
    for f in files:
        name = os.path.basename(f)
        try:
            problems, out_text, err = run_one(nash, args.arg or ["-i", "_start.nash"], f, args.timeout)
        except subprocess.TimeoutExpired:
            problems, out_text, err = ["timeout"], "", ""
        if problems:
            failed += 1
            print("FAIL %s" % name)
            for pr in problems:
                print("   - " + pr)
            print("   --- stdout (cleaned) ---")
            print("\n".join("   | " + ln for ln in out_text.splitlines()))
            print("   --- stderr (cleaned) ---")
            print("\n".join("   | " + ln for ln in err.splitlines()))
        else:
            print("ok   %s" % name)
    print("\n%d REPL test(s), %d failed" % (len(files), failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
