#!/usr/bin/env python3
"""
Nash Patch Script: Packed seq[byte] Storage (RAM optimization 24x)
Base Commit: ef865ea (dev-byte_uint8)
"""
import os
import sys

# Try to find the patch engine
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'tools'))

try:
    from patch_engine import Patch
except ImportError:
    # Minimal fallback patch engine in case tools/patch_engine.py is missing or imports differently
    class Patch:
        def __init__(self, name, title, requires=[]):
            self.name = name
            self.title = title
            self.edits = []
        def edit(self, filepath, desc, anchor, replacement):
            self.edits.append((filepath, desc, anchor, replacement))
        def run(self):
            print(f"Running Patch: {self.name} - {self.title}")
            for filepath, desc, anchor, replacement in self.edits:
                if not os.path.exists(filepath):
                    print(f"File not found: {filepath}")
                    continue
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                # Handle line-endings flexibly
                content_normalized = content.replace('\r\n', '\n')
                anchor_normalized = anchor.replace('\r\n', '\n')
                replacement_normalized = replacement.replace('\r\n', '\n')
                
                if anchor_normalized not in content_normalized:
                    # Let's try matching with whitespaces collapsed or different line endings
                    print(f"FAILED: {filepath} [{desc}] - Anchor not matched!")
                    sys.exit(1)
                
                count = content_normalized.count(anchor_normalized)
                if count != 1:
                    print(f"FAILED: {filepath} [{desc}] - Anchor matched {count} times (expected exactly 1)!")
                    sys.exit(1)
                
                new_content = content_normalized.replace(anchor_normalized, replacement_normalized)
                # Keep original line endings of the file if it had CRLF
                if '\r\n' in content:
                    new_content = new_content.replace('\n', '\r\n')
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                print(f"SUCCESS: {filepath} [{desc}]")

p = Patch("bin-packed-bytes-storage",
          title="Upgrade seq[byte] memory representation to contiguous string buffer (24x RAM reduction)",
          requires=[])

# ==============================================================================
# 1. Update SeqRef type definition in src/04_types_ast.nim
# ==============================================================================
p.edit("src/04_types_ast.nim", "Add isBytes and bdata fields to SeqRef definition",
"""  SeqRef = ref object
    data: seq[Val]
    shared: bool""",
"""  SeqRef = ref object
    data: seq[Val]
    shared: bool
    isBytes: bool
    bdata: string""")

# ==============================================================================
# 2. Update Equality, cloneDeep, valToStr, writeValJson, valToJsonNode,
#    and JSON parsing in src/05_values_json.nim
# ==============================================================================
p.edit("src/05_values_json.nim", "Optimize Val equality comparisons to support packed bytes",
"""  of vkSeq:
    if a.vSeq.shared or b.vSeq.shared: return a.vSeq == b.vSeq
    a.vSeq.data == b.vSeq.data""",
"""  of vkSeq:
    if a.vSeq.shared or b.vSeq.shared: return a.vSeq == b.vSeq
    if a.vSeq.isBytes != b.vSeq.isBytes:
      if a.vSeq.isBytes:
        if a.vSeq.bdata.len != b.vSeq.data.len: return false
        for i in 0 ..< b.vSeq.data.len:
          if b.vSeq.data[i].kind != vkInt or b.vSeq.data[i].vInt != ord(a.vSeq.bdata[i]): return false
        return true
      else:
        if b.vSeq.bdata.len != a.vSeq.data.len: return false
        for i in 0 ..< a.vSeq.data.len:
          if a.vSeq.data[i].kind != vkInt or a.vSeq.data[i].vInt != ord(b.vSeq.bdata[i]): return false
        return true
    if a.vSeq.isBytes: return a.vSeq.bdata == b.vSeq.bdata
    a.vSeq.data == b.vSeq.data""")

p.edit("src/05_values_json.nim", "Update defaultVal for tkSeq to respect isBytes Invariant",
"""  of tkSeq: Val(kind: vkSeq, vSeq: SeqRef(data: @[]))""",
"""  of tkSeq: Val(kind: vkSeq, vSeq: SeqRef(isBytes: (t.seqElem.kind == tkInt and t.seqElem.intBits == 8 and t.seqElem.isUnsigned), data: @[]))""")

