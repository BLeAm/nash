# ==============================================================================
# 8c. UTF-8 Aware Line Buffer & Terminal Raw Mode Engine
# ==============================================================================
proc utf8CharLen(b: char): int {.inline.} =
  let c = ord(b)
  if c < 0x80: 1
  elif (c and 0xE0) == 0xC0: 2
  elif (c and 0xF0) == 0xE0: 3
  elif (c and 0xF8) == 0xF0: 4
  else: 1

proc prevUtf8Boundary(s: string, pos: int): int =
  if pos <= 0: return 0
  result = pos - 1
  while result > 0 and (ord(s[result]) and 0xC0) == 0x80:
    dec result

proc nextUtf8Boundary(s: string, pos: int): int =
  if pos >= s.len: return s.len
  let step = utf8CharLen(s[pos])
  min(s.len, pos + step)

proc displayCols(s: string, stopByte = -1): int =
  let limit = if stopByte < 0 or stopByte > s.len: s.len else: stopByte
  var i = 0
  while i < limit:
    let (cp, step) = rxDecode(s, i)
    i += step
    if (cp >= 0x0E31 and cp <= 0x0E3A) or (cp >= 0x0E47 and cp <= 0x0E4E):
      discard # Thai combining vowel/tone marks have 0 column width
    elif cp >= 0x1100 and (
      (cp >= 0x1100 and cp <= 0x115F) or
      (cp >= 0x2E80 and cp <= 0xA4CF) or
      (cp >= 0xAC00 and cp <= 0xD7A3) or
      (cp >= 0xF900 and cp <= 0xFAFF) or
      (cp >= 0xFE10 and cp <= 0xFE6F) or
      (cp >= 0xFF00 and cp <= 0xFF60) or
      (cp >= 0x1F300 and cp <= 0x1FAFF)):
      result += 2
    else:
      result += 1

proc termColsCount(): int =
  result = 80
  try:
    let (tw, _) = terminalSize()
    if tw > 0: result = tw
  except CatchableError:
    discard

proc wrappedCursorPos(promptCols: int, s: string, stopByte = -1, termCols = 80): tuple[row, col: int] =
  let w = max(1, termCols)
  let limit = if stopByte < 0 or stopByte > s.len: s.len else: stopByte
  var r = promptCols div w
  var c = promptCols mod w
  var i = 0
  while i < limit:
    let (cp, step) = rxDecode(s, i)
    i += step
    var cw = 1
    if (cp >= 0x0E31 and cp <= 0x0E3A) or (cp >= 0x0E47 and cp <= 0x0E4E):
      cw = 0
    elif cp >= 0x1100 and (
      (cp >= 0x1100 and cp <= 0x115F) or
      (cp >= 0x2E80 and cp <= 0xA4CF) or
      (cp >= 0xAC00 and cp <= 0xD7A3) or
      (cp >= 0xF900 and cp <= 0xFAFF) or
      (cp >= 0xFE10 and cp <= 0xFE6F) or
      (cp >= 0xFF00 and cp <= 0xFF60) or
      (cp >= 0x1F300 and cp <= 0x1FAFF)):
      cw = 2
    if cw > 0 and c + cw > w:
      inc r
      c = 0
    c += cw
    if c >= w:
      inc r
      c -= w
  (r, c)

proc clipToDisplayCols(s: string, maxCols: int): string =
  if maxCols <= 0 or s.len == 0: return ""
  var cols = 0
  var i = 0
  while i < s.len:
    let (cp, step) = rxDecode(s, i)
    var cw = 1
    if (cp >= 0x0E31 and cp <= 0x0E3A) or (cp >= 0x0E47 and cp <= 0x0E4E):
      cw = 0
    elif cp >= 0x1100 and (
      (cp >= 0x1100 and cp <= 0x115F) or
      (cp >= 0x2E80 and cp <= 0xA4CF) or
      (cp >= 0xAC00 and cp <= 0xD7A3) or
      (cp >= 0xF900 and cp <= 0xFAFF) or
      (cp >= 0xFE10 and cp <= 0xFE6F) or
      (cp >= 0xFF00 and cp <= 0xFF60) or
      (cp >= 0x1F300 and cp <= 0x1FAFF)):
      cw = 2
    if cols + cw > maxCols:
      break
    cols += cw
    i += step
  s[0 ..< i]

