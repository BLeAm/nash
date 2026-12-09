#!/usr/bin/env python3
r'''
docs-bin3-done: ARCHITECTURE.md rev 92 = binary round 3 `bin-3-file-streams` (FileStream + whole-file bytes) documented and confirmed green
by the maintainer (333 passed, 0 failed, 0 skipped; check_sync in sync: 48 lexer words, 322 builtins typed, 328 documented rows).
Docs only: no source change. Run from the repository root:  python3 tools/patch_docs_bin3_done.py --dry-run   then without the flag.
'''
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin3-done",
          title="ARCHITECTURE.md rev 92: round bin-3-file-streams done (333 tests green)",
          requires=[])

# base: ARCHITECTURE.md rev 91, sources at 8818ca2 + patch bin-3-file-streams (branch dev-byte_uint8)

# ---------------------------------------------------------------- header, history, last verified state
p.edit("ARCHITECTURE.md", "revision number",
r'''**Revision 91** (2026-12-09). History:''',
r'''**Revision 92** (2026-12-09). History:''')

p.edit("ARCHITECTURE.md", "history: rev 92",
r'''the work board (14.9) and the status board (21.6) updated; no source change.''',
r'''the work board (14.9) and the status board (21.6) updated; no source change.
rev 92 = binary round 3 `bin-3-file-streams`, confirmed green by the maintainer (333 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows): the builtin type `FileStream` (a `tkObject`, `isRef = true`, fields `id` / `path` / `mode` / `closed`; `tFileStream` + `isFileStreamType` in 08, registered in `newTypeChecker`), a handle table in `src/03e_binary.nim` (`BinStream`, `binStreamOpen` / `Get` / `Close` / `Read` / `ReadAll` / `ReadLine` / `Write` / `SetPos` / `Pos` / `Size` / `AtEnd` / `Flush`, plus `binReadFileSlice`), the 16 builtins `readBytes` / `writeBytes` / `appendBytes` / `openStream` / `flush` / `atEnd` / `getPosition` / `setPosition` / `seek` / `streamSize` / `readStreamBytes` / `readStreamStr` / `readStreamLine` / `readStreamAllBytes` / `writeStreamBytes` / `writeStreamStr` (09 types them, 13 runs them via `fileStreamToVal` / `isFileStreamVal`, 16 documents them in the category `File I/O` and lists them in `NashBuiltinFuncs`; `FileStream` is also in `NashBuiltinTypes`), all of them in `impureBuiltins` (10), and `close` now takes a `Process` or a `FileStream` (the existing `of "close"` branch in 09 and 13 and its single `BuiltinDocs` row are extended, so there is no duplicate label); tests n412-n417 (6 tests: 327 + 6 = 333). The first version of the patch aborted its dry run on the `NashBuiltinTypes` anchor of `16` (a raw string ended in `\"` and kept the backslash); the fixed patch is the one that was applied. "Last verified state", the work board (14.9), the test index (12), the known limitations (15), the decision log (17) and the status board (21.6) updated.''')

p.edit("ARCHITECTURE.md", "last verified state",
r'''Last verified state (rev 90, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 327 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 306 builtins typed, 312 documented rows);''',
r'''Last verified state (rev 92, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 333 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 322 builtins typed, 328 documented rows);''')

# ---------------------------------------------------------------- 2: repository layout
p.edit("ARCHITECTURE.md", "layout: 03e",
r'''# hex, Base64, byte order, endian pack / unpack (pure Nim, section 21)''',
r'''# hex, Base64, byte order, endian pack / unpack, FileStream handle table (pure Nim, section 21)''')

