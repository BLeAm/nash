# ==============================================================================
# 8e. Interactive Line Editor State & Rendering
# ==============================================================================
type
  ReadOutcome = enum
    roSubmit, roSubmitBlock, roInterrupt, roEof

  LineEditor = ref object
    history: seq[string]
    historyFile: string
    killBuffer: string

proc loadHistory(ed: LineEditor) =
  if ed.historyFile.len == 0 or not fileExists(ed.historyFile): return
  try:
    for line in lines(ed.historyFile):
      let clean = line.replace("\\n", "\n").replace("\\\\", "\\").strip(leading = false, trailing = true)
      if clean.len > 0 and (ed.history.len == 0 or ed.history[^1] != clean):
        ed.history.add(clean)
  except CatchableError:
    discard

proc addHistory(ed: LineEditor, entry: string) =
  let clean = entry.strip(leading = false, trailing = true)
  if clean.len == 0: return
  if ed.history.len > 0 and ed.history[^1] == clean: return
  ed.history.add(clean)
  if ed.historyFile.len > 0:
    try:
      let encoded = clean.replace("\\", "\\\\").replace("\n", "\\n")
      let f = open(ed.historyFile, fmAppend)
      try: f.writeLine(encoded)
      finally: f.close()
    except CatchableError:
      discard

proc findGhostSuggestion(ed: LineEditor, buf: string, tc: TypeChecker): string =
  if buf.strip().len == 0: return ""
  for i in countdown(ed.history.len - 1, 0):
    let h = ed.history[i]
    if h.startsWith(buf) and h.len > buf.len and '\n' notin h[buf.len .. ^1]:
      return h[buf.len .. ^1]
  var repStart = 0
  var matches: seq[string]
  shellCompletionAllowed = false      # CONTRACT(20->19): no bash process for the ghost hint
  try:
    (repStart, matches) = getCompletions(buf, buf.len, tc)
  finally:
    shellCompletionAllowed = true
  if matches.len > 0 and repStart < buf.len:
    let prefixLen = buf.len - repStart
    if matches[0].len > prefixLen:
      return matches[0][prefixLen .. ^1]
  ""

# CONTRACT(20->23): the single source of the menu's grid shape. formatCompletionMenu draws with it and menuMove (arrow keys)
# navigates with it, so the two never disagree about the number of columns.
proc menuGrid(items: seq[string], termCols: int): tuple[availCols, cellWidth, numCols: int] =
  let availCols = max(12, termCols - 1)
  let gridCols = max(8, availCols - 2)
  var maxItemCols = 0
  for it in items:
    let w = displayCols(it)
    if w > maxItemCols: maxItemCols = w
  let cellWidth = min(gridCols, maxItemCols + 3)
  (availCols, cellWidth, max(1, gridCols div max(1, cellWidth)))

proc menuNumCols(items: seq[string]): int =
  var termCols = 80
  try:
    let (tw, _) = terminalSize()
    if tw > 0: termCols = tw
  except CatchableError:
    discard
  menuGrid(items, termCols).numCols

# New selection after an arrow key (idx = -1: nothing selected yet). Left/Right step by one item, Up/Down by one row; both wrap
# (Down from the last row goes to the top of the same column, Up from the first row to the bottom of it).
proc menuMove(idx, count, numCols: int, key: KeyKind): int =
  if count <= 0: return -1
  if idx < 0:
    return (if key in {kkRight, kkDown}: 0 else: count - 1)
  case key
  of kkRight: (idx + 1) mod count
  of kkLeft: (idx - 1 + count) mod count
  of kkDown:
    let nxt = idx + numCols
    if nxt < count: nxt else: idx mod numCols
  of kkUp:
    let nxt = idx - numCols
    if nxt >= 0: nxt
    else:
      let c = idx mod numCols
      var last = ((count - 1) div numCols) * numCols + c
      if last >= count: last -= numCols
      last
  else: idx

# NOTE(design): Fits every menu row strictly inside terminal width/height so lines never auto-wrap and push the prompt.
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
  let maxVisibleRows = clamp(termRows - reservedRows - 2, 1, 8)
  let (availCols, cellWidth, numCols) = menuGrid(items, termCols)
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
    var footerRaw = "  [" & posInfo & " candidates - Tab/arrows to choose, Esc to cancel]"
    if displayCols(footerRaw) > availCols:
      footerRaw = "  [" & posInfo & "]"
      if displayCols(footerRaw) > availCols:
        footerRaw = footerRaw[0 ..< min(footerRaw.len, availCols)]
    result.add(CDim & footerRaw & CReset)

var lastLineEditorCursorRow = 0
var lastLineEditorTotalRows = 1