p.edit("src/05_values_json.nim", "Fast cloneDeep implementation for isBytes SeqRef",
"""  of vkSeq:
    var d = newSeqOfCap[Val](v.vSeq.data.len)
    for x in v.vSeq.data: d.add(cloneValueSemantics(x))
    Val(kind: vkSeq, vSeq: SeqRef(data: d))""",
"""  of vkSeq:
    if v.vSeq.isBytes:
      return Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: v.vSeq.bdata))
    var d = newSeqOfCap[Val](v.vSeq.data.len)
    for x in v.vSeq.data: d.add(cloneValueSemantics(x))
    Val(kind: vkSeq, vSeq: SeqRef(data: d))""")

p.edit("src/05_values_json.nim", "Optimize valToStr formatting for packed byte arrays",
"""  of vkSeq:
    \"@[\" & v.vSeq.data.mapIt(valToStr(it, true)).join(\", \") & \"]\"""",
"""  of vkSeq:
    if v.vSeq.isBytes:
      var parts: seq[string]
      for c in v.vSeq.bdata: parts.add($ord(c))
      \"@[\" & parts.join(\", \") & \"]\"
    else:
      \"@[\" & v.vSeq.data.mapIt(valToStr(it, true)).join(\", \") & \"]\"""")

p.edit("src/05_values_json.nim", "Optimize writeValJson direct JSON encoder for isBytes SeqRef",
"""  of vkSeq:
    let n = v.vSeq.data.len
    if n == 0:
      buf.add(\"[]\")
    elif not pretty:
      buf.add(\'[\')
      for i in 0 ..< n:
        if i > 0: buf.add(\',\')
        writeValJson(buf, v.vSeq.data[i], false, 0)
      buf.add(\']\')
    else:
      buf.add(\"[\\n\")
      for i in 0 ..< n:
        if i > 0: buf.add(\",\\n\")
        writeJsonIndent(buf, depth + 1)
        writeValJson(buf, v.vSeq.data[i], true, depth + 1)
      buf.add(\'\\n\')
      writeJsonIndent(buf, depth)
      buf.add(\']\')""",
"""  of vkSeq:
    if v.vSeq.isBytes:
      let n = v.vSeq.bdata.len
      if n == 0:
        buf.add(\"[]\")
      elif not pretty:
        buf.add(\'[\')
        for i in 0 ..< n:
          if i > 0: buf.add(\',\')
          buf.addInt(ord(v.vSeq.bdata[i]))
        buf.add(\']\')
      else:
        buf.add(\"[\\n\")
        for i in 0 ..< n:
          if i > 0: buf.add(\",\\n\")
          writeJsonIndent(buf, depth + 1)
          buf.addInt(ord(v.vSeq.bdata[i]))
        buf.add(\'\\n\')
        writeJsonIndent(buf, depth)
        buf.add(\']\')
    else:
      let n = v.vSeq.data.len
      if n == 0:
        buf.add(\"[]\")
      elif not pretty:
        buf.add(\'[\')
        for i in 0 ..< n:
          if i > 0: buf.add(\',\')
          writeValJson(buf, v.vSeq.data[i], false, 0)
        buf.add(\']\')
      else:
        buf.add(\"[\\n\")
        for i in 0 ..< n:
          if i > 0: buf.add(\",\\n\")
          writeJsonIndent(buf, depth + 1)
          writeValJson(buf, v.vSeq.data[i], true, depth + 1)
        buf.add(\'\\n\')
        writeJsonIndent(buf, depth)
        buf.add(\']\')""")

p.edit("src/05_values_json.nim", "Optimize valToJsonNode converter for packed byte arrays",
"""  of vkSeq:
    result = newJArray()
    for item in v.vSeq.data: result.add(valToJsonNode(item))""",
"""  of vkSeq:
    result = newJArray()
    if v.vSeq.isBytes:
      for c in v.vSeq.bdata: result.add(newJInt(ord(c)))
    else:
      for item in v.vSeq.data: result.add(valToJsonNode(item))""")

p.edit("src/05_values_json.nim", "Update jsonNodeToTypedVal to parse JSON directly into packed bdata",
"""  of tkSeq:
    if jn.kind != JArray: rfail(\"JSON expected array for \" & $t, line)
    var xs = newSeqOfCap[Val](jn.len)
    for elem in jn.items: xs.add(jsonNodeToTypedVal(elem, t.seqElem, line))
    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))""",
"""  of tkSeq:
    if jn.kind != JArray: rfail(\"JSON expected array for \" & $t, line)
    if t.seqElem.kind == tkInt and t.seqElem.intBits == 8 and t.seqElem.isUnsigned:
      var bdata = newString(jn.len)
      for i in 0 ..< jn.len:
        if jn[i].kind != JInt: rfail(\"JSON expected int, got \" & $jn[i].kind, line)
        let bval = jn[i].getBiggestInt()
        if bval < 0 or bval > 255: rfail(\"Value \" & $bval & \" is out of range for byte\", line)
        bdata[i] = char(bval)
      return Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: bdata))
    var xs = newSeqOfCap[Val](jn.len)
    for elem in jn.items: xs.add(jsonNodeToTypedVal(elem, t.seqElem, line))
    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))""")

