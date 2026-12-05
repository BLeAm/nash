#!/usr/bin/env python3
"""
Vim-style search in the :full_help pager: /text <Enter>, ?text <Enter>, n, N (smartcase, wrap-around,
highlighted hits, Esc clears). Edits src/22_pager_manual.nim (pager + the two ManualSource places that
describe the keys) and ARCHITECTURE.md (section 13). The revision line of ARCHITECTURE.md is NOT touched.
Run from the repository root:  python3 tools/patch_pager_search.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-pager-search",
          title="vim-style search (/ ? n N) in the :full_help pager",
          requires=[])

# base commit seen by the author: e1aab8d (tools.txt header)

p.edit("src/22_pager_manual.nim", "pager: search helpers + new displayWithPager",
r"""proc displayWithPager(title, content: string) =
  if not stdout.isatty():
    echo content
    return

  let (termCols, termRows) = terminalSize()
  let pageSize = max(5, termRows - 2)
  let rawLines = content.splitLines()
  var top = 0

  enableRawMode()
  defer: disableRawMode()

  while true:
    stdout.write("\x1b[2J\x1b[H")
    let bot = min(top + pageSize, rawLines.len)
    for r in top ..< bot:
      stdout.write(rawLines[r] & "\r\n")

    let pct = int((float(bot) / float(max(1, rawLines.len))) * 100.0)
    let footer = CBold & CBgGray & CWhite & " [" & title & " | Lines " & $(top + 1) & "-" & $bot &
                 " of " & $rawLines.len & " (" & $pct & "%) | Up/Down/j/k, Space/b, q to exit] " & CReset
    stdout.write(footer)
    stdout.flushFile()

    let ev = readKeyEvent()
    case ev.kind
    of kkChar:
      if ev.text == "q" or ev.text == "Q": break
      elif ev.text == "j": top = min(max(0, rawLines.len - pageSize), top + 1)
      elif ev.text == "k": top = max(0, top - 1)
      elif ev.text == " ": top = min(max(0, rawLines.len - pageSize), top + pageSize)
      elif ev.text == "b": top = max(0, top - pageSize)
      elif ev.text == "g": top = 0
      elif ev.text == "G": top = max(0, rawLines.len - pageSize)
    of kkDown, kkEnter:
      top = min(max(0, rawLines.len - pageSize), top + 1)
    of kkUp:
      top = max(0, top - 1)
    of kkPageDown:
      top = min(max(0, rawLines.len - pageSize), top + pageSize)
    of kkPageUp:
      top = max(0, top - pageSize)
    of kkHome:
      top = 0
    of kkEnd:
      top = max(0, rawLines.len - pageSize)
    of kkEsc, kkCtrlC, kkCtrlD, kkEof:
      break
    else:
      discard

  stdout.write("\x1b[2J\x1b[H")
  stdout.flushFile()
""",
r"""# ---- search inside the pager: vim style  /text <Enter>, ?text <Enter>, n, N ----
# The lines hold ANSI colour codes, so the search runs on the plain text and the hits are
# mapped back onto the coloured line. Smartcase like vim: an upper-case letter in the
# pattern makes the search case sensitive (ASCII letters only, other bytes compare as is).
const
  PgHitOn = "\x1b[7m"        # every hit: reverse video (keeps the colours of the line)
  PgHitOff = "\x1b[27m"
  PgCurOn = "\x1b[7;4m"      # hits on the current match line: reverse + underline
  PgCurOff = "\x1b[27;24m"

# `s` without its ANSI CSI sequences (ESC [ ... final byte).
proc pgStripAnsi(s: string): string =
  var i = 0
  while i < s.len:
    if s[i] == '\x1b' and i + 1 < s.len and s[i + 1] == '[':
      i += 2
      while i < s.len and s[i] notin {'@' .. '~'}: inc i
      inc i
    else:
      result.add(s[i])
      inc i

# Non-overlapping hits of the non-empty `pat` in `hay` as [from, to) byte ranges.
proc pgFindHits(hay, pat: string): seq[(int, int)] =
  var start = 0
  while start + pat.len <= hay.len:
    let p = hay.find(pat, start)
    if p < 0: break
    result.add((p, p + pat.len))
    start = p + pat.len

# `raw` (with colour codes) with the ranges `hits` (byte offsets in the PLAIN text) wrapped
# in `on` / `off`. A colour code inside a hit would end the highlight, so `on` is repeated.
proc pgHighlight(raw: string, hits: seq[(int, int)], on, off: string): string =
  if hits.len == 0: return raw
  var i = 0            # byte in raw
  var p = 0            # byte in the plain text
  var h = 0            # next hit
  var inHit = false
  while i < raw.len:
    if raw[i] == '\x1b' and i + 1 < raw.len and raw[i + 1] == '[':
      let st = i
      i += 2
      while i < raw.len and raw[i] notin {'@' .. '~'}: inc i
      inc i
      result.add(raw[st ..< min(i, raw.len)])
      if inHit: result.add(on)
      continue
    if not inHit and h < hits.len and p == hits[h][0]:
      result.add(on)
      inHit = true
    result.add(raw[i])
    inc i
    inc p
    if inHit and p == hits[h][1]:
      result.add(off)
      inHit = false
      inc h
  if inHit: result.add(off)

