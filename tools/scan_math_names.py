#!/usr/bin/env python3
"""
List places where existing Nash code already uses a name that section 23 is going to add
(math / random / stats module members), and module files that would clash with `import math`,
`import random` or `import stats`.

    python3 tools/scan_math_names.py tests lib src            # directories or .nash files
    python3 tools/scan_math_names.py --names                  # print the name list

Report kinds:
  DEFINE  a declaration of the name:  proc / func / iterator / template / macro / converter / type /
          var / let / const / for-loop variable / parameter, in a line such as `proc mean(xs: seq[float])`
  MODULE  a file called math.nash / random.nash / stats.nash (it competes with the native module)
  USE     the name is called or read (only shown with --uses; very noisy)

A DEFINE hit is not an error by itself: whether a user definition shadows the builtin is decided by the
checker (finding 5 of section 23.2). The scan is a text scan, so each hit is checked by eye.
"""
import os
import re
import sys

MATH = """sin cos tan arcsin arccos arctan arctan2 sinh cosh tanh arcsinh arccosh arctanh
exp ln log log2 log10 pow sqrt cbrt hypot floor ceil round trunc isNaN isInf gcd lcm
degToRad radToDeg floorDiv floorMod euclDiv euclMod divmod sgn clamp isqrt
PI E TAU Inf NegInf NaN
asin acos atan atan2 asinh acosh atanh""".split()
RANDOM = "randomize rand sample shuffle gauss initRand Rand".split()
STATS = """sum prod mean median variance varianceS stddev stddevS standardDeviation min max
dot cumsum linspace argmin argmax""".split()
GROUPS = [("math", MATH), ("random", RANDOM), ("stats", STATS)]
NAME_GROUP = {}
for g, names in GROUPS:
    for n in names:
        NAME_GROUP.setdefault(n, g)

DECL = re.compile(r"^\s*(?:proc|func|iterator|template|macro|converter|method|type|var|let|const)\s+`?([A-Za-z_]\w*)`?\*?")
PARAM = re.compile(r"\b([A-Za-z_]\w*)\s*(?:,\s*[A-Za-z_]\w*\s*)*:\s*[A-Za-z\[]")
FOR = re.compile(r"^\s*for\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s+in\b")
PROCLINE = re.compile(r"^\s*(?:proc|func|iterator|template|macro|converter|method)\b[^(]*\((.*)\)")
WORD = re.compile(r"[A-Za-z_]\w*")


def strip_noise(line):
    line = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)
    line = re.sub(r"'(?:\\.|[^'\\])*'", "''", line)
    return line.split("#", 1)[0]


def scan_file(path, uses):
    out = []
    try:
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return out
    base = os.path.basename(path)
    if base in ("math.nash", "random.nash", "stats.nash"):
        out.append(("MODULE", path, 1, "file %s competes with the native module '%s'" % (base, base[:-5])))
    in_triple = False
    for no, raw in enumerate(lines, 1):
        if raw.count('"""') % 2 == 1:
            in_triple = not in_triple
            continue
        if in_triple:
            continue
        line = strip_noise(raw)
        m = DECL.match(line)
        if m and m.group(1) in NAME_GROUP:
            out.append(("DEFINE", path, no, "%s  [%s]" % (raw.strip(), NAME_GROUP[m.group(1)])))
        pm = PROCLINE.match(line)
        if pm:
            for p in PARAM.finditer(pm.group(1)):
                if p.group(1) in NAME_GROUP:
                    out.append(("DEFINE", path, no, "parameter '%s' in: %s  [%s]" % (p.group(1), raw.strip(), NAME_GROUP[p.group(1)])))
        fm = FOR.match(line)
        if fm:
            for v in re.split(r"\s*,\s*", fm.group(1)):
                if v in NAME_GROUP:
                    out.append(("DEFINE", path, no, "loop variable '%s' in: %s  [%s]" % (v, raw.strip(), NAME_GROUP[v])))
        if uses:
            for w in WORD.findall(line):
                if w in NAME_GROUP and not m:
                    out.append(("USE", path, no, "%s in: %s" % (w, raw.strip())))
                    break
    return out


def walk(targets):
    for t in targets:
        if os.path.isfile(t):
            yield t
        else:
            for d, _, files in os.walk(t):
                for f in sorted(files):
                    if f.endswith(".nash"):
                        yield os.path.join(d, f)


def main(argv):
    if "--names" in argv:
        for g, names in GROUPS:
            print("%-7s %s" % (g, " ".join(names)))
        return 0
    uses = "--uses" in argv
    targets = [a for a in argv if not a.startswith("--")] or ["tests", "lib", "src"]
    hits = []
    for f in walk(targets):
        hits += scan_file(f, uses)
    for kind, path, no, text in hits:
        print("%-6s %s:%d  %s" % (kind, path, no, text))
    n = sum(1 for h in hits if h[0] != "USE")
    print("\n%d hit(s) (DEFINE / MODULE). Check each by eye (text scan)." % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