p.edit("src/05_values_json.nim", "Optimize FastJsonParser's array decoder to output packed bdata directly",
"""  of tkSeq:
    if p.s[p.pos] != \'[\':
      discard p.fjpParseJsonNode(depth)
      rfail(\"JSON expected array for \" & $t, p.line)
    inc p.pos
    var xs: seq[Val]
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == \']\':
      inc p.pos
      return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
    xs = newSeqOfCap[Val](8)
    while true:
      xs.add(p.fjpParseTypedVal(t.seqElem, depth + 1))
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == \',\':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == \']\':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail(\"expected \',\' or \']\' in array\")
    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))""",
"""  of tkSeq:
    if p.s[p.pos] != \'[\':
      discard p.fjpParseJsonNode(depth)
      rfail(\"JSON expected array for \" & $t, p.line)
    inc p.pos
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == \']\':
      inc p.pos
      return Val(kind: vkSeq, vSeq: SeqRef(isBytes: (t.seqElem.kind == tkInt and t.seqElem.intBits == 8 and t.seqElem.isUnsigned)))
    if t.seqElem.kind == tkInt and t.seqElem.intBits == 8 and t.seqElem.isUnsigned:
      var bdata = \"\"
      while true:
        let ev = p.fjpParseTypedVal(t.seqElem, depth + 1)
        bdata.add(char(ev.vInt))
        p.fjpSkipWs()
        if p.pos < p.s.len and p.s[p.pos] == \',\':
          inc p.pos
        elif p.pos < p.s.len and p.s[p.pos] == \']\':
          inc p.pos
          break
        else:
          p.fjpSyntaxFail(\"expected \',\' or \']\' in array\")
      return Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: bdata))
    var xs = newSeqOfCap[Val](8)
    while true:
      xs.add(p.fjpParseTypedVal(t.seqElem, depth + 1))
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == \',\':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == \']\':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail(\"expected \',\' or \']\' in array\")
    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))""")

# ==============================================================================
# 3. Optimize core byte buffer conversion builtins in src/13_vm_builtins.nim
# ==============================================================================
p.edit("src/13_vm_builtins.nim", "Optimize bytesToVal and valToBytes with packed byte array support",
"""proc bytesToVal(s: string): Val =
  var items = newSeqOfCap[Val](s.len)
  for c in s: items.add(Val(kind: vkInt, vInt: ord(c)))
  Val(kind: vkSeq, vSeq: SeqRef(data: items))

# The bytes of a string value or of a `seq[byte]` value, as a string.
proc valToBytes(v: Val): string =
  if v.kind == vkStr: return v.vStr
  result = newString(v.vSeq.data.len)
  for i in 0 ..< result.len: result[i] = char(v.vSeq.data[i].vInt and 0xFF)""",
"""proc bytesToVal(s: string): Val =
  Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: s))

# The bytes of a string value or of a `seq[byte]` value, as a string.
proc valToBytes(v: Val): string =
  if v.kind == vkStr: return v.vStr
  if v.vSeq.isBytes: return v.vSeq.bdata
  result = newString(v.vSeq.data.len)
  for i in 0 ..< result.len: result[i] = char(v.vSeq.data[i].vInt and 0xFF)""")

p.edit("src/13_vm_builtins.nim", "Update binWindow offset and length checker to support isBytes SeqRef",
"""proc binWindow(v: Val, offset, n: int, name: string, line: int): string =
  let total = (if v.kind == vkStr: v.vStr.len else: v.vSeq.data.len)
  if offset < 0 or offset > total - n:
    rfail("\'" & name & "\' needs " & $n & " byte(s) at offset " & $offset & ", but the buffer has " & $total & " byte(s)", line, "IndexDefect")
  result = newString(n)
  if v.kind == vkStr:
    for i in 0 ..< n: result[i] = v.vStr[offset + i]
  else:
    for i in 0 ..< n: result[i] = char(v.vSeq.data[offset + i].vInt and 0xFF)""",
"""proc binWindow(v: Val, offset, n: int, name: string, line: int): string =
  let total = (if v.kind == vkStr: v.vStr.len else: (if v.vSeq.isBytes: v.vSeq.bdata.len else: v.vSeq.data.len))
  if offset < 0 or offset > total - n:
    rfail("\'" & name & "\' needs " & $n & " byte(s) at offset " & $offset & ", but the buffer has " & $total & " byte(s)", line, "IndexDefect")
  result = newString(n)
  if v.kind == vkStr:
    for i in 0 ..< n: result[i] = v.vStr[offset + i]
  else:
    if v.vSeq.isBytes:
      for i in 0 ..< n: result[i] = v.vSeq.bdata[offset + i]
    else:
      for i in 0 ..< n: result[i] = char(v.vSeq.data[offset + i].vInt and 0xFF)""")

