# ==============================================================================
# 8b. Pretty Printer & Syntax Highlighter
# ==============================================================================
proc valToColorStr(v: Val, quoteStrings = false, depth = 0): string =
  case v.kind
  of vkVoid: CDim & "nil" & CReset
  of vkInt: CYellow & (if v.vUns and v.vInt < 0: $cast[uint64](v.vInt) else: $v.vInt) & CReset
  of vkFloat: CYellow & $v.vFloat & CReset
  of vkBool: CMagenta & $v.vBool & CReset
  of vkStr:
    if quoteStrings:
      let esc = v.vStr.multiReplace([("\\", "\\\\"), ("\"", "\\\""), ("\n", "\\n"), ("\t", "\\t"), ("\r", "\\r")])
      CGreen & "\"" & esc & "\"" & CReset
    else:
      v.vStr
  of vkEnum:
    CMagenta & v.vEnumType.enumMembers[v.vEnumOrd] & CReset
  of vkSeq:
    if sqLen(v.vSeq) == 0: return CBold & "@[]" & CReset
    var items: seq[string]
    sqEach(v.vSeq, it):
      items.add(valToColorStr(it, true, depth + 1))
    let oneLine = "@[" & items.join(", ") & "]"
    if oneLine.len > 100 and depth < 2 and sqLen(v.vSeq) > 3:
      let pad = "  ".repeat(depth + 1)
      let closePad = "  ".repeat(depth)
      return CBold & "@[\n" & CReset & pad & items.join(",\n" & pad) & "\n" & closePad & CBold & "]" & CReset
    CBold & "@[" & CReset & items.join(", ") & CBold & "]" & CReset
  of vkTable:
    if v.vTab.isSet:
      var setParts: seq[string]
      for k in v.vTab.data.keys: setParts.add(valToColorStr(k, true, depth + 1))
      return CBold & "{" & CReset & setParts.join(", ") & CBold & "}" & CReset
    if v.vTab.data.len == 0: return CBold & "{:}" & CReset
    var parts: seq[string]
    for k, val in v.vTab.data:
      parts.add(valToColorStr(k, true, depth + 1) & ": " & valToColorStr(val, true, depth + 1))
    if parts.len > 3 and depth < 2:
      let pad = "  ".repeat(depth + 1)
      let closePad = "  ".repeat(depth)
      return CBold & "{\n" & CReset & pad & parts.join(",\n" & pad) & "\n" & closePad & CBold & "}" & CReset
    CBold & "{" & CReset & parts.join(", ") & CBold & "}" & CReset
  of vkTuple:
    var parts: seq[string]
    for f in v.vTup.fields:
      let prefix = if f.name.len > 0: CCyan & f.name & CReset & ": " else: ""
      parts.add(prefix & valToColorStr(f.val, true, depth + 1))
    "(" & parts.join(", ") & ")"
  of vkObject:
    var parts: seq[string]
    for k, val in v.vObj.fields:
      parts.add(CCyan & k & CReset & ": " & valToColorStr(val, true, depth + 1))
    CBold & CCyan & v.vObj.typ.objName & CReset & "(" & parts.join(", ") & ")"
  of vkJson:
    if v.vJson.isNil: CMagenta & "null" & CReset
    elif v.vJson.kind == JString and not quoteStrings: v.vJson.getStr()
    else: CGreen & v.vJson.pretty() & CReset
  of vkProc:
    CMagenta & "<proc>" & CReset
  of vkRegex:
    CFgOrange & "re\"" & v.vRegex.pattern & "\"" & CReset &
      (if v.vRegex.flags.len > 0: CDim & " (" & v.vRegex.flags & ")" & CReset else: "")
  of vkProcess:
    if v.vHandle.isNil: CMagenta & "<process>" & CReset
    else: CMagenta & "<process " & v.vHandle.cmd & ">" & CReset
  of vkHtml:
    CMagenta & htmlSummary(v.vHtml) & CReset