# The numbers of the lines that hold the pattern, ascending.
proc pgCollectHits(plain, plainLow: seq[string], pat: string, matchCase: bool): seq[int] =
  let needle = if matchCase: pat else: pat.toLowerAscii()
  for i in 0 ..< plain.len:
    let hay = if matchCase: plain[i] else: plainLow[i]
    if hay.find(needle) >= 0: result.add(i)

# First hit line after (forward) or before `cur`; wraps around like vim ('wrapscan').
proc pgNextHit(hits: seq[int], cur: int, forward: bool): tuple[line: int, wrapped: bool] =
  if hits.len == 0: return (-1, false)
  if forward:
    for h in hits:
      if h > cur: return (h, false)
    return (hits[0], true)
  for i in countdown(hits.high, 0):
    if hits[i] < cur: return (hits[i], false)
  return (hits[^1], true)

proc pgIndexOf(xs: seq[int], x: int): int =
  result = -1
  for i, v in xs:
    if v == x: return i

proc pgDropLastChar(s: var string) =
  var n = s.len
  if n == 0: return
  dec n
  while n > 0 and (ord(s[n]) and 0xC0) == 0x80: dec n
  s.setLen(n)

proc pgDropFirstChar(s: string): string =
  var i = 1
  while i < s.len and (ord(s[i]) and 0xC0) == 0x80: inc i
  result = s[min(i, s.len) .. ^1]

# Moves `cur` to the next hit line and scrolls only when that line is not on the screen.
# If the user scrolled away from `cur`, the search starts from the top of the screen.
proc pgJump(hitLines: seq[int], forward: bool, cur, top: var int,
            pageSize, maxTop: int, msg: var string) =
  if cur < top or cur >= top + pageSize:
    cur = if forward: top - 1 else: top
  let (line, wrapped) = pgNextHit(hitLines, cur, forward)
  if line < 0:
    msg = "Pattern not found"
    return
  cur = line
  if line < top or line >= top + pageSize:
    top = min(maxTop, max(0, line - 2))
  if wrapped:
    msg = if forward: "search hit BOTTOM, continuing at TOP"
          else: "search hit TOP, continuing at BOTTOM"

# Reads a pattern on the footer row after `prefix` ('/' or '?'). Enter accepts (an empty
# input keeps the previous pattern), Esc / Ctrl+C / Backspace on an empty input cancel.
proc pgReadPattern(prefix: string, pat: var string, termCols: int): bool =
  var buf = ""
  while true:
    var tail = buf
    while tail.len > 0 and displayCols(prefix & tail) > termCols - 1:
      tail = pgDropFirstChar(tail)
    stdout.write("\r\x1b[2K" & prefix & tail)
    stdout.flushFile()
    let ev = readKeyEvent()
    case ev.kind
    of kkChar:
      buf.add(ev.text)
    of kkBackspace:
      if buf.len == 0: return false
      pgDropLastChar(buf)
    of kkCtrlU:
      buf = ""
    of kkEnter:
      if buf.len > 0: pat = buf
      return pat.len > 0
    of kkEsc, kkCtrlC, kkCtrlD, kkEof:
      return false
    else:
      discard

