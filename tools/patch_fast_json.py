#!/usr/bin/env python3
"""
High-performance direct JSON encoder & single-pass cursor decoder for Nash.
Run from the repository root:
    python3 tools/patch_fast_json.py --dry-run
    python3 tools/patch_fast_json.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("fast-json",
          title="Direct single-buffer JSON encoder and single-pass cursor decoder (toJson, parseJson, fromJson)",
          requires=[])

# base state seen by the author: ARCHITECTURE.md Revision 27 (109 tests)

p.edit("src/05_values_json.nim", "implement writeValJson, valToJsonStr, jsonNodeToStr before valToJsonNode",
r"""  of vkRegex: "re\"" & v.vRegex.pattern & "\"" & (if v.vRegex.flags.len > 0: " (" & v.vRegex.flags & ")" else: "")
  of vkProcess: (if v.vHandle.isNil: "<process>" else: "<process " & v.vHandle.cmd & ">")

proc valToJsonNode(v: Val): JsonNode =""",
r"""  of vkRegex: "re\"" & v.vRegex.pattern & "\"" & (if v.vRegex.flags.len > 0: " (" & v.vRegex.flags & ")" else: "")
  of vkProcess: (if v.vHandle.isNil: "<process>" else: "<process " & v.vHandle.cmd & ">")

# ---- high-performance direct JSON encoder (single buffer, slice-copy escaping, zero intermediate JsonNode) ----
const jsonHexChars = "0123456789abcdef"

proc writeEscapedJsonStr(buf: var string, s: string) {.inline.} =
  buf.add('"')
  var start = 0
  let n = s.len
  var i = 0
  while i < n:
    let c = s[i]
    if ord(c) < 0x20 or c == '"' or c == '\\':
      if i > start: buf.add(s[start ..< i])
      case c
      of '"': buf.add("\\\"")
      of '\\': buf.add("\\\\")
      of '\b': buf.add("\\b")
      of '\f': buf.add("\\f")
      of '\n': buf.add("\\n")
      of '\r': buf.add("\\r")
      of '\t': buf.add("\\t")
      else:
        let b = ord(c)
        buf.add("\\u00")
        buf.add(jsonHexChars[(b shr 4) and 0xF])
        buf.add(jsonHexChars[b and 0xF])
      start = i + 1
    inc i
  if start == 0:
    buf.add(s)
  elif start < n:
    buf.add(s[start ..< n])
  buf.add('"')

proc writeJsonIndent(buf: var string, depth: int) {.inline.} =
  for _ in 0 ..< depth: buf.add("  ")

