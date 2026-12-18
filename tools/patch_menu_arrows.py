#!/usr/bin/env python3
"""
Arrow keys move the highlight in the Tab completion menu (line editor 20 and block editor 23).

Run from the repository root:
    python3 tools/patch_menu_arrows.py --dry-run
    python3 tools/patch_menu_arrows.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-menu-arrows",
          title="Left/Right/Up/Down move the selection of the completion menu",
          requires=[])

# base commit seen by the author: baeaad5

p.edit("src/20_line_editor.nim", "menuGrid / menuNumCols / menuMove helpers",
r'''# NOTE(design): Fits every menu row strictly inside terminal width/height so lines never auto-wrap and push the prompt.
proc formatCompletionMenu(''',
r'''# CONTRACT(20->23): the single source of the menu's grid shape. formatCompletionMenu draws with it and menuMove (arrow keys)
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
proc formatCompletionMenu(''')

p.edit("src/20_line_editor.nim", "formatCompletionMenu uses menuGrid",
r'''  let availCols = max(12, termCols - 1)
  let maxVisibleRows = clamp(termRows - reservedRows - 2, 1, 8)
  let gridCols = max(8, availCols - 2)

  var maxItemCols = 0
  for it in items:
    let w = displayCols(it)
    if w > maxItemCols: maxItemCols = w
  let cellWidth = min(gridCols, maxItemCols + 3)
  let numCols = max(1, gridCols div max(1, cellWidth))
''',
r'''  let maxVisibleRows = clamp(termRows - reservedRows - 2, 1, 8)
  let (availCols, cellWidth, numCols) = menuGrid(items, termCols)
''')

p.edit("src/20_line_editor.nim", "footer mentions the arrow keys",
r'''candidates - Tab/Shift+Tab to cycle, Esc to cancel]"''',
r'''candidates - Tab/arrows to choose, Esc to cancel]"''')

p.edit("src/20_line_editor.nim", "arrow keys in the line editor menu",
r'''    # Reset tab menu on non-tab keys
    if ev.kind notin {kkTab, kkShiftTab}:
      menuItems.setLen(0)''',
r'''    # Arrow keys move inside an open completion menu (the menu stays open)
    if menuItems.len > 0 and ev.kind in {kkLeft, kkRight, kkUp, kkDown}:
      menuIdx = menuMove(menuIdx, menuItems.len, menuNumCols(menuItems), ev.kind)
      let chosen = menuItems[menuIdx]
      buf = buf[0 ..< menuReplaceStart] & chosen & buf[cursor .. ^1]
      cursor = menuReplaceStart + chosen.len
      continue

    # Reset tab menu on non-tab keys
    if ev.kind notin {kkTab, kkShiftTab}:
      menuItems.setLen(0)''')

p.edit("src/23_block_editor.nim", "arrow keys in the block editor menu",
r'''    if ev.kind notin {kkTab, kkShiftTab}:
      menuMatches.setLen(0)''',
r'''    # Arrow keys move inside an open completion menu (the menu stays open)
    if menuMatches.len > 0 and ev.kind in {kkLeft, kkRight, kkUp, kkDown}:
      menuIdx = menuMove(menuIdx, menuMatches.len, menuNumCols(menuMatches), ev.kind)
      let curLine = blkLines[curRow]
      let chosen = menuMatches[menuIdx]
      blkLines[curRow] = curLine[0 ..< menuReplaceStart] & chosen & curLine[curCol .. ^1]
      curCol = menuReplaceStart + chosen.len
      continue

    if ev.kind notin {kkTab, kkShiftTab}:
      menuMatches.setLen(0)''')

p.run()
