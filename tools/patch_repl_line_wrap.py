#!/usr/bin/env python3
"""
Patch: repl-line-wrap
Fixes REPL visual line pushing/duplication when ghost hints or typed lines exceed terminal width:
  1. Clips ghost suggestions to the remaining columns on the cursor's current physical row so a ghost
     hint never triggers a terminal soft-wrap.
  2. Tracks physical wrapped rows (and cursor row/col across soft-wraps, including VT100 xenl delayed-wrap
     boundary resolution) in both the single-line editor (src/20_line_editor.nim) and the 2D block editor
     (src/23_block_editor.nim).

Run from the repository root:
    python3 tools/patch_repl_line_wrap.py --dry-run
    python3 tools/patch_repl_line_wrap.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("repl-line-wrap",
          title="Track physical wrapped rows for typed input and clip ghost hints to current row width in REPL",
          requires=[])

# base commit seen by the author: 6157ca8 (branch dev-htmlparser)

p.edit("src/18_terminal_raw.nim", "add termColsCount, wrappedCursorPos, and clipToDisplayCols helpers",
"""      result += 2
    else:
      result += 1

when defined(posix):
""",
"""      result += 2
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
""")

p.edit("src/20_line_editor.nim", "track physical wrapped rows and clip ghost hint in renderEditorLine",
"""proc renderEditorLine(promptVis, promptStyled, buf: string, cursor: int,
                      ghost: string, menuItems: seq[string], menuIdx: int,
                      searchMode: bool, searchQuery: string, searchMatch: string,
                      tc: TypeChecker, prevMenuLines: var int) =
  stdout.write("\\r\\x1b[2K")
  let highlighted = highlightNashLine(buf, tc)
  stdout.write(promptStyled & highlighted)
  if cursor == buf.len and ghost.len > 0 and not searchMode and menuItems.len == 0:
    stdout.write(CFgGray & ghost & CReset)

  var extraBelow = 0
  if searchMode:
    stdout.write("\\r\\n\\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    inc extraBelow
  elif menuItems.len > 0:
    let mLines = formatCompletionMenu(menuItems, menuIdx, 1)
    for ml in mLines:
      stdout.write("\\r\\n\\x1b[2K" & ml)
      inc extraBelow

  if prevMenuLines > extraBelow:
    let diff = prevMenuLines - extraBelow
    for _ in 1 .. diff:
      stdout.write("\\r\\n\\x1b[2K")
    stdout.write("\\x1b[" & $diff & "A")

  if extraBelow > 0:
    stdout.write("\\x1b[" & $extraBelow & "A")

  prevMenuLines = extraBelow
  let targetCol = displayCols(promptVis) + displayCols(buf, cursor)
  stdout.write("\\r")
  if targetCol > 0:
    stdout.write("\\x1b[" & $targetCol & "C")
  stdout.flushFile()

proc clearMenuBelow(prevMenuLines: var int) =
  if prevMenuLines <= 0: return
  for _ in 1 .. prevMenuLines:
    stdout.write("\\r\\n\\x1b[2K")
  stdout.write("\\x1b[" & $prevMenuLines & "A\\r")
  prevMenuLines = 0
proc readInteractiveLine(ed: LineEditor, promptVis, promptStyled: string,
                         initialIndent: string, tc: TypeChecker,
                         outLine: var string): ReadOutcome =
  if not stdin.isatty():
    if stdin.readLine(outLine): return roSubmit
    return roEof

  enableRawMode()
  defer: disableRawMode()

  var buf = initialIndent
  var cursor = buf.len
  var histIdx = ed.history.len
  var savedCurrent = ""
  var prevMenuLines = 0

  var menuItems: seq[string] = @[]
  var menuIdx = -1
  var menuReplaceStart = 0
  var menuOriginalWord = ""

  var searchMode = false
  var searchQuery = ""
  var searchHistIdx = ed.history.len - 1

  while true:
    let ghost = if cursor == buf.len and menuItems.len == 0: ed.findGhostSuggestion(buf, tc) else: ""
    let searchMatch = if searchMode and searchHistIdx >= 0 and searchHistIdx < ed.history.len: ed.history[searchHistIdx] else: ""
    renderEditorLine(promptVis, promptStyled, buf, cursor, ghost, menuItems, menuIdx,
                     searchMode, searchQuery, searchMatch, tc, prevMenuLines)""",
"""var lastLineEditorCursorRow = 0
var lastLineEditorTotalRows = 1

proc renderEditorLine(promptVis, promptStyled, buf: string, cursor: int,
                      ghost: string, menuItems: seq[string], menuIdx: int,
                      searchMode: bool, searchQuery: string, searchMatch: string,
                      tc: TypeChecker, prevMenuLines: var int) =
  let termCols = termColsCount()
  let promptCols = displayCols(promptVis)
  if lastLineEditorCursorRow > 0:
    stdout.write("\\x1b[" & $lastLineEditorCursorRow & "A")
  stdout.write("\\r\\x1b[J")

  let highlighted = highlightNashLine(buf, tc)
  stdout.write(promptStyled & highlighted)

  let (eolRow, eolCol) = wrappedCursorPos(promptCols, buf, buf.len, termCols)
  if eolCol == 0 and eolRow > 0 and (promptCols + displayCols(buf)) > 0:
    # NOTE(design): Resolve VT100 xenl delayed-wrap state at exact right margin so row math matches terminal cursor.
    stdout.write(" \\r\\x1b[2K")

  if cursor == buf.len and ghost.len > 0 and not searchMode and menuItems.len == 0:
    let availGhostCols = max(0, termCols - 1 - eolCol)
    let clippedGhost = clipToDisplayCols(ghost, availGhostCols)
    if clippedGhost.len > 0:
      stdout.write(CFgGray & clippedGhost & CReset)

  let inputRows = eolRow + 1
  var extraBelow = 0
  if searchMode:
    stdout.write("\\r\\n\\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    let prefixRaw = "(reverse-i-search) `" & searchQuery & "`: "
    let statusRaw = if searchMatch.len > 0: "found" else: "no match"
    if displayCols(prefixRaw) + displayCols(statusRaw) <= max(1, termCols - 1):
      stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    else:
      let maxQ = max(0, termCols - 1 - 24 - displayCols(statusRaw))
      let qClip = clipToDisplayCols(searchQuery, maxQ)
      stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & qClip & CReset & "`: " & status)
    inc extraBelow
  elif menuItems.len > 0:
    let mLines = formatCompletionMenu(menuItems, menuIdx, inputRows)
    for ml in mLines:
      stdout.write("\\r\\n\\x1b[2K" & ml)
      inc extraBelow

  let totalDrawnRows = inputRows + extraBelow
  if lastLineEditorTotalRows > totalDrawnRows:
    let diff = lastLineEditorTotalRows - totalDrawnRows
    for _ in 1 .. diff:
      stdout.write("\\r\\n\\x1b[2K")
    stdout.write("\\x1b[" & $diff & "A")

  let (targetRow, targetCol) = wrappedCursorPos(promptCols, buf, cursor, termCols)
  let bottomRow = totalDrawnRows - 1
  let upCount = bottomRow - targetRow
  if upCount > 0:
    stdout.write("\\x1b[" & $upCount & "A")
  stdout.write("\\r")
  if targetCol > 0:
    stdout.write("\\x1b[" & $targetCol & "C")
  stdout.flushFile()

  prevMenuLines = extraBelow
  lastLineEditorCursorRow = targetRow
  lastLineEditorTotalRows = totalDrawnRows

proc clearMenuBelow(prevMenuLines: var int) =
  if lastLineEditorCursorRow > 0:
    stdout.write("\\x1b[" & $lastLineEditorCursorRow & "A")
  stdout.write("\\r\\x1b[J")
  prevMenuLines = 0
  lastLineEditorCursorRow = 0
  lastLineEditorTotalRows = 1

proc readInteractiveLine(ed: LineEditor, promptVis, promptStyled: string,
                         initialIndent: string, tc: TypeChecker,
                         outLine: var string): ReadOutcome =
  if not stdin.isatty():
    if stdin.readLine(outLine): return roSubmit
    return roEof

  enableRawMode()
  defer: disableRawMode()

  var buf = initialIndent
  var cursor = buf.len
  var histIdx = ed.history.len
  var savedCurrent = ""
  var prevMenuLines = 0
  lastLineEditorCursorRow = 0
  lastLineEditorTotalRows = 1

  var menuItems: seq[string] = @[]
  var menuIdx = -1
  var menuReplaceStart = 0
  var menuOriginalWord = ""

  var searchMode = false
  var searchQuery = ""
  var searchHistIdx = ed.history.len - 1

  while true:
    let ghost = if cursor == buf.len and menuItems.len == 0: ed.findGhostSuggestion(buf, tc) else: ""
    let searchMatch = if searchMode and searchHistIdx >= 0 and searchHistIdx < ed.history.len: ed.history[searchHistIdx] else: ""
    renderEditorLine(promptVis, promptStyled, buf, cursor, ghost, menuItems, menuIdx,
                     searchMode, searchQuery, searchMatch, tc, prevMenuLines)""")

p.edit("src/20_line_editor.nim", "restore clean physical line on Ctrl+C in readInteractiveLine",
"""    of kkCtrlC:
      clearMenuBelow(prevMenuLines)
      stdout.write("^C\\r\\n")
      stdout.flushFile()
      outLine = ""
      return roInterrupt""",
"""    of kkCtrlC:
      clearMenuBelow(prevMenuLines)
      stdout.write(promptStyled & highlightNashLine(buf, tc) & "^C\\r\\n")
      stdout.flushFile()
      outLine = ""
      return roInterrupt""")

p.edit("src/23_block_editor.nim", "track physical wrapped rows and clip ghost hint in redrawBlockEditor",
"""proc redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                       lines: seq[string], curRow, curCol: int,
                       ghost: string, searchMode: bool, searchQuery, searchMatch: string,
                       tc: TypeChecker, prevDrawnRows: var int, prevCursorRow: var int,
                       menuItems: seq[string] = @[], menuIdx = -1) =
  if prevCursorRow > 0:
    stdout.write("\\x1b[" & $prevCursorRow & "A")
  stdout.write("\\r")

  for r in 0 ..< lines.len:
    let pStyled = if r == 0: pStyledFirst else: pStyledCont
    stdout.write("\\x1b[2K" & pStyled & highlightNashLine(lines[r], tc))
    if r == lines.len - 1 and curRow == lines.len - 1 and curCol == lines[r].len and
       ghost.len > 0 and not searchMode and menuItems.len == 0:
      stdout.write(CFgGray & ghost & CReset)
    if r < lines.len - 1:
      stdout.write("\\r\\n")

  var extraRows = lines.len
  if searchMode:
    stdout.write("\\r\\n\\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    inc extraRows
  elif menuItems.len > 0:
    let mLines = formatCompletionMenu(menuItems, menuIdx, lines.len)
    for ml in mLines:
      stdout.write("\\r\\n\\x1b[2K" & ml)
      inc extraRows

  if prevDrawnRows > extraRows:
    let diff = prevDrawnRows - extraRows
    for _ in 1 .. diff:
      stdout.write("\\r\\n\\x1b[2K")
    stdout.write("\\x1b[" & $diff & "A")

  let bottomRow = extraRows - 1
  let upCount = bottomRow - curRow
  if upCount > 0:
    stdout.write("\\x1b[" & $upCount & "A")
  stdout.write("\\r")

  let pVis = if curRow == 0: pVisFirst else: pVisCont
  let targetCol = displayCols(pVis) + displayCols(lines[curRow], curCol)
  if targetCol > 0:
    stdout.write("\\x1b[" & $targetCol & "C")
  stdout.flushFile()

  prevDrawnRows = extraRows
  prevCursorRow = curRow""",
"""proc redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                       lines: seq[string], curRow, curCol: int,
                       ghost: string, searchMode: bool, searchQuery, searchMatch: string,
                       tc: TypeChecker, prevDrawnRows: var int, prevCursorRow: var int,
                       menuItems: seq[string] = @[], menuIdx = -1) =
  let termCols = termColsCount()
  if prevCursorRow > 0:
    stdout.write("\\x1b[" & $prevCursorRow & "A")
  stdout.write("\\r\\x1b[J")

  var physTotalRows = 0
  var targetPhysRow = 0
  var targetPhysCol = 0

  for r in 0 ..< lines.len:
    let pVis = if r == 0: pVisFirst else: pVisCont
    let pStyled = if r == 0: pStyledFirst else: pStyledCont
    let pCols = displayCols(pVis)
    stdout.write("\\x1b[2K" & pStyled & highlightNashLine(lines[r], tc))

    let (eolRow, eolCol) = wrappedCursorPos(pCols, lines[r], lines[r].len, termCols)
    if eolCol == 0 and eolRow > 0 and (pCols + displayCols(lines[r])) > 0:
      stdout.write(" \\r\\x1b[2K")

    if r == curRow:
      let (cRowOff, cCol) = wrappedCursorPos(pCols, lines[r], curCol, termCols)
      targetPhysRow = physTotalRows + cRowOff
      targetPhysCol = cCol

    if r == lines.len - 1 and curRow == lines.len - 1 and curCol == lines[r].len and
       ghost.len > 0 and not searchMode and menuItems.len == 0:
      let availGhostCols = max(0, termCols - 1 - eolCol)
      let clippedGhost = clipToDisplayCols(ghost, availGhostCols)
      if clippedGhost.len > 0:
        stdout.write(CFgGray & clippedGhost & CReset)

    physTotalRows += eolRow + 1
    if r < lines.len - 1:
      stdout.write("\\r\\n")

  var extraRows = physTotalRows
  if searchMode:
    stdout.write("\\r\\n\\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    let prefixRaw = "(reverse-i-search) `" & searchQuery & "`: "
    let statusRaw = if searchMatch.len > 0: "found" else: "no match"
    if displayCols(prefixRaw) + displayCols(statusRaw) <= max(1, termCols - 1):
      stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    else:
      let maxQ = max(0, termCols - 1 - 24 - displayCols(statusRaw))
      let qClip = clipToDisplayCols(searchQuery, maxQ)
      stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & qClip & CReset & "`: " & status)
    inc extraRows
  elif menuItems.len > 0:
    let mLines = formatCompletionMenu(menuItems, menuIdx, physTotalRows)
    for ml in mLines:
      stdout.write("\\r\\n\\x1b[2K" & ml)
      inc extraRows

  if prevDrawnRows > extraRows:
    let diff = prevDrawnRows - extraRows
    for _ in 1 .. diff:
      stdout.write("\\r\\n\\x1b[2K")
    stdout.write("\\x1b[" & $diff & "A")

  let bottomRow = extraRows - 1
  let upCount = bottomRow - targetPhysRow
  if upCount > 0:
    stdout.write("\\x1b[" & $upCount & "A")
  stdout.write("\\r")

  if targetPhysCol > 0:
    stdout.write("\\x1b[" & $targetPhysCol & "C")
  stdout.flushFile()

  prevDrawnRows = extraRows
  prevCursorRow = targetPhysRow""")

p.edit("src/23_block_editor.nim", "use physical wrapped row counts when exiting block editor",
"""  template finishBlockExit(marker: string) =
    let downToLast = blkLines.len - 1 - curRow
    if downToLast > 0: stdout.write("\\x1b[" & $downToLast & "B")
    let extraBelow = prevDrawnRows - blkLines.len
    if extraBelow > 0:
      for _ in 1 .. extraBelow:
        stdout.write("\\r\\n\\x1b[2K")
      stdout.write("\\x1b[" & $extraBelow & "A")
    stdout.write(marker & "\\r\\n")
    stdout.flushFile()""",
"""  template blockPhysicalRows(): int =
    let tcCols = termColsCount()
    var total = 0
    for i in 0 ..< blkLines.len:
      let pv = if i == 0: pVisFirst else: pVisCont
      let (er, _) = wrappedCursorPos(displayCols(pv), blkLines[i], blkLines[i].len, tcCols)
      total += er + 1
    total

  template finishBlockExit(marker: string) =
    let physRows = blockPhysicalRows()
    let downToLast = physRows - 1 - prevCursorRow
    if downToLast > 0: stdout.write("\\x1b[" & $downToLast & "B")
    let extraBelow = prevDrawnRows - physRows
    if extraBelow > 0:
      for _ in 1 .. extraBelow:
        stdout.write("\\r\\n\\x1b[2K")
      stdout.write("\\x1b[" & $extraBelow & "A")
    stdout.write(marker & "\\r\\n")
    stdout.flushFile()""")

p.edit("src/23_block_editor.nim", "use physical wrapped rows on trailing empty-line submit in block editor",
"""      if blkLines.len > 1 and curRow == blkLines.len - 1 and curLine.strip().len == 0 and depth <= 0 and not inTriple:
        stdout.write("\\x1b[2K")
        let extraBelow = prevDrawnRows - blkLines.len
        if extraBelow > 0:
          for _ in 1 .. extraBelow:
            stdout.write("\\r\\n\\x1b[2K")
          stdout.write("\\x1b[" & $extraBelow & "A")
        blkLines.setLen(blkLines.len - 1)
        stdout.write("\\r\\n"); stdout.flushFile()
        outBlock = blkLines.join("\\n")
        return roSubmit""",
"""      if blkLines.len > 1 and curRow == blkLines.len - 1 and curLine.strip().len == 0 and depth <= 0 and not inTriple:
        let physRows = blockPhysicalRows()
        stdout.write("\\r\\x1b[J")
        let extraBelow = prevDrawnRows - physRows
        if extraBelow > 0:
          for _ in 1 .. extraBelow:
            stdout.write("\\r\\n\\x1b[2K")
          stdout.write("\\x1b[" & $extraBelow & "A")
        blkLines.setLen(blkLines.len - 1)
        stdout.write("\\r\\n"); stdout.flushFile()
        outBlock = blkLines.join("\\n")
        return roSubmit""")

p.edit("ARCHITECTURE.md", "document REPL soft-wrap tracking and ghost clipping in section 13 and revision header",
"""**Revision 44** (2026-12-02). History: rev 1 = architecture + first collaboration rules;""",
"""**Revision 45** (2026-12-02). History: rev 1 = architecture + first collaboration rules;""")

p.edit("ARCHITECTURE.md", "add rev 45 history entry",
"""rev 44 = docs only: HTML 5 entity names without `;` and `:nth-child(an+b of S)` recorded as deliberately NOT implemented (15, 18.2, 18.6); no source change;
> Audience:""",
"""rev 44 = docs only: HTML 5 entity names without `;` and `:nth-child(an+b of S)` recorded as deliberately NOT implemented (15, 18.2, 18.6); no source change;
rev 45 = REPL line & block editors track physical wrapped rows across soft-wrapped input lines (with VT100 delayed-wrap resolution) and clip ghost hints to the remaining columns of the current row (18, 20, 23; section 13);
> Audience:""")

p.edit("ARCHITECTURE.md", "document wrapped row tracking and ghost clipping in section 13",
"""* Done: Tab shows the candidate list (menu rows are fitted to the terminal width/height, see the NOTE in 20).""",
"""* Done: Tab shows the candidate list (menu rows are fitted to the terminal width/height, see the NOTE in 20).
* Done: Long input lines and ghost hints in `renderEditorLine` (20) and `redrawBlockEditor` (23): ghost hints are clipped to the remaining columns on the cursor's current physical row (`clipToDisplayCols`, 18) so a ghost hint never triggers a terminal soft-wrap; typed text that exceeds `terminalSize()` soft-wraps naturally and both editors track physical wrapped rows and `(row, col)` cursor coordinates (`wrappedCursorPos`, 18, including VT100 `xenl` right-margin wrap resolution).""")

p.run()