# ---------------------------------------------------------------- 9: builtins and docs
p.edit("ARCHITECTURE.md", "section 9: FileStream paragraph",
r'''`rows.add(ys)` on a `seq[seq[T]]` still pushes one element: 13 tells them apart with `args[i].typ` (`addAppends`).''',
r'''`rows.add(ys)` on a `seq[seq[T]]` still pushes one element: 13 tells them apart with `args[i].typ` (`addAppends`).

**FileStream and whole-file bytes (03e, 08, 09, 10, 13, 16; section 21 round 3):** `FileStream` is a builtin ref object type (`tFileStream`, a `tkObject` with `isRef = true`, no new `TypeKind` / `ValKind`, R9) with the fields `id`, `path`, `mode`, `closed`; `isFileStreamType` (08) compares by name (`objName == "FileStream"`), so a copied `NType` still matches. The value carries only the `id`; the open `File` lives in the handle table of `03e` (`var binStreams`, element type `BinStream`: the Nim name is not `FileStream` because `nash.nim` imports `std/streams`, which exports that name). Ids are never reused (slot 0 is never valid, a closed slot becomes `nil`), so a stale or forged id fails with an IOError instead of reaching another file; the object is shared, so every alias sees `closed`. `fileStreamToVal` / `isFileStreamVal` (13) build and recognise the value. Modes: `r`/`rb`, `w`/`wb`, `a`/`ab`, `r+`/`rb+` (file must exist), `w+`/`wb+`; an unknown mode is a ValueError raised before the file is opened, a failed open is an IOError. A read/write stream (`r+`, `w+`) switches direction with a `setFilePos` (`binStreamSwitch`), as C stdio requires. `readStreamBytes` / `readStreamStr` return up to `count` bytes (fewer near the end, empty at the end, no error); `readStreamLine` returns a line without its line ending and raises IOError at the end of the file; `setPosition` / `seek` accept a position past the end and raise IndexDefect for a negative one; `readBytes(path, offset = 0, count = -1)` raises IndexDefect for an offset past the end and returns what is there for a count past the end. The stream builtins (`flush`, `atEnd`, `seek`, ...) are claimed only when the first argument is a `FileStream` (09 and 13 return "not a builtin" otherwise, like the `Process` branch), so user procs with those names keep working; `close` is the same `of "close"` branch as for `Process`. `writeBytes` / `appendBytes` use Nim's `writeFile` / `open(fmAppend)` (IOError on failure). All 16 builtins are impure (`impureBuiltins`, 10): calling one in a `func` is an error.''')

# ---------------------------------------------------------------- 12: test index
p.edit("ARCHITECTURE.md", "test index: n412-n417",
r'''`fromBytes` of a string, `xs.add(300)` on a `seq[byte]`.''',
r'''`fromBytes` of a string, `xs.add(300)` on a `seq[byte]`.
* n412-n417 (FileStream and whole-file bytes, section 21 round 3): n412 `writeBytes` / `appendBytes` / `readBytes` with offset and count (count past the end, offset equal to the size gives an empty seq); n413 a `wb` stream written with `writeStreamBytes` / `writeStreamStr` / `packU32LE`, `getPosition`, `close` twice and `closed`, reopened with the default mode `rb`: `streamSize`, `readStreamBytes`, `setPosition`, `readStreamStr`, `unpackU32LE`, `atEnd`, `seek`, `readStreamAllBytes`, a read at the end gives an empty seq; n414 `readStreamLine` loop with `atEnd`, `r+` overwrite then read back, `a` append; n415 use after `close` (`# expect-error: closed`); n416 unknown mode `rwx` (`# expect-error: unknown mode`); n417 `writeStreamBytes(s, "abc")` (`# expect-error: requires seq[byte]`).''')

# ---------------------------------------------------------------- 14.9: work board
p.edit("ARCHITECTURE.md", "work board: round 3 done",
r'''round 3 next, round 4 planned (section 21) |''',
r'''round 3 `bin-3-file-streams` done (rev 92, 333 tests green); round 4 next (section 21) |''')

# ---------------------------------------------------------------- 15: known limitations
p.edit("ARCHITECTURE.md", "limits: chunked FileStream",
r'''(use the chunked `FileStream` of round 3 for big files)''',
r'''(use the chunked `FileStream` for big files)''')

p.edit("ARCHITECTURE.md", "limits: FileStream",
r'''Base64 has no URL-safe alphabet; `add(seq[T], seq[T])` now appends where it used to be a TypeError.''',
r'''Base64 has no URL-safe alphabet; `add(seq[T], seq[T])` now appends where it used to be a TypeError.
* FileStream (section 21, rev 92): there is no finalizer, a stream that is never closed keeps its file open (use `defer: close(s)`); the handle table only grows (an id is never reused, a closed slot is just `nil`); `closed` is set only by `close` on that object, not by the table; `readBytes` / `readStreamAllBytes` build a `seq[byte]` of the whole range (one `Val` per byte), so read big files in chunks with `readStreamBytes`; the tests n412-n417 do not yet cover `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func` (the plan in 21.4 lists them).''')

