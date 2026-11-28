#!/usr/bin/env python3
"""
Single-quoted strings: 'say "hi"' is a string exactly like "say \"hi\"" (same escapes), so a double quote needs no escape.
Also &'..{expr}..' (interpolation), r'..' (raw, '' is a quote) and re'..'. There is no char type, so the old char-literal
rule (exactly one character between the quotes) is gone: 'a' is still the string "a", 'abc' is now a string too.

BEHAVIOUR CHANGES (see the hand-off note):
  * `'''` was the char literal for a single quote; it now lexes as '' (empty string) followed by an unterminated ' -> use '\''
    or "'" instead.
  * `a &'x'` / `a&'x'` was `a & 'x'` (concatenation); with the new &'..' form it is an interpolated string, exactly as
    `a &"x"` already is. Write `a & 'x'` (with a space after the &).
  * `$'..'` (shell string) is NOT added: `$'a'` is still `$` applied to the string 'a'.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-single-quote-strings",
          title="'...' string literals (also &'..', r'..', re'..')",
          requires=["claude-docs-verified-104"])   # revision line chain (rev 20 -> 21)

# base commit seen by the author: not known (snapshot = code.txt + ARCHITECTURE.md rev 16, plus patches up to rev 20)

# ---------------------------------------------------------------- 06 lexer
p.edit("src/06_lexer.nim", "readEscapedStr takes the quote character",
r"""proc readEscapedStr(src: string, i: var int, line: var int, file = ""): string =
  if i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
""",
r"""proc readEscapedStr(src: string, i: var int, line: var int, file = "", q = '"'): string =
  if q == '"' and i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
""")

p.edit("src/06_lexer.nim", "readEscapedStr: loop until the closing quote character",
r"""  inc i # skip '"'
  while i < src.len and src[i] != '"':
    if src[i] == '\n':
      cfail("LexerError", "Newline in single-quoted string; use \"\"\"...\"\"\" for multiline", line, file)
""",
r"""  inc i # skip the opening quote
  while i < src.len and src[i] != q:
    if src[i] == '\n':
      if q != '"':
        cfail("LexerError", "Newline in '...' string literal; use \"\"\"...\"\"\" for multiline", line, file)
      cfail("LexerError", "Newline in single-quoted string; use \"\"\"...\"\"\" for multiline", line, file)
""")

p.edit("src/06_lexer.nim", "readRawStr takes the quote character",
r"""proc readRawStr(src: string, i: var int, line: int, file = ""): string =
  inc i # skip '"'
  while i < src.len:
    if src[i] == '"':
      if i + 1 < src.len and src[i+1] == '"':
        result.add('"'); i += 2; continue
""",
r"""proc readRawStr(src: string, i: var int, line: int, file = "", q = '"'): string =
  inc i # skip the opening quote
  while i < src.len:
    if src[i] == q:
      if i + 1 < src.len and src[i+1] == q:
        result.add(q); i += 2; continue
""")

p.edit("src/06_lexer.nim", "'...' is an ordinary string (the char literal is gone)",
r"""    of '\'':
      let ln = line; inc i
      var cStr = ""
      if i < src.len and src[i] == '\\':
        inc i
        if i >= src.len: cfail("LexerError", "Unterminated char literal", ln, file)
        case src[i]
        of 'n': cStr = "\n"
        of 'r': cStr = "\r"
        of 't': cStr = "\t"
        of '\\': cStr = "\\"
        of '\'': cStr = "'"
        else: cStr = $src[i]
        inc i
      elif i < src.len:
        cStr = $src[i]; inc i
      if i >= src.len or src[i] != '\'':
        cfail("LexerError", "Expected closing ''' for char literal", ln, file)
      inc i
      result.add(Token(kind: tokStr, lexeme: cStr, line: ln))
""",
r"""    of '\'':
      # NOTE(design): there is no char type, so '...' is just another way to write a string (same escapes as "...").
      let ln = line
      let s = readEscapedStr(src, i, line, file, '\'')
      result.add(Token(kind: tokStr, lexeme: s, line: ln))