proc writeJsonNodeFast(buf: var string, jn: JsonNode, pretty: bool, depth: int) =
  if jn.isNil:
    buf.add("null")
    return
  case jn.kind
  of JNull: buf.add("null")
  of JBool: buf.add(if jn.bval: "true" else: "false")
  of JInt: buf.addInt(jn.num)
  of JFloat: buf.addFloat(jn.fnum)
  of JString: writeEscapedJsonStr(buf, jn.str)
  of JArray:
    let n = jn.elems.len
    if n == 0:
      buf.add("[]")
    elif not pretty:
      buf.add('[')
      for i in 0 ..< n:
        if i > 0: buf.add(',')
        writeJsonNodeFast(buf, jn.elems[i], false, 0)
      buf.add(']')
    else:
      buf.add("[\n")
      for i in 0 ..< n:
        if i > 0: buf.add(",\n")
        writeJsonIndent(buf, depth + 1)
        writeJsonNodeFast(buf, jn.elems[i], true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add(']')
  of JObject:
    let n = jn.fields.len
    if n == 0:
      buf.add("{}")
    elif not pretty:
      buf.add('{')
      var first = true
      for k, val in jn.fields.pairs:
        if not first: buf.add(',')
        first = false
        writeEscapedJsonStr(buf, k)
        buf.add(':')
        writeJsonNodeFast(buf, val, false, 0)
      buf.add('}')
    else:
      buf.add("{\n")
      var first = true
      for k, val in jn.fields.pairs:
        if not first: buf.add(",\n")
        first = false
        writeJsonIndent(buf, depth + 1)
        writeEscapedJsonStr(buf, k)
        buf.add(": ")
        writeJsonNodeFast(buf, val, true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add('}')

proc writeValJson(buf: var string, v: Val, pretty: bool, depth: int) =
  case v.kind
  of vkVoid: buf.add("null")
  of vkInt: buf.addInt(BiggestInt(v.vInt))
  of vkFloat: buf.addFloat(v.vFloat)
  of vkBool: buf.add(if v.vBool: "true" else: "false")
  of vkStr: writeEscapedJsonStr(buf, v.vStr)
  of vkEnum: writeEscapedJsonStr(buf, v.vEnumType.enumMembers[v.vEnumOrd])
  of vkJson: writeJsonNodeFast(buf, v.vJson, pretty, depth)
  of vkSeq:
    let n = v.vSeq.data.len
    if n == 0:
      buf.add("[]")
    elif not pretty:
      buf.add('[')
      for i in 0 ..< n:
        if i > 0: buf.add(',')
        writeValJson(buf, v.vSeq.data[i], false, 0)
      buf.add(']')
    else:
      buf.add("[\n")
      for i in 0 ..< n:
        if i > 0: buf.add(",\n")
        writeJsonIndent(buf, depth + 1)
        writeValJson(buf, v.vSeq.data[i], true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add(']')
  of vkTable:
    if v.vTab.isSet:
      let n = v.vTab.data.len
      if n == 0:
        buf.add("[]")
      elif not pretty:
        buf.add('[')
        var first = true
        for k in v.vTab.data.keys:
          if not first: buf.add(',')
          first = false
          writeValJson(buf, k, false, 0)
        buf.add(']')
      else:
        buf.add("[\n")
        var first = true
        for k in v.vTab.data.keys:
          if not first: buf.add(",\n")
          first = false
          writeJsonIndent(buf, depth + 1)
          writeValJson(buf, k, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add(']')
    else:
      let n = v.vTab.data.len
      if n == 0:
        buf.add("{}")
      elif not pretty:
        buf.add('{')
        var first = true
        for k, val in v.vTab.data.pairs:
          if not first: buf.add(',')
          first = false
          case k.kind
          of vkStr: writeEscapedJsonStr(buf, k.vStr)
          of vkInt:
            buf.add('"')
            buf.addInt(BiggestInt(k.vInt))
            buf.add('"')
          of vkBool:
            buf.add(if k.vBool: "\"true\"" else: "\"false\"")
          of vkEnum: writeEscapedJsonStr(buf, k.vEnumType.enumMembers[k.vEnumOrd])
          else: writeEscapedJsonStr(buf, valToStr(k))
          buf.add(':')
          writeValJson(buf, val, false, 0)
        buf.add('}')
      else:
        buf.add("{\n")
        var first = true
        for k, val in v.vTab.data.pairs:
          if not first: buf.add(",\n")
          first = false
          writeJsonIndent(buf, depth + 1)
          case k.kind
          of vkStr: writeEscapedJsonStr(buf, k.vStr)
          of vkInt:
            buf.add('"')
            buf.addInt(BiggestInt(k.vInt))
            buf.add('"')
          of vkBool:
            buf.add(if k.vBool: "\"true\"" else: "\"false\"")
          of vkEnum: writeEscapedJsonStr(buf, k.vEnumType.enumMembers[k.vEnumOrd])
          else: writeEscapedJsonStr(buf, valToStr(k))
          buf.add(": ")
          writeValJson(buf, val, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add('}')
  of vkTuple:
    let n = v.vTup.fields.len
    let hasNames = n > 0 and v.vTup.fields[0].name.len > 0
    if hasNames:
      if not pretty:
        buf.add('{')
        for i in 0 ..< n:
          if i > 0: buf.add(',')
          writeEscapedJsonStr(buf, v.vTup.fields[i].name)
          buf.add(':')
          writeValJson(buf, v.vTup.fields[i].val, false, 0)
        buf.add('}')
      else:
        buf.add("{\n")
        for i in 0 ..< n:
          if i > 0: buf.add(",\n")
          writeJsonIndent(buf, depth + 1)
          writeEscapedJsonStr(buf, v.vTup.fields[i].name)
          buf.add(": ")
          writeValJson(buf, v.vTup.fields[i].val, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add('}')
    else:
      if n == 0:
        buf.add("[]")
      elif not pretty:
        buf.add('[')
        for i in 0 ..< n:
          if i > 0: buf.add(',')
          writeValJson(buf, v.vTup.fields[i].val, false, 0)
        buf.add(']')
      else:
        buf.add("[\n")
        for i in 0 ..< n:
          if i > 0: buf.add(",\n")
          writeJsonIndent(buf, depth + 1)
          writeValJson(buf, v.vTup.fields[i].val, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add(']')
  of vkObject:
    let n = v.vObj.fields.items.len
    if n == 0:
      buf.add("{}")
    elif not pretty:
      buf.add('{')
      for i in 0 ..< n:
        if i > 0: buf.add(',')
        buf.add('"')
        buf.add($v.vObj.fields.items[i].key)
        buf.add("\":")
        writeValJson(buf, v.vObj.fields.items[i].val, false, 0)
      buf.add('}')
    else:
      buf.add("{\n")
      for i in 0 ..< n:
        if i > 0: buf.add(",\n")
        writeJsonIndent(buf, depth + 1)
        buf.add('"')
        buf.add($v.vObj.fields.items[i].key)
        buf.add("\": ")
        writeValJson(buf, v.vObj.fields.items[i].val, true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add('}')
  of vkProc: buf.add("\"<proc>\"")
  of vkRegex: writeEscapedJsonStr(buf, v.vRegex.pattern)
  of vkProcess: buf.add("\"<process>\"")

proc valToJsonStr(v: Val, pretty = false): string =
  result = newStringOfCap(128)
  writeValJson(result, v, pretty, 0)

proc jsonNodeToStr(jn: JsonNode, pretty = false): string =
  result = newStringOfCap(128)
  writeJsonNodeFast(result, jn, pretty, 0)

proc valToJsonNode(v: Val): JsonNode =""")

p.edit("src/05_values_json.nim", "add single-pass cursor JSON parser and direct typed decoder after jsonNodeToTypedVal",
r"""    return Val(kind: vkObject, vObj: ObjRef(typ: t, fields: objTab))
  else:
    return Val(kind: vkVoid)
""",
r"""    return Val(kind: vkObject, vObj: ObjRef(typ: t, fields: objTab))
  else:
    return Val(kind: vkVoid)

# ---- high-performance single-pass JSON cursor parser & direct typed decoder ----
type
  FastJsonParser = object
    s: string
    pos: int
    line: int

proc fjpSyntaxFail(p: FastJsonParser, msg: string) {.noreturn.} =
  rfail("Invalid JSON: " & msg & " at byte " & $p.pos, p.line, "JsonParsingError")

proc fjpSkipWs(p: var FastJsonParser) {.inline.} =
  let n = p.s.len
  var i = p.pos
  while i < n:
    let c = p.s[i]
    if c == ' ' or c == '\n' or c == '\r' or c == '\t':
      inc i
    else:
      break
  p.pos = i

proc fjpHexVal(c: char): int {.inline.} =
  case c
  of '0'..'9': ord(c) - ord('0')
  of 'a'..'f': ord(c) - ord('a') + 10
  of 'A'..'F': ord(c) - ord('A') + 10
  else: -1

proc fjpParseHex4(p: var FastJsonParser): int {.inline.} =
  if p.pos + 4 > p.s.len: p.fjpSyntaxFail("incomplete \\uXXXX escape")
  var v = 0
  for k in 0 ..< 4:
    let d = fjpHexVal(p.s[p.pos + k])
    if d < 0: p.fjpSyntaxFail("invalid hex digit in \\uXXXX escape")
    v = (v shl 4) or d
  p.pos += 4
  v

proc fjpAppendUtf8(buf: var string, cp: int) {.inline.} =
  if cp < 0x80:
    buf.add(char(cp))
  elif cp < 0x800:
    buf.add(char(0xC0 or (cp shr 6)))
    buf.add(char(0x80 or (cp and 0x3F)))
  elif cp < 0x10000:
    buf.add(char(0xE0 or (cp shr 12)))
    buf.add(char(0x80 or ((cp shr 6) and 0x3F)))
    buf.add(char(0x80 or (cp and 0x3F)))
  else:
    buf.add(char(0xF0 or (cp shr 18)))
    buf.add(char(0x80 or ((cp shr 12) and 0x3F)))
    buf.add(char(0x80 or ((cp shr 6) and 0x3F)))
    buf.add(char(0x80 or (cp and 0x3F)))

proc fjpParseStr(p: var FastJsonParser): string =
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
        result.add(p.s[start ..< i])
      inc i
      if i >= n:
        p.pos = i
        p.fjpSyntaxFail("unterminated escape sequence in string")
      let esc = p.s[i]
      inc i
      case esc
      of '"': result.add('"')
      of '\\': result.add('\\')
      of '/': result.add('/')
      of 'b': result.add('\b')
      of 'f': result.add('\f')
      of 'n': result.add('\n')
      of 'r': result.add('\r')
      of 't': result.add('\t')
      of 'u':
        p.pos = i
        var cp = p.fjpParseHex4()
        if cp >= 0xD800 and cp <= 0xDBFF:
          if p.pos + 2 <= n and p.s[p.pos] == '\\' and p.s[p.pos + 1] == 'u':
            p.pos += 2
            let lo = p.fjpParseHex4()
            if lo >= 0xDC00 and lo <= 0xDFFF:
              cp = 0x10000 + ((cp - 0xD800) shl 10) + (lo - 0xDC00)
        fjpAppendUtf8(result, cp)
        i = p.pos
      else:
        p.pos = i - 1
        p.fjpSyntaxFail("invalid escape character '\\" & $esc & "'")
      start = i
    elif ord(c) < 0x20:
      p.pos = i
      p.fjpSyntaxFail("unescaped control character in string")
    else:
      inc i
  p.pos = i
  p.fjpSyntaxFail("unterminated string literal")

proc fjpMatchLit(p: var FastJsonParser, lit: string): bool {.inline.} =
  let n = lit.len
  if p.pos + n > p.s.len: return false
  for k in 0 ..< n:
    if p.s[p.pos + k] != lit[k]: return false
  if p.pos + n < p.s.len and p.s[p.pos + n] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
    return false
  p.pos += n
  true

# Scans a JSON number token; returns (isFloat, intVal, floatVal).
proc fjpParseNumberToken(p: var FastJsonParser): (bool, BiggestInt, float) =
  let n = p.s.len
  let start = p.pos
  var i = start
  var neg = false
  if i < n and p.s[i] == '-':
    neg = true
    inc i
  if i >= n or p.s[i] notin {'0'..'9'}:
    p.fjpSyntaxFail("invalid number")
  let digitStart = i
  var uval: uint64 = 0
  var overflow = false
  if p.s[i] == '0':
    inc i
    if i < n and p.s[i] in {'0'..'9'}:
      p.pos = i
      p.fjpSyntaxFail("leading zero in number")
  else:
    while i < n and p.s[i] in {'0'..'9'}:
      let d = uint64(ord(p.s[i]) - ord('0'))
      if i - digitStart < 19:
        uval = uval * 10'u64 + d
      else:
        if uval > (high(uint64) - d) div 10'u64:
          overflow = true
        else:
          uval = uval * 10'u64 + d
      inc i
  var isFlt = false
  if i < n and p.s[i] == '.':
    isFlt = true
    inc i
    if i >= n or p.s[i] notin {'0'..'9'}:
      p.pos = i
      p.fjpSyntaxFail("expected digit after decimal point")
    while i < n and p.s[i] in {'0'..'9'}: inc i
  if i < n and p.s[i] in {'e', 'E'}:
    isFlt = true
    inc i
    if i < n and p.s[i] in {'+', '-'}: inc i
    if i >= n or p.s[i] notin {'0'..'9'}:
      p.pos = i
      p.fjpSyntaxFail("expected digit in exponent")
    while i < n and p.s[i] in {'0'..'9'}: inc i
  p.pos = i
  if not isFlt:
    if not neg:
      if not overflow and uval <= uint64(high(BiggestInt)):
        return (false, BiggestInt(uval), 0.0)
    else:
      if not overflow and uval <= uint64(high(BiggestInt)) + 1'u64:
        if uval == uint64(high(BiggestInt)) + 1'u64:
          return (false, low(BiggestInt), 0.0)
        return (false, -BiggestInt(uval), 0.0)
  try:
    let fv = parseFloat(p.s[start ..< i])
    return (true, 0'i64, fv)
  except ValueError:
    p.fjpSyntaxFail("invalid float literal")

proc fjpParseJsonNode(p: var FastJsonParser, depth = 0): JsonNode =
  if depth > 512: p.fjpSyntaxFail("JSON nesting too deep")
  p.fjpSkipWs()
  if p.pos >= p.s.len: p.fjpSyntaxFail("unexpected end of input")
  let c = p.s[p.pos]
  case c
  of 'n':
    if not p.fjpMatchLit("null"): p.fjpSyntaxFail("expected 'null'")
    return newJNull()
  of 't':
    if not p.fjpMatchLit("true"): p.fjpSyntaxFail("expected 'true'")
    return newJBool(true)
  of 'f':
    if not p.fjpMatchLit("false"): p.fjpSyntaxFail("expected 'false'")
    return newJBool(false)
  of '"':
    return newJString(p.fjpParseStr())
  of '-', '0'..'9':
    let (isFlt, iv, fv) = p.fjpParseNumberToken()
    if isFlt: return newJFloat(fv)
    else: return newJInt(iv)
  of '[':
    inc p.pos
    result = newJArray()
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == ']':
      inc p.pos
      return
    while true:
      result.elems.add(p.fjpParseJsonNode(depth + 1))
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or ']' in array")
  of '{':
    inc p.pos
    result = newJObject()
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      let k = p.fjpParseStr()
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      result.fields[k] = p.fjpParseJsonNode(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
  else:
    p.fjpSyntaxFail("unexpected character '" & $c & "'")

# Validates and skips an unknown JSON value in O(N) with zero heap allocations.
proc fjpSkipVal(p: var FastJsonParser, depth = 0) =
  if depth > 512: p.fjpSyntaxFail("JSON nesting too deep")
  p.fjpSkipWs()
  if p.pos >= p.s.len: p.fjpSyntaxFail("unexpected end of input")
  let c = p.s[p.pos]
  case c
  of 'n':
    if not p.fjpMatchLit("null"): p.fjpSyntaxFail("expected 'null'")
  of 't':
    if not p.fjpMatchLit("true"): p.fjpSyntaxFail("expected 'true'")
  of 'f':
    if not p.fjpMatchLit("false"): p.fjpSyntaxFail("expected 'false'")
  of '"':
    let n = p.s.len
    inc p.pos
    var i = p.pos
    while i < n:
      let ch = p.s[i]
      if ch == '"':
        p.pos = i + 1
        return
      elif ch == '\\':
        inc i
        if i >= n:
          p.pos = i
          p.fjpSyntaxFail("unterminated escape sequence in string")
        let esc = p.s[i]
        inc i
        if esc == 'u':
          p.pos = i
          discard p.fjpParseHex4()
          i = p.pos
        elif esc notin {'"', '\\', '/', 'b', 'f', 'n', 'r', 't'}:
          p.pos = i - 1
          p.fjpSyntaxFail("invalid escape character")
      elif ord(ch) < 0x20:
        p.pos = i
        p.fjpSyntaxFail("unescaped control character in string")
      else:
        inc i
    p.pos = i
    p.fjpSyntaxFail("unterminated string literal")
  of '-', '0'..'9':
    discard p.fjpParseNumberToken()
  of '[':
    inc p.pos
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == ']':
      inc p.pos
      return
    while true:
      p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or ']' in array")
  of '{':
    inc p.pos
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
  else:
    p.fjpSyntaxFail("unexpected character '" & $c & "'")

proc fjpPeekKindName(p: var FastJsonParser): string =
  let saved = p.pos
  let jn = p.fjpParseJsonNode()
  p.pos = saved
  $jn.kind

proc fjpParseTypedVal(p: var FastJsonParser, t: NType, depth = 0): Val =
  if depth > 512: p.fjpSyntaxFail("JSON nesting too deep")
  p.fjpSkipWs()
  if p.pos >= p.s.len: p.fjpSyntaxFail("unexpected end of input")
  case t.kind
  of tkJson:
    return Val(kind: vkJson, vJson: p.fjpParseJsonNode(depth))
  of tkInt:
    if p.s[p.pos] in {'-', '0'..'9'}:
      let saved = p.pos
      let (isFlt, iv, _) = p.fjpParseNumberToken()
      if not isFlt:
        return Val(kind: vkInt, vInt: int(iv))
      p.pos = saved
    let kn = p.fjpPeekKindName()
    rfail("JSON expected int, got " & kn, p.line)
  of tkFloat:
    if p.s[p.pos] in {'-', '0'..'9'}:
      let (isFlt, iv, fv) = p.fjpParseNumberToken()
      if isFlt: return Val(kind: vkFloat, vFloat: fv)
      else: return Val(kind: vkFloat, vFloat: float(iv))
    let kn = p.fjpPeekKindName()
    rfail("JSON expected float, got " & kn, p.line)
  of tkBool:
    if p.s[p.pos] == 't' and p.fjpMatchLit("true"):
      return Val(kind: vkBool, vBool: true)
    if p.s[p.pos] == 'f' and p.fjpMatchLit("false"):
      return Val(kind: vkBool, vBool: false)
    let kn = p.fjpPeekKindName()
    rfail("JSON expected bool, got " & kn, p.line)
  of tkStr:
    if p.s[p.pos] == '"':
      return Val(kind: vkStr, vStr: p.fjpParseStr())
    let kn = p.fjpPeekKindName()
    rfail("JSON expected string, got " & kn, p.line)
  of tkEnum:
    if p.s[p.pos] == '"':
      let sv = p.fjpParseStr()
      let idx = t.enumMembers.find(sv)
      if idx < 0: rfail("Invalid enum value '" & sv & "' for " & t.enumName, p.line)
      return Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t)
    elif p.s[p.pos] in {'-', '0'..'9'}:
      let saved = p.pos
      let (isFlt, iv, _) = p.fjpParseNumberToken()
      if not isFlt:
        let idx = int(iv)
        if idx < 0 or idx >= t.enumMembers.len:
          rfail("Enum ordinal out of range for " & t.enumName, p.line)
        return Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t)
      p.pos = saved
    discard p.fjpParseJsonNode(depth)
    rfail("JSON expected string or int for enum " & t.enumName, p.line)
  of tkSeq:
    if p.s[p.pos] != '[':
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected array for " & $t, p.line)
    inc p.pos
    var xs: seq[Val]
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == ']':
      inc p.pos
      return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
    xs = newSeqOfCap[Val](8)
    while true:
      xs.add(p.fjpParseTypedVal(t.seqElem, depth + 1))
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or ']' in array")
    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
  of tkTable:
    if p.s[p.pos] != '{':
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected object for " & $t, p.line)
    inc p.pos
    var tab = initOrderedTable[Val, Val]()
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return Val(kind: vkTable, vTab: TabRef(data: tab))
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      let k = p.fjpParseStr()
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      let kv = case t.tabKey.kind
        of tkStr: Val(kind: vkStr, vStr: k)
        of tkInt:
          try: Val(kind: vkInt, vInt: parseInt(k))
          except ValueError: rfail("Cannot parse JSON key '" & k & "' as int", p.line)
        of tkBool:
          try: Val(kind: vkBool, vBool: parseBool(k))
          except ValueError: rfail("Cannot parse JSON key '" & k & "' as bool", p.line)
        of tkEnum:
          let idx = t.tabKey.enumMembers.find(k)
          if idx < 0: rfail("Invalid enum key '" & k & "'", p.line)
          Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t.tabKey)
        else: Val(kind: vkStr, vStr: k)
      tab[kv] = p.fjpParseTypedVal(t.tabVal, depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
    return Val(kind: vkTable, vTab: TabRef(data: tab))
  of tkTuple:
    let nf = t.tupFields.len
    if p.s[p.pos] == '[':
      inc p.pos
      var fs = newSeqOfCap[tuple[name: string, val: Val]](nf)
      p.fjpSkipWs()
      var count = 0
      if p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
      else:
        while true:
          if count < nf:
            fs.add((t.tupFields[count].name, p.fjpParseTypedVal(t.tupFields[count].typ, depth + 1)))
          else:
            p.fjpSkipVal(depth + 1)
          inc count
          p.fjpSkipWs()
          if p.pos < p.s.len and p.s[p.pos] == ',':
            inc p.pos
          elif p.pos < p.s.len and p.s[p.pos] == ']':
            inc p.pos
            break
          else:
            p.fjpSyntaxFail("expected ',' or ']' in array")
      if count != nf:
        rfail("JSON array length " & $count & " does not match " & $t, p.line)
      return Val(kind: vkTuple, vTup: TupRef(fields: fs))
    elif p.s[p.pos] == '{':
      inc p.pos
      var vals = newSeq[Val](nf)
      var seen = newSeq[bool](nf)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
      else:
        while true:
          p.fjpSkipWs()
          if p.pos >= p.s.len or p.s[p.pos] != '"':
            p.fjpSyntaxFail("expected string key in object")
          let k = p.fjpParseStr()
          p.fjpSkipWs()
          if p.pos >= p.s.len or p.s[p.pos] != ':':
            p.fjpSyntaxFail("expected ':' after object key")
          inc p.pos
          var fIdx = -1
          for i in 0 ..< nf:
            if t.tupFields[i].name.len > 0 and t.tupFields[i].name == k:
              fIdx = i
              break
          if fIdx >= 0:
            vals[fIdx] = p.fjpParseTypedVal(t.tupFields[fIdx].typ, depth + 1)
            seen[fIdx] = true
          else:
            p.fjpSkipVal(depth + 1)
          p.fjpSkipWs()
          if p.pos < p.s.len and p.s[p.pos] == ',':
            inc p.pos
          elif p.pos < p.s.len and p.s[p.pos] == '}':
            inc p.pos
            break
          else:
            p.fjpSyntaxFail("expected ',' or '}' in object")
      var fs = newSeqOfCap[tuple[name: string, val: Val]](nf)
      for i in 0 ..< nf:
        if t.tupFields[i].name.len == 0 or not seen[i]:
          rfail("JSON missing tuple field '" & t.tupFields[i].name & "'", p.line)
        fs.add((t.tupFields[i].name, vals[i]))
      return Val(kind: vkTuple, vTup: TupRef(fields: fs))
    else:
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected object or array for " & $t, p.line)
  of tkObject:
    if p.s[p.pos] != '{':
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected object for " & t.objName, p.line)
    if t.discName.len > 0:
      let jn = p.fjpParseJsonNode(depth)
      return jsonNodeToTypedVal(jn, t, p.line)
    inc p.pos
    let nf = t.objFields.len
    var objTab = initFieldMap(nf)
    for i in 0 ..< nf:
      objTab.rawAdd(internField(t.objFields[i].name), defaultVal(t.objFields[i].typ))
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return Val(kind: vkObject, vObj: ObjRef(typ: t, fields: objTab))
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      let k = p.fjpParseStr()
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      var fIdx = -1
      for i in 0 ..< nf:
        if t.objFields[i].name == k:
          fIdx = i
          break
      if fIdx >= 0:
        p.fjpSkipWs()
        if p.pos < p.s.len and p.s[p.pos] == 'n' and p.fjpMatchLit("null"):
          objTab.items[fIdx].val = defaultVal(t.objFields[fIdx].typ)
        else:
          objTab.items[fIdx].val = p.fjpParseTypedVal(t.objFields[fIdx].typ, depth + 1)
      else:
        p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
    return Val(kind: vkObject, vObj: ObjRef(typ: t, fields: objTab))
  else:
    p.fjpSkipVal(depth)
    return Val(kind: vkVoid)

proc parseJsonFast(s: string, line: int): JsonNode =
  var p = FastJsonParser(s: s, pos: 0, line: line)
  result = p.fjpParseJsonNode(0)
  p.fjpSkipWs()
  if p.pos < p.s.len:
    p.fjpSyntaxFail("unexpected trailing content")

proc fromJsonFast(s: string, t: NType, line: int): Val =
  var p = FastJsonParser(s: s, pos: 0, line: line)
  result = p.fjpParseTypedVal(t, 0)
  p.fjpSkipWs()
  if p.pos < p.s.len:
    p.fjpSyntaxFail("unexpected trailing content")
""")

p.edit("src/13_vm_builtins.nim", "use valToJsonStr and parseJsonFast in toJson/toJsonPretty/parseJson builtins",
r"""    # JSON
    of "toJson":
      let jn = valToJsonNode(av(0))
      let prettyFlag = args.len == 2 and av(1).vBool
      return (true, Val(kind: vkStr, vStr: if prettyFlag: jn.pretty() else: $jn))
    of "toJsonPretty":
      return (true, Val(kind: vkStr, vStr: valToJsonNode(av(0)).pretty()))
    of "parseJson":
      try: return (true, Val(kind: vkJson, vJson: parseJson(av(0).vStr)))
      except JsonParsingError as je: rfail("Invalid JSON: " & je.msg, line, "JsonParsingError")""",
r"""    # JSON
    of "toJson":
      let v0 = av(0)
      let prettyFlag = args.len == 2 and av(1).vBool
      return (true, Val(kind: vkStr, vStr: valToJsonStr(v0, prettyFlag)))
    of "toJsonPretty":
      return (true, Val(kind: vkStr, vStr: valToJsonStr(av(0), true)))
    of "parseJson":
      return (true, Val(kind: vkJson, vJson: parseJsonFast(av(0).vStr, line)))""")

p.edit("src/14_vm_eval.nim", "use single-pass fromJsonFast in ekFromJson",
r"""  of ekFromJson:
    let raw = vm.evalExpr(fp, curClosure, e.fjExpr).vStr
    var jn: JsonNode
    try: jn = parseJson(raw)
    except JsonParsingError as je: rfail("Invalid JSON: " & je.msg, e.line, "JsonParsingError")
    jsonNodeToTypedVal(jn, e.fjTargetType, e.line)""",
r"""  of ekFromJson:
    let raw = vm.evalExpr(fp, curClosure, e.fjExpr).vStr
    fromJsonFast(raw, e.fjTargetType, e.line)""")

p.edit("interfaces.txt", "record new JSON procs in 05_values_json.nim",
r"""proc valToStr(v: Val, quoteStrings = false): string =
proc valToJsonNode(v: Val): JsonNode =
proc jsonNodeToTypedVal(jn: JsonNode, t: NType, line: int): Val =""",
r"""proc valToStr(v: Val, quoteStrings = false): string =
proc writeEscapedJsonStr(buf: var string, s: string) {.inline.} =
proc writeJsonIndent(buf: var string, depth: int) {.inline.} =
proc writeJsonNodeFast(buf: var string, jn: JsonNode, pretty: bool, depth: int) =
proc writeValJson(buf: var string, v: Val, pretty: bool, depth: int) =
proc valToJsonStr(v: Val, pretty = false): string =
proc jsonNodeToStr(jn: JsonNode, pretty = false): string =
proc valToJsonNode(v: Val): JsonNode =
proc jsonNodeToTypedVal(jn: JsonNode, t: NType, line: int): Val =
proc parseJsonFast(s: string, line: int): JsonNode =
proc fromJsonFast(s: string, t: NType, line: int): Val =""")

p.edit("ARCHITECTURE.md", "bump revision to 28 and document fast JSON encoder/decoder",
r"""**Revision 27** (2026-11-30). History: rev 1 = architecture + first collaboration rules;""",
r"""**Revision 28** (2026-11-30). History: rev 1 = architecture + first collaboration rules;""")

p.edit("ARCHITECTURE.md", "add rev 28 to history line",
r"""rev 27 = Unicode runes: `Rune` (= string of one code point), `toRunes`/`runes`/`runeLen`/`runeAt`/`runeAtPos`/`runeSubStr`/`Rune(c)`/`isAlpha`…/`validateUtf8`, Unicode `toUpper`/`toLower`/`reversed`, `ord` of a non-ASCII character (9, 17), tests n160-n165. If you were given an older revision, ask the maintainer for the latest.""",
r"""rev 27 = Unicode runes: `Rune` (= string of one code point), `toRunes`/`runes`/`runeLen`/`runeAt`/`runeAtPos`/`runeSubStr`/`Rune(c)`/`isAlpha`…/`validateUtf8`, Unicode `toUpper`/`toLower`/`reversed`, `ord` of a non-ASCII character (9, 17), tests n160-n165;
rev 28 = direct single-buffer JSON encoder (`valToJsonStr`) and single-pass cursor decoder (`parseJsonFast`, `fromJsonFast` in 05/13/14), tests n166-n168. If you were given an older revision, ask the maintainer for the latest.""")

p.edit("ARCHITECTURE.md", "update test index with n166-n168",
r"""n160–n165 Unicode runes (n164–n165 are error tests).""",
r"""n160–n165 Unicode runes (n164–n165 are error tests), n166–n168 fast JSON encoder/decoder (n167–n168 are error tests).""")

p.edit("ARCHITECTURE.md", "add fast-json to work board",
r"""| Regex bytecode VM & pre-filters (patch `regex-bytecode-vm`) | Gemini | master | 02 | done (rev 23, 109 tests green) |""",
r"""| Regex bytecode VM & pre-filters (patch `regex-bytecode-vm`) | Gemini | master | 02 | done (rev 23, 109 tests green) |
| Direct single-buffer JSON encoder & single-pass decoder (patch `fast-json`) | Gemini | master | 05, 13, 14 | applied (rev 28, tests n166–n168) |""")

p.edit("ARCHITECTURE.md", "add decision log entry for fast JSON encoder/decoder",
r"""| `Rune` is an alias of `string` (a string of exactly one code point) and the `std/unicode` calls are qualified (`from std/unicode import nil`) | the maintainer will not add a char type; an alias needs no new `TypeKind`/`ValKind` (R9) and makes `seq[Rune]`, `find`, `==`, `&`, `join`, `echo` work with no other change; qualified calls cannot clash with Nash's own identifiers |""",
r"""| `Rune` is an alias of `string` (a string of exactly one code point) and the `std/unicode` calls are qualified (`from std/unicode import nil`) | the maintainer will not add a char type; an alias needs no new `TypeKind`/`ValKind` (R9) and makes `seq[Rune]`, `find`, `==`, `&`, `join`, `echo` work with no other change; qualified calls cannot clash with Nash's own identifiers |
| `toJson`/`toJsonPretty` serialize `Val` directly into a single string buffer (`valToJsonStr`) and `fromJson`/`parseJson` use a single-pass cursor parser (`fromJsonFast`/`parseJsonFast`) with zero-allocation skipping of unknown fields | avoids allocating and destroying an intermediate `JsonNode` tree on every `toJson` and `fromJson` call and avoids `std/streams` lexer overhead |""")

p.new_file("tests/new/n166_fast_json.nash", "test fast JSON encoder and single-pass typed/dynamic decoder",
r"""type Status = enum
  stPending, stActive, stDone

type Item = object
  id: int
  title: string
  tags: seq[string]
  ok: bool

type Wrapper = object
  name: string
  status: Status
  scores: Table[string, int]
  pair: tuple[a: int, b: string]
  items: seq[Item]
  extra: int

var scores = {"alpha": 10, "beta": -25}
var it1 = Item(id: 1, title: "hello \"world\"\nline2\t" & chr(1), tags: @["a", "b"], ok: true)
var it2 = Item(id: 2, title: "ไทย / unicode 🚀", tags: @[], ok: false)
var w = Wrapper(
  name: "test\\slash",
  status: stActive,
  scores: scores,
  pair: (a: 7, b: "seven"),
  items: @[it1, it2],
  extra: 99
)

let compact = w.toJson()
echo compact

let decoded = compact.fromJson(Wrapper)
echo decoded.name
echo decoded.status
echo decoded.scores["alpha"], " ", decoded.scores["beta"]
echo decoded.pair.a, ":", decoded.pair.b
let anon = (100, 200)
echo anon.toJson()
let anonBack = "[100,200]".fromJson(tuple[x: int, y: int])
echo anonBack[0], ",", anonBack[1]
echo decoded.items.len
echo decoded.items[0].id, " ", decoded.items[0].title.len, " ", decoded.items[0].ok
echo decoded.items[1].title
echo decoded.toJson() == compact

# Pretty JSON round-trip and unicode surrogate / unknown field skipping
let pretty = it1.toJsonPretty()
echo pretty.contains("\n  \"id\": 1,")
let it1Back = pretty.fromJson(Item)
echo it1Back == it1

let rawWithUnknown = r'{"extra_arr": [1, true, {"nested": "skip\nme", "u": "\u0041\uD83D\uDE80"}], "id": 42, "title": "\u0048i \uD83D\uDE80", "tags": ["x"], "ok": null, "z": false}'
let itSkipped = rawWithUnknown.fromJson(Item)
echo itSkipped.id, " ", itSkipped.title, " ", itSkipped.tags[0], " ", itSkipped.ok

# Set serialization and dynamic parseJson
let s = {10, 20, 30}
echo s.toJson()
let jn = parseJson(rawWithUnknown)
echo jn["id"].getInt(), " ", jn["title"].getStr(), " ", jn.hasKey("extra_arr")

# Catchable JsonParsingError
try:
  let bad1 = parseJson("{\"a\": 1} trailing")
  echo bad1
except JsonParsingError:
  echo "caught trailing"

try:
  let bad2 = "[1, 2".fromJson(seq[int])
  echo bad2.len
except JsonParsingError:
  echo "caught unclosed"
""")

p.new_file("tests/new/n166_fast_json.expected", "expected output for n166_fast_json",
r"""{"name":"test\\slash","status":"stActive","scores":{"alpha":10,"beta":-25},"pair":{"a":7,"b":"seven"},"items":[{"id":1,"title":"hello \"world\"\nline2\t\u0001","tags":["a","b"],"ok":true},{"id":2,"title":"ไทย / unicode 🚀","tags":[],"ok":false}],"extra":99}
test\slash
stActive
10 -25
7:seven
[100,200]
100,200
2
1 20 true
ไทย / unicode 🚀
true
true
true
42 Hi 🚀 x false
[10,20,30]
42 Hi 🚀 true
caught trailing
caught unclosed
""")

p.new_file("tests/new/n167_json_syntax_err.nash", "expect error on malformed JSON in parseJson",
r"""# expect-error: Invalid JSON:
let j = parseJson("{\"unterminated\": 123")
echo j
""")

p.new_file("tests/new/n168_fromjson_type_err.nash", "expect error on type mismatch in fromJson",
r"""# expect-error: JSON expected int, got JString
let n = "\"not_an_int\"".fromJson(int)
echo n
""")

p.run()