when defined(posix):
  type
    Termios {.importc: "struct termios", header: "<termios.h>", pure, final.} = object
      c_iflag {.importc.}: cuint
      c_oflag {.importc.}: cuint
      c_cflag {.importc.}: cuint
      c_lflag {.importc.}: cuint
      c_cc {.importc.}: array[32, cuchar]

  var
    TCSANOW {.importc, header: "<termios.h>".}: cint
    ICANON {.importc, header: "<termios.h>".}: cuint
    ECHO_FLAG {.importc: "ECHO", header: "<termios.h>".}: cuint
    ISIG {.importc, header: "<termios.h>".}: cuint
    IXON {.importc, header: "<termios.h>".}: cuint
    IEXTEN {.importc, header: "<termios.h>".}: cuint
    ICRNL {.importc, header: "<termios.h>".}: cuint
    VMIN {.importc, header: "<termios.h>".}: cint
    VTIME {.importc, header: "<termios.h>".}: cint

  proc tcgetattr(fd: cint, termios_p: ptr Termios): cint {.importc, header: "<termios.h>".}
  proc tcsetattr(fd: cint, optional_actions: cint, termios_p: ptr Termios): cint {.importc, header: "<termios.h>".}

  var savedTermios: Termios
  var rawModeActive = false

  proc enableRawMode() =
    if rawModeActive or not stdin.isatty(): return
    if tcgetattr(0, addr savedTermios) == 0:
      var raw = savedTermios
      raw.c_iflag = raw.c_iflag and not (IXON or ICRNL)
      raw.c_lflag = raw.c_lflag and not (ECHO_FLAG or ICANON or ISIG or IEXTEN)
      raw.c_cc[VMIN] = 1.cuchar
      raw.c_cc[VTIME] = 0.cuchar
      discard tcsetattr(0, TCSANOW, addr raw)
      rawModeActive = true

  proc disableRawMode() =
    if not rawModeActive: return
    discard tcsetattr(0, TCSANOW, addr savedTermios)
    rawModeActive = false

  proc readByteTimeout(timeoutMs: int): int =
    var pfd: posix.TPollfd
    pfd.fd = 0
    pfd.events = posix.POLLIN
    let r = posix.poll(addr pfd, 1, cint(timeoutMs))
    if r <= 0: return -1
    var ch: char
    let n = posix.read(0, addr ch, 1)
    if n <= 0: return -1
    ord(ch)
else:
  proc enableRawMode() = discard
  proc disableRawMode() = discard
  proc readByteTimeout(timeoutMs: int): int = -1

type
  KeyKind = enum
    kkChar, kkEnter, kkTab, kkShiftTab, kkBackspace, kkDelete,
    kkLeft, kkRight, kkUp, kkDown, kkHome, kkEnd,
    kkWordLeft, kkWordRight, kkPageUp, kkPageDown,
    kkCtrlA, kkCtrlB, kkCtrlC, kkCtrlD, kkCtrlE, kkCtrlF,
    kkCtrlK, kkCtrlL, kkCtrlN, kkCtrlP, kkCtrlR, kkCtrlU, kkCtrlW, kkCtrlY,
    kkAltBackspace, kkAltD, kkAltEnter, kkEsc, kkEof, kkUnknown

  KeyEvent = object
    kind: KeyKind
    text: string

