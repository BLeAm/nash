# Interactive 2D multi-line block editor matching IPython behavior
proc redrawBlockEditor(pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                       lines: seq[string], curRow, curCol: int,
                       ghost: string, searchMode: bool, searchQuery, searchMatch: string,
                       tc: TypeChecker, prevDrawnRows: var int, prevCursorRow: var int,
                       menuItems: seq[string] = @[], menuIdx = -1) =
  let termCols = termColsCount()
  if prevCursorRow > 0:
    stdout.write("\x1b[" & $prevCursorRow & "A")
  stdout.write("\r\x1b[J")

  var physTotalRows = 0
  var targetPhysRow = 0
  var targetPhysCol = 0

  for r in 0 ..< lines.len:
    let pVis = if r == 0: pVisFirst else: pVisCont
    let pStyled = if r == 0: pStyledFirst else: pStyledCont
    let pCols = displayCols(pVis)
    stdout.write("\x1b[2K" & pStyled & highlightNashLine(lines[r], tc))

    let (eolRow, eolCol) = wrappedCursorPos(pCols, lines[r], lines[r].len, termCols)
    if eolCol == 0 and eolRow > 0 and (pCols + displayCols(lines[r])) > 0:
      stdout.write(" \r\x1b[2K")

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
      stdout.write("\r\n")

  var extraRows = physTotalRows
  if searchMode:
    stdout.write("\r\n\x1b[2K")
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
      stdout.write("\r\n\x1b[2K" & ml)
      inc extraRows

  if prevDrawnRows > extraRows:
    let diff = prevDrawnRows - extraRows
    for _ in 1 .. diff:
      stdout.write("\r\n\x1b[2K")
    stdout.write("\x1b[" & $diff & "A")

  let bottomRow = extraRows - 1
  let upCount = bottomRow - targetPhysRow
  if upCount > 0:
    stdout.write("\x1b[" & $upCount & "A")
  stdout.write("\r")

  if targetPhysCol > 0:
    stdout.write("\x1b[" & $targetPhysCol & "C")
  stdout.flushFile()

  prevDrawnRows = extraRows
  prevCursorRow = targetPhysRow