# CONTRACT(06->17): the literal suffixes of the lexer (`'u8`, `u16`, `'f32` ...). Returns the length of the suffix that starts at `i`
# (an optional `'` and a type suffix that ends the word), 0 when there is none.
proc hlNumSuffixLen(line: string, i: int): int =
  var j = i
  if j < line.len and line[j] == '\'': inc j
  if j >= line.len or line[j] notin {'i', 'u', 'f'}: return 0
  for sfx in ["i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "f32", "f64"]:
    if line.continuesWith(sfx, j):
      let e = j + sfx.len
      if e >= line.len or line[e] notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: return e - i
  0

# CONTRACT(10->17): `visibleTemplates` (10) says whether the current module may call `name` as a template; the highlighter
# colours such a name like a proc.
proc isTemplateName(tc: TypeChecker, name: string): bool =
  if tc.isNil or tc.curModule.isNil: return false
  visibleTemplates(tc, name).len > 0

proc highlightNashLine(line: string, tc: TypeChecker = nil): string =
  if line.len == 0: return ""
  let trimmed = line.strip(leading = true, trailing = false)
  if trimmed.startsWith("!") or trimmed.startsWith(":") or trimmed.startsWith("%") or trimmed.startsWith("?"):
    let leadSpaces = line.len - trimmed.len
    let pfx = if leadSpaces > 0: line[0 ..< leadSpaces] else: ""
    if trimmed.startsWith("!"):
      return pfx & CBold & CFgOrange & "!" & CReset & CGreen & trimmed[1 .. ^1] & CReset
    elif trimmed.startsWith("?"):
      return pfx & CBold & CYellow & trimmed & CReset
    else:
      let sp = trimmed.find(' ')
      if sp < 0:
        return pfx & CBold & CMagenta & trimmed & CReset
      else:
        return pfx & CBold & CMagenta & trimmed[0 ..< sp] & CReset & trimmed[sp .. ^1]

  var i = 0
  while i < line.len:
    let c = line[i]
    if c == '#':
      result.add(CFgGray & CItalic & line[i .. ^1] & CReset)
      break
    if c == '$' and i + 1 < line.len and (line[i+1] == '"' or (line[i+1] == '$' and i + 2 < line.len and (line[i+2] == '"' or (line[i+2] == '?' and i + 3 < line.len and line[i+3] == '"')))):
      let start = i
      if line[i+1] == '"' : i += 2
      elif line[i+2] == '"': i += 3
      else: i += 4
      while i < line.len and line[i] != '"':
        if line[i] == '\\' and i + 1 < line.len: i += 2
        else: inc i
      if i < line.len: inc i
      result.add(CFgOrange & line[start ..< i] & CReset)
      continue
    if c == '&' and i + 1 < line.len and line[i+1] == '"':
      let start = i
      i += 2
      while i < line.len and line[i] != '"':
        if line[i] == '\\' and i + 1 < line.len: i += 2
        else: inc i
      if i < line.len: inc i
      result.add(CGreen & line[start ..< i] & CReset)
      continue
    if c == '"':
      let start = i
      if line.continuesWith("\"\"\"", i):
        i += 3
        while i < line.len and not line.continuesWith("\"\"\"", i): inc i
        if i < line.len: i += 3
      else:
        inc i
        while i < line.len and line[i] != '"':
          if line[i] == '\\' and i + 1 < line.len: i += 2
          else: inc i
        if i < line.len: inc i
      result.add(CGreen & line[start ..< i] & CReset)
      continue
    if c == '\'':
      let start = i
      inc i
      while i < line.len and line[i] != '\'':
        if line[i] == '\\' and i + 1 < line.len: i += 2
        else: inc i
      if i < line.len: inc i
      result.add(CGreen & line[start ..< i] & CReset)
      continue
    if c in {'0'..'9'}:
      let start = i
      if c == '0' and i + 2 < line.len and line[i+1] in {'x', 'X', 'b', 'B', 'o', 'O'} and
         line[i+2] in {'0'..'9', 'a'..'f', 'A'..'F', '_'}:
        i += 2
        while i < line.len and line[i] in {'0'..'9', 'a'..'f', 'A'..'F', '_'}: inc i
      else:
        while i < line.len and line[i] in {'0'..'9', '_', '.'}:
          if line[i] == '.' and i + 1 < line.len and line[i+1] == '.': break
          inc i
      i += hlNumSuffixLen(line, i)
      result.add(CYellow & line[start ..< i] & CReset)
      continue
    if c in {'a'..'z', 'A'..'Z', '_'}:
      let start = i
      while i < line.len and line[i] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}: inc i
      let word = line[start ..< i]
      if (word == "r" or word == "re" or word == "fmt") and i < line.len and line[i] in {'"', '\''}:
        let pq = line[i]
        inc i
        while i < line.len and line[i] != pq:
          if line[i] == '\\' and i + 1 < line.len: i += 2
          else: inc i
        if i < line.len: inc i
        result.add(CFgOrange & line[start ..< i] & CReset)
        continue
      if word notin NashKeywords and word notin ["true", "false"] and i < line.len and line[i] in {'"', '\''}:
        # CONTRACT(06->17): `name"text"`, `name'text'` and `name"""text"""` (Nim's generalized raw string call) are one token for the lexer.
        let pq = line[i]
        if pq == '"' and line.continuesWith("\"\"\"", i):
          i += 3
          while i < line.len and not line.continuesWith("\"\"\"", i): inc i
          if i < line.len:
            i += 3
            while i < line.len and line[i] == '"': inc i
        else:
          inc i
          while i < line.len:
            if line[i] == pq:
              if i + 1 < line.len and line[i+1] == pq:
                i += 2
                continue
              break
            inc i
          if i < line.len: inc i
        result.add(CFgOrange & line[start ..< i] & CReset)
        continue
      var doMarker = false
      if word == "do":
        # Section 25, T11 (D18): `do` is a contextual word, so it gets the keyword colour only right before `:` (the block marker of
        # `f(x) do:`); anywhere else it is an ordinary name.
        var j = i
        while j < line.len and line[j] == ' ': inc j
        doMarker = j < line.len and line[j] == ':'
      if word in NashKeywords or doMarker:
        result.add(CBold & CBlue & word & CReset)
      elif word in ["true", "false", "result"]:
        result.add(CMagenta & word & CReset)
      elif not tc.isNil and not tc.curModule.isNil and word in tc.curModule.moduleAliases:
        result.add(CUnder & CCyan & word & CReset)
      elif word in NashBuiltinTypes or word in ["untyped", "typed"] or (not tc.isNil and word in tc.types):
        result.add(CCyan & word & CReset)
      elif word in NashBuiltinFuncs or (not tc.isNil and word in procRegistry) or isTemplateName(tc, word):
        result.add(CYellow & word & CReset)
      else:
        result.add(word)
      continue
    if c == '{' and i + 1 < line.len and line[i+1] == '.' and (i + 2 >= line.len or line[i+2] notin {'.', '0'..'9'}):
      # CONTRACT(06->17): `{.` starts a pragma list (a `{` followed by `.` and then neither `.` nor a digit), `.}` ends it;
      # an unfinished list is coloured to the end of the line.
      let start = i
      let close = line.find(".}", i + 2)
      i = if close < 0: line.len else: close + 2
      result.add(CMagenta & line[start ..< i] & CReset)
      continue
    if c in {'=', '+', '-', '*', '/', '<', '>', '!', '&', '|', '@', '^', ':'}:
      result.add(CCyan & $c & CReset)
      inc i
      continue
    result.add(c)
    inc i

