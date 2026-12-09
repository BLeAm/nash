#!/usr/bin/env python3
"""
bin-3-file-streams: section 21 round 3. Whole-file bytes (readBytes / writeBytes / appendBytes) and the FileStream API
(openStream, close, flush, atEnd, getPosition, setPosition / seek, streamSize, readStream*, writeStream*).
Run from the repository root:  python3 tools/patch_bin3_file_streams.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-3-file-streams",
          title="section 21 round 3: FileStream + whole-file byte I/O",
          requires=[])

# base commit seen by the author: 8818ca2 (dev-byte_uint8)

# ---------------------------------------------------------------- 03e: pure-Nim handle table
p.edit("src/03e_binary.nim", "FileStream handle table and whole-file slice read (pure Nim)",
r"""  if nbytes == 4: float(cast[float32](uint32(u)))
  else: cast[float](u)""",
r"""  if nbytes == 4: float(cast[float32](uint32(u)))
  else: cast[float](u)

# ---- FileStream handle table (section 21, round 3) ----
# NOTE(design): a Nash `FileStream` value carries only an `id`; the open File lives here, so every copy of the value is the same
# stream. Ids are never reused (a closed slot becomes nil), so a stale or forged id fails cleanly instead of reaching another file.
# The Nim type is `BinStream`, not `FileStream`, because nash.nim imports std/streams (which exports a FileStream type).
type
  BinStream = ref object
    f: File
    path, mode: string
    canRead, canWrite: bool
    lastWrite: bool          # C stdio needs a seek between a write and a following read (and back): see binStreamSwitch

var binStreams: seq[BinStream] = @[BinStream(nil)]   # slot 0 is never a valid id

proc binStreamOpen(path, mode: string): int =
  var fm: FileMode
  var r, w = false
  case mode
  of "r", "rb":
    fm = fmRead
    r = true
  of "w", "wb":
    fm = fmWrite
    w = true
  of "a", "ab":
    fm = fmAppend
    w = true
  of "r+", "rb+":
    fm = fmReadWriteExisting
    r = true
    w = true
  of "w+", "wb+":
    fm = fmReadWrite
    r = true
    w = true
  else: binFail("ValueError", "openStream: unknown mode '" & mode & "' (expected r, rb, w, wb, a, ab, r+, rb+, w+ or wb+)")
  var f: File
  if not open(f, path, fm): binFail("IOError", "openStream: cannot open '" & path & "' (mode " & mode & ")")
  binStreams.add(BinStream(f: f, path: path, mode: mode, canRead: r, canWrite: w))
  binStreams.len - 1

proc binStreamGet(what: string, id: int): BinStream =
  if id <= 0 or id >= binStreams.len: binFail("ValueError", "'" & what & "': invalid FileStream (id " & $id & ")")
  result = binStreams[id]
  if result.isNil: binFail("IOError", "'" & what & "': the FileStream is closed")

# Closing an unknown or already closed stream does nothing.
proc binStreamClose(id: int) =
  if id > 0 and id < binStreams.len and not binStreams[id].isNil:
    binStreams[id].f.close()
    binStreams[id] = nil

proc binStreamSwitch(s: BinStream, writing: bool) =
  if s.canRead and s.canWrite and s.lastWrite != writing:
    s.f.setFilePos(s.f.getFilePos())
  s.lastWrite = writing

proc binStreamFlush(id: int) = binStreamGet("flush", id).f.flushFile()
proc binStreamPos(id: int): int = int(binStreamGet("getPosition", id).f.getFilePos())
proc binStreamSize(id: int): int = int(binStreamGet("streamSize", id).f.getFileSize())

proc binStreamAtEnd(id: int): bool =
  let s = binStreamGet("atEnd", id)
  s.f.getFilePos() >= s.f.getFileSize()

# A position past the end is allowed (like Nim's setFilePos); a negative one is an IndexDefect.
proc binStreamSetPos(what: string, id, pos: int) =
  let s = binStreamGet(what, id)
  if pos < 0: binFail("IndexDefect", "'" & what & "': negative position " & $pos)
  s.f.setFilePos(pos)