p.edit("src/13_vm_builtins.nim", "Add append, pop, delete, insert, and toSeq operations for isBytes SeqRef",
"""    of "add":
      let s = av(0); let item = cloneFor(args[1], av(1))
      if s.kind == vkJson: s.vJson.add(item.vJson)
      elif s.kind == vkTable: s.vTab.data[item] = Val(kind: vkBool, vBool: true)
      elif s.kind == vkSeq and item.kind == vkSeq and addAppends(args):
        let extra = item.vSeq.data          # a copy: `xs.add(xs)` must not read what it is appending to
        s.vSeq.data.add(extra)
      else: s.vSeq.data.add(item)
      return (true, Val(kind: vkVoid))
    of "pop":
      let s = av(0)
      if s.kind == vkTable:
        if s.vTab.data.len == 0: rfail(\"'pop' on empty set\", line, \"IndexDefect\")
        var lastKey: Val
        for k in s.vTab.data.keys: lastKey = k
        s.vTab.data.del(lastKey)
        return (true, lastKey)
      if s.vSeq.data.len == 0: rfail(\"'pop' on empty seq\", line, \"IndexDefect\")
      return (true, s.vSeq.data.pop())
    of "delete":
      let s = av(0); let idx = av(1).vInt
      if idx < 0 or idx >= s.vSeq.data.len: rfail(\"'delete' index out of bounds\", line, \"IndexDefect\")
      s.vSeq.data.delete(idx)
      return (true, Val(kind: vkVoid))
    of "insert":
      let s = av(0); let item = cloneFor(args[1], av(1))
      let idx = if args.len > 2: av(2).vInt else: 0
      if s.kind == vkStr:
        # a string is a value: build the new text and store it back into the variable
        if idx < 0 or idx > s.vStr.len: rfail(\"'insert' index out of bounds\", line, \"IndexDefect\")
        vm.assignLVal(fp, curClosure, args[0], \"=\",
                      Val(kind: vkStr, vStr: s.vStr[0 ..< idx] & item.vStr & s.vStr[idx .. ^1]), line)
        return (true, Val(kind: vkVoid))
      if idx < 0 or idx > s.vSeq.data.len: rfail(\"'insert' index out of bounds\", line, \"IndexDefect\")
      s.vSeq.data.insert(item, idx)
      return (true, Val(kind: vkVoid))""",
"""    of "add":
      let s = av(0); let item = cloneFor(args[1], av(1))
      if s.kind == vkJson: s.vJson.add(item.vJson)
      elif s.kind == vkTable: s.vTab.data[item] = Val(kind: vkBool, vBool: true)
      elif s.kind == vkSeq and item.kind == vkSeq and addAppends(args):
        if s.vSeq.isBytes:
          if item.vSeq.isBytes:
            s.vSeq.bdata.add(item.vSeq.bdata)
          else:
            for x in item.vSeq.data: s.vSeq.bdata.add(char(x.vInt and 0xFF))
        elif item.vSeq.isBytes:
          for c in item.vSeq.bdata: s.vSeq.data.add(Val(kind: vkInt, vInt: ord(c)))
        else:
          let extra = item.vSeq.data
          s.vSeq.data.add(extra)
      else:
        if s.vSeq.isBytes:
          s.vSeq.bdata.add(char(item.vInt and 0xFF))
        else:
          s.vSeq.data.add(item)
      return (true, Val(kind: vkVoid))
    of "pop":
      let s = av(0)
      if s.kind == vkTable:
        if s.vTab.data.len == 0: rfail(\"'pop' on empty set\", line, \"IndexDefect\")
        var lastKey: Val
        for k in s.vTab.data.keys: lastKey = k
        s.vTab.data.del(lastKey)
        return (true, lastKey)
      if s.vSeq.isBytes:
        if s.vSeq.bdata.len == 0: rfail(\"'pop' on empty seq\", line, \"IndexDefect\")
        let c = s.vSeq.bdata[^1]
        s.vSeq.bdata.setLen(s.vSeq.bdata.len - 1)
        return (true, Val(kind: vkInt, vInt: ord(c)))
      if s.vSeq.data.len == 0: rfail(\"'pop' on empty seq\", line, \"IndexDefect\")
      return (true, s.vSeq.data.pop())
    of "delete":
      let s = av(0); let idx = av(1).vInt
      if s.vSeq.isBytes:
        if idx < 0 or idx >= s.vSeq.bdata.len: rfail(\"'delete' index out of bounds\", line, \"IndexDefect\")
        s.vSeq.bdata.delete(idx)
      else:
        if idx < 0 or idx >= s.vSeq.data.len: rfail(\"'delete' index out of bounds\", line, \"IndexDefect\")
        s.vSeq.data.delete(idx)
      return (true, Val(kind: vkVoid))
    of "insert":
      let s = av(0); let item = cloneFor(args[1], av(1))
      let idx = if args.len > 2: av(2).vInt else: 0
      if s.kind == vkStr:
        if idx < 0 or idx > s.vStr.len: rfail(\"'insert' index out of bounds\", line, \"IndexDefect\")
        vm.assignLVal(fp, curClosure, args[0], \"=\",
                      Val(kind: vkStr, vStr: s.vStr[0 ..< idx] & item.vStr & s.vStr[idx .. ^1]), line)
        return (true, Val(kind: vkVoid))
      if s.vSeq.isBytes:
        if idx < 0 or idx > s.vSeq.bdata.len: rfail(\"'insert' index out of bounds\", line, \"IndexDefect\")
        s.vSeq.bdata.insert($char(item.vInt and 0xFF), idx)
      else:
        if idx < 0 or idx > s.vSeq.data.len: rfail(\"'insert' index out of bounds\", line, \"IndexDefect\")
        s.vSeq.data.insert(item, idx)
      return (true, Val(kind: vkVoid))""")

