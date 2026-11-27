#!/usr/bin/env python3
"""
IPython-style interactive Tab completion menu below the REPL prompt with cycling highlight.
Run from the repository root:
    python3 tools/patch_tab_menu.py --dry-run
    python3 tools/patch_tab_menu.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("gemini-tab-menu",
          title="Show candidate grid below REPL prompt on Tab with cycling selection highlight",
          requires=[])

# base snapshot: Nash 2.3 sources from code.txt (with TcSnapshot contracts in 21_repl_engine.nim)

p.edit("src/20_line_editor.nim", "add formatCompletionMenu helper and render/clear menu in LineEditor",
r"""proc renderEditorLine(promptVis, promptStyled, buf: string, cursor: int,
                      ghost: string, menuItems: seq[string], menuIdx: int,
                      searchMode: bool, searchQuery: string, searchMatch: string,
                      tc: TypeChecker, prevMenuLines: var int) =
  stdout.write("\r\x1b[2K")
  let highlighted = highlightNashLine(buf, tc)
  stdout.write(promptStyled & highlighted)
  if cursor == buf.len and ghost.len > 0 and not searchMode:
    stdout.write(CFgGray & ghost & CReset)

  if searchMode:
    stdout.write("\r\n\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    stdout.write("\x1b[1A")

  let targetCol = displayCols(promptVis) + displayCols(buf, cursor)
  stdout.write("\r")
  if targetCol > 0:
    stdout.write("\x1b[" & $targetCol & "C")
  stdout.flushFile()

proc clearMenuBelow(prevMenuLines: var int) = discard""",
r"""# NOTE(design): Fits every menu row strictly inside terminal width/height so lines never auto-wrap and push the prompt.
proc formatCompletionMenu(items: seq[string], selectedIdx: int, reservedRows = 2): seq[string] =
  if items.len == 0: return @[]
  var termCols = 80
  var termRows = 24
  try:
    let (tw, th) = terminalSize()
    if tw > 0: termCols = tw
    if th > 0: termRows = th
  except CatchableError:
    discard
  let availCols = max(12, termCols - 1)
  let maxVisibleRows = clamp(termRows - reservedRows - 2, 1, 8)
  let gridCols = max(8, availCols - 2)

  var maxItemCols = 0
  for it in items:
    let w = displayCols(it)
    if w > maxItemCols: maxItemCols = w
  let cellWidth = min(gridCols, maxItemCols + 3)
  let numCols = max(1, gridCols div max(1, cellWidth))
  let totalRows = (items.len + numCols - 1) div numCols

  var winStart = 0
  var dataRows = totalRows
  let showPager = totalRows > maxVisibleRows
  if showPager:
    dataRows = max(1, maxVisibleRows - 1)
    if selectedIdx >= 0:
      let selRow = selectedIdx div numCols
      if selRow >= dataRows:
        winStart = min(totalRows - dataRows, selRow - dataRows + 1)

  let winEnd = min(totalRows, winStart + dataRows)
  for r in winStart ..< winEnd:
    var rowStr = "  "
    var usedCols = 2
    for c in 0 ..< numCols:
      let idx = r * numCols + c
      if idx >= items.len: break
      var label = items[idx]
      var lw = displayCols(label)
      let maxLabelW = max(1, availCols - usedCols - 2)
      if lw > maxLabelW:
        while label.len > 0 and displayCols(label) > max(0, maxLabelW - 1):
          label.setLen(prevUtf8Boundary(label, label.len))
        label.add("~")
        lw = displayCols(label)
      if idx == selectedIdx:
        rowStr.add("\x1b[7m" & CBold & CCyan & " " & label & " " & CReset)
      else:
        rowStr.add(" " & label & " ")
      usedCols += lw + 2
      if c < numCols - 1:
        let padExtra = max(0, cellWidth - (lw + 2))
        if usedCols + padExtra <= availCols:
          rowStr.add(" ".repeat(padExtra))
          usedCols += padExtra
    result.add(rowStr)

  if showPager:
    let shownLo = winStart * numCols + 1
    let shownHi = min(items.len, winEnd * numCols)
    let posInfo = if selectedIdx >= 0: $(selectedIdx + 1) & "/" & $items.len
                  else: $shownLo & "-" & $shownHi & " of " & $items.len
    var footerRaw = "  [" & posInfo & " candidates - Tab/Shift+Tab to cycle, Esc to cancel]"
    if displayCols(footerRaw) > availCols:
      footerRaw = "  [" & posInfo & "]"
      if displayCols(footerRaw) > availCols:
        footerRaw = footerRaw[0 ..< min(footerRaw.len, availCols)]
    result.add(CDim & footerRaw & CReset)

proc renderEditorLine(promptVis, promptStyled, buf: string, cursor: int,
                      ghost: string, menuItems: seq[string], menuIdx: int,
                      searchMode: bool, searchQuery: string, searchMatch: string,
                      tc: TypeChecker, prevMenuLines: var int) =
  stdout.write("\r\x1b[2K")
  let highlighted = highlightNashLine(buf, tc)
  stdout.write(promptStyled & highlighted)
  if cursor == buf.len and ghost.len > 0 and not searchMode and menuItems.len == 0:
    stdout.write(CFgGray & ghost & CReset)

  var extraBelow = 0
  if searchMode:
    stdout.write("\r\n\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    inc extraBelow
  elif menuItems.len > 0:
    let mLines = formatCompletionMenu(menuItems, menuIdx, 1)
    for ml in mLines:
      stdout.write("\r\n\x1b[2K" & ml)
      inc extraBelow

  if prevMenuLines > extraBelow:
    let diff = prevMenuLines - extraBelow
    for _ in 1 .. diff:
      stdout.write("\r\n\x1b[2K")
    stdout.write("\x1b[" & $diff & "A")

  if extraBelow > 0:
    stdout.write("\x1b[" & $extraBelow & "A")

  prevMenuLines = extraBelow
  let targetCol = displayCols(promptVis) + displayCols(buf, cursor)
  stdout.write("\r")
  if targetCol > 0:
    stdout.write("\x1b[" & $targetCol & "C")
  stdout.flushFile()

proc clearMenuBelow(prevMenuLines: var int) =
  if prevMenuLines <= 0: return
  for _ in 1 .. prevMenuLines:
    stdout.write("\r\n\x1b[2K")
  stdout.write("\x1b[" & $prevMenuLines & "A\r")
  prevMenuLines = 0""")

p.edit("src/20_line_editor.nim", "let Esc revert inline candidate and close completion menu in LineEditor",
r"""    # Reset tab menu on non-tab keys
    if ev.kind notin {kkTab, kkShiftTab}:
      menuItems.setLen(0)
      menuIdx = -1""",
r"""    # Esc while completion menu is open restores original prefix and closes menu
    if ev.kind == kkEsc and menuItems.len > 0:
      if menuIdx >= 0:
        buf = buf[0 ..< menuReplaceStart] & menuOriginalWord & buf[cursor .. ^1]
        cursor = menuReplaceStart + menuOriginalWord.len
      menuItems.setLen(0)
      menuIdx = -1
      clearMenuBelow(prevMenuLines)
      continue

    # Reset tab menu on non-tab keys
    if ev.kind notin {kkTab, kkShiftTab}:
      menuItems.setLen(0)
      menuIdx = -1""")

p.edit("src/23_block_editor.nim", "add menuItems and menuIdx defaulted parameters to redrawBlockEditor",
r"""proc redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                       lines: seq[string], curRow, curCol: int,
                       ghost: string, searchMode: bool, searchQuery, searchMatch: string,
                       tc: TypeChecker, prevDrawnRows: var int, prevCursorRow: var int) =
  if prevCursorRow > 0:
    stdout.write("\x1b[" & $prevCursorRow & "A")
  stdout.write("\r")

  for r in 0 ..< lines.len:
    let pStyled = if r == 0: pStyledFirst else: pStyledCont
    stdout.write("\x1b[2K" & pStyled & highlightNashLine(lines[r], tc))
    if r == lines.len - 1 and curRow == lines.len - 1 and curCol == lines[r].len and ghost.len > 0 and not searchMode:
      stdout.write(CFgGray & ghost & CReset)
    if r < lines.len - 1:
      stdout.write("\r\n")

  var extraRows = lines.len
  if searchMode:
    stdout.write("\r\n\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    inc extraRows

  if prevDrawnRows > extraRows:
    let diff = prevDrawnRows - extraRows
    for _ in 1 .. diff:
      stdout.write("\r\n\x1b[2K")
    stdout.write("\x1b[" & $diff & "A")

  let bottomRow = if searchMode: lines.len else: lines.len - 1
  let upCount = bottomRow - curRow""",
r"""proc redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                       lines: seq[string], curRow, curCol: int,
                       ghost: string, searchMode: bool, searchQuery, searchMatch: string,
                       tc: TypeChecker, prevDrawnRows: var int, prevCursorRow: var int,
                       menuItems: seq[string] = @[], menuIdx = -1) =
  if prevCursorRow > 0:
    stdout.write("\x1b[" & $prevCursorRow & "A")
  stdout.write("\r")

  for r in 0 ..< lines.len:
    let pStyled = if r == 0: pStyledFirst else: pStyledCont
    stdout.write("\x1b[2K" & pStyled & highlightNashLine(lines[r], tc))
    if r == lines.len - 1 and curRow == lines.len - 1 and curCol == lines[r].len and
       ghost.len > 0 and not searchMode and menuItems.len == 0:
      stdout.write(CFgGray & ghost & CReset)
    if r < lines.len - 1:
      stdout.write("\r\n")

  var extraRows = lines.len
  if searchMode:
    stdout.write("\r\n\x1b[2K")
    let status = if searchMatch.len > 0: CGreen & "found" & CReset else: CRed & "no match" & CReset
    stdout.write(CBold & CMagenta & "(reverse-i-search)" & CReset & " `" & CYellow & searchQuery & CReset & "`: " & status)
    inc extraRows
  elif menuItems.len > 0:
    let mLines = formatCompletionMenu(menuItems, menuIdx, lines.len)
    for ml in mLines:
      stdout.write("\r\n\x1b[2K" & ml)
      inc extraRows

  if prevDrawnRows > extraRows:
    let diff = prevDrawnRows - extraRows
    for _ in 1 .. diff:
      stdout.write("\r\n\x1b[2K")
    stdout.write("\x1b[" & $diff & "A")

  let bottomRow = extraRows - 1
  let upCount = bottomRow - curRow""")

p.edit("src/23_block_editor.nim", "pass menu state to redrawBlockEditor and add helper to clear menu rows on exit",
r"""  var menuMatches: seq[string] = @[]
  var menuIdx = -1
  var menuReplaceStart = 0

  var searchMode = false
  var searchQuery = ""
  var searchHistIdx = ed.history.len - 1

  while true:
    let ghost = if curRow == blkLines.len - 1 and curCol == blkLines[^1].len and menuMatches.len == 0:
                  ed.findGhostSuggestion(blkLines.join("\n"), tc)
                else: ""
    let searchMatch = if searchMode and searchHistIdx >= 0 and searchHistIdx < ed.history.len: ed.history[searchHistIdx] else: ""

    redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont,
                      blkLines, curRow, curCol, ghost, searchMode, searchQuery, searchMatch,
                      tc, prevDrawnRows, prevCursorRow)""",
r"""  var menuMatches: seq[string] = @[]
  var menuIdx = -1
  var menuReplaceStart = 0
  var menuOrigWord = ""

  template finishBlockExit(marker: string) =
    let downToLast = blkLines.len - 1 - curRow
    if downToLast > 0: stdout.write("\x1b[" & $downToLast & "B")
    let extraBelow = prevDrawnRows - blkLines.len
    if extraBelow > 0:
      for _ in 1 .. extraBelow:
        stdout.write("\r\n\x1b[2K")
      stdout.write("\x1b[" & $extraBelow & "A")
    stdout.write(marker & "\r\n")
    stdout.flushFile()

  var searchMode = false
  var searchQuery = ""
  var searchHistIdx = ed.history.len - 1

  while true:
    let ghost = if curRow == blkLines.len - 1 and curCol == blkLines[^1].len and menuMatches.len == 0:
                  ed.findGhostSuggestion(blkLines.join("\n"), tc)
                else: ""
    let searchMatch = if searchMode and searchHistIdx >= 0 and searchHistIdx < ed.history.len: ed.history[searchHistIdx] else: ""

    redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont,
                      blkLines, curRow, curCol, ghost, searchMode, searchQuery, searchMatch,
                      tc, prevDrawnRows, prevCursorRow, menuMatches, menuIdx)""")

p.edit("src/23_block_editor.nim", "handle Esc revert and clear extra rows on exit in readInteractiveBlock",
r"""      of kkEnter:
        searchMode = false
        let down = blkLines.len - 1 - curRow
        if down > 0: stdout.write("\x1b[" & $down & "B")
        stdout.write("\r\n")
        stdout.flushFile()
        outBlock = blkLines.join("\n")
        return roSubmit
      else:
        searchMode = false
        searchQuery = ""

    if ev.kind notin {kkTab, kkShiftTab}:
      menuMatches.setLen(0)
      menuIdx = -1

    case ev.kind
    of kkEof:
      stdout.write("\r\n"); stdout.flushFile()
      return roEof

    of kkCtrlD:
      let curLine = blkLines[curRow]
      if blkLines.len == 1 and curLine.len == 0:
        stdout.write("\r\n"); stdout.flushFile()
        return roEof
      elif curCol < curLine.len:
        let nxt = nextUtf8Boundary(curLine, curCol)
        blkLines[curRow].delete(curCol ..< nxt)

    of kkCtrlC:
      let down = blkLines.len - 1 - curRow
      if down > 0: stdout.write("\x1b[" & $down & "B")
      stdout.write("^C\r\n"); stdout.flushFile()
      outBlock = ""
      return roInterrupt""",
r"""      of kkEnter:
        searchMode = false
        finishBlockExit("")
        outBlock = blkLines.join("\n")
        return roSubmit
      else:
        searchMode = false
        searchQuery = ""

    if ev.kind == kkEsc and menuMatches.len > 0:
      if menuIdx >= 0:
        let curLine = blkLines[curRow]
        blkLines[curRow] = curLine[0 ..< menuReplaceStart] & menuOrigWord & curLine[curCol .. ^1]
        curCol = menuReplaceStart + menuOrigWord.len
      menuMatches.setLen(0)
      menuIdx = -1
      continue

    if ev.kind notin {kkTab, kkShiftTab}:
      menuMatches.setLen(0)
      menuIdx = -1

    case ev.kind
    of kkEof:
      finishBlockExit("")
      return roEof

    of kkCtrlD:
      let curLine = blkLines[curRow]
      if blkLines.len == 1 and curLine.len == 0:
        finishBlockExit("")
        return roEof
      elif curCol < curLine.len:
        let nxt = nextUtf8Boundary(curLine, curCol)
        blkLines[curRow].delete(curCol ..< nxt)

    of kkCtrlC:
      finishBlockExit("^C")
      outBlock = ""
      return roInterrupt""")

p.edit("src/23_block_editor.nim", "save menuOrigWord on Tab and clean menu rows on Enter/Alt+Enter submit",
r"""          let lcp = longestCommonPrefix(matches)
          let origWord = curLine[repStart ..< curCol]
          menuMatches = matches
          menuReplaceStart = repStart
          if lcp.len > origWord.len:
            blkLines[curRow] = curLine[0 ..< repStart] & lcp & curLine[curCol .. ^1]
            curCol = repStart + lcp.len
            menuIdx = -1
          else:
            menuIdx = if ev.kind == kkTab: 0 else: matches.len - 1
            let chosen = menuMatches[menuIdx]
            blkLines[curRow] = curLine[0 ..< menuReplaceStart] & chosen & curLine[curCol .. ^1]
            curCol = menuReplaceStart + chosen.len
      else:
        if ev.kind == kkTab:
          menuIdx = (menuIdx + 1) mod menuMatches.len
        else:
          menuIdx = (menuIdx - 1 + menuMatches.len) mod menuMatches.len
        let chosen = menuMatches[menuIdx]
        blkLines[curRow] = curLine[0 ..< menuReplaceStart] & chosen & curLine[curCol .. ^1]
        curCol = menuReplaceStart + chosen.len

    of kkEnter:
      let curLine = blkLines[curRow]
      let fullBlock = blkLines.join("\n")
      let (depth, inTriple) = scanOpen(fullBlock)
      let lastCode = stripComment(curLine)

      if blkLines.len == 1 and (curLine.strip().startsWith("!") or curLine.strip().startsWith("!?") or
                                curLine.strip().startsWith(":") or curLine.strip().startsWith("%") or
                                curLine.strip().startsWith("?")):
        let down = blkLines.len - 1 - curRow
        if down > 0: stdout.write("\x1b[" & $down & "B")
        stdout.write("\r\n"); stdout.flushFile()
        outBlock = curLine
        return roSubmit

      if blkLines.len == 1 and not opensBlock(lastCode) and depth <= 0 and not inTriple and curRow == 0:
        let down = blkLines.len - 1 - curRow
        if down > 0: stdout.write("\x1b[" & $down & "B")
        stdout.write("\r\n"); stdout.flushFile()
        outBlock = curLine
        return roSubmit

      if blkLines.len > 1 and curRow == blkLines.len - 1 and curLine.strip().len == 0 and depth <= 0 and not inTriple:
        blkLines.setLen(blkLines.len - 1)
        stdout.write("\r\n"); stdout.flushFile()
        outBlock = blkLines.join("\n")
        return roSubmit""",
r"""          let lcp = longestCommonPrefix(matches)
          let origWord = curLine[repStart ..< curCol]
          menuOrigWord = origWord
          menuMatches = matches
          menuReplaceStart = repStart
          if lcp.len > origWord.len:
            blkLines[curRow] = curLine[0 ..< repStart] & lcp & curLine[curCol .. ^1]
            curCol = repStart + lcp.len
            menuIdx = -1
          else:
            menuIdx = if ev.kind == kkTab: 0 else: matches.len - 1
            let chosen = menuMatches[menuIdx]
            blkLines[curRow] = curLine[0 ..< menuReplaceStart] & chosen & curLine[curCol .. ^1]
            curCol = menuReplaceStart + chosen.len
      else:
        if ev.kind == kkTab:
          menuIdx = (menuIdx + 1) mod menuMatches.len
        else:
          menuIdx = (menuIdx - 1 + menuMatches.len) mod menuMatches.len
        let chosen = menuMatches[menuIdx]
        blkLines[curRow] = curLine[0 ..< menuReplaceStart] & chosen & curLine[curCol .. ^1]
        curCol = menuReplaceStart + chosen.len

    of kkEnter:
      let curLine = blkLines[curRow]
      let fullBlock = blkLines.join("\n")
      let (depth, inTriple) = scanOpen(fullBlock)
      let lastCode = stripComment(curLine)

      if blkLines.len == 1 and (curLine.strip().startsWith("!") or curLine.strip().startsWith("!?") or
                                curLine.strip().startsWith(":") or curLine.strip().startsWith("%") or
                                curLine.strip().startsWith("?")):
        finishBlockExit("")
        outBlock = curLine
        return roSubmit

      if blkLines.len == 1 and not opensBlock(lastCode) and depth <= 0 and not inTriple and curRow == 0:
        finishBlockExit("")
        outBlock = curLine
        return roSubmit

      if blkLines.len > 1 and curRow == blkLines.len - 1 and curLine.strip().len == 0 and depth <= 0 and not inTriple:
        stdout.write("\x1b[2K")
        let extraBelow = prevDrawnRows - blkLines.len
        if extraBelow > 0:
          for _ in 1 .. extraBelow:
            stdout.write("\r\n\x1b[2K")
          stdout.write("\x1b[" & $extraBelow & "A")
        blkLines.setLen(blkLines.len - 1)
        stdout.write("\r\n"); stdout.flushFile()
        outBlock = blkLines.join("\n")
        return roSubmit""")

p.edit("src/23_block_editor.nim", "clean menu rows on Alt+Enter submit",
r"""    of kkAltEnter:
      let down = blkLines.len - 1 - curRow
      if down > 0: stdout.write("\x1b[" & $down & "B")
      stdout.write("\r\n"); stdout.flushFile()
      outBlock = blkLines.join("\n")
      return roSubmit""",
r"""    of kkAltEnter:
      finishBlockExit("")
      outBlock = blkLines.join("\n")
      return roSubmit""")

p.edit("interfaces.txt", "update 20_line_editor.nim proc signatures",
r"""------------- src/20_line_editor.nim ------------
type
  ReadOutcome = enum
    roSubmit, roSubmitBlock, roInterrupt, roEof
