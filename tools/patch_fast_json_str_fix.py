#!/usr/bin/env python3
"""
Fixup patch for fjpParseStr when a JSON string starts with an escape sequence (e.g. "\u0048i").
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("fast-json-str-fix",
          title="Fix fjpParseStr hasEsc tracking when string begins with an escape sequence",
          requires=["fast-json"])

p.edit("src/05_values_json.nim", "track hasEsc explicitly in fjpParseStr so leading escapes are not overwritten",
r"""proc fjpParseStr(p: var FastJsonParser): string =
  let n = p.s.len
  if p.pos >= n or p.s[p.pos] != '"':
    p.fjpSyntaxFail("expected '\"'")
  inc p.pos
  var i = p.pos
  var start = i
  while i < n:
    let c = p.s[i]
    if c == '"':
      if start == p.pos:
        result = p.s[start ..< i]
        p.pos = i + 1
        return
      else:
        if i > start: result.add(p.s[start ..< i])
        p.pos = i + 1
        return
    elif c == '\\':
      if start == p.pos:
        result = newStringOfCap(max(16, (i - start) + 16))
      if i > start:
        result.add(p.s[start ..< i])""",
r"""proc fjpParseStr(p: var FastJsonParser): string =
  let n = p.s.len
  if p.pos >= n or p.s[p.pos] != '"':
    p.fjpSyntaxFail("expected '\"'")
  inc p.pos
  var i = p.pos
  var start = i
  var hasEsc = false
  while i < n:
    let c = p.s[i]
    if c == '"':
      if not hasEsc:
        result = p.s[start ..< i]
        p.pos = i + 1
        return
      else:
        if i > start: result.add(p.s[start ..< i])
        p.pos = i + 1
        return
    elif c == '\\':
      if not hasEsc:
        hasEsc = true
        result = newStringOfCap(max(16, (i - start) + 16))
      if i > start:
        result.add(p.s[start ..< i])""")

p.run()