proc renderEditorLine(promptVis, promptStyled, buf: string, cursor: int,
                      ghost: string, menuItems: seq[string], menuIdx: int,
                      searchMode: bool, searchQuery: string, searchMatch: string,
                      tc: TypeChecker, prevMenuLines: var int) =
  let termCols = termColsCount()
  let promptCols = displayCols(promptVis)
  if lastLineEditorCursorRow > 0:
    stdout.write("\x1b[" & $lastLineEditorCursorRow & "A")
  stdout.write("\r\x1b[J")

  let highlighted = highlightNashLine(buf, tc)
  stdout.write(promptStyled & highlighted)

  let (eolRow, eolCol) = wrappedCursorPos(promptCols, buf, buf.len, termCols)
  if eolCol == 0 and eolRow > 0 and (promptCols + displayCols(buf)) > 0:
    # NOTE(design): Resolve VT100 xenl delayed-wrap state at exact right margin so row math matches terminal cursor.
    stdout.write(" \r\x1b[2K")

  if cursor == buf.len and ghost.len > 0 and not searchMode and menuItems.len == 0:
    let availGhostCols = max(0, termCols - 1 - eolCol)
    let clippedGhost = clipToDisplayCols(ghost, availGhostCols)
    if clippedGhost.len > 0:
      stdout.write(CFgGray & clippedGhost & CReset)

  let inputRows = eolRow + 1
  var extraBelow = 0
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
    inc extraBelow
  elif menuItems.len > 0:
    let mLines = formatCompletionMenu(menuItems, menuIdx, inputRows)
    for ml in mLines:
      stdout.write("\r\n\x1b[2K" & ml)
      inc extraBelow

  let totalDrawnRows = inputRows + extraBelow
  if lastLineEditorTotalRows > totalDrawnRows:
    let diff = lastLineEditorTotalRows - totalDrawnRows
    for _ in 1 .. diff:
      stdout.write("\r\n\x1b[2K")
    stdout.write("\x1b[" & $diff & "A")

  let (targetRow, targetCol) = wrappedCursorPos(promptCols, buf, cursor, termCols)
  let bottomRow = totalDrawnRows - 1
  let upCount = bottomRow - targetRow
  if upCount > 0:
    stdout.write("\x1b[" & $upCount & "A")
  stdout.write("\r")
  if targetCol > 0:
    stdout.write("\x1b[" & $targetCol & "C")
  stdout.flushFile()

  prevMenuLines = extraBelow
  lastLineEditorCursorRow = targetRow
  lastLineEditorTotalRows = totalDrawnRows