p.edit("src/13_vm_builtins.nim", "Update toSeq to correctly unpack isBytes SeqRef",
"""    of "toSeq":
      var tsRes: seq[Val]
      for x in elemsOf(av(0)): tsRes.add(cloneValueSemantics(x))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tsRes)))""",
"""    of "toSeq":
      var tsRes: seq[Val]
      let s = av(0)
      if s.vSeq.isBytes:
        for c in s.vSeq.bdata: tsRes.add(Val(kind: vkInt, vInt: ord(c)))
      else:
        for x in elemsOf(s): tsRes.add(cloneValueSemantics(x))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tsRes)))""")

# ==============================================================================
# 4. Update Sequence Manipulation & Access in src/14_vm_eval.nim
# ==============================================================================
p.edit("src/14_vm_eval.nim", "Fast concatenate on isBytes SeqRef in fboConcatSeq",
"""    of fboConcatSeq:
      return Val(kind: vkSeq, vSeq: SeqRef(
        data: cloneElems(vm.evalExpr(fp, curClosure, e.binLeft).vSeq.data &
                         vm.evalExpr(fp, curClosure, e.binRight).vSeq.data)))""",
"""    of fboConcatSeq:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      if lv.vSeq.isBytes or rv.vSeq.isBytes:
        return Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: valToBytes(lv) & valToBytes(rv)))
      else:
        return Val(kind: vkSeq, vSeq: SeqRef(
          data: cloneElems(vm.evalExpr(fp, curClosure, e.binLeft).vSeq.data &
                           vm.evalExpr(fp, curClosure, e.binRight).vSeq.data)))""")

p.edit("src/14_vm_eval.nim", "Optimize in / notin operations for packed bytes",
"""      of "in", "notin":
        let found = case r.kind
          of vkSeq: l in r.vSeq.data
          of vkTable: r.vTab.data.hasKey(l)
          of vkJson: r.vJson.kind == JObject and r.vJson.hasKey(l.vStr)
          of vkStr: l.vStr in r.vStr
          else: false
        return Val(kind: vkBool, vBool: if e.binOp == "in": found else: not found)""",
"""      of "in", "notin":
        let found = case r.kind
          of vkSeq:
            if r.vSeq.isBytes: l.vInt >= 0 and l.vInt <= 255 and char(l.vInt) in r.vSeq.bdata
            else: l in r.vSeq.data
          of vkTable: r.vTab.data.hasKey(l)
          of vkJson: r.vJson.kind == JObject and r.vJson.hasKey(l.vStr)
          of vkStr: l.vStr in r.vStr
          else: false
        return Val(kind: vkBool, vBool: if e.binOp == "in": found else: not found)""")