# Up to `n` bytes; fewer near the end of the file (not an error), none at the end.
proc binStreamRead(what: string, id, n: int): string =
  let s = binStreamGet(what, id)
  if not s.canRead: binFail("IOError", "'" & what & "': a stream opened with mode " & s.mode & " is not readable")
  if n < 0: binFail("ValueError", "'" & what & "': negative count " & $n)
  binStreamSwitch(s, false)
  result = newString(n)
  let got = (if n > 0: s.f.readBuffer(addr result[0], n) else: 0)
  result.setLen(got)

proc binStreamReadAll(id: int): string =
  const Chunk = 65536
  while true:
    let part = binStreamRead("readStreamAllBytes", id, Chunk)
    result.add(part)
    if part.len < Chunk: break

# One line without its line ending; reading at the end of the file is an IOError (like Nim's readLine).
proc binStreamReadLine(id: int): string =
  let s = binStreamGet("readStreamLine", id)
  if not s.canRead: binFail("IOError", "'readStreamLine': a stream opened with mode " & s.mode & " is not readable")
  binStreamSwitch(s, false)
  if not s.f.readLine(result): binFail("IOError", "readStreamLine: end of file")

proc binStreamWrite(what: string, id: int, data: string) =
  let s = binStreamGet(what, id)
  if not s.canWrite: binFail("IOError", "'" & what & "': a stream opened with mode " & s.mode & " is not writable")
  binStreamSwitch(s, true)
  if data.len > 0 and s.f.writeBuffer(unsafeAddr data[0], data.len) != data.len:
    binFail("IOError", "'" & what & "': short write to '" & s.path & "'")

# `count` bytes of a file from `offset` (a negative count: up to the end). A count past the end gives what is there;
# an offset past the end (or negative) is an IndexDefect.
proc binReadFileSlice(path: string, offset, count: int): string =
  if offset < 0: binFail("IndexDefect", "readBytes: negative offset " & $offset)
  var f: File
  if not open(f, path, fmRead): binFail("IOError", "readBytes: cannot open '" & path & "'")
  try:
    let size = int(f.getFileSize())
    if offset > size:
      binFail("IndexDefect", "readBytes: offset " & $offset & " is past the end of '" & path & "' (" & $size & " bytes)")
    let n = (if count < 0: size - offset else: min(count, size - offset))
    result = newString(n)
    if n > 0:
      f.setFilePos(offset)
      result.setLen(f.readBuffer(addr result[0], n))
  finally:
    f.close()""")

# ---------------------------------------------------------------- 08: the type
p.edit("src/08_typechecker_core.nim", "tFileStream (tkObject, isRef) + isFileStreamType",
r"""proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
""",
r"""# The builtin `FileStream` (section 21, round 3; R9: a tkObject, no new TypeKind / ValKind). `id` names the open file in the 03e
# handle table; `path` / `mode` are informational and `closed` is set by `close`. Shared by the checker (09) and the VM (13).
let tFileStream = NType(kind: tkObject, objName: "FileStream", isRef: true,
                        objFields: @[ObjectFieldDef(name: "id", typ: tInt), ObjectFieldDef(name: "path", typ: tStr),
                                     ObjectFieldDef(name: "mode", typ: tStr), ObjectFieldDef(name: "closed", typ: tBool)])

# NOTE(design): compared by name, not by ref identity, so a copied NType (snapshot, alias) still matches.
proc isFileStreamType(t: NType): bool =
  not t.isNil and t.kind == tkObject and t.isRef and t.objName == "FileStream"

proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
""")

p.edit("src/08_typechecker_core.nim", "register FileStream",
r"""  result.types["HtmlNode"] = tHtml
""",
r"""  result.types["HtmlNode"] = tHtml
  result.types["FileStream"] = tFileStream
