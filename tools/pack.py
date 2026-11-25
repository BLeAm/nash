#!/usr/bin/env python3
"""
Pack source files into ONE text file for pasting/uploading to an AI assistant.

    python3 tools/pack.py out.txt src/04_types_ast.nim src/07_parser.nim
    python3 tools/pack.py out.txt "src/1[7-9]_*.nim" "src/2*.nim"        # globs allowed

The pack starts with the git short hash (and whether the tree has uncommitted changes) so that the
assistant and the maintainer always know which snapshot the assistant saw (see ARCHITECTURE.md).
Sections use the separators  #========== begin - <path> ============  /  #========== end - <path> ============ .
"""
import glob
import subprocess
import sys


def git(*args):
    try:
        return subprocess.run(["git"] + list(args), capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return ""


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out, patterns = sys.argv[1], sys.argv[2:]
    files = []
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if not hits:
            sys.exit("no file matches %r" % pat)
        files += [h for h in hits if h not in files]
    head = git("rev-parse", "--short", "HEAD") or "unknown"
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "unknown"
    dirty = "DIRTY (uncommitted changes)" if git("status", "--porcelain") else "clean"
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write("# Nash source pack | commit %s | branch %s | tree %s\n" % (head, branch, dirty))
        f.write("# files: %s\n\n" % ", ".join(files))
        for path in files:
            with open(path, encoding="utf-8", newline="") as src:
                text = src.read()
            f.write("#========== begin - %s ============\n" % path)
            f.write(text if text.endswith("\n") else text + "\n")
            f.write("#========== end - %s ============\n\n" % path)
    print("wrote %s (%d files, commit %s, %s)" % (out, len(files), head, dirty))


if __name__ == "__main__":
    main()
