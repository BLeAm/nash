#!/usr/bin/env python3
"""
Find `break` statements (without a label) whose innermost enclosing construct is a `block`.

Nash today (like Nim 2.x) lets an unnamed `break` leave the innermost `block`. Section 22 of
ARCHITECTURE.md changes this to the Nimony rule: an unnamed `break` leaves the innermost LOOP
(`for` / `while`) only. This script lists the places in .nash files that behave differently
afterwards, so they can be reviewed BEFORE the behaviour changes. It is a text scan by
indentation (it does not parse Nash), so check each hit by eye.

  CHANGES   the block sits inside a loop: the unnamed `break` used to leave the block, it will
            leave the loop. Silent change of behaviour: fix it with a named block
            (`block flag:` ... `break flag`).
  ERROR     there is no loop around the block (inside the same proc): after the change this is
            a compile error ("`break` without a label only leaves a loop; ...").

Usage (repository root):
    python3 tools/scan_break_in_block.py tests lib src          # directories or files
    python3 tools/scan_break_in_block.py --all tests            # also list the breaks that are fine
"""
import os
import re
import sys

LOOPS = ("for", "while")
BLOCKS = ("block",)
BOUNDARY = ("proc", "func", "iterator", "method", "template", "macro", "converter")
HEADERS = LOOPS + BLOCKS + BOUNDARY

BREAK_RE = re.compile(r"(?<![\w`'\"])break(?![\w`'\"])")


def strip_code(line, in_triple):
    """Blank out string literals and comments (keeps columns). Returns (text, in_triple)."""
    out = []
    i = 0
    n = len(line)
    while i < n:
        if in_triple:
            j = line.find('"""', i)
            if j < 0:
                out.append(" " * (n - i))
                return "".join(out), True
            out.append(" " * (j + 3 - i))
            i = j + 3
            in_triple = False
            continue
        c = line[i]
        if line.startswith('"""', i):
            in_triple = True
            out.append("   ")
            i += 3
            continue
        if c == "#":
            out.append(" " * (n - i))
            break
        if c in "\"'":
            j = i + 1
            while j < n and line[j] != c:
                j += 2 if line[j] == "\\" else 1
            out.append(" " * (min(j, n - 1) + 1 - i))
            i = j + 1
            continue
        out.append(c)
        i += 1
    return "".join(out), in_triple


def first_word(s):
    m = re.match(r"\s*([A-Za-z_]\w*)", s)
    return m.group(1) if m else ""


def header_chain(text):
    """Headers on one line before a `break`, e.g. 'for i in x: block b: break' -> ['for', 'block']."""
    chain = []
    for seg in text.split(":"):
        w = first_word(seg)
        if w in HEADERS:
            chain.append(w)
    return chain


def scan_file(path, show_all):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            raw = f.read().splitlines()
    except OSError as e:
        print("cannot read %s: %s" % (path, e))
        return 0, 0
    lines, in_triple = [], False
    for ln in raw:
        code, in_triple = strip_code(ln, in_triple)
        lines.append(code)
    changes = errors = 0
    for idx, code in enumerate(lines):
        for m in BREAK_RE.finditer(code):
            rest = code[m.end():]
            if re.match(r"\s*[A-Za-z_]\w*", rest) and not rest.lstrip().startswith(";"):
                continue  # `break name`: named, unchanged
            # constructs from the inside out: first the headers on this very line, then by indentation
            before = code[:m.start()]
            stack = list(reversed(header_chain(before)))
            indent = len(code) - len(code.lstrip())
            j = idx - 1
            cur = indent
            while j >= 0 and cur > 0:
                t = lines[j]
                if t.strip():
                    ind = len(t) - len(t.lstrip())
                    if ind < cur:
                        w = first_word(t)
                        if w in HEADERS:
                            stack.append(w)
                            if w in BOUNDARY:
                                break
                        cur = ind
                j -= 1
            innermost = next((w for w in stack if w in LOOPS + BLOCKS), "")
            if innermost in BLOCKS:
                loop_around = False
                for w in stack:
                    if w in BOUNDARY:
                        break
                    if w in LOOPS:
                        loop_around = True
                        break
                if loop_around:
                    changes += 1
                    print("%s:%d: CHANGES  %s" % (path, idx + 1, raw[idx].strip()))
                else:
                    errors += 1
                    print("%s:%d: ERROR    %s" % (path, idx + 1, raw[idx].strip()))
            elif show_all:
                print("%s:%d: fine     %s" % (path, idx + 1, raw[idx].strip()))
    return changes, errors


def main(argv):
    show_all = "--all" in argv
    targets = [a for a in argv if not a.startswith("--")] or ["."]
    files = []
    for t in targets:
        if os.path.isdir(t):
            for dp, dn, fn in os.walk(t):
                dn[:] = [d for d in dn if not d.startswith(".")]
                files += [os.path.join(dp, f) for f in sorted(fn) if f.endswith((".nash", ".nsh"))]
        else:
            files.append(t)
    tc = te = 0
    for p in files:
        c, e = scan_file(p, show_all)
        tc += c
        te += e
    print("\n%d file(s) scanned: %d place(s) change behaviour (CHANGES), %d become an error (ERROR)." % (len(files), tc, te))


if __name__ == "__main__":
    main(sys.argv[1:])
