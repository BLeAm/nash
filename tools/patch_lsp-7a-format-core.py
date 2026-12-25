#!/usr/bin/env python3
"""
L7a `lsp-7a-format-core` (roadmap 28): token-based formatter, `nash --fmt` / `--fmt-check`, tools/check_fmt.py, tests.
Base: branch dev-lsp, be610c5.   python3 tools/patch_lsp-7a-format-core.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-7a-format-core", title="formatter core, nash --fmt")

p.new_file("src/24e_format.nim", "formatter",
r'''# ==============================================================================
# 24e. Formatter (roadmap 28, L7a): `nash --fmt`, `nash --fmt-check`
# ==============================================================================
# NOTE(design): token based. The author's line breaks stay; only indentation, the spaces between tokens and blank lines
# change. Token and comment text is copied from the source through `Token.span`, never printed from `lexeme`. Comments
# are whatever starts with '#' between two token spans, so the lexer needs no comment option.
# CONTRACT(06,07->24e): new syntax whose meaning depends on spacing must be added to `nfmSensitive`.

type
  NfmAtom = object            # one piece of source text: a token (or tokens sharing a span), a ';' or a comment
    a, b: int                 # byte range, `b` exclusive
    line, endLine: int
    isTok, isComment: bool
    first, last: TokKind      # of the tokens made from this text
    lex: string               # lexeme of the first token
    depth: int                # net change of the bracket depth

  NfmParen = object           # an open `(` that holds statements: its lines form blocks of their own
    depth: int                # bracket depth inside it
    outer: int                # shift of the line that opened it
    base: int                 # new column of its statements
    hang: int                 # new indentation of the opening line when the `(` ends it, else -1 (alignment is kept)
    cols: seq[int]            # original columns of the open blocks; empty until its first line break

  NfmResult = object
    ok: bool
    text: string              # the formatted text; the input itself when `ok` is false
    reason: string            # why the input was refused

const
  nfmLayout = {tokNewline, tokIndent, tokDedent, tokEof}
  nfmOpeners = {tokLParen, tokLBracket, tokLBrace}
  nfmClosers = {tokRParen, tokRBracket, tokRBrace}
  nfmExprEnd = {tokInt, tokFloat, tokBool, tokStr, tokFmtStr, tokShellCode, tokShellOut, tokShellBoth, tokIdent,
                tokNil, tokRParen, tokRBracket, tokRBrace}
  nfmCommandArg = {tokInt, tokFloat, tokStr, tokFmtStr, tokBool, tokNil, tokIdent, tokShellCode, tokShellOut,
                   tokShellBoth, tokNot, tokAt, tokLBracket, tokLBrace, tokDollar, tokLParen}
  nfmSpaceBeforeBracket = {tokIf, tokElif, tokWhile, tokReturn, tokIn, tokNotin, tokAnd, tokOr, tokCase, tokOf}
  nfmOpChars = {'+', '-', '*', '/', '=', '<', '>', '%', '|', '~', '?', '&', '^', '@', '$', '!', '.'}
  nfmWordChars = {'a'..'z', 'A'..'Z', '0'..'9', '_'}

# Is the space before a token of kind `next`, after one of kind `prev`, part of the meaning (command call, lambda head)?
proc nfmSensitive(prev, next: TokKind): bool =
  (prev == tokIdent and next in nfmCommandArg) or (next == tokLParen and prev in nfmExprEnd)

proc nfmAtoms(src: string, toks: seq[Token], atoms: var seq[NfmAtom]): string =
  var starts = @[0]
  for i in 0 ..< src.len:
    if src[i] == '\n': starts.add(i + 1)
  var pos = 0
  var line = 1

  template fillGap(stop: int) =
    while pos < stop:
      case src[pos]
      of '\n':
        inc line
        inc pos
      of ' ', '\t', '\r': inc pos
      of ';':
        atoms.add(NfmAtom(a: pos, b: pos + 1, line: line, endLine: line))
        inc pos
      of '#':
        var e = pos
        while e < src.len and src[e] != '\n': inc e
        var last = e
        while last > pos and src[last - 1] in {' ', '\t', '\r'}: dec last
        atoms.add(NfmAtom(a: pos, b: last, line: line, endLine: line, isComment: true))
        pos = e
      else:
        return "line " & $line & ": text that belongs to no token"

  for t in toks:
    if t.kind in nfmLayout: continue
    if t.span.sLine <= 0: return "line " & $t.line & ": a token without a position"
    let a = starts[t.span.sLine - 1] + t.span.sCol - 1
    var b = starts[t.span.eLine - 1] + t.span.eCol - 1
    let change = (if t.kind in nfmOpeners: 1 elif t.kind in nfmClosers: -1 else: 0)
    if atoms.len > 0 and atoms[^1].isTok and atoms[^1].a == a:
      atoms[^1].last = t.kind           # `255'u8`, `re"x"`, `f"x"`: several tokens, one text
      atoms[^1].depth += change
      continue
    if a < pos or b > src.len or b <= a: return "line " & $t.line & ": overlapping token positions"
    if t.kind in {tokBangOut, tokBangBoth}:
      while b > a and src[b - 1] in {' ', '\t', '\r'}: dec b
    fillGap(a)
    atoms.add(NfmAtom(a: a, b: b, line: line, endLine: int(t.span.eLine), isTok: true,
                      first: t.kind, last: t.kind, lex: t.lexeme, depth: change))
    pos = b
    line = int(t.span.eLine)
  fillGap(src.len)
  ""

# Would writing `x` and `y` without a space between them lex differently?
proc nfmGlues(src: string, x, y: NfmAtom): bool =
  let l = src[x.b - 1]
  let r = src[y.a]
  (l in nfmWordChars and r in nfmWordChars + {'"', '\''}) or (l in nfmOpChars and r in nfmOpChars) or
    (l in {'&', '$'} and r in {'"', '\''}) or (l == '{' and r == '.')

proc nfmLayoutText(src: string, atoms: seq[NfmAtom]): string =
  let eol = (if "\r\n" in src: "\r\n" else: "\n")
  var
    outp = newStringOfCap(src.len + src.len div 8)
    stack = @[0]              # original columns of the open indentation blocks, as in the lexer
    depth = 0                 # bracket depth
    delta = 0                 # shift of the current logical line, applied to its continuation lines
    prevTok = -1              # index of the last token atom
    prevUnary = false
    prevMarker = false        # the previous atom is an export marker `*`
    importLine = false
    lineFirst = -1            # first atom of the current physical line
    parens: seq[NfmParen]
    indent = 0                # new indentation of the current physical line
    nextCode = newSeq[int](atoms.len)   # column of the next line that starts with code (for comment lines)

  proc column(i: int): int =
    var k = atoms[i].a
    while k > 0 and src[k - 1] != '\n': dec k
    atoms[i].a - k

  var upcoming = 0
  for i in countdown(atoms.high, 0):
    nextCode[i] = upcoming
    if not atoms[i].isComment and (i == 0 or atoms[i].line > atoms[i - 1].endLine): upcoming = column(i)

  for i in 0 ..< atoms.len:
    let cur = atoms[i]
    let newLine = i == 0 or cur.line > atoms[i - 1].endLine
    var unary = false
    var marker = false

    if cur.isTok:
      let lexeme = cur.lex
      if cur.first in {tokDollar, tokCaret, tokAt} or (cur.first == tokOp and lexeme notin ["..", "..<"]):
        unary = prevTok < 0 or (newLine and depth == 0) or atoms[prevTok].last notin nfmExprEnd
      # export marker: `name*` in a declaration
      if cur.first == tokOp and lexeme == "*" and prevTok == i - 1 and i > 0 and atoms[i - 1].last == tokIdent and
         atoms[i - 1].b == cur.a:
        if i + 1 >= atoms.len or atoms[i + 1].line > cur.endLine or atoms[i + 1].isComment:
          marker = true
        else:
          let nx = atoms[i + 1]
          if nx.first in {tokColon, tokComma} or (nx.first == tokAssign and nx.lex == "=") or nx.lex == "{.":
            marker = true
          elif nx.first in {tokLParen, tokLBracket} and nx.a == cur.b:
            marker = lineFirst == i - 1 or (i >= 2 and atoms[i - 2].isTok and atoms[i - 2].first in {tokProc, tokType})
        if marker: unary = false

    if newLine:
      lineFirst = i
      if cur.isTok: importLine = cur.first == tokImport
      if i > 0:
        outp.add(eol)
        if cur.line - atoms[i - 1].endLine > 1: outp.add(eol)      # at most one blank line
      let col = column(i)
      var target = 0
      if parens.len > 0 and depth == parens[^1].depth and cur.isTok and cur.first != tokRParen:
        template fr: untyped = parens[^1]
        if fr.cols.len == 0:
          fr.cols = @[col]
          fr.base = (if fr.hang >= 0: fr.hang + 2 else: max(0, col + fr.outer))
        if cur.first == tokDot:
          target = fr.base + 2 * fr.cols.len
        else:
          if col > fr.cols[^1]:
            fr.cols.add(col)
          else:
            while fr.cols.len > 1 and col < fr.cols[^1]: discard fr.cols.pop()
          target = fr.base + 2 * fr.cols.high
        delta = target - col
      elif depth > 0:
        if parens.len > 0 and depth == parens[^1].depth and cur.isTok and cur.first == tokRParen:
          delta = parens[^1].outer
          if parens[^1].hang >= 0: delta = parens[^1].hang - col
        target = max(0, col + delta)
      elif cur.isComment:
        var level = stack.high
        if col > stack[^1] and nextCode[i] > stack[^1]:
          level = stack.len                       # it belongs to the block that starts below
        else:
          while level > 0 and stack[level] > col: dec level
        target = 2 * level
      elif cur.first == tokDot and prevTok >= 0 and col > stack[^1]:
        target = 2 * stack.len                    # a `.name` continuation line
        delta = target - col
      else:
        if col > stack[^1]:
          stack.add(col)
        else:
          while stack.len > 1 and col < stack[^1]: discard stack.pop()
        target = 2 * stack.high
        delta = target - col
      outp.add(spaces(target))
      indent = target
    else:
      let prev = atoms[i - 1]
      let had = cur.a > prev.b
      var sep = " "
      if cur.isComment:
        sep = spaces(max(1, cur.a - prev.b))      # trailing comments keep the author's alignment
      elif not cur.isTok: sep = ""                # ';'
      elif not prev.isTok: sep = " "
      else:
        let keep = (if had: " " else: "")
        if prev.last in nfmOpeners or cur.first in nfmClosers or cur.first == tokComma: sep = ""
        elif importLine:
          sep = (if prev.last == tokComma: " " else: keep)
        elif cur.first == tokColon: sep = ""
        elif prev.last in {tokComma, tokColon}: sep = " "
        elif nfmSensitive(prev.last, cur.first): sep = keep
        elif marker: sep = ""
        elif prevMarker: sep = (if cur.first in {tokLParen, tokLBracket}: "" elif cur.lex == "{.": keep else: " ")
        elif cur.first == tokDot: sep = (if prev.last in nfmExprEnd: "" else: keep)
        elif prev.last == tokDot: sep = ""
        elif cur.lex in ["..", "..<"] or prev.lex in ["..", "..<"]: sep = keep
        elif prevUnary: sep = ""
        elif (cur.first in {tokCaret, tokAt, tokDollar} and not unary) or
             (prev.first in {tokCaret, tokAt, tokDollar}): sep = keep
        elif cur.first in {tokLParen, tokLBracket}:
          if prev.last in nfmSpaceBeforeBracket or prev.last in {tokOp, tokAssign, tokArrow}: sep = " "
          else: sep = keep
        if sep.len == 0 and had and nfmGlues(src, prev, cur): sep = " "
      outp.add(sep)

    outp.add(src[cur.a ..< cur.b])
    if cur.isTok:
      depth += cur.depth
      if cur.lex == "(;":
        let ends = i + 1 >= atoms.len or atoms[i + 1].line > cur.endLine
        parens.add(NfmParen(depth: depth, outer: delta, hang: (if ends: indent else: -1)))
      while parens.len > 0 and depth < parens[^1].depth:
        delta = parens.pop().outer
      prevTok = i
      prevUnary = unary
      prevMarker = marker
    elif not cur.isComment:
      prevTok = -1              # ';' ends the expression: `a; -b`
      prevUnary = false
      prevMarker = false

  if atoms.len > 0: outp.add(eol)
  outp

# The safety check: the same tokens (layout tokens included), the same line structure, the same spacing where the parser
# reads it and the same comments. Returns "" or what differs.
proc nfmDifference(a, b: seq[Token], x, y: seq[NfmAtom], src, outp: string): string =
  if a.len != b.len: return "the number of tokens changed"
  for i in 0 ..< a.len:
    let at = "line " & $a[i].line & ": "
    if a[i].kind != b[i].kind or a[i].lexeme != b[i].lexeme: return at & "a token changed"
    if i == 0 or a[i].kind in nfmLayout: continue
    if nfmSensitive(a[i - 1].kind, a[i].kind) and a[i].spBefore != b[i].spBefore:
      return at & "spacing that the parser reads changed"
    if (a[i].span.sLine == a[i - 1].span.eLine) != (b[i].span.sLine == b[i - 1].span.eLine):
      return at & "a line break changed"
  var before, after: seq[string]
  for c in x:
    if c.isComment: before.add(src[c.a ..< c.b])
  for c in y:
    if c.isComment: after.add(outp[c.a ..< c.b])
  if before != after: return "the comments changed"
  ""

# The one entry point (L7a; L7b calls it too): text in, formatted text or the reason for refusing it out.
proc nfmFormat(src: string, file = ""): NfmResult =
  result = NfmResult(ok: false, text: src)
  try:
    let before = tokenize(src, file)
    var atoms: seq[NfmAtom]
    result.reason = nfmAtoms(src, before, atoms)
    if result.reason.len > 0: return
    let outp = nfmLayoutText(src, atoms)
    let after = tokenize(outp, file)
    var atoms2: seq[NfmAtom]
    result.reason = nfmAtoms(outp, after, atoms2)
    if result.reason.len > 0: return
    result.reason = nfmDifference(before, after, atoms, atoms2, src, outp)
    if result.reason.len > 0: return
    result.ok = true
    result.text = outp
  except NashCompileError as e:
    result.reason = "line " & $e.line & ": " & e.msg

# `nash --fmt <files>` rewrites in place (`-`: stdin to stdout); `nash --fmt-check` writes nothing.
# Exit code: 0 done / already formatted, 1 (--fmt-check) a file would change, 2 usage, unreadable or refused.
proc nfmMain(args: seq[string], checkOnly: bool): int =
  let opt = (if checkOnly: "--fmt-check" else: "--fmt")
  if args.len == 0:
    stderr.writeLine("nash: option " & opt & " requires a file path or '-'")
    return 2
  for path in args:
    var src = ""
    try:
      src = (if path == "-": stdin.readAll() else: readFile(path))
    except IOError:
      stderr.writeLine("nash: cannot open '" & path & "'")
      result = 2
      continue
    let r = nfmFormat(src, (if path == "-": "" else: path))
    if not r.ok:
      stderr.writeLine("nash: " & path & ": not formatted: " & r.reason)
      if path == "-" and not checkOnly: stdout.write(src)
      result = 2
    elif checkOnly:
      if r.text != src:
        echo path
        result = max(result, 1)
    elif path == "-":
      stdout.write(r.text)
    elif r.text != src:
      try:
        writeFile(path, r.text)
      except IOError:
        stderr.writeLine("nash: cannot write '" & path & "'")
        result = 2
''')

p.new_file("tools/check_fmt.py", "formatter checks",
r'''#!/usr/bin/env python3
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
''')

p.new_file("tests/fmt/01_indent_blank.expected", "formatter pair",
r'''proc f(n: int): int =
  var t = 0

  for i in 0 ..< n:
    t += i
  t

echo f(3)
''')

p.new_file("tests/fmt/01_indent_blank.input", "formatter pair",
r'''

proc f(n: int): int =    
    var t = 0



    for i in 0 ..< n:
            t += i
    t


echo f(3)


''')

p.new_file("tests/fmt/02_spacing.expected", "formatter pair",
r'''type
  P* = object
    x*, y*: int
proc add*(a: int, b: int = 1): int = a + b
var v = add(2, b = 3) * -1
let s = @[1, 2]
echo s[^1], s[0 ..< 2], -v, not(v > 0)
let t = {"a": 1, "b": 2}
let n: seq [int] = @[]
let g = (x) => x * 2
''')

p.new_file("tests/fmt/02_spacing.input", "formatter pair",
r'''type
  P* = object
    x*,y* : int
proc   add*( a:int,b : int=1 ):int=a+b
var v=add( 2 ,b=3 )*-1
let s=@ [1,2]
echo s[ ^ 1 ],s[0 ..< 2],-v,not(v>0)
let t={"a" : 1,"b":2}
let n:seq [int]=@[]
let g=(x)=>x*2
''')

p.new_file("tests/fmt/03_command_calls.expected", "formatter pair",
r'''echo add 1, 2
echo foo - x
add s, 3
map s, (v) => v + 1
xs.add (x) => x
echo xs [1] + 1
echo(f"a  b", 255'u8, re"c+", r"d")
run "x", level = 2
''')

p.new_file("tests/fmt/03_command_calls.input", "formatter pair",
r'''echo add 1 ,2
echo foo -x
add s ,3
map s,(v) => v+1
xs.add (x) => x
echo xs [1]+1
echo(f"a  b", 255'u8, re"c+" , r"d")
run   "x"  ,  level=2
''')

p.new_file("tests/fmt/04_comments.expected", "formatter pair",
r'''# head
if a:
  # inside
  b()      # trailing, alignment kept
  # still inside
# outside
let xs = [
    1,   # one
    2
]
''')

p.new_file("tests/fmt/04_comments.input", "formatter pair",
r'''   # head
if a:
      # inside
      b()      # trailing, alignment kept
          # still inside
# outside
let xs = [
    1,   # one
    2
]
''')

p.new_file("tests/fmt/05_strings.expected", "formatter pair",
r'''proc f() =
  let s = """
      keep   this  

    # not a comment
  """
  echo &"{s}  x", $"ls   -l"
  ! echo   a   # part of the command
''')

p.new_file("tests/fmt/05_strings.input", "formatter pair",
r'''proc f() =
    let s = """
      keep   this  

    # not a comment
  """
    echo &"{s}  x" ,$"ls   -l"
    ! echo   a   # part of the command   
''')

p.new_file("tests/fmt/06_semicolon_parens.expected", "formatter pair",
r'''var i = 0; i += 1; echo i
if i > 0: i = 1; i = 2
let r = (
  var t = 2
  if t > 1:
    t = t - 1
  t * 2
)
let q = (var u = 1; u + 1)
''')

p.new_file("tests/fmt/06_semicolon_parens.input", "formatter pair",
r'''var i=0 ;i+=1;   echo i
if i>0: i=1 ; i=2
let r = (
      var t = 2
      if t>1:
              t = t-1
      t*2
   )
let q = (var u = 1; u+1)
''')

p.new_file("tests/fmt/07_continuation.expected", "formatter pair",
r'''proc f() =
  let r = walk(".")
    .filter((e) => e.len > 0)
    .map((e) => e)
  let z = if r.len > 0: 1
    elif r.len == 0: 2
    else: 3
''')

p.new_file("tests/fmt/07_continuation.input", "formatter pair",
r'''proc f() =
    let r = walk(".")
            .filter((e) => e.len>0)
                  .map((e) => e)
    let z = if r.len > 0: 1
            elif r.len == 0: 2
            else: 3
''')

p.edit("nash.nim", "include 24e",
r'''include "src/24d_lsp_features.nim"
''',
r'''include "src/24d_lsp_features.nim"
include "src/24e_format.nim"
''')

p.edit("src/25_cli_main.nim", "usage",
r'''  echo "  nash --lsp                 language server over stdio (for editors)"
''',
r'''  echo "  nash --lsp                 language server over stdio (for editors)"
  echo "  nash --fmt files...        format files in place ('-': stdin to stdout)"
  echo "  nash --fmt-check files...  list the files --fmt would change (exit 1)"
''')

p.edit("src/25_cli_main.nim", "--fmt / --fmt-check",
r'''    quit(lspMain())     # further arguments such as --stdio are ignored
''',
r'''    quit(lspMain())     # further arguments such as --stdio are ignored
  of "--fmt", "--fmt-check":
    quit(nfmMain(argv[1 .. ^1], argv[0] == "--fmt-check"))
''')

p.edit("ARCHITECTURE.md", "file list",
r'''src/24d_lsp_features.nim      # language server: navigation, completion, signature help
''',
r'''src/24d_lsp_features.nim      # language server: navigation, completion, signature help
src/24e_format.nim            # formatter: nash --fmt, --fmt-check
''')

p.edit("ARCHITECTURE.md", "revision",
r'''**Revision 221** (2026-12-25).''',
r'''**Revision 222** (2026-12-25).''')

p.edit("docs/roadmaps/28-lsp.md", "status board",
r'''| L7a | not started | | 28.22 |
''',
r'''| L7a | delivered (rev 222), not built or run by the maintainer | | 28.22, 28.23 |
''')

p.edit("docs/roadmaps/28-lsp.md", "L7a notes",
r'''## 28.11 Questions for the maintainer (unanswered = default)
''',
r'''## 28.23 L7a notes: formatter core (rev 222)

* Entry point: `nfmFormat(src, file)` in 24e returns `ok`, `text` (the input when refused) and `reason`.
* No lexer option (differs from 28.22): comments are read from the text between token spans, so 06 is unchanged.
* Indentation is 2 spaces for blocks, also inside statement-list parentheses. Continuation lines inside other brackets
  keep their offset from the statement's first line; a `.name` line gets one level.
* At most one blank line in a row, none at the start or end; CRLF files stay CRLF.
* Kept as the author wrote it: spacing after a name before a possible argument or `(`, around `..` / `..<` and binary
  `^` `@` `$`, inside `import` lines, and before a trailing comment (at least one space).
* Tests: `python3 tools/check_fmt.py --nash <binary>` (pairs in `tests/fmt/`, then a copy of `tests/`).
* Answers to 28.11 questions 2, 4, 5 are the defaults.

## 28.11 Questions for the maintainer (unanswered = default)
''')

p.edit("docs/HISTORY.md", "history entry",
r'''  requests), with a work protocol (28.22).
''',
r'''  requests), with a work protocol (28.22).
- **Rev 222** (2026-12-25) `lsp-7a-format-core` (roadmap 28, L7a, base `be610c5`; NOT yet run by the maintainer):
  token-based formatter `src/24e_format.nim`, `nash --fmt` / `--fmt-check`, `tools/check_fmt.py`, `tests/fmt/` (28.23).
''')

p.run()