""")

# ---------------------------------------------------------------- 09: typing
p.edit("src/09_typechecker_builtins.nim", "typing of whole-file bytes and FileStream builtins",
r"""  # Process API
  of "startProcess":""",
r"""  # FileStream and whole-file bytes (section 21, round 3; engine: 03e_binary.nim, runtime: 13). Every one is impure (in `impureBuiltins`).
  of "readBytes":
    reqCount(1, 3)
    if not sameType(argT(0), tStr): cfail("TypeError", "'readBytes' path must be string", line, tc.curFile)
    for i in 1 ..< args.len:
      if argT(i).kind != tkInt: cfail("TypeError", "'readBytes' offset and count must be int, got " & $argT(i), line, tc.curFile)
    return (true, bytesSeqType())
  of "writeBytes", "appendBytes":
    reqCount(2, 2)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' path must be string", line, tc.curFile)
    let t1 = argT(1)
    if not tc.isBytesArg(args[1], t1): cfail("TypeError", "'" & name & "' requires seq[byte], got " & $t1, line, tc.curFile)
    return (true, tVoid)
  of "openStream":
    reqCount(1, 2)
    if not sameType(argT(0), tStr): cfail("TypeError", "'openStream' path must be string", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tStr): cfail("TypeError", "'openStream' mode must be string", line, tc.curFile)
    return (true, tFileStream)
  of "flush", "atEnd", "getPosition", "setPosition", "seek", "streamSize", "readStreamBytes", "readStreamStr",
     "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr":
    # like the Process branch: another first argument leaves the name to user procs
    if args.len == 0 or not isFileStreamType(argT(0)): return (false, nil)
    case name
    of "flush":
      reqCount(1, 1)
      return (true, tVoid)
    of "atEnd":
      reqCount(1, 1)
      return (true, tBool)
    of "getPosition", "streamSize":
      reqCount(1, 1)
      return (true, tInt)
    of "readStreamLine":
      reqCount(1, 1)
      return (true, tStr)
    of "readStreamAllBytes":
      reqCount(1, 1)
      return (true, bytesSeqType())
    of "setPosition", "seek", "readStreamBytes", "readStreamStr":
      reqCount(2, 2)
      if argT(1).kind != tkInt: cfail("TypeError", "'" & name & "' requires int as the second argument, got " & $argT(1), line, tc.curFile)
      if name == "readStreamBytes": return (true, bytesSeqType())
      if name == "readStreamStr": return (true, tStr)
      return (true, tVoid)
    of "writeStreamBytes":
      reqCount(2, 2)
      let w1 = argT(1)
      if not tc.isBytesArg(args[1], w1): cfail("TypeError", "'writeStreamBytes' requires seq[byte], got " & $w1, line, tc.curFile)
      return (true, tVoid)
    else:
      reqCount(2, 2)
      if not sameType(argT(1), tStr): cfail("TypeError", "'writeStreamStr' requires string, got " & $argT(1), line, tc.curFile)
      return (true, tVoid)
  # Process API
  of "startProcess":""")

p.edit("src/09_typechecker_builtins.nim", "close(FileStream) shares the Process `close` branch",
r"""if args.len == 0 or argT(0).kind != tkProcess: return (false, nil)""",
r"""if name == "close" and args.len >= 1 and isFileStreamType(argT(0)):
      reqCount(1, 1)
      return (true, tVoid)
    if args.len == 0 or argT(0).kind != tkProcess: return (false, nil)""")

# ---------------------------------------------------------------- 10: purity
p.edit("src/10_typechecker_expr.nim", "new builtins are impure",
r""""writeStdin", "closeStdin", "kill", "terminate", "close", "loadHtml"]""",
r""""writeStdin", "closeStdin", "kill", "terminate", "close", "loadHtml",
  "readBytes", "writeBytes", "appendBytes", "openStream", "flush", "atEnd", "getPosition", "setPosition", "seek",
  "streamSize", "readStreamBytes", "readStreamStr", "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr"]""")

# ---------------------------------------------------------------- 13: runtime
p.edit("src/13_vm_builtins.nim", "FileStream value helpers",
r"""  for i in 0 ..< result.len: result[i] = char(v.vSeq.data[i].vInt and 0xFF)
""",
r"""  for i in 0 ..< result.len: result[i] = char(v.vSeq.data[i].vInt and 0xFF)