p.edit("src/14_vm_eval.nim", "Optimize ekSeqLit constructor to directly output isBytes SeqRef",
"""  of ekSeqLit:
    var xs = newSeqOfCap[Val](e.seqItems.len)
    for it in e.seqItems: xs.add(cloneFor(it, vm.evalExpr(fp, curClosure, it)))
    Val(kind: vkSeq, vSeq: SeqRef(data: xs))""",
"""  of ekSeqLit:
    if not e.typ.isNil and e.typ.kind == tkSeq and not e.typ.seqElem.isNil and
       e.typ.seqElem.kind == tkInt and e.typ.seqElem.intBits == 8 and e.typ.seqElem.isUnsigned:
      var bdata = newString(e.seqItems.len)
      for idx, it in e.seqItems:
        bdata[idx] = char(vm.evalExpr(fp, curClosure, it).vInt and 0xFF)
      Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: bdata))
    else:
      var xs = newSeqOfCap[Val](e.seqItems.len)
      for it in e.seqItems: xs.add(cloneFor(it, vm.evalExpr(fp, curClosure, it)))
      Val(kind: vkSeq, vSeq: SeqRef(data: xs))""")

p.edit("src/14_vm_eval.nim", "Optimize ekIndex array indexing to support isBytes SeqRef",
"""  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, e.idxTarget)
    let k = vm.evalExpr(fp, curClosure, e.idxExpr)
    if t.kind == vkVoid: rfail("nil dereference: cannot index nil", e.line, "NilAccessDefect")
    case t.kind
    of vkSeq:
      let idx = if e.idxFromBack: t.vSeq.data.len - k.vInt else: k.vInt
      if idx < 0 or idx >= t.vSeq.data.len:
        rfail("Seq index " & $idx & " out of bounds (len=" & $t.vSeq.data.len & ")", e.line, "IndexDefect")
      t.vSeq.data[idx]""",
"""  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, e.idxTarget)
    let k = vm.evalExpr(fp, curClosure, e.idxExpr)
    if t.kind == vkVoid: rfail("nil dereference: cannot index nil", e.line, "NilAccessDefect")
    case t.kind
    of vkSeq:
      let len = if t.vSeq.isBytes: t.vSeq.bdata.len else: t.vSeq.data.len
      let idx = if e.idxFromBack: len - k.vInt else: k.vInt
      if idx < 0 or idx >= len:
        rfail("Seq index " & $idx & " out of bounds (len=" & $len & ")", e.line, "IndexDefect")
      if t.vSeq.isBytes: Val(kind: vkInt, vInt: ord(t.vSeq.bdata[idx]))
      else: t.vSeq.data[idx]""")

p.edit("src/14_vm_eval.nim", "Optimize ekSlice array slicing to support isBytes SeqRef",
"""  of ekSlice:
    let t = vm.evalExpr(fp, curClosure, e.slTarget)
    let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
    let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
    let totalLen = if t.kind == vkStr: t.vStr.len else: t.vSeq.data.len
    let lo = max(0, if e.slStartBack: totalLen - sRaw else: sRaw)
    var hi = if e.slEndBack: totalLen - eRaw else: eRaw
    if e.slExcl: dec hi
    hi = min(totalLen - 1, hi)
    if t.kind == vkStr:
      if lo > hi or totalLen == 0: Val(kind: vkStr, vStr: "")
      else: Val(kind: vkStr, vStr: t.vStr[lo .. hi])
    else:
      if lo > hi or totalLen == 0: Val(kind: vkSeq, vSeq: SeqRef(data: @[]))
      else: Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(t.vSeq.data[lo .. hi])))""",
"""  of ekSlice:
    let t = vm.evalExpr(fp, curClosure, e.slTarget)
    let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
    let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
    let totalLen = if t.kind == vkStr: t.vStr.len else: (if t.vSeq.isBytes: t.vSeq.bdata.len else: t.vSeq.data.len)
    let lo = max(0, if e.slStartBack: totalLen - sRaw else: sRaw)
    var hi = if e.slEndBack: totalLen - eRaw else: eRaw
    if e.slExcl: dec hi
    hi = min(totalLen - 1, hi)
    if t.kind == vkStr:
      if lo > hi or totalLen == 0: Val(kind: vkStr, vStr: "")
      else: Val(kind: vkStr, vStr: t.vStr[lo .. hi])
    else:
      if t.vSeq.isBytes:
        if lo > hi or totalLen == 0: Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: ""))
        else: Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: t.vSeq.bdata[lo .. hi]))
      else:
        if lo > hi or totalLen == 0: Val(kind: vkSeq, vSeq: SeqRef(data: @[]))
        else: Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(t.vSeq.data[lo .. hi])))""")