# ---------------------------------------------------------------- 17: decision log
p.edit("ARCHITECTURE.md", "decision log: round 3",
r'''no new builtin name, no AST rewrite, `14` / `15` untouched |''',
r'''no new builtin name, no AST rewrite, `14` / `15` untouched |
| (rev 92, section 21) A `FileStream` value holds only an `id`; the open `File` is in the handle table of `03e` (`BinStream`), ids are never reused and a closed slot is `nil` | every copy of the value is the same stream; a stale or forged id fails cleanly instead of reaching another file; `03e` stays free of Nash types and can be compiled on its own (the Nim type is not called `FileStream` because `std/streams` exports that name) |
| (rev 92, section 21) The stream builtins (`flush`, `atEnd`, `seek`, `getPosition`, ...) are claimed only when the first argument is a `FileStream`, and `close` extends the existing `Process` branch in 09 and 13 instead of adding a second label | those names are common and a user proc may use them; `check_sync.py` reports duplicate `case` labels (a compile error) |
| (rev 92, section 21) A short read near the end of a file is not an error (`readStreamBytes` / `readStreamStr` give what is there, empty at the end), but `readStreamLine` at the end is an IOError; a position past the end is allowed, a negative one is an IndexDefect; an unknown mode is a ValueError raised before the open | follows Nim's `readBuffer` / `readLine` / `setFilePos`, so a chunked loop `while not atEnd(s)` needs no error handling |''')

# ---------------------------------------------------------------- 21.4: round 3 status
p.edit("ARCHITECTURE.md", "21.4: round 3 status",
r'''error tests on missing file / reading closed stream / calling in `func`).''',
r'''error tests on missing file / reading closed stream / calling in `func`).
  * **Status:** done in rev 92 (333 tests green). The delivered tests n412-n417 cover the whole-file bytes, a write / reopen / random-access round trip, `readStreamLine`, the `r+` and `a` modes, use after `close`, an unknown mode and a type error; `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func` are not covered yet (see section 15).''')

# ---------------------------------------------------------------- 21.6: status board
p.edit("ARCHITECTURE.md", "21.6: round 3 row",
r'''| 3 | `bin-3-file-streams` | planned | n412–n417 | Send: `03e, 08, 09, 10, 13, 16, ARCHITECTURE.md, interfaces.txt, tools.txt` |''',
r'''| 3 | `bin-3-file-streams` | done (rev 92 docs, confirmed green: 333 passed, check_sync in sync with 322 typed / 328 rows; base `8818ca2`, branch `dev-byte_uint8`) | n412, n413, n414, n415, n416, n417 | Done: see rev 92 and section 9 (FileStream). Notes for round 4: `BuiltinDocs` category `File I/O` now holds the 16 new rows (the manual and `:help` should list them); `FileStream` is in `NashBuiltinTypes` (16); `06` was not part of round 3, so check whether `nashTypeNames()` needs it too; completion has no `FileStreamMethods` yet: add it in 19 (methods: `close`, `flush`, `atEnd`, `getPosition`, `setPosition`, `seek`, `streamSize`, `readStreamBytes`, `readStreamStr`, `readStreamLine`, `readStreamAllBytes`, `writeStreamBytes`, `writeStreamStr`; fields `id`, `path`, `mode`, `closed`) and hide `FileStream` from `:types` (24); `interfaces.txt` lacks the new procs of 03e (`binStream*`, `binReadFileSlice`), 08 (`isFileStreamType`) and 13 (`fileStreamToVal`, `isFileStreamVal`) until the maintainer regenerates it; round 4 should add the tests that round 3 left out (see section 15). Send: `16, 17, 19, 22, 24, tools/check_sync.py, ARCHITECTURE.md, interfaces.txt` |''')

p.run()
