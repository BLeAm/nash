#!/usr/bin/env python3
"""
A line that starts with '.' and is indented deeper than the current block continues the previous line:

    let n = xs
      .filter((x) => x > 1)
      .sum

Run from the repository root:
    python3 tools/patch_leading_dot.py --dry-run
    python3 tools/patch_leading_dot.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-leading-dot",
          title="method chains may continue on lines that start with '.'",
          requires=[])

# base commit seen by the author: baeaad5

p.edit("src/06_lexer.nim", "add dotContinuation",
"""# Does the `(` at token index `i` (closed at `m`) hold statements?""",
"""# Is the first line at or after src[start] that is neither blank nor a comment a `.name` continuation line?
# pos: index of its '.', or -1; skipped: blank/comment lines before it; col: its indentation.
proc dotContinuation(src: string, start: int): tuple[pos, skipped, col: int] =
  var j = start
  var skipped = 0
  while j < src.len:
    var col = 0
    while j < src.len and src[j] == ' ':
      inc col
      inc j
    if j >= src.len: break
    if src[j] in {'\\n', '\\r', '#'}:
      while j < src.len and src[j] != '\\n': inc j
      inc j
      inc skipped
      continue
    if src[j] == '.' and not (j + 1 < src.len and src[j + 1] == '.'):   # not `..` / `..<`
      return (j, skipped, col)
    break
  (-1, 0, 0)

# Does the `(` at token index `i` (closed at `m`) hold statements?""")

p.edit("src/06_lexer.nim", "join continuation lines",
"""    of '\\n':
      if parenDepth == 0:
        if result.len > 0""",
"""    of '\\n':
      let cont = dotContinuation(src, i + 1)
      if parenDepth == 0:
        # No tokNewline / tokIndent: the parser sees one logical line; token line numbers stay the real ones.
        if cont.pos >= 0 and cont.col > indentStack[^1] and result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
          line += 1 + cont.skipped
          i = cont.pos
          continue
        if result.len > 0""")

p.edit("src/06_lexer.nim", "no soft newline before a continuation inside ()",
"""      elif parenKinds.len > 0 and parenKinds[^1] == '(' and not""",
"""      elif cont.pos < 0 and parenKinds.len > 0 and parenKinds[^1] == '(' and not""")

p.edit("src/22_pager_manual.nim", "manual",
"""                 holds statements is a statement-list expression (5).
""",
"""                 holds statements is a statement-list expression (5).
                 A line that starts with '.' and is indented deeper than
                 its block continues the line before (method chains).
""")

p.new_file("tests/new/leading_dot.nash", "test: leading-dot continuation",
"""let xs = @[1, 2, 3, 4]
var
  total = xs
    .filter((x) => x > 1)

    # a comment inside the chain
    .map((x) => x * 10)
    .sum
echo total
if true:
  let n = "a b c"
    .split(" ")
    .len
  echo n
let b = "a.bak"
  .endsWith ".bak"
echo b
echo (xs
  .len)
""")

p.new_file("tests/new/leading_dot.expected", "expected output",
"""90
3
true
4
""")

p.run()