proc loadHistory(ed: LineEditor) =
proc addHistory(ed: LineEditor, entry: string) =
proc findGhostSuggestion(ed: LineEditor, buf: string, tc: TypeChecker): string =
proc renderEditorLine(promptVis, promptStyled, buf: string, cursor: int,
                      ghost: string, menuItems: seq[string], menuIdx: int,
                      searchMode: bool, searchQuery: string, searchMatch: string,
                      tc: TypeChecker, prevMenuLines: var int) =""",
r"""------------- src/20_line_editor.nim ------------
type
  ReadOutcome = enum
    roSubmit, roSubmitBlock, roInterrupt, roEof
proc loadHistory(ed: LineEditor) =
proc addHistory(ed: LineEditor, entry: string) =
proc findGhostSuggestion(ed: LineEditor, buf: string, tc: TypeChecker): string =
proc formatCompletionMenu(items: seq[string], selectedIdx: int, reservedRows = 2): seq[string] =
proc renderEditorLine(promptVis, promptStyled, buf: string, cursor: int,
                      ghost: string, menuItems: seq[string], menuIdx: int,
                      searchMode: bool, searchQuery: string, searchMatch: string,
                      tc: TypeChecker, prevMenuLines: var int) =""")

p.edit("interfaces.txt", "update redrawBlockEditor signature in interfaces.txt",
r"""------------- src/23_block_editor.nim ------------

proc redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                       lines: seq[string], curRow, curCol: int,
                       ghost: string, searchMode: bool, searchQuery, searchMatch: string,
                       tc: TypeChecker, prevDrawnRows: var int, prevCursorRow: var int) =""",
r"""------------- src/23_block_editor.nim ------------

proc redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                       lines: seq[string], curRow, curCol: int,
                       ghost: string, searchMode: bool, searchQuery, searchMatch: string,
                       tc: TypeChecker, prevDrawnRows: var int, prevCursorRow: var int,
                       menuItems: seq[string] = @[], menuIdx = -1) =""")

p.run()
