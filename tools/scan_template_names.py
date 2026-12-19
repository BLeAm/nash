#!/usr/bin/env python3
"""
List every use of the word `template` under tests/ and docs/ (and the sources) so that the effect of the new keyword (section 25, F13,
round T2a) is visible. Run from the repository root:   python3 tools/scan_template_names.py [dir ...]

A hit in a .nash script OUTSIDE a string literal or a comment is a script that the keyword breaks ("BREAKS"). Everything else
(a string, a comment, an .expected / .golden file, a document) is only listed ("text"), and a line that declares a template is "decl".
Exit code 1 when a script breaks.
"""
import os
import re
import sys

WORD = re.compile(r"\btemplate\b")
DECL = re.compile(r"^\s*template\s+[A-Za-z_]\w*\*?\s*[(=:{]")      # a template declaration written for the new keyword


def code_part(line):
    """The part of a Nash source line outside of `#` comments and simple string literals (a heuristic, enough for a scan)."""
    out, i, q = [], 0, None
    while i < len(line):
        c = line[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#":
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def main():
    roots = sys.argv[1:] or ["tests", "docs", "src"]
    breaks = 0
    for root in roots:
        for dirpath, _, names in os.walk(root):
            for fn in sorted(names):
                path = os.path.join(dirpath, fn)
                if not fn.endswith((".nash", ".nsh", ".expected", ".golden", ".md", ".nim", ".txt", ".py")):
                    continue
                try:
                    lines = open(path, encoding="utf-8").read().splitlines()
                except (OSError, UnicodeDecodeError):
                    continue
                for no, line in enumerate(lines, 1):
                    if not WORD.search(line):
                        continue
                    script = fn.endswith((".nash", ".nsh"))
                    if script and DECL.match(line):
                        kind = "decl"
                    else:
                        kind = "BREAKS" if script and WORD.search(code_part(line)) else "text"
                    if kind == "BREAKS":
                        breaks += 1
                    print("%-6s %s:%d: %s" % (kind, path, no, line.strip()[:100]))
    print("\n%d script line(s) use `template` as a name (the keyword breaks them)" % breaks)
    sys.exit(1 if breaks else 0)


if __name__ == "__main__":
    main()