proc readInteractiveBlock(ed: LineEditor, pVisFirst, pStyledFirst, pVisCont, pStyledCont: string,
                          tc: TypeChecker, outBlock: var string): ReadOutcome =
  if not stdin.isatty():
    var full = ""
    var ln = ""
    while stdin.readLine(ln):
      full.add(ln & "\n")
      let (d, inT) = scanOpen(full)
      if d <= 0 and not inT and (ln.strip().len == 0 or not opensBlock(stripComment(ln))):
        break
    if full.len == 0: return roEof
    outBlock = full.strip(leading = false, trailing = true)
    return roSubmit

  enableRawMode()
  defer: disableRawMode()

  var blkLines = @[""]
  var curRow = 0
  var curCol = 0
  var histIdx = ed.history.len
  var savedCurrent = @[""]

  var prevDrawnRows = 0
  var prevCursorRow = 0

  var menuMatches: seq[string] = @[]
  var menuIdx = -1
  var menuReplaceStart = 0
  var menuOrigWord = ""

  template blockPhysicalRows(): int =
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
    if downToLast > 0: stdout.write("\x1b[" & $downToLast & "B")
    let extraBelow = prevDrawnRows - physRows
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
                      tc, prevDrawnRows, prevCursorRow, menuMatches, menuIdx)

    let ev = readKeyEvent()

    if searchMode:
      case ev.kind
      of kkChar:
        searchQuery.add(ev.text)
        var found = -1
        for i in countdown(ed.history.len - 1, 0):
          if searchQuery in ed.history[i]:
            found = i; break
        searchHistIdx = found
        if found >= 0:
          blkLines = ed.history[found].splitLines()
          if blkLines.len == 0: blkLines = @[""]
          curRow = blkLines.len - 1
          curCol = blkLines[^1].len
        continue
      of kkCtrlR:
        var found = -1
        let startFrom = if searchHistIdx > 0: searchHistIdx - 1 else: ed.history.len - 1
        for i in countdown(startFrom, 0):
          if searchQuery in ed.history[i]:
            found = i; break
        if found >= 0:
          searchHistIdx = found
          blkLines = ed.history[found].splitLines()
          if blkLines.len == 0: blkLines = @[""]
          curRow = blkLines.len - 1
          curCol = blkLines[^1].len
        continue
      of kkBackspace:
        if searchQuery.len > 0:
          let prev = prevUtf8Boundary(searchQuery, searchQuery.len)
          searchQuery.setLen(prev)
        continue
      of kkEsc:
        searchMode = false
        searchQuery = ""
        continue
      of kkEnter:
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

    # Arrow keys move inside an open completion menu (the menu stays open)
    if menuMatches.len > 0 and ev.kind in {kkLeft, kkRight, kkUp, kkDown}:
      menuIdx = menuMove(menuIdx, menuMatches.len, menuNumCols(menuMatches), ev.kind)
      let curLine = blkLines[curRow]
      let chosen = menuMatches[menuIdx]
      blkLines[curRow] = curLine[0 ..< menuReplaceStart] & chosen & curLine[curCol .. ^1]
      curCol = menuReplaceStart + chosen.len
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
      return roInterrupt

    of kkCtrlL:
      stdout.write("\x1b[2J\x1b[H"); stdout.flushFile()
      prevDrawnRows = 0
      prevCursorRow = 0

    of kkCtrlR:
      searchMode = true
      searchQuery = ""
      searchHistIdx = ed.history.len - 1

    of kkTab, kkShiftTab:
      let curLine = blkLines[curRow]
      let before = curLine[0 ..< curCol]
      if before.strip().len == 0 and ev.kind == kkTab:
        blkLines[curRow].insert("  ", curCol)
        curCol += 2
        continue

      if menuMatches.len == 0:
        let (repStart, matches) = getCompletions(curLine, curCol, tc)
        if matches.len == 0:
          continue
        elif matches.len == 1:
          let m = matches[0]
          blkLines[curRow] = curLine[0 ..< repStart] & m & curLine[curCol .. ^1]
          curCol = repStart + m.len
        else:
          let lcp = longestCommonPrefix(matches)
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
        let physRows = blockPhysicalRows()
        stdout.write("\r\x1b[J")
        let extraBelow = prevDrawnRows - physRows
        if extraBelow > 0:
          for _ in 1 .. extraBelow:
            stdout.write("\r\n\x1b[2K")
          stdout.write("\x1b[" & $extraBelow & "A")
        blkLines.setLen(blkLines.len - 1)
        stdout.write("\r\n"); stdout.flushFile()
        outBlock = blkLines.join("\n")
        return roSubmit

      let after = curLine[curCol .. ^1]
      blkLines[curRow] = curLine[0 ..< curCol]
      var nextIndent = " ".repeat(leadingIndentCount(curLine))
      if opensBlock(lastCode):
        nextIndent = " ".repeat(leadingIndentCount(curLine) + 2)
      elif lastCode in ["return", "break", "continue"] or
           lastCode.startsWith("return ") or lastCode.startsWith("break ") or lastCode.startsWith("raise "):
        nextIndent = " ".repeat(max(0, leadingIndentCount(curLine) - 2))

      blkLines.insert(nextIndent & after, curRow + 1)
      inc curRow
      curCol = nextIndent.len

    of kkAltEnter:
      finishBlockExit("")
      outBlock = blkLines.join("\n")
      return roSubmit

    of kkUp, kkCtrlP:
      if curRow > 0:
        dec curRow
        curCol = min(curCol, blkLines[curRow].len)
      else:
        if ed.history.len > 0:
          if histIdx == ed.history.len:
            savedCurrent = blkLines
          let prefix = blkLines[0]
          var found = -1
          for i in countdown(histIdx - 1, 0):
            if prefix.len == 0 or ed.history[i].startsWith(prefix):
              found = i; break
          if found < 0 and prefix.len > 0 and histIdx > 0:
            if histIdx < ed.history.len and blkLines.join("\n") == ed.history[histIdx]:
              found = histIdx - 1
          if found >= 0:
            histIdx = found
            blkLines = ed.history[histIdx].splitLines()
            if blkLines.len == 0: blkLines = @[""]
            curRow = 0
            curCol = min(prefix.len, blkLines[0].len)

    of kkDown, kkCtrlN:
      if curRow < blkLines.len - 1:
        inc curRow
        curCol = min(curCol, blkLines[curRow].len)
      else:
        if histIdx < ed.history.len:
          let prefix = blkLines[0]
          var found = ed.history.len
          for i in histIdx + 1 ..< ed.history.len:
            if prefix.len == 0 or ed.history[i].startsWith(prefix):
              found = i; break
          histIdx = found
          if histIdx == ed.history.len:
            blkLines = savedCurrent
          else:
            blkLines = ed.history[histIdx].splitLines()
            if blkLines.len == 0: blkLines = @[""]
          curRow = blkLines.len - 1
          curCol = blkLines[^1].len

    of kkLeft, kkCtrlB:
      if curCol > 0:
        curCol = prevUtf8Boundary(blkLines[curRow], curCol)
      elif curRow > 0:
        dec curRow
        curCol = blkLines[curRow].len

    of kkRight, kkCtrlF:
      let curLine = blkLines[curRow]
      if curCol < curLine.len:
        curCol = nextUtf8Boundary(curLine, curCol)
      elif curRow < blkLines.len - 1:
        inc curRow
        curCol = 0
      elif ghost.len > 0:
        blkLines[curRow].add(ghost)
        curCol = blkLines[curRow].len

    of kkWordLeft:
      let curLine = blkLines[curRow]
      while curCol > 0 and curLine[curCol - 1] notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
        curCol = prevUtf8Boundary(curLine, curCol)
      while curCol > 0 and curLine[curCol - 1] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
        curCol = prevUtf8Boundary(curLine, curCol)

    of kkWordRight:
      let curLine = blkLines[curRow]
      if curRow == blkLines.len - 1 and curCol == curLine.len and ghost.len > 0:
        blkLines[curRow].add(ghost)
        curCol = blkLines[curRow].len
      else:
        while curCol < curLine.len and curLine[curCol] notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
          curCol = nextUtf8Boundary(curLine, curCol)
        while curCol < curLine.len and curLine[curCol] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
          curCol = nextUtf8Boundary(curLine, curCol)

    of kkHome, kkCtrlA:
      curCol = 0

    of kkEnd, kkCtrlE:
      if curRow == blkLines.len - 1 and curCol == blkLines[curRow].len and ghost.len > 0:
        blkLines[curRow].add(ghost)
      curCol = blkLines[curRow].len

    of kkBackspace:
      let curLine = blkLines[curRow]
      if curCol > 0:
        let before = curLine[0 ..< curCol]
        if before.strip().len == 0 and curCol >= 2 and (curCol mod 2) == 0:
          blkLines[curRow].delete(curCol - 2 ..< curCol)
          curCol -= 2
        else:
          if curCol < curLine.len and
             ((curLine[curCol - 1] == '(' and curLine[curCol] == ')') or
              (curLine[curCol - 1] == '[' and curLine[curCol] == ']') or
              (curLine[curCol - 1] == '{' and curLine[curCol] == '}') or
              (curLine[curCol - 1] == '"' and curLine[curCol] == '"')):
            blkLines[curRow].delete(curCol - 1 .. curCol)
            dec curCol
          else:
            let prev = prevUtf8Boundary(curLine, curCol)
            blkLines[curRow].delete(prev ..< curCol)
            curCol = prev
      elif curRow > 0:
        let prevLen = blkLines[curRow - 1].len
        blkLines[curRow - 1].add(blkLines[curRow])
        blkLines.delete(curRow)
        dec curRow
        curCol = prevLen

    of kkDelete:
      let curLine = blkLines[curRow]
      if curCol < curLine.len:
        let nxt = nextUtf8Boundary(curLine, curCol)
        blkLines[curRow].delete(curCol ..< nxt)
      elif curRow < blkLines.len - 1:
        blkLines[curRow].add(blkLines[curRow + 1])
        blkLines.delete(curRow + 1)

    of kkCtrlU:
      let curLine = blkLines[curRow]
      if curCol > 0:
        ed.killBuffer = curLine[0 ..< curCol]
        blkLines[curRow] = curLine[curCol .. ^1]
        curCol = 0

    of kkCtrlK:
      let curLine = blkLines[curRow]
      if curCol < curLine.len:
        ed.killBuffer = curLine[curCol .. ^1]
        blkLines[curRow] = curLine[0 ..< curCol]
      elif curRow < blkLines.len - 1:
        blkLines[curRow].add(blkLines[curRow + 1])
        blkLines.delete(curRow + 1)

    of kkCtrlW, kkAltBackspace:
      let curLine = blkLines[curRow]
      if curCol > 0:
        let endPos = curCol
        while curCol > 0 and curLine[curCol - 1] == ' ':
          curCol = prevUtf8Boundary(curLine, curCol)
        while curCol > 0 and curLine[curCol - 1] notin {' ', '\t', '/', '.', '(', '[', '{'}:
          curCol = prevUtf8Boundary(curLine, curCol)
        ed.killBuffer = curLine[curCol ..< endPos]
        blkLines[curRow].delete(curCol ..< endPos)

    of kkAltD:
      let curLine = blkLines[curRow]
      if curCol < curLine.len:
        var endPos = curCol
        while endPos < curLine.len and curLine[endPos] == ' ':
          endPos = nextUtf8Boundary(curLine, endPos)
        while endPos < curLine.len and curLine[endPos] notin {' ', '\t', '/', '.', ')', ']', '}'}:
          endPos = nextUtf8Boundary(curLine, endPos)
        ed.killBuffer = curLine[curCol ..< endPos]
        blkLines[curRow].delete(curCol ..< endPos)

    of kkCtrlY:
      if ed.killBuffer.len > 0:
        blkLines[curRow].insert(ed.killBuffer, curCol)
        curCol += ed.killBuffer.len

    of kkChar:
      let ch = ev.text
      let curLine = blkLines[curRow]
      if ch.len == 1 and curCol < curLine.len and ch[0] in {')', ']', '}', '"'} and curLine[curCol] == ch[0]:
        inc curCol
      elif ch == "(" and (curCol == curLine.len or curLine[curCol] in {' ', ')', ']', '}', ',', ':'}):
        blkLines[curRow].insert("()", curCol)
        inc curCol
      elif ch == "[" and (curCol == curLine.len or curLine[curCol] in {' ', ')', ']', '}', ',', ':'}):
        blkLines[curRow].insert("[]", curCol)
        inc curCol
      elif ch == "{" and (curCol == curLine.len or curLine[curCol] in {' ', ')', ']', '}', ',', ':'}):
        blkLines[curRow].insert("{}", curCol)
        inc curCol
      else:
        blkLines[curRow].insert(ch, curCol)
        curCol += ch.len

    of kkUnknown, kkPageUp, kkPageDown, kkEsc:
      discard