proc readKeyEvent(): KeyEvent =
  when defined(posix):
    var ch: char
    let n = posix.read(0, addr ch, 1)
    if n <= 0: return KeyEvent(kind: kkEof)
    let b = ord(ch)
    case b
    of 1: return KeyEvent(kind: kkCtrlA)
    of 2: return KeyEvent(kind: kkCtrlB)
    of 3: return KeyEvent(kind: kkCtrlC)
    of 4: return KeyEvent(kind: kkCtrlD)
    of 5: return KeyEvent(kind: kkCtrlE)
    of 6: return KeyEvent(kind: kkCtrlF)
    of 7: return KeyEvent(kind: kkEsc)
    of 8, 127: return KeyEvent(kind: kkBackspace)
    of 9: return KeyEvent(kind: kkTab)
    of 10, 13: return KeyEvent(kind: kkEnter)
    of 11: return KeyEvent(kind: kkCtrlK)
    of 12: return KeyEvent(kind: kkCtrlL)
    of 14: return KeyEvent(kind: kkCtrlN)
    of 16: return KeyEvent(kind: kkCtrlP)
    of 18: return KeyEvent(kind: kkCtrlR)
    of 21: return KeyEvent(kind: kkCtrlU)
    of 23: return KeyEvent(kind: kkCtrlW)
    of 25: return KeyEvent(kind: kkCtrlY)
    of 27:
      let b1 = readByteTimeout(25)
      if b1 < 0: return KeyEvent(kind: kkEsc)
      if b1 == 10 or b1 == 13: return KeyEvent(kind: kkAltEnter)
      if b1 == 127 or b1 == 8: return KeyEvent(kind: kkAltBackspace)
      if b1 == ord('b') or b1 == ord('B'): return KeyEvent(kind: kkWordLeft)
      if b1 == ord('f') or b1 == ord('F'): return KeyEvent(kind: kkWordRight)
      if b1 == ord('d') or b1 == ord('D'): return KeyEvent(kind: kkAltD)
      if b1 == ord('O'):
        let b2 = readByteTimeout(25)
        case b2
        of ord('A'): return KeyEvent(kind: kkUp)
        of ord('B'): return KeyEvent(kind: kkDown)
        of ord('C'): return KeyEvent(kind: kkRight)
        of ord('D'): return KeyEvent(kind: kkLeft)
        of ord('H'): return KeyEvent(kind: kkHome)
        of ord('F'): return KeyEvent(kind: kkEnd)
        else: return KeyEvent(kind: kkUnknown)
      if b1 == ord('['):
        var seqStr = ""
        while true:
          let nb = readByteTimeout(25)
          if nb < 0: break
          seqStr.add(chr(nb))
          if nb >= 0x40 and nb <= 0x7E: break
        case seqStr
        of "A": return KeyEvent(kind: kkUp)
        of "B": return KeyEvent(kind: kkDown)
        of "C": return KeyEvent(kind: kkRight)
        of "D": return KeyEvent(kind: kkLeft)
        of "H", "1~", "7~": return KeyEvent(kind: kkHome)
        of "F", "4~", "8~": return KeyEvent(kind: kkEnd)
        of "3~": return KeyEvent(kind: kkDelete)
        of "5~": return KeyEvent(kind: kkPageUp)
        of "6~": return KeyEvent(kind: kkPageDown)
        of "Z": return KeyEvent(kind: kkShiftTab)
        of "1;5C", "1;3C", "5C": return KeyEvent(kind: kkWordRight)
        of "1;5D", "1;3D", "5D": return KeyEvent(kind: kkWordLeft)
        of "1;5A", "1;3A": return KeyEvent(kind: kkUp)
        of "1;5B", "1;3B": return KeyEvent(kind: kkDown)
        of "3;5~", "3;3~": return KeyEvent(kind: kkAltD)
        else: return KeyEvent(kind: kkUnknown)
      return KeyEvent(kind: kkUnknown)
    else:
      if b < 32: return KeyEvent(kind: kkUnknown)
      let ulen = utf8CharLen(ch)
      var s = $ch
      for k in 1 ..< ulen:
        let nb = readByteTimeout(25)
        if nb >= 0: s.add(chr(nb))
      return KeyEvent(kind: kkChar, text: s)
  else:
    let c = getch()
    if ord(c) in {10, 13}: return KeyEvent(kind: kkEnter)
    return KeyEvent(kind: kkChar, text: $c)

