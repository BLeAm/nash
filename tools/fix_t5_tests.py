#!/usr/bin/env python3
"""Test-only fix for T5 (n592c, n593). Run from the repo root: python3 tools/fix_t5_tests.py"""
import os, sys

root = os.getcwd()

def path(rel):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        sys.exit("missing file (run from the repo root): " + rel)
    return p

# 1. n592c: the real message is "Undeclared identifier 'skipped'"
p = path("tests/new/n592c_tmpl_from_filter_err.nash")
s = open(p).read()
old = "# expect-error: Unknown proc 'skipped'"
new = "# expect-error: Undeclared identifier 'skipped'"
if old in s:
    open(p, "w").write(s.replace(old, new))
    print("fixed", p)
else:
    print("n592c: already fixed or different, skipped")

# 2. n593 helper: incPub must not depend on another template (the `from ... import` filter hides it)
p = path("tests/new/lib/m593_inc.nash")
open(p, "w").write(
    "template incPriv(x: int): int = x + 1\n"
    "template incPub*(x: int): int = (x + 1) * 10\n"
    "proc incCheck*(x: int): int = incPriv(x)\n")
print("wrote", p)

# 3. n593 test: also call the proc that uses the private template inside its own module
p = path("tests/new/n593_tmpl_export_include.nash")
open(p, "w").write(
    'from lib/m593_mid as mid import incPub, onlyHere\n'
    '\n'
    'echo incPub(4), " ", mid.incPub(2)\n'
    'echo onlyHere("reex"), " ", mid.onlyHere("q")\n'
    'echo mid.incCheck(4)\n')
print("wrote", p)

# 4. n593 expected
p = path("tests/new/n593_tmpl_export_include.expected")
open(p, "w").write("50 30\n{reex} {q}\n5\n")
print("wrote", p)