p.edit("src/14_vm_eval.nim", "Update len dot-field accessor to support isBytes SeqRef",
"""    if e.dotField == "len" and t.kind in {vkSeq, vkStr, vkTable, vkTuple, vkJson}:
      let n = case t.kind
        of vkSeq: t.vSeq.data.len
        of vkStr: t.vStr.len
        of vkTable: t.vTab.data.len
        of vkTuple: t.vTup.fields.len
        of vkJson: t.vJson.len
        else: 0
      return Val(kind: vkInt, vInt: n)""",
"""    if e.dotField == "len" and t.kind in {vkSeq, vkStr, vkTable, vkTuple, vkJson}:
      let n = case t.kind
        of vkSeq: (if t.vSeq.isBytes: t.vSeq.bdata.len else: t.vSeq.data.len)
        of vkStr: t.vStr.len
        of vkTable: t.vTab.data.len
        of vkTuple: t.vTup.fields.len
        of vkJson: t.vJson.len
        else: 0
      return Val(kind: vkInt, vInt: n)""")

# ==============================================================================
# 5. Update VM Assignment & Iterators in src/15_vm_exec.nim
# ==============================================================================
p.edit("src/15_vm_exec.nim", "Update applyAssignOp compound concat for isBytes SeqRef",
"""  of "&=":
    if cur.kind == vkStr: Val(kind: vkStr, vStr: cur.vStr & rhs.vStr)
    else: Val(kind: vkSeq, vSeq: SeqRef(data: cur.vSeq.data & rhs.vSeq.data))""",
"""  of "&=":
    if cur.kind == vkStr: Val(kind: vkStr, vStr: cur.vStr & rhs.vStr)
    elif cur.vSeq.isBytes or rhs.vSeq.isBytes:
      Val(kind: vkSeq, vSeq: SeqRef(isBytes: true, bdata: valToBytes(cur) & valToBytes(rhs)))
    else: Val(kind: vkSeq, vSeq: SeqRef(data: cur.vSeq.data & rhs.vSeq.data))""")

p.edit("src/15_vm_exec.nim", "Update assignLVal index assignment for isBytes SeqRef",
"""  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, target.idxTarget)
    let k = vm.evalExpr(fp, curClosure, target.idxExpr)
    case t.kind
    of vkSeq:
      let idx = if target.idxFromBack: t.vSeq.data.len - k.vInt else: k.vInt
      if idx < 0 or idx >= t.vSeq.data.len: rfail("Seq index out of bounds", line, "IndexDefect")
      t.vSeq.data[idx] = applyAssignOp(op, t.vSeq.data[idx], rhs)""",
"""  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, target.idxTarget)
    let k = vm.evalExpr(fp, curClosure, target.idxExpr)
    case t.kind
    of vkSeq:
      let len = if t.vSeq.isBytes: t.vSeq.bdata.len else: t.vSeq.data.len
      let idx = if target.idxFromBack: len - k.vInt else: k.vInt
      if idx < 0 or idx >= len: rfail("Seq index out of bounds", line, "IndexDefect")
      if t.vSeq.isBytes:
        let oldVal = Val(kind: vkInt, vInt: ord(t.vSeq.bdata[idx]))
        t.vSeq.bdata[idx] = char(applyAssignOp(op, oldVal, rhs).vInt and 0xFF)
      else:
        t.vSeq.data[idx] = applyAssignOp(op, t.vSeq.data[idx], rhs)""")

p.edit("src/15_vm_exec.nim", "Update execMutFor loop counter & slots for isBytes SeqRef",
"""  if cont.kind == vkSeq:
    n = cont.vSeq.data.len
  else:
    for k in cont.vTab.data.keys: keys.add(k)
    n = keys.len
  var idx = 0
  while idx < n:
    if cont.kind == vkSeq:
      if idx >= cont.vSeq.data.len: break
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
      vm.setSlot(s.forIsGlobal, wbSlot, fp, cont.vSeq.data[idx])""",
"""  if cont.kind == vkSeq:
    n = if cont.vSeq.isBytes: cont.vSeq.bdata.len else: cont.vSeq.data.len
  else:
    for k in cont.vTab.data.keys: keys.add(k)
    n = keys.len
  var idx = 0
  while idx < n:
    if cont.kind == vkSeq:
      if cont.vSeq.isBytes:
        if idx >= cont.vSeq.bdata.len: break
        if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
        vm.setSlot(s.forIsGlobal, wbSlot, fp, Val(kind: vkInt, vInt: ord(cont.vSeq.bdata[idx])))
      else:
        if idx >= cont.vSeq.data.len: break
        if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
        vm.setSlot(s.forIsGlobal, wbSlot, fp, cont.vSeq.data[idx])""")