""")

p.edit("src/06_lexer.nim", "&'..' interpolated string",
r"""    of '&':
      if i + 1 < src.len and src[i+1] == '"':
        let ln = line; inc i
        let s = readEscapedStr(src, i, line, file)
""",
r"""    of '&':
      if i + 1 < src.len and src[i+1] in {'"', '\''}:
        let ln = line; inc i
        let s = readEscapedStr(src, i, line, file, src[i])
""")

p.edit("src/06_lexer.nim", "r'..' raw string",
r"""      if word == "r" and i < src.len and src[i] == '"':
        let ln = line
        result.add(Token(kind: tokStr, lexeme: readRawStr(src, i, ln, file), line: ln))
""",
r"""      if word == "r" and i < src.len and src[i] in {'"', '\''}:
        let ln = line
        result.add(Token(kind: tokStr, lexeme: readRawStr(src, i, ln, file, src[i]), line: ln))
""")

p.edit("src/06_lexer.nim", "re'..' regex literal",
r"""      if word == "re" and i < src.len and src[i] == '"':
        # re"pattern" (raw string) is sugar for re("pattern")
        let ln = line
        let rawPat = readRawStr(src, i, ln, file)
""",
r"""      if word == "re" and i < src.len and src[i] in {'"', '\''}:
        # re"pattern" (raw string) is sugar for re("pattern")
        let ln = line
        let rawPat = readRawStr(src, i, ln, file, src[i])
""")

p.edit("src/06_lexer.nim", "fmt'..' interpolated string",
r"""      if word == "fmt" and i < src.len and src[i] == '"':
        let ln = line
        result.add(Token(kind: tokFmtStr, lexeme: readEscapedStr(src, i, line, file), line: ln))
""",
r"""      if word == "fmt" and i < src.len and src[i] in {'"', '\''}:
        let ln = line
        result.add(Token(kind: tokFmtStr, lexeme: readEscapedStr(src, i, line, file, src[i]), line: ln))
""")

# ---------------------------------------------------------------- 17 highlighter
p.edit("src/17_repl_highlight.nim", "highlight r'..' re'..' fmt'..'",
r"""      if (word == "r" or word == "re" or word == "fmt") and i < line.len and line[i] == '"':
        inc i
        while i < line.len and line[i] != '"':
""",
r"""      if (word == "r" or word == "re" or word == "fmt") and i < line.len and line[i] in {'"', '\''}:
        let pq = line[i]
        inc i
        while i < line.len and line[i] != pq:
""")

# ---------------------------------------------------------------- 21 REPL: multi-line detection and comment stripping
p.edit("src/21_repl_engine.nim", "scanOpen: remember which quote opened the string",
r"""  var inStr = false
  while i < buf.len:
    let c = buf[i]
    if inTriple:
""",
r"""  var inStr = false
  var strQuote = '"'
  while i < buf.len:
    let c = buf[i]
    if inTriple:
""")
p.edit("src/21_repl_engine.nim", "scanOpen: a string ends at its own quote",
r"""      if c == '"' or c == '\n': inStr = false
    else:
      case c
""",
r"""      if c == strQuote or c == '\n': inStr = false
    else:
      case c
""")
p.edit("src/21_repl_engine.nim", "scanOpen: '...' is a string, not a 3-character char literal",
r"""        inStr = true
      of '\'':
        if i + 1 < buf.len and buf[i + 1] == '\\': i += 4
        else: i += 3
        continue
""",
r"""        inStr = true
        strQuote = '"'
      of '\'':
        inStr = true
        strQuote = '\''
""")
p.edit("src/21_repl_engine.nim", "stripComment: '#' inside a '...' string is not a comment",
r"""  var inStr = false
  var i = 0
  while i < line.len:
    let c = line[i]
    if inStr:
      if c == '\\': i += 2; continue
      if c == '"': inStr = false
    else:
      if c == '"': inStr = true
      elif c == '#': return line[0 ..< i].strip()