proc clearMenuBelow(prevMenuLines: var int) =
  if lastLineEditorCursorRow > 0:
    stdout.write("\x1b[" & $lastLineEditorCursorRow & "A")
  stdout.write("\r\x1b[J")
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
                     searchMode, searchQuery, searchMatch, tc, prevMenuLines)

    let ev = readKeyEvent()

    # Handle Reverse-i-Search mode (Ctrl+R)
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
          buf = ed.history[found].replace("\n", " ")
          cursor = buf.len
        continue
      of kkCtrlR:
        var found = -1
        let startFrom = if searchHistIdx > 0: searchHistIdx - 1 else: ed.history.len - 1
        for i in countdown(startFrom, 0):
          if searchQuery in ed.history[i]:
            found = i; break
        if found >= 0:
          searchHistIdx = found
          buf = ed.history[found].replace("\n", " ")
          cursor = buf.len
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
        clearMenuBelow(prevMenuLines)
        stdout.write("\r\x1b[2K" & promptStyled & highlightNashLine(buf, tc) & "\r\n")
        stdout.flushFile()
        outLine = buf
        return roSubmit
      else:
        searchMode = false
        searchQuery = ""

    # Esc while completion menu is open restores original prefix and closes menu
    if ev.kind == kkEsc and menuItems.len > 0:
      if menuIdx >= 0:
        buf = buf[0 ..< menuReplaceStart] & menuOriginalWord & buf[cursor .. ^1]
        cursor = menuReplaceStart + menuOriginalWord.len
      menuItems.setLen(0)
      menuIdx = -1
      clearMenuBelow(prevMenuLines)
      continue

    # Arrow keys move inside an open completion menu (the menu stays open)
    if menuItems.len > 0 and ev.kind in {kkLeft, kkRight, kkUp, kkDown}:
      menuIdx = menuMove(menuIdx, menuItems.len, menuNumCols(menuItems), ev.kind)
      let chosen = menuItems[menuIdx]
      buf = buf[0 ..< menuReplaceStart] & chosen & buf[cursor .. ^1]
      cursor = menuReplaceStart + chosen.len
      continue

    # Reset tab menu on non-tab keys
    if ev.kind notin {kkTab, kkShiftTab}:
      menuItems.setLen(0)
      menuIdx = -1

    case ev.kind
    of kkEof:
      clearMenuBelow(prevMenuLines)
      stdout.write("\r\n")
      stdout.flushFile()
      return roEof

    of kkCtrlD:
      if buf.len == 0:
        clearMenuBelow(prevMenuLines)
        stdout.write("\r\n")
        stdout.flushFile()
        return roEof
      elif cursor < buf.len:
        let nxt = nextUtf8Boundary(buf, cursor)
        buf.delete(cursor ..< nxt)

    of kkCtrlC:
      clearMenuBelow(prevMenuLines)
      stdout.write(promptStyled & highlightNashLine(buf, tc) & "^C\r\n")
      stdout.flushFile()
      outLine = ""
      return roInterrupt

    of kkEnter:
      clearMenuBelow(prevMenuLines)
      stdout.write("\r\x1b[2K" & promptStyled & highlightNashLine(buf, tc) & "\r\n")
      stdout.flushFile()
      outLine = buf
      return roSubmit

    of kkAltEnter:
      clearMenuBelow(prevMenuLines)
      stdout.write("\r\x1b[2K" & promptStyled & highlightNashLine(buf, tc) & "\r\n")
      stdout.flushFile()
      outLine = buf
      return roSubmitBlock

    of kkCtrlL:
      clearMenuBelow(prevMenuLines)
      stdout.write("\x1b[2J\x1b[H")
      stdout.flushFile()

    of kkCtrlR:
      searchMode = true
      searchQuery = ""
      searchHistIdx = ed.history.len - 1

    of kkTab, kkShiftTab:
      let beforeCursor = buf[0 ..< cursor]
      if beforeCursor.strip().len == 0 and ev.kind == kkTab:
        buf.insert("  ", cursor)
        cursor += 2
        continue

      if menuItems.len == 0:
        let (repStart, matches) = getCompletions(buf, cursor, tc)
        if matches.len == 0:
          continue
        elif matches.len == 1:
          let m = matches[0]
          buf = buf[0 ..< repStart] & m & buf[cursor .. ^1]
          cursor = repStart + m.len
        else:
          let lcp = longestCommonPrefix(matches)
          menuOriginalWord = buf[repStart ..< cursor]
          menuReplaceStart = repStart
          menuItems = matches
          if lcp.len > menuOriginalWord.len:
            buf = buf[0 ..< repStart] & lcp & buf[cursor .. ^1]
            cursor = repStart + lcp.len
            menuIdx = -1
          else:
            menuIdx = if ev.kind == kkTab: 0 else: matches.len - 1
            let chosen = menuItems[menuIdx]
            buf = buf[0 ..< menuReplaceStart] & chosen & buf[cursor .. ^1]
            cursor = menuReplaceStart + chosen.len
      else:
        if ev.kind == kkTab:
          menuIdx = (menuIdx + 1) mod menuItems.len
        else:
          menuIdx = (menuIdx - 1 + menuItems.len) mod menuItems.len
        let chosen = menuItems[menuIdx]
        buf = buf[0 ..< menuReplaceStart] & chosen & buf[cursor .. ^1]
        cursor = menuReplaceStart + chosen.len

    of kkBackspace:
      if cursor > 0:
        let before = buf[0 ..< cursor]
        if before.strip().len == 0 and cursor >= 2 and (cursor mod 2) == 0:
          buf.delete(cursor - 2 ..< cursor)
          cursor -= 2
        else:
          if cursor < buf.len and
             ((buf[cursor - 1] == '(' and buf[cursor] == ')') or
              (buf[cursor - 1] == '[' and buf[cursor] == ']') or
              (buf[cursor - 1] == '{' and buf[cursor] == '}') or
              (buf[cursor - 1] == '"' and buf[cursor] == '"')):
            buf.delete(cursor - 1 .. cursor)
            dec cursor
          else:
            let prev = prevUtf8Boundary(buf, cursor)
            buf.delete(prev ..< cursor)
            cursor = prev

    of kkDelete:
      if cursor < buf.len:
        let nxt = nextUtf8Boundary(buf, cursor)
        buf.delete(cursor ..< nxt)

    of kkLeft, kkCtrlB:
      if cursor > 0:
        cursor = prevUtf8Boundary(buf, cursor)

    of kkRight, kkCtrlF:
      if cursor < buf.len:
        cursor = nextUtf8Boundary(buf, cursor)
      elif ghost.len > 0:
        buf.add(ghost)
        cursor = buf.len

    of kkWordLeft:
      while cursor > 0 and buf[cursor - 1] notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
        cursor = prevUtf8Boundary(buf, cursor)
      while cursor > 0 and buf[cursor - 1] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
        cursor = prevUtf8Boundary(buf, cursor)

    of kkWordRight:
      if cursor == buf.len and ghost.len > 0:
        buf.add(ghost)
        cursor = buf.len
      else:
        while cursor < buf.len and buf[cursor] notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
          cursor = nextUtf8Boundary(buf, cursor)
        while cursor < buf.len and buf[cursor] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
          cursor = nextUtf8Boundary(buf, cursor)

    of kkHome, kkCtrlA:
      cursor = 0

    of kkEnd, kkCtrlE:
      if cursor == buf.len and ghost.len > 0:
        buf.add(ghost)
      cursor = buf.len

    of kkCtrlU:
      if cursor > 0:
        ed.killBuffer = buf[0 ..< cursor]
        buf = buf[cursor .. ^1]
        cursor = 0

    of kkCtrlK:
      if cursor < buf.len:
        ed.killBuffer = buf[cursor .. ^1]
        buf = buf[0 ..< cursor]

    of kkCtrlW, kkAltBackspace:
      if cursor > 0:
        let endPos = cursor
        while cursor > 0 and buf[cursor - 1] == ' ':
          cursor = prevUtf8Boundary(buf, cursor)
        while cursor > 0 and buf[cursor - 1] notin {' ', '\t', '/', '.', '(', '[', '{'}:
          cursor = prevUtf8Boundary(buf, cursor)
        ed.killBuffer = buf[cursor ..< endPos]
        buf.delete(cursor ..< endPos)

    of kkAltD:
      if cursor < buf.len:
        var endPos = cursor
        while endPos < buf.len and buf[endPos] == ' ':
          endPos = nextUtf8Boundary(buf, endPos)
        while endPos < buf.len and buf[endPos] notin {' ', '\t', '/', '.', ')', ']', '}'}:
          endPos = nextUtf8Boundary(buf, endPos)
        ed.killBuffer = buf[cursor ..< endPos]
        buf.delete(cursor ..< endPos)

    of kkCtrlY:
      if ed.killBuffer.len > 0:
        buf.insert(ed.killBuffer, cursor)
        cursor += ed.killBuffer.len

    of kkUp, kkCtrlP, kkPageUp:
      if ed.history.len > 0:
        if histIdx == ed.history.len:
          savedCurrent = buf
        let prefix = buf[0 ..< cursor]
        var found = -1
        for i in countdown(histIdx - 1, 0):
          if prefix.len == 0 or ed.history[i].startsWith(prefix):
            found = i; break
        if found < 0 and prefix.len > 0 and histIdx > 0:
          if histIdx < ed.history.len and buf == ed.history[histIdx]:
            found = histIdx - 1
        if found >= 0:
          histIdx = found
          buf = ed.history[histIdx]
          if '\n' in buf:
            buf = buf.splitLines()[0]
          cursor = buf.len

    of kkDown, kkCtrlN, kkPageDown:
      if histIdx < ed.history.len:
        let prefix = if cursor < buf.len: buf[0 ..< cursor] else: ""
        var found = ed.history.len
        for i in histIdx + 1 ..< ed.history.len:
          if prefix.len == 0 or ed.history[i].startsWith(prefix):
            found = i; break
        histIdx = found
        if histIdx == ed.history.len:
          buf = savedCurrent
        else:
          buf = ed.history[histIdx]
          if '\n' in buf:
            buf = buf.splitLines()[0]
        cursor = buf.len

    of kkEsc:
      clearMenuBelow(prevMenuLines)

    of kkChar:
      let ch = ev.text
      if ch.len == 1 and cursor < buf.len and ch[0] in {')', ']', '}', '"'} and buf[cursor] == ch[0]:
        inc cursor
      elif ch == "(" and (cursor == buf.len or buf[cursor] in {' ', ')', ']', '}', ',', ':'}):
        buf.insert("()", cursor)
        inc cursor
      elif ch == "[" and (cursor == buf.len or buf[cursor] in {' ', ')', ']', '}', ',', ':'}):
        buf.insert("[]", cursor)
        inc cursor
      elif ch == "{" and (cursor == buf.len or buf[cursor] in {' ', ')', ']', '}', ',', ':'}):
        buf.insert("{}", cursor)
        inc cursor
      else:
        buf.insert(ch, cursor)
        cursor += ch.len

    of kkUnknown:
      discard