proc displayWithPager(title, content: string) =
  if not stdout.isatty():
    echo content
    return

  let (termCols, termRows) = terminalSize()
  let pageSize = max(5, termRows - 2)
  let rawLines = content.splitLines()
  let maxTop = max(0, rawLines.len - pageSize)
  var top = 0

  # search state (see the search helpers above)
  var plain, plainLow: seq[string]
  for l in rawLines:
    let p = pgStripAnsi(l)
    plain.add(p)
    plainLow.add(p.toLowerAscii())
  var pat = ""             # the last pattern, "" = no search
  var fwd = true           # direction of the last search ('/' forward, '?' backward)
  var matchCase = false    # smartcase
  var hitLines: seq[int]   # lines that hold a hit
  var cur = 0              # the current match line (or the line a search starts from)
  var msg = ""             # status text for the footer, cleared by the next key

  enableRawMode()
  defer: disableRawMode()

  while true:
    stdout.write("\x1b[2J\x1b[H")
    let bot = min(top + pageSize, rawLines.len)
    let needle = if matchCase: pat else: pat.toLowerAscii()
    for r in top ..< bot:
      if pat.len > 0:
        let hay = if matchCase: plain[r] else: plainLow[r]
        let hits = pgFindHits(hay, needle)
        if r == cur:
          stdout.write(pgHighlight(rawLines[r], hits, PgCurOn, PgCurOff) & "\r\n")
        else:
          stdout.write(pgHighlight(rawLines[r], hits, PgHitOn, PgHitOff) & "\r\n")
      else:
        stdout.write(rawLines[r] & "\r\n")

    let pct = int((float(bot) / float(max(1, rawLines.len))) * 100.0)
    var mid: string
    if msg.len > 0:
      mid = msg
    elif pat.len > 0:
      let k = pgIndexOf(hitLines, cur)
      let pos = if k >= 0: $(k + 1) & "/" & $(hitLines.len) else: $(hitLines.len) & " lines"
      mid = (if fwd: "/" else: "?") & pat & " " & pos & " | n/N next/prev, Esc clears, q exit"
    else:
      mid = "Up/Down/j/k, Space/b, / search, q to exit"
    let footerText = " [" & title & " | Lines " & $(top + 1) & "-" & $bot &
                     " of " & $rawLines.len & " (" & $pct & "%) | " & mid & "] "
    stdout.write(CBold & CBgGray & CWhite & clipToDisplayCols(footerText, termCols - 1) & CReset)
    stdout.flushFile()

    let ev = readKeyEvent()
    msg = ""
    case ev.kind
    of kkChar:
      if ev.text == "q" or ev.text == "Q": break
      elif ev.text == "j": top = min(maxTop, top + 1)
      elif ev.text == "k": top = max(0, top - 1)
      elif ev.text == " ": top = min(maxTop, top + pageSize)
      elif ev.text == "b": top = max(0, top - pageSize)
      elif ev.text == "g": top = 0
      elif ev.text == "G": top = maxTop
      elif ev.text == "/" or ev.text == "?":
        var newPat = pat
        if pgReadPattern(ev.text, newPat, termCols):
          pat = newPat
          fwd = ev.text == "/"
          matchCase = pat != pat.toLowerAscii()
          hitLines = pgCollectHits(plain, plainLow, pat, matchCase)
          pgJump(hitLines, fwd, cur, top, pageSize, maxTop, msg)
          if hitLines.len == 0: msg = "Pattern not found: " & pat
      elif ev.text == "n" or ev.text == "N":
        if pat.len == 0:
          msg = "No previous search pattern"
        else:
          pgJump(hitLines, (if ev.text == "n": fwd else: not fwd), cur, top, pageSize, maxTop, msg)
          if hitLines.len == 0: msg = "Pattern not found: " & pat
    of kkDown, kkEnter:
      top = min(maxTop, top + 1)
    of kkUp:
      top = max(0, top - 1)
    of kkPageDown:
      top = min(maxTop, top + pageSize)
    of kkPageUp:
      top = max(0, top - pageSize)
    of kkHome:
      top = 0
    of kkEnd:
      top = maxTop
    of kkEsc:
      if pat.len > 0:
        pat = ""
        hitLines.setLen(0)
      else:
        break
    of kkCtrlC, kkCtrlD, kkEof:
      break
    else:
      discard

  stdout.write("\x1b[2J\x1b[H")
  stdout.flushFile()
""")

p.edit("src/22_pager_manual.nim", "manual section 1: describe the search keys",
r"""  the REPL (12), limits (13). Press q to leave.
""",
r"""  the REPL (12), limits (13). Press q to leave. Search like vim: /text
  Enter (? searches backwards), then n / N for the next / previous match;
  Esc clears the highlight.
""")

p.edit("src/22_pager_manual.nim", "manual section 12: :full_help line",
r"""  :full_help        this manual
""",
r"""  :full_help        this manual (pager keys: j k Space b g G / ? n N q)
""")

p.edit("ARCHITECTURE.md", "section 13: pager search note",
r"""  this since mod-10 (check 6): lines <= 78 columns (TRIPLEQ expanded), headings `## N. TITLE` numbered 1..N, one `@@KEYWORDS@@` and one `@@BUILTINS@@` line, closed code fences.
""",
r"""  this since mod-10 (check 6): lines <= 78 columns (TRIPLEQ expanded), headings `## N. TITLE` numbered 1..N, one `@@KEYWORDS@@` and one `@@BUILTINS@@` line, closed code fences.
  Pager search (rev 70, `displayWithPager`, 22): `/text` Enter searches forward, `?text` backward, `n` / `N` repeat in the same / the opposite
  direction (wraps around), Esc clears the highlight (a second Esc leaves), smartcase. The search runs on the ANSI-stripped text (`pgStripAnsi`),
  the hits are mapped back onto the coloured line (`pgHighlight`); search units are lines. A new key binding goes into `ManualSource` (sections 1, 12).
""")

p.run()