""",
r"""  var inStr = false
  var quote = '"'
  var i = 0
  while i < line.len:
    let c = line[i]
    if inStr:
      if c == '\\': i += 2; continue
      if c == quote: inStr = false
    else:
      if c == '"' or c == '\'':
        inStr = true
        quote = c
      elif c == '#': return line[0 ..< i].strip()
""")

# ---------------------------------------------------------------- manual (22)
p.edit("src/22_pager_manual.nim", "manual: literal examples",
r"""re"^\d+$"                                     # Regex (flags: i m s x)
""",
r"""'say "hi"'    &'{d["k"]}'    r'C:\dir'        # '...' = "...": no \" needed
re"^\d+$"                                     # Regex (flags: i m s x)
""")
p.edit("src/22_pager_manual.nim", "manual: string paragraph",
r"""  backslashes (write "" for a quote). Integers: `div`/`mod` are integer
""",
r"""  backslashes (write "" for a quote). '...' is the same as "..." (also
  &'..', r'..', re'..'; in r'..' write '' for a quote): use it when the text
  contains a double quote. There is no char type: 'a' is the string "a".
  Integers: `div`/`mod` are integer
""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n140_single_quote_strings.nash", "'...' strings: same as \"...\", quotes, escapes, empty, comment char",
r"""let a = 'hello'
let b = "hello"
if a == b: echo "same"
echo 'say "hi"'
echo 'it\'s'
echo ''.len
echo 'a\tb'.len
echo '\n'.len
echo 'x'
echo 'a # b'
""")
p.new_file("tests/new/n140_single_quote_strings.expected", "expected output of n140",
"same\nsay \"hi\"\nit's\n0\n3\n1\nx\na # b\n")

p.new_file("tests/new/n141_single_quote_prefixes.nash", "&'..' interpolation, r'..' raw string",
r"""let d = {"k": "v"}
let n = 3
echo &'n={n} d={d["k"]}'
echo r'a\nb'
echo r'it''s'
""")
p.new_file("tests/new/n141_single_quote_prefixes.expected", "expected output of n141",
"n=3 d=v\na\\nb\nit's\n")

p.new_file("tests/new/n142_err_single_quote_newline.nash", "error: '...' string running into a line break",
r"""# expect-error: Newline in '...' string literal
echo 'abc
""")

# ---------------------------------------------------------------- docs (rule R8)
A = "ARCHITECTURE.md"
p.edit(A, "revision line", "**Revision 20** (2026-11-28).", "**Revision 21** (2026-11-28).")
p.edit(A, "history entry",
"(104 tests; n76 now expects the unknown-parameter error of a builtin). If you were given an older revision",
"(104 tests; n76 now expects the unknown-parameter error of a builtin);\n"
"rev 21 = single-quoted strings (8, 12, 17), tests n140-n142. If you were given an older revision")
p.edit(A, "section 8 lexer notes",
"`!cmd` at statement level is a shell escape.",
"`!cmd` at statement level is a shell escape. `'...'` is a string like `\"...\"` (same escapes, `readEscapedStr(.., q)`), also `&'..'`, `r'..'`,\n"
"  `re'..'`; there is no char type, so `'a'` is the string \"a\" and `'''` is no longer a char literal. `$'..'` is NOT a shell string.")
p.edit(A, "test index",
"n130–n135 named arguments for builtins (n133–n135 are error tests).",
"n130–n135 named arguments for builtins (n133–n135 are error tests), n140–n142 single-quoted strings (n142 is an error test).")
p.edit(A, "decision log",
"generated parts cannot |",
"generated parts cannot |\n"
"| `'...'` is an ordinary string literal (no char type); `&'..'`, `r'..'`, `re'..'` follow, `$'..'` does not | the maintainer will not add a char type, so `'` can spare escaping `\"`; `$'a'` already means `$` applied to a string |")

p.run()