# A new FileStream value (section 21, round 3): a ref object of tFileStream (08); `id` names the open file in the 03e handle table.
proc fileStreamToVal(id: int, path, mode: string): Val =
  var fields = initFieldMap(4)
  fields["id"] = Val(kind: vkInt, vInt: id)
  fields["path"] = Val(kind: vkStr, vStr: path)
  fields["mode"] = Val(kind: vkStr, vStr: mode)
  fields["closed"] = Val(kind: vkBool, vBool: false)
  Val(kind: vkObject, vObj: ObjRef(typ: tFileStream, fields: fields))

proc isFileStreamVal(v: Val): bool =
  v.kind == vkObject and not v.vObj.isNil and v.vObj.typ.objName == "FileStream"
""")

p.edit("src/13_vm_builtins.nim", "runtime of whole-file bytes and FileStream builtins",
r"""    of "toBytes":
      return (true, bytesToVal(av(0).vStr))""",
r"""    # FileStream and whole-file bytes (section 21, round 3; engine: 03e_binary.nim). A bad mode, a closed stream or a failed read /
    # write raises BinError (caught at the end of evalBuiltin); a failed open in writeBytes / appendBytes raises Nim's IOError.
    of "readBytes":
      let rpath = av(0).vStr
      let roff = (if args.len >= 2: av(1).vInt else: 0)
      let rcount = (if args.len == 3: av(2).vInt else: -1)
      return (true, bytesToVal(binReadFileSlice(rpath, roff, rcount)))
    of "writeBytes":
      let wpath = av(0).vStr
      writeFile(wpath, valToBytes(av(1)))
      return (true, Val(kind: vkVoid))
    of "appendBytes":
      let apath = av(0).vStr
      let adata = valToBytes(av(1))
      let af = open(apath, fmAppend)
      try: af.write(adata)
      finally: af.close()
      return (true, Val(kind: vkVoid))
    of "openStream":
      let opath = av(0).vStr
      let omode = (if args.len == 2: av(1).vStr else: "rb")
      return (true, fileStreamToVal(binStreamOpen(opath, omode), opath, omode))
    of "flush", "atEnd", "getPosition", "setPosition", "seek", "streamSize", "readStreamBytes", "readStreamStr",
       "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr":
      let fsv = av(0)
      if not isFileStreamVal(fsv): return (false, Val(kind: vkVoid))
      let fid = fsv.vObj.fields["id"].vInt
      case name
      of "flush":
        binStreamFlush(fid)
      of "atEnd":
        return (true, Val(kind: vkBool, vBool: binStreamAtEnd(fid)))
      of "getPosition":
        return (true, Val(kind: vkInt, vInt: binStreamPos(fid)))
      of "streamSize":
        return (true, Val(kind: vkInt, vInt: binStreamSize(fid)))
      of "setPosition", "seek":
        binStreamSetPos(name, fid, av(1).vInt)
      of "readStreamBytes":
        return (true, bytesToVal(binStreamRead(name, fid, av(1).vInt)))
      of "readStreamStr":
        return (true, Val(kind: vkStr, vStr: binStreamRead(name, fid, av(1).vInt)))
      of "readStreamLine":
        return (true, Val(kind: vkStr, vStr: binStreamReadLine(fid)))
      of "readStreamAllBytes":
        return (true, bytesToVal(binStreamReadAll(fid)))
      of "writeStreamBytes":
        binStreamWrite(name, fid, valToBytes(av(1)))
      else:
        binStreamWrite(name, fid, av(1).vStr)
      return (true, Val(kind: vkVoid))
    of "toBytes":
      return (true, bytesToVal(av(0).vStr))""")

p.edit("src/13_vm_builtins.nim", "close(FileStream) shares the Process `close` branch",
r"""if pv.kind != vkProcess: return (false, Val(kind: vkVoid))""",
r"""if name == "close" and pv.kind == vkObject and not pv.vObj.isNil and pv.vObj.typ.objName == "FileStream":
        # the object is shared (isRef), so every alias sees `closed`; closing twice does nothing
        binStreamClose(pv.vObj.fields["id"].vInt)
        pv.vObj.fields["closed"] = Val(kind: vkBool, vBool: true)
        return (true, Val(kind: vkVoid))
      if pv.kind != vkProcess: return (false, Val(kind: vkVoid))""")

# ---------------------------------------------------------------- 16: docs and name lists
p.edit("src/16_runner_docs.nim", "close doc covers FileStream",
r"""BuiltinDoc(name: "close", sig: "close(p: Process)", category: "Process", desc: "Close process handles and release resources."),""",
r"""BuiltinDoc(name: "close", sig: "close(h: Process | FileStream)", category: "Process", desc: "Close a Process (release its handles) or a FileStream (sets `closed`; closing twice does nothing)."),""")

p.edit("src/16_runner_docs.nim", "docs rows for the new builtins",
r"""BuiltinDoc(name: "unpackF64BE", sig: "unpackF64BE(buf: seq[byte] | string, offset: int = 0): float", category: "Binary", desc: "Read an IEEE 754 float64 (8 bytes, big endian) at `offset`; the result is a float. Raises IndexDefect when the buffer is too short."),""",
r"""BuiltinDoc(name: "unpackF64BE", sig: "unpackF64BE(buf: seq[byte] | string, offset: int = 0): float", category: "Binary", desc: "Read an IEEE 754 float64 (8 bytes, big endian) at `offset`; the result is a float. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "readBytes", sig: "readBytes(path: string, offset: int = 0, count: int = -1): seq[byte]", category: "File I/O", desc: "Read `count` bytes of a file from `offset` (a negative count reads to the end; a count past the end gives what is there). IndexDefect for an offset past the end."),
  BuiltinDoc(name: "writeBytes", sig: "writeBytes(path: string, data: seq[byte])", category: "File I/O", desc: "Write bytes to a file, overwriting existing content."),
  BuiltinDoc(name: "appendBytes", sig: "appendBytes(path: string, data: seq[byte])", category: "File I/O", desc: "Append bytes to the end of a file."),
  BuiltinDoc(name: "openStream", sig: "openStream(path: string, mode: string = \"rb\"): FileStream", category: "File I/O", desc: "Open a file for random-access I/O. Modes: r/rb, w/wb, a/ab, r+/rb+ (file must exist), w+/wb+. ValueError for an unknown mode, IOError when the file cannot be opened."),
  BuiltinDoc(name: "flush", sig: "flush(fs: FileStream)", category: "File I/O", desc: "Flush buffered writes of a FileStream to the file."),
  BuiltinDoc(name: "atEnd", sig: "atEnd(fs: FileStream): bool", category: "File I/O", desc: "True when the position of a FileStream is at (or past) the end of the file."),
  BuiltinDoc(name: "getPosition", sig: "getPosition(fs: FileStream): int", category: "File I/O", desc: "The current byte position of a FileStream."),
  BuiltinDoc(name: "setPosition", sig: "setPosition(fs: FileStream, pos: int)", category: "File I/O", desc: "Move a FileStream to byte `pos` from the start (IndexDefect when negative)."),
  BuiltinDoc(name: "seek", sig: "seek(fs: FileStream, pos: int)", category: "File I/O", desc: "Alias of setPosition."),
  BuiltinDoc(name: "streamSize", sig: "streamSize(fs: FileStream): int", category: "File I/O", desc: "The size in bytes of the file behind a FileStream."),
  BuiltinDoc(name: "readStreamBytes", sig: "readStreamBytes(fs: FileStream, count: int): seq[byte]", category: "File I/O", desc: "Read up to `count` bytes (fewer near the end of the file, none at the end)."),
  BuiltinDoc(name: "readStreamStr", sig: "readStreamStr(fs: FileStream, count: int): string", category: "File I/O", desc: "Read up to `count` bytes as a string."),
  BuiltinDoc(name: "readStreamLine", sig: "readStreamLine(fs: FileStream): string", category: "File I/O", desc: "Read one line without its line ending; IOError at the end of the file."),
  BuiltinDoc(name: "readStreamAllBytes", sig: "readStreamAllBytes(fs: FileStream): seq[byte]", category: "File I/O", desc: "Read every byte from the current position to the end of the file."),
  BuiltinDoc(name: "writeStreamBytes", sig: "writeStreamBytes(fs: FileStream, data: seq[byte])", category: "File I/O", desc: "Write bytes at the current position of a FileStream."),
  BuiltinDoc(name: "writeStreamStr", sig: "writeStreamStr(fs: FileStream, s: string)", category: "File I/O", desc: "Write a string at the current position of a FileStream."),""")

p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs",
r""""parseIso"
  ]""",
r""""parseIso",
    "readBytes", "writeBytes", "appendBytes", "openStream", "flush", "atEnd", "getPosition", "setPosition", "seek",
    "streamSize", "readStreamBytes", "readStreamStr", "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr"
  ]""")

# NOTE: plain quoted strings on purpose - a raw triple-quoted string cannot end with a `"` (the original anchor ended in `\"` and kept a stray backslash).
p.edit("src/16_runner_docs.nim", "NashBuiltinTypes",
'"TimeInterval", "Timezone", "Month", "WeekDay"',
'"TimeInterval", "Timezone", "Month", "WeekDay", "FileStream"')

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n412_bytes_whole_file.nash", "readBytes / writeBytes / appendBytes",
r"""let p = "n412_tmp.bin"
writeBytes(p, @[0, 1, 2, 255])
echo toHex(readBytes(p))
appendBytes(p, toBytes("AB"))
echo toHex(readBytes(p))
echo toHex(readBytes(p, 2))
echo toHex(readBytes(p, 1, 2))
echo toHex(readBytes(p, 4, 100))
echo len(readBytes(p, 6))
removeFile(p)
""")
p.new_file("tests/new/n412_bytes_whole_file.expected", "expected output",
"""000102ff
000102ff4142
02ff4142
0102
4142
0
""")

p.new_file("tests/new/n413_filestream_rw.nash", "FileStream write, reopen, random access",
r"""let p = "n413_tmp.bin"
let w = openStream(p, "wb")
writeStreamBytes(w, @[1, 2, 3])
writeStreamStr(w, "xyz")
writeStreamBytes(w, packU32LE(258))
echo getPosition(w)
close(w)
echo w.closed
close(w)
let r = openStream(p)
echo r.mode
echo streamSize(r)
echo toHex(readStreamBytes(r, 2))
echo getPosition(r)
setPosition(r, 3)
echo readStreamStr(r, 3)
echo unpackU32LE(readStreamBytes(r, 4))
echo atEnd(r)
seek(r, 0)
echo toHex(readStreamAllBytes(r))
echo atEnd(r)
echo len(readStreamBytes(r, 5))
close(r)
removeFile(p)
""")
p.new_file("tests/new/n413_filestream_rw.expected", "expected output",
"""10
true
rb
10
0102
2
xyz
258
true
01020378797a02010000
true
0
""")

p.new_file("tests/new/n414_filestream_lines.nash", "readStreamLine, r+ and a modes",
r"""let p = "n414_tmp.txt"
writeFile(p, "alpha\nbeta\ngamma\n")
let s = openStream(p, "r")
var n = 0
while not atEnd(s):
  echo readStreamLine(s)
  n += 1
echo n
close(s)
let rw = openStream(p, "r+")
writeStreamStr(rw, "ALPHA")
setPosition(rw, 0)
echo readStreamLine(rw)
close(rw)
let a = openStream(p, "a")
writeStreamStr(a, "delta\n")
close(a)
echo len(readFile(p))
removeFile(p)
""")
p.new_file("tests/new/n414_filestream_lines.expected", "expected output",
"""alpha
beta
gamma
3
ALPHA
23
""")

p.new_file("tests/new/n415_filestream_closed.nash", "use after close is an IOError",
r"""# expect-error: closed
let p = "n415_tmp.bin"
writeBytes(p, @[1, 2])
let s = openStream(p)
close(s)
removeFile(p)
echo len(readStreamBytes(s, 1))
""")

p.new_file("tests/new/n416_filestream_bad_mode.nash", "unknown mode is a ValueError (checked before opening)",
r"""# expect-error: unknown mode
let s = openStream("n416_never_created.bin", "rwx")
""")

p.new_file("tests/new/n417_filestream_typecheck.nash", "writeStreamBytes needs seq[byte]",
r"""# expect-error: requires seq[byte]
let s = openStream("n417_never_created.bin", "wb")
writeStreamBytes(s, "abc")
""")

p.run()