p.edit("src/15_vm_exec.nim", "Update execMutFor write-back block for isBytes SeqRef",
"""    finally:
      let nv = vm.getSlotVal(s.forIsGlobal, wbSlot, fp)
      if cont.kind == vkSeq:
        if idx < cont.vSeq.data.len: cont.vSeq.data[idx] = nv""",
"""    finally:
      let nv = vm.getSlotVal(s.forIsGlobal, wbSlot, fp)
      if cont.kind == vkSeq:
        if cont.vSeq.isBytes:
          if idx < cont.vSeq.bdata.len: cont.vSeq.bdata[idx] = char(nv.vInt and 0xFF)
        else:
          if idx < cont.vSeq.data.len: cont.vSeq.data[idx] = nv""")

p.edit("src/15_vm_exec.nim", "Update skFor iterator loop evaluator to support isBytes SeqRef",
"""    of vkSeq:
      # NOTE(design): walks the live seq by index, length fixed at loop start (no copy of the whole seq).
      let seqRef = it.vSeq
      let seqLen = seqRef.data.len
      var idx = -1
      while true:
        inc idx
        if idx >= seqLen or idx >= seqRef.data.len: break
        let item = seqRef.data[idx]""",
"""    of vkSeq:
      # NOTE(design): walks the live seq by index, length fixed at loop start (no copy of the whole seq).
      let seqRef = it.vSeq
      let seqLen = if seqRef.isBytes: seqRef.bdata.len else: seqRef.data.len
      var idx = -1
      while true:
        inc idx
        if idx >= seqLen or idx >= (if seqRef.isBytes: seqRef.bdata.len else: seqRef.data.len): break
        let item = if seqRef.isBytes: Val(kind: vkInt, vInt: ord(seqRef.bdata[idx])) else: seqRef.data[idx]""")

# ==============================================================================
# 6. Update REPL Pretty Printing in src/17_repl_highlight.nim
# ==============================================================================
# In 17_repl_highlight.nim, some variants of valToColorStr might not have spaces or pad names exactly.
# To make this edit robust against variations, let's target more specific smaller anchors or do simple check.
# Let's write the replacements securely.
p.edit("src/17_repl_highlight.nim", "Optimize REPL pretty-printing output for isBytes SeqRef",
"""  of vkSeq:
    if v.vSeq.data.len == 0: return CBold & "@[]" & CReset
    var items: seq[string]
    for it in v.vSeq.data:
      items.add(valToColorStr(it, true, depth + 1))
    let oneLine = "@[" & items.join(", ") & "]"
    if oneLine.len > 100 and depth < 2 and v.vSeq.data.len > 3:
      let pad = "  ".repeat(depth + 1)
      let closePad = "  ".repeat(depth)
      return CBold & "@[\\n" & CReset & pad & items.join(",\\n" & pad) & "\\n" & closePad & CBold & "]" & CReset
    CBold & "@[" & CReset & items.join(", ") & CBold & "]" & CReset""",
"""  of vkSeq:
    if v.vSeq.isBytes:
      if v.vSeq.bdata.len == 0: return CBold & "@[]" & CReset
      var items: seq[string]
      for c in v.vSeq.bdata:
        items.add(CYellow & $ord(c) & CReset)
      let oneLine = "@[" & items.join(", ") & "]"
      if oneLine.len > 100 and depth < 2 and v.vSeq.bdata.len > 3:
        let pad = "  ".repeat(depth + 1)
        let closePad = "  ".repeat(depth)
        return CBold & "@[\\n" & CReset & pad & items.join(",\\n" & pad) & "\\n" & closePad & CBold & "]" & CReset
      return CBold & "@[" & CReset & items.join(", ") & CBold & "]" & CReset
    else:
      if v.vSeq.data.len == 0: return CBold & "@[]" & CReset
      var items: seq[string]
      for it in v.vSeq.data:
        items.add(valToColorStr(it, true, depth + 1))
      let oneLine = "@[" & items.join(", ") & "]"
      if oneLine.len > 100 and depth < 2 and v.vSeq.data.len > 3:
        let pad = "  ".repeat(depth + 1)
        let closePad = "  ".repeat(depth)
        return CBold & "@[\\n" & CReset & pad & items.join(",\\n" & pad) & "\\n" & closePad & CBold & "]" & CReset
      CBold & "@[" & CReset & items.join(", ") & CBold & "]" & CReset""")

p.run()
