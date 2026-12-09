# ==============================================================================
# 3e. Binary helpers: hex, Base64, byte order, endian pack / unpack (pure Nim, section 21)
# ==============================================================================
# NOTE(design): like 03b / 03c / 03d this file knows no Nash type: it works on Nim strings used as byte buffers, so it can be
# compiled and tested on its own. The glue (a `seq[byte]` value <-> a string, argument checks) lives in 13.

type
  # `excName` is the name of the Nash exception that 13 raises for it: ValueError (bad hex / Base64), RangeDefect (a value that does not fit
  # the field) or IndexDefect (a read past the end of a buffer).
  BinError* = object of CatchableError
    excName*: string

proc binFail(excName, msg: string) {.noreturn.} =
  var e = newException(BinError, msg)
  e.excName = excName
  raise e

# ---- hex ----
const BinHexDigits = "0123456789abcdef"

# Bytes as lower-case hex, two digits per byte, no prefix and no separator.
proc binToHex(s: string): string =
  result = newStringOfCap(s.len * 2)
  for c in s:
    result.add(BinHexDigits[ord(c) shr 4])
    result.add(BinHexDigits[ord(c) and 15])

# An integer as lower-case hex of its 64-bit two's complement pattern. width = 0: the shortest even number of digits (at least 2);
# width 1..64: exactly that many digits (the low bits, padded with zeros on the left).
proc binIntToHex(n, width: int): string =
  let u = cast[uint64](n)
  var digits = width
  if digits == 0:
    digits = 2
    while digits < 16 and (u shr uint64(digits * 4)) != 0: digits += 2
  result = newString(digits)
  for i in 0 ..< digits:
    let shift = (digits - 1 - i) * 4
    result[i] = (if shift >= 64: '0' else: BinHexDigits[int((u shr uint64(shift)) and 15'u64)])

proc binHexVal(c: char): int =
  case c
  of '0'..'9': ord(c) - ord('0')
  of 'a'..'f': ord(c) - ord('a') + 10
  of 'A'..'F': ord(c) - ord('A') + 10
  else: -1

# Hex text to bytes. ASCII white space between the digits is ignored; an odd number of digits or any other character is a ValueError.
proc binFromHex(s: string): string =
  var pending = -1
  var digits = 0
  for i, c in s:
    if c in {' ', '\t', '\r', '\n'}: continue
    let v = binHexVal(c)
    if v < 0: binFail("ValueError", "fromHex: invalid hex digit '" & $c & "' at position " & $i)
    inc digits
    if pending < 0: pending = v
    else:
      result.add(chr(pending * 16 + v))
      pending = -1
  if pending >= 0: binFail("ValueError", "fromHex: odd number of hex digits (" & $digits & ")")

# ---- Base64 (RFC 4648, standard alphabet, '=' padding) ----
const BinB64Chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

proc binBase64Encode(s: string): string =
  result = newStringOfCap(((s.len + 2) div 3) * 4)
  var i = 0
  while i + 2 < s.len:
    let n = (ord(s[i]) shl 16) or (ord(s[i + 1]) shl 8) or ord(s[i + 2])
    result.add(BinB64Chars[(n shr 18) and 63])
    result.add(BinB64Chars[(n shr 12) and 63])
    result.add(BinB64Chars[(n shr 6) and 63])
    result.add(BinB64Chars[n and 63])
    i += 3
  let rest = s.len - i
  if rest == 1:
    let n = ord(s[i]) shl 16
    result.add(BinB64Chars[(n shr 18) and 63])
    result.add(BinB64Chars[(n shr 12) and 63])
    result.add("==")
  elif rest == 2:
    let n = (ord(s[i]) shl 16) or (ord(s[i + 1]) shl 8)
    result.add(BinB64Chars[(n shr 18) and 63])
    result.add(BinB64Chars[(n shr 12) and 63])
    result.add(BinB64Chars[(n shr 6) and 63])
    result.add('=')

proc binB64Val(c: char): int =
  case c
  of 'A'..'Z': ord(c) - ord('A')
  of 'a'..'z': ord(c) - ord('a') + 26
  of '0'..'9': ord(c) - ord('0') + 52
  of '+': 62
  of '/': 63
  else: -1

# Base64 text to bytes. White space is ignored and the '=' padding is optional; a character outside the alphabet, a '=' in the middle
# or an impossible length (one digit too many) is a ValueError.
proc binBase64Decode(s: string): string =
  var acc = 0
  var bits = 0
  var padSeen = 0
  var digits = 0
  for i, c in s:
    if c in {' ', '\t', '\r', '\n'}: continue
    if c == '=':
      inc padSeen
      continue
    if padSeen > 0: binFail("ValueError", "base64Decode: data after the '=' padding at position " & $i)
    let v = binB64Val(c)
    if v < 0: binFail("ValueError", "base64Decode: invalid character '" & $c & "' at position " & $i)
    inc digits
    acc = ((acc shl 6) or v) and 0xFFFFFF
    bits += 6
    if bits >= 8:
      bits -= 8
      result.add(chr((acc shr bits) and 0xFF))
  if digits mod 4 == 1: binFail("ValueError", "base64Decode: invalid length (" & $digits & " digits)")
  if padSeen > 2: binFail("ValueError", "base64Decode: too much '=' padding")

# ---- byte order and rotation (on the low 16 / 32 / 64 bits of an int) ----
proc binBswap16(x: int): int =
  let u = uint64(x) and 0xFFFF'u64
  int(((u and 0xFF'u64) shl 8) or (u shr 8))

proc binBswap32(x: int): int =
  let u = uint64(x) and 0xFFFFFFFF'u64
  int(((u and 0xFF'u64) shl 24) or ((u and 0xFF00'u64) shl 8) or ((u shr 8) and 0xFF00'u64) or (u shr 24))

proc binBswap64(x: int): int =
  var u = cast[uint64](x)
  var r = 0'u64
  for _ in 0 ..< 8:
    r = (r shl 8) or (u and 0xFF'u64)
    u = u shr 8
  cast[int](r)

# Rotate the low 32 bits (the result is 0 .. 2^32-1); `n` is taken modulo 32, a negative `n` rotates the other way.
proc binRotl32(x, n: int): int =
  let u = uint32(uint64(x) and 0xFFFFFFFF'u64)
  let k = uint32(((n mod 32) + 32) mod 32)
  if k == 0: return int(u)
  int((u shl k) or (u shr (32'u32 - k)))

proc binRotr32(x, n: int): int = binRotl32(x, -(n mod 32))

# ---- endian pack / unpack of 2, 4 or 8 byte numbers ----
# Range of an integer field of `nbytes` bytes (nbytes < 8; an 8 byte field takes every int as its bit pattern).
proc binFieldRange(nbytes: int, signed: bool): (int, int) =
  let bits = nbytes * 8
  if signed: (-(1 shl (bits - 1)), (1 shl (bits - 1)) - 1)
  else: (0, (1 shl bits) - 1)

# `v` as `nbytes` bytes (2, 4 or 8), little endian when `le`. A value outside the range of the field is a RangeDefect (`what` is the
# builtin's name for the message): nothing is truncated silently. For 8 bytes every int is accepted, a negative one is the bit pattern
# of the unsigned value.
proc binPackInt(what: string, v, nbytes: int, le, signed: bool): string =
  if nbytes < 8:
    let (lo, hi) = binFieldRange(nbytes, signed)
    if v < lo or v > hi:
      binFail("RangeDefect", "'" & what & "' value " & $v & " is out of range " & $lo & ".." & $hi)
  let u = cast[uint64](v)
  result = newString(nbytes)
  for i in 0 ..< nbytes:
    let b = char((u shr uint64(8 * i)) and 0xFF'u64)
    if le: result[i] = b
    else: result[nbytes - 1 - i] = b

# The `chunk` (exactly 2, 4 or 8 bytes) as an integer; a signed field is sign extended. 8 bytes give the 64-bit pattern.
proc binUnpackInt(chunk: string, le, signed: bool): int =
  let nbytes = chunk.len
  var u = 0'u64
  for i in 0 ..< nbytes:
    let b = uint64(ord(chunk[if le: nbytes - 1 - i else: i]))
    u = (u shl 8) or b
  if signed and nbytes < 8 and (u and (1'u64 shl uint64(nbytes * 8 - 1))) != 0:
    return int(u) - (1 shl (nbytes * 8))
  cast[int](u)

# `v` as an IEEE 754 float32 (4 bytes) or float64 (8 bytes); a float32 rounds like `float32(v)`.
proc binPackFloat(v: float, nbytes: int, le: bool): string =
  let u = (if nbytes == 4: uint64(cast[uint32](float32(v))) else: cast[uint64](v))
  result = newString(nbytes)
  for i in 0 ..< nbytes:
    let b = char((u shr uint64(8 * i)) and 0xFF'u64)
    if le: result[i] = b
    else: result[nbytes - 1 - i] = b

proc binUnpackFloat(chunk: string, le: bool): float =
  let nbytes = chunk.len
  var u = 0'u64
  for i in 0 ..< nbytes:
    let b = uint64(ord(chunk[if le: nbytes - 1 - i else: i]))
    u = (u shl 8) or b
  if nbytes == 4: float(cast[float32](uint32(u)))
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
    f.close()
