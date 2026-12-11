# Nash — Roadmap 21: byte, sized numerics, binary packing, FileStream

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.
> Session pack for a round of this roadmap: `ARCHITECTURE.md` + `docs/COLLABORATION.md` + this file (+ `interfaces.txt`, `tools.txt` and the sources the round lists). The hand-off lists below that say `ARCHITECTURE.md` mean this pack, and "section N of ARCHITECTURE.md" means this file.

## 21. `byte`/`uint8`, Sized Numerics, Binary Packing & `FileStream` I/O — roadmap and status

**Read this section first when you start or continue the binary/stream work in a fresh chat.** It is the shared memory and contract of the whole workstream (rule R8: every round's patch MUST update the status board in 21.6 and any design details in 21.2–21.5 that changed in that round).

### 21.1 Goal & Rationale

Provide complete, Nim-compatible support for `byte`/`uint8`, fixed-width integer and float types, binary buffer manipulation, binary struct packing/unpacking, and random-access/chunked `FileStream` I/O:

```nim
# 1. byte / sized numeric types, hex escapes & literal suffixes
var b: byte = 0xFF'u8                         # byte == uint8; suffixes 'u8 'i8 'i16 'u16 'i32 'u32 'i64 'u64 'f32 'f64
let magic = "\x89PNG\r\n\x1a\n"               # \xHH hex byte escape in strings
var buf: seq[byte] = magic.toBytes()          # string <-> seq[byte]

# 2. Binary packing, hex & base64 utilities
var packet: seq[byte] = @[]
packet.add(packU16BE(0x1234))                 # 2 bytes: @[0x12'u8, 0x34'u8]
packet.add(packI32LE(-42))                    # 4 bytes little-endian
let port = packet.unpackU16BE(0)              # 0x1234
echo packet.toHex()                           # "1234d6ffffff"
echo base64Encode(packet)                     # Base64 string (accepts string or seq[byte])

# 3. Random-access & chunked FileStream I/O (constant memory for large files)
var fs = openStream("archive.bin", "rb")
defer: fs.close()
let header = fs.readStreamBytes(16)           # seq[byte] of up to 16 bytes
fs.setPosition(1024)                          # seek to byte offset 1024
while not fs.atEnd():
  let chunk = fs.readStreamBytes(4096)
  # process chunk...
```

**Why this architecture (Performance & R9 rationale):**
* **Why not add `vkInt8..vkUInt64`, `vkFloat32` to `ValKind`?**
  In Nash's register VM (`04_types_ast.nim`, `12_vm_core.nim`), `vm.regs` is a `seq[Val]` where each `Val` slot is already aligned to 16–24 bytes on a 64-bit CPU. On modern 64-bit hardware, 64-bit integer (`int`) and 64-bit float (`float`) arithmetic execute in 1 cycle — identical to 8/16/32-bit operations. Adding 10 new enum members to `TypeKind` and `ValKind` would violate **R9** (breaking exhaustive `case` statements across the codebase) and **slow down** `evalExpr` (`14_vm_eval.nim`) by bloating `FastBinOp` dispatch and causing CPU branch mispredictions.
* **Subkind fields on `NType` + unboxed `vkInt`/`vkFloat` at runtime:**
  By keeping `kind: tkInt` / `tkFloat` and adding `intBits: int` (`0` = default 64-bit, or `8, 16, 32, 64`) and `isUnsigned: bool` on `NType`, all values remain `vkInt` / `vkFloat` in registers and reuse `fboAddInt` / `fboAddFloat` at full speed! Meanwhile, the type checker distinguishes `byte` (`uint8`), `int8`, `int16`, `uint16`, `int32`, `uint32`, `float32` for proc overloading, type checking, and explicit conversions (`byte(x)`, `uint8(x)`, `int16(x)`, etc.).

### 21.2 Architectural design & invariants (do not violate these, section 10 style)

1. **No new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, or `TokKind` enum members (R9):**
   * On `NType` (`04_types_ast.nim`): add `intBits: int` and `isUnsigned: bool` (top-level fields on `NType`, like `isRef: bool`).
     * Canonical `tInt` has `intBits = 0, isUnsigned = false`. `int64` aliases `tInt`; `float64` aliases `tFloat`.
     * Sized integer types registered in `newTypeChecker` (`08_typechecker_core.nim`):
       * `int8` (`intBits: 8, isUnsigned: false`)
       * `uint8` (`intBits: 8, isUnsigned: true`), and `byte` is an exact alias of `tUInt8` (`tc.types["byte"] = tUInt8`, `$` prints `"byte"` or `"uint8"` consistently — see item 2)
       * `int16` (`16, false`), `uint16` (`16, true`)
       * `int32` (`32, false`), `uint32` (`32, true`)
       * `uint64` (`64, true`), and `uint` aliases `tUInt64`
     * Sized float type: `float32` (`kind: tkFloat, intBits: 32`).
2. **Type identity, `$` formatting, and ergonomic compatibility with `int` / `float`:**
   * `$` on `NType` (`04_types_ast.nim`):
     * For `tkInt`: if `intBits == 0`: `"int"`; if `isUnsigned and intBits == 8`: `"byte"`; elif `isUnsigned`: `"uint" & $intBits`; else: `"int" & $intBits`.
     * For `tkFloat`: if `intBits == 32`: `"float32"`; else: `"float"`.
   * `sameType(a, b)` (`08_typechecker_core.nim`): compares `a.intBits == b.intBits and a.isUnsigned == b.isUnsigned` when both are `tkInt` or both are `tkFloat`. Thus `byte` and `uint8` are the exact same `NType`, while `byte`, `int16`, `int32`, and `int` are distinct types (so `seq[byte]` is distinct from `seq[int]`, and procs can overload on `byte` vs `int`).
   * **Ergonomic literal & arithmetic rules (so sized types are pleasant to use):**
     * **Integer literal coercion (`intLitToSized`, 10):** Just as `intLitToFloat` converts an `ekInt` literal (and `-ekInt`) where a `float` is expected, an `ekInt` literal converts in place where a sized integer (`byte`, `int16`, `int32`, etc.) is expected (`var b: byte = 255`, `var xs: seq[byte] = @[1, 2, 3]`, `b == 0xFF`, `b + 1`), raising a compile-time `TypeError` ("out of range for <type>") if the literal value is outside that type's range (e.g. `var b: byte = 300`).
     * **Arithmetic & bitwise operators on sized integers (`10_typechecker_expr.nim`):** `+ - * div mod and or xor shl shr ashr == != < <= > >=` accept two operands of the SAME sized integer type (or one sized integer and an `int` literal, via `intLitToSized`) and yield that sized type (using the existing `fboAddInt` etc.).
     * **Explicit conversion builtins (`09`, `13`):** `byte(x)`, `uint8(x)`, `int8(x)`, `int16(x)`, `uint16(x)`, `int32(x)`, `uint32(x)`, `int64(x)`, `uint64(x)`, `uint(x)`, `float32(x)`, `float64(x)`:
       * Converting from any integer/float/bool/enum/string masks or truncates to the target width using two's complement bit representation for unsigned/signed wrapping (`toU8(n) = n and 0xFF`, `toI8(n) = int(cast[int8](n and 0xFF))`, `toI16(n) = int(cast[int16](n and 0xFFFF))`, `toU16(n) = n and 0xFFFF`, `toI32(n) = int(cast[int32](n and 0xFFFFFFFF'i64))`, `toU32(n) = n and 0xFFFFFFFF'i64`, `toF32(f) = float(float32(f))`), and `int(x)` / `float(x)` accept any sized integer/float.
     * **Generic constraints (`satisfiesConstraint`, 10):** `SomeInteger`, `SomeNumber`, and `Ordinal` already check `t.kind == tkInt`, so all sized integers automatically satisfy them! `sortableType` (09) and Table/Set keys also check `tkInt`/`tkFloat` and work automatically.
3. **Hex string escapes `\xHH` and numeric literal suffixes (`06_lexer.nim`):**
   * In `readEscapedStr` (`06_lexer.nim`): add `of \'x\', \'X\':` that reads exactly 2 hex digits (`0..9, a..f, A..F`) and appends `chr(val)` (raises `SyntaxError` if not followed by 2 hex digits). This makes `"\x00\xFF"` work in double- and single-quoted strings and interpolated strings.
   * In number tokenization (`06_lexer.nim`): after reading an integer or float literal (`42`, `0xFF`, `3.14`), if the cursor is at `'` (optional) followed immediately by a type suffix `u8`, `i8`, `u16`, `i16`, `u32`, `i32`, `u64`, `i64`, `f32`, `f64` (e.g. `0xFF'u8`, `0xFFu8`, `100'i32`, `1.5'f32`), consume the suffix and emit it as a call or tagged literal (cleanest zero-AST-change trick: the lexer emits the 4 tokens `<type>(<number>)`, e.g. `uint8 ( 0xFF )`, just as `f"x"` emits `f ( "x" )`! That way the parser, type checker, and VM handle `0xFF'u8` and `1.5'f32` with zero new `TokKind` or `ExprKind`!).
4. **Pure-Nim binary & stream engine (`src/03e_binary.nim`):**
   * Included in `nash.nim` right after `03d_glob.nim` (before `04_types_ast.nim`).
   * Holds pure-Nim implementations of:
     * Hex & Base64: `binToHex`, `binFromHex`, `binBase64Encode`, `binBase64Decode`.
     * Endian pack/unpack: `binPackInt(val: int, bytes: int, le: bool): array/seq`, `binUnpackInt(buf: string, offset: int, bytes: int, le: bool, signed: bool): int`, `binPackFloat32/64`, `binUnpackFloat32/64`.
     * `FileStream` handle registry: a `FileStreamObj` wrapping Nim's `File` (opened with `fmRead`, `fmWrite`, `fmReadWrite`, `fmReadWriteExisting`, `fmAppend`), managed in a table/seq by integer handle ID (`streamOpen`, `streamClose`, `streamReadBytes`, `streamReadStr`, `streamReadLine`, `streamWriteBytes`, `streamWriteStr`, `streamFlush`, `streamSeek`, `streamTell`, `streamAtEnd`, `streamSize`).
5. **`FileStream` type representation (like `DateTime` in `04b_times.nim`):**
   * Registered in `newTypeChecker` (`08`) as `tFileStream = NType(kind: tkObject, objName: "FileStream", isRef: true, objFields: @[ObjectFieldDef(name: "id", typ: tInt), ObjectFieldDef(name: "path", typ: tStr), ObjectFieldDef(name: "mode", typ: tStr), ObjectFieldDef(name: "closed", typ: tBool)])`.
   * Because `isRef == true`, `var fs: FileStream = nil`, `fs == nil`, and `isNil(fs)` work out of the box!
   * All `FileStream` builtins and binary builtins are **core** builtins (always available without `import`, matching `readFile`/`writeFile` and Decision A of Section 20). All file/stream I/O builtins are added to `impureBuiltins` (`10_typechecker_expr.nim`) so `func` purity is enforced.

6. **Packed `seq[byte]` (21.8 round C2, rev 104):** a `SeqRef` is in one of two modes: ordinary (`data: seq[Val]`) or packed (`isPacked`, the elements are the chars of `buf`, `data` is empty). The mode is a representation, not a type: `Val`, `ValKind` and the checker do not know it, every reader accepts both modes, and a packed seq that is given a value that is not 0..255 is converted to the ordinary mode in place (`sqUnpack`). Packed values are created only by code that knows the static type `seq[byte]` (`newBytesVal` from `bytesToVal`, `defaultVal`, the `ekSeqLit` branch of `evalExpr`, and `sqSliceVal` / `sqConcatNew` / `cloneDeep` / `sqAssign` which keep a packed source packed). `Val ==` compares a packed seq with an ordinary one element by element.

### 21.3 Complete API Summary by Round

| Category | Builtin / Feature | Signature & Behaviour | Round |
|---|---|---|---|
| **Types** | `byte`, `uint8`, `int8`, `int16`, `uint16`, `int32`, `uint32`, `int64`, `uint64`, `uint`, `float32`, `float64` | Built-in types (`byte` = `uint8`, `int64` = `int`, `float64` = `float`, `uint` = `uint64`) | 1 |
| **Literals** | `"\xHH"`, `0xFF\'u8`, `42\'i32`, `1.5\'f32` | 2-digit hex escape in strings; Nim numeric type suffixes (`\'u8`, `\'i8`, `\'u16`, `\'i16`, `\'u32`, `\'i32`, `\'u64`, `\'i64`, `\'f32`, `\'f64`, with or without `\'`) | 1 |
| **Conversions** | `byte(x)`, `uint8(x)`, `int8(x)`, `int16(x)`, `uint16(x)`, `int32(x)`, `uint32(x)`, `int64(x)`, `uint64(x)`, `uint(x)`, `float32(x)`, `float64(x)` | Convert int/float/bool/enum/string to the target sized type (integers mask/wrap to bit width; strings parse and range-check) | 1 |
| **Byte / String** | `toBytes(s: string): seq[byte]` / `fromBytes(bs: seq[byte]): string` | Convert raw string bytes to `seq[byte]` and back (0..255 masked) | 2 |
| **Hex & Base64** | `toHex(x: string \| seq[byte] \| int, len: int = 0): string`, `fromHex(s: string): seq[byte]`, `base64Encode(x: string \| seq[byte]): string`, `base64Decode(s: string): seq[byte]`, `base64DecodeStr(s: string): string` | Hex and Base64 encoding/decoding (`fromHex` / `base64Decode*` raise `ValueError` on invalid input) | 2 |
| **Bitwise Utils** | `bitnot(x: int): int`, `bswap16(x: int): int`, `bswap32(x: int): int`, `bswap64(x: int): int`, `rotl32(x, n: int): int`, `rotr32(x, n: int): int` | Bitwise byte-swap and 32-bit bit rotation helpers | 2 |
| **Binary Pack** | `packU16LE`, `packU16BE`, `packI16LE`, `packI16BE`, `packU32LE`, `packU32BE`, `packI32LE`, `packI32BE`, `packU64LE`, `packU64BE`, `packI64LE`, `packI64BE`, `packF32LE`, `packF32BE`, `packF64LE`, `packF64BE` | `(v: int \| float): seq[byte]` — serialize number into 2, 4, or 8 bytes in Little- or Big-Endian order | 2 |
| **Binary Unpack** | `unpackU16LE`, `unpackU16BE`, `unpackI16LE`, `unpackI16BE`, `unpackU32LE`, `unpackU32BE`, `unpackI32LE`, `unpackI32BE`, `unpackU64LE`, `unpackU64BE`, `unpackI64LE`, `unpackI64BE`, `unpackF32LE`, `unpackF32BE`, `unpackF64LE`, `unpackF64BE` | `(buf: seq[byte] \| string, offset: int = 0): int \| float` (`unpackU64LE` / `unpackU64BE`: `uint64`, rev 98) — read 2, 4, or 8 bytes at `offset` (raises `IndexDefect` if out of bounds) | 2 |
| **Whole-File Bytes** | `readBytes(path: string, offset: int = 0, count: int = -1): seq[byte]`, `writeBytes(path: string, data: seq[byte])`, `appendBytes(path: string, data: seq[byte])` | Read whole file (or slice from `offset` of `count` bytes) as `seq[byte]`; write/append `seq[byte]` to file | 3 |
| **FileStream** | `openStream(path: string, mode: string = "rb"): FileStream`, `close(fs: FileStream)`, `flush(fs: FileStream)`, `atEnd(fs: FileStream): bool`, `getPosition(fs: FileStream): int`, `setPosition(fs: FileStream, pos: int)` (alias `seek`), `streamSize(fs: FileStream): int` | Open file stream (`"r"`, `"rb"`, `"w"`, `"wb"`, `"a"`, `"ab"`, `"r+"`, `"rb+"`, `"w+"`, `"wb+"`); seek/tell/EOF/close (`IOError` on failure or closed stream) | 3 |
| **Stream R/W** | `readStreamBytes(fs: FileStream, count: int): seq[byte]`, `readStreamStr(fs: FileStream, count: int): string`, `readStreamLine(fs: FileStream): string`, `readStreamAllBytes(fs: FileStream): seq[byte]`, `writeStreamBytes(fs: FileStream, data: seq[byte])`, `writeStreamStr(fs: FileStream, s: string)` | Chunked binary and text reading/writing on an open `FileStream` | 3 |

### 21.4 Work Plan: 4 Rounds (sized for single free-tier AI chat sessions)

Each round is scoped to touch a small set of files and generate ~180–260 lines of patch code so any assistant (Claude, ChatGPT, Gemini) can complete the entire patch + tests + `ARCHITECTURE.md` update in one response without hitting output token limits.

* **Round 1 — `bin-1-types-literals`: `byte`/`uint8` & sized numeric types, `\xHH` string escapes, literal suffixes (`'u8` etc.) & conversion builtins.**
  * **What it does:**
    1. In `04_types_ast.nim`: add `intBits: int` and `isUnsigned: bool` to `NType`; define `tInt8`, `tUInt8` (`byte`), `tInt16`, `tUInt16`, `tInt32`, `tUInt32`, `tUInt64`, `tFloat32`; update `$` on `NType`.
    2. In `06_lexer.nim`: add `\xHH` hex escape to `readEscapedStr`; in number lexing, recognize `'u8`, `'i8`, `'u16`, `'i16`, `'u32`, `'i32`, `'u64`, `'i64`, `'f32`, `'f64` (and without `'`, e.g. `0xFFu8`) and emit `<typeName> ( <numberToken> )`; add the new type names to `nashTypeNames()`.
    3. In `08_typechecker_core.nim`: register `byte`, `uint8`, `int8`, `int16`, `uint16`, `int32`, `uint32`, `int64`, `uint64`, `uint`, `float32`, `float64` in `newTypeChecker`; update `sameType` to compare `intBits` and `isUnsigned`.
    4. In `09_typechecker_builtins.nim`, `10_typechecker_expr.nim`, `13_vm_builtins.nim`, `16_runner_docs.nim`: add `intLitToSized` coercion in `10` (for binary ops, `var`/`let` init, assignments, seq literals, comparisons, `case` patterns); add conversion builtins `byte`, `uint8`, `int8`, `int16`, `uint16`, `int32`, `uint32`, `int64`, `uint64`, `uint`, `float32`, `float64` in `09`, `13`, and `16` (`NashBuiltinTypes`, `NashBuiltinFuncs`, `BuiltinDocs`).
  * **Files maintainer MUST send for Round 1:**
    1. `src/04_types_ast.nim`
    2. `src/06_lexer.nim`
    3. `src/08_typechecker_core.nim`
    4. `src/09_typechecker_builtins.nim`
    5. `src/10_typechecker_expr.nim`
    6. `src/11_typechecker_stmt.nim`
    7. `src/13_vm_builtins.nim`
    8. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n400`–`n405` (`byte`/`uint8` & sized types, `\xHH` escapes, `'u8`/`'i32`/`'f32` suffixes, wrapping/conversion functions, `seq[byte]`, overloading on `byte` vs `int`, range error on out-of-bounds literal `var b: byte = 300`).

* **Round 2 — `bin-2-bytes-pack`: `src/03e_binary.nim`, `toBytes`/`fromBytes`, Hex, Base64, Bitwise helpers & Endian Pack/Unpack.**
  * **What it does:**
    1. Create `src/03e_binary.nim` and include it in `nash.nim` after `03d_glob.nim`.
    2. Implement `toBytes`, `fromBytes`, `toHex`, `fromHex`, `base64Encode`, `base64Decode`, `base64DecodeStr`, `bitnot`, `bswap16`, `bswap32`, `bswap64`, `rotl32`, `rotr32`, and the `pack*` / `unpack*` family (`U16`, `I16`, `U32`, `I32`, `U64`, `I64`, `F32`, `F64` in `LE` and `BE`).
    3. Wire typing in `09_typechecker_builtins.nim`, runtime in `13_vm_builtins.nim`, and docs in `16_runner_docs.nim`.
  * **Files maintainer MUST send for Round 2:**
    1. `nash.nim`
    2. `src/04_types_ast.nim`
    3. `src/09_typechecker_builtins.nim`
    4. `src/13_vm_builtins.nim`
    5. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n406`–`n411` (`toBytes`/`fromBytes` round-trip with binary data, `toHex`/`fromHex`, `base64Encode`/`base64Decode`, `bswap*`/`rotl32`/`rotr32`, `pack*`/`unpack*` LE/BE on both `seq[byte]` and `string`, error tests on invalid hex/base64 and unpack out-of-bounds).

* **Round 3 — `bin-3-file-streams`: `readBytes`/`writeBytes`/`appendBytes` & `FileStream` random-access/chunked I/O.**
  * **What it does:**
    1. Extend `src/03e_binary.nim` with the `FileStream` handle table and stream operations (`openStream`, `close`, `flush`, `atEnd`, `getPosition`, `setPosition`, `seek`, `streamSize`, `readStreamBytes`, `readStreamStr`, `readStreamLine`, `readStreamAllBytes`, `writeStreamBytes`, `writeStreamStr`).
    2. Register `FileStream` (`tFileStream`, `tkObject` with `isRef = true`) in `08_typechecker_core.nim` (`newTypeChecker`).
    3. Wire `readBytes`, `writeBytes`, `appendBytes`, and all `FileStream` builtins in `09_typechecker_builtins.nim` (Note: `close` is already a builtin for `Process`; extend its `of "close":` branch in `09` and `13` to accept `Process` OR `FileStream`!), `10_typechecker_expr.nim` (`impureBuiltins`), `13_vm_builtins.nim`, and `16_runner_docs.nim`.
  * **Files maintainer MUST send for Round 3:**
    1. `src/03e_binary.nim`
    2. `src/08_typechecker_core.nim`
    3. `src/09_typechecker_builtins.nim`
    4. `src/10_typechecker_expr.nim`
    5. `src/13_vm_builtins.nim`
    6. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n412`–`n417` (`readBytes`/`writeBytes`/`appendBytes` with partial offset/count, `openStream` read/write/seek/tell/atEnd, chunked reading loop, `defer: fs.close()`, `Process.close` still works alongside `FileStream.close`, error tests on missing file / reading closed stream / calling in `func`).
  * **Status:** done in rev 92 (333 tests green). The delivered tests n412-n417 cover the whole-file bytes, a write / reopen / random-access round trip, `readStreamLine`, the `r+` and `a` modes, use after `close`, an unknown mode and a type error; `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func` are not covered yet (see section 15).

* **Round 4 — `bin-4-repl-manual`: REPL completion, highlighting, `:full_help` manual & end-to-end binary tests.**
  * **What it does:**
    1. In `19_completion.nim`: add `FileStreamMethods` for `FileStream`, add binary/hex/base64/unpack methods to `StrMethods` and `SeqMethods` (when `seqElem` is `byte`), and verify UFCS completion.
    2. In `24_repl_loop.nim`: hide built-in types (`byte`, `uint8..uint64`, `float32..float64`, `FileStream`) from `:types` listing (which lists only user-defined types).
    3. In `22_pager_manual.nim`: update `ManualSource` (Sections 3, 4, 7, 10, 13) to document `\xHH`, numeric suffixes, `byte`/sized types, binary packing, and `FileStream` I/O (keeping every line <= 78 cols per `check_sync.py` check 6).
    4. Add end-to-end binary format tests (parsing a real binary header + in-place binary patching via `FileStream`).
  * **Files maintainer MUST send for Round 4:**
    1. `src/16_runner_docs.nim`
    2. `src/17_repl_highlight.nim`
    3. `src/19_completion.nim`
    4. `src/22_pager_manual.nim`
    5. `src/24_repl_loop.nim`
    6. `tools/check_sync.py`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n418`–`n420` (end-to-end binary header builder/parser & stream patching + REPL completion check).
  * **Status:** done (rev 93 source, confirmed green in rev 94: 336 passed, 0 failed, 0 skipped; check_sync in sync). Tests: n418, n419, n419b in `tests/new`, n420 in `tests/repl`. `16` and `17` needed only the highlighter edit (17); `16` was sent and needed no change.

### 21.5 Effort and risk summary

| Round | New / changed files | Hotspots | Size | Main risk & mitigation |
|---|---|---|---|---|
| 1 | 8 changed | 04, 06, 08, 10, 16 | medium | Numeric suffix lexing (`0xFF'u8`) and `intLitToSized` coercion: emitting `<type>(<lit>)` in the lexer avoids any parser/AST change; keep `sameType` strict for non-literals so overloading works |
| 2 | 1 new (`03e`) + 4 changed | 09, 13, 16 | medium | Endian sign-extension for 16/32-bit signed unpack: use `cast[int16]` / `cast[int32]` in `03e_binary.nim` and test negative values thoroughly |
| 3 | 6 changed | 08, 09, 10, 13, 16 | medium | `close` builtin name is shared with `Process`: extend the existing `of "close":` branch in `09` and `13` (and update the single `BuiltinDocs` row in `16` to `close(h: Process \| FileStream)`) so `check_sync.py` sees no duplicate label |
| 4 | 5 changed | 19, 22, 24 | small | `ManualSource` 78-column limit: verify every edited manual line length <= 78 characters |

### 21.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-binary-plan` | delivered (rev 87, base `cae66d0`) | — | Section 21 architecture, rationale & 4-round plan |
| 1 | `bin-1-types-literals` | done (rev 88 source, confirmed green in rev 89: 317 passed, check_sync in sync; base `cae66d0`) | n400, n401, n402, n402b, n403, n404, n405, n405b, n405c | Send: `04, 06, 08, 09, 10, 11, 13, 16, ARCHITECTURE.md, interfaces.txt, tools.txt`. Notes for round 2: the helpers `wrapToBits` (13), `litToSized` / `litFitsDeep` / `wrapSized` (10) and `isSizedInt` / `isSizedNum` (04) exist; `toBytes` / `pack*` should return `seq[byte]` (type `byte`); `unpack*` take `seq[byte]` or `string`; `add`, `chr`, `toHex` do not coerce literals yet (see section 15) |
| 2 | `bin-2-bytes-pack` | done (rev 90 source, confirmed green in rev 91: 327 passed, check_sync in sync with 306 typed / 312 rows; base `8818ca2`, branch `dev-byte_uint8`) | n406, n407, n408, n409, n410, n411, n411b, n411c, n411d, n411e | Done: see rev 90 and section 9 (binary helpers). Notes for round 3: `bytesToVal` / `valToBytes` / `binWindow` (13) are the seq[byte] <-> string glue to reuse for `readBytes` / `writeBytes` / `readStreamBytes`; `isBytesArg` (09) accepts `seq[byte]` or a literal seq; `BinError.excName` is the way to raise a Nash exception from 03e; `BuiltinDocs` category `Binary` is new (round 4: check that `:help` / the manual list it); round 3 should send `03e, 08, 09, 10, 13, 16` plus `nash.nim` is NOT needed (03e is already included) |
| 3 | `bin-3-file-streams` | done (rev 92 docs, confirmed green: 333 passed, check_sync in sync with 322 typed / 328 rows; base `8818ca2`, branch `dev-byte_uint8`) | n412, n413, n414, n415, n416, n417 | Done: see rev 92 and section 9 (FileStream). Notes for round 4: `BuiltinDocs` category `File I/O` now holds the 16 new rows (the manual and `:help` should list them); `FileStream` is in `NashBuiltinTypes` (16); `06` was not part of round 3, so check whether `nashTypeNames()` needs it too; completion has no `FileStreamMethods` yet: add it in 19 (methods: `close`, `flush`, `atEnd`, `getPosition`, `setPosition`, `seek`, `streamSize`, `readStreamBytes`, `readStreamStr`, `readStreamLine`, `readStreamAllBytes`, `writeStreamBytes`, `writeStreamStr`; fields `id`, `path`, `mode`, `closed`) and hide `FileStream` from `:types` (24); `interfaces.txt` lacks the new procs of 03e (`binStream*`, `binReadFileSlice`), 08 (`isFileStreamType`) and 13 (`fileStreamToVal`, `isFileStreamVal`) until the maintainer regenerates it; round 4 should add the tests that round 3 left out (see section 15). Send: `16, 17, 19, 22, 24, tools/check_sync.py, ARCHITECTURE.md, interfaces.txt` |
| 4 | `bin-4-repl-manual` | done (rev 93 source, confirmed green in rev 94: 336 passed, 0 failed, 0 skipped; check_sync in sync with 322 typed / 328 rows; base `ef865ea`, branch `dev-byte_uint8`) | n418, n419, n419b, n420 | Files: `17 (hlNumSuffixLen, hex / suffix numbers), 19 (BinStrMethods, BinSeqMethods, BinUnpackMethods, FileStreamMethods, isByteType), 22 (ManualSource 1, 3, 4, 7, 13), 24 (:types), tools/check_sync.py (check 8), ARCHITECTURE.md`; `16` needed no edit; `interfaces.txt` needs regeneration (new `isByteType` in 19, `hlNumSuffixLen` in 17). Assumptions (n419b's substring `openStream`; `readBytes` of a missing file is an IOError) held in the green run. Section 21 is finished |

### 21.7 How to continue in a fresh chat (AI Hand-off Protocol)

When starting a fresh chat for Round `N`:
1. **Maintainer gives the AI:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt` (`patch_engine.py`, `patch_template.py`, `check_sync.py`), and the exact files listed for Round `N` in 21.4/21.6, with the prompt: *"ทำ Round N (`bin-N-...`) ของ Section 21 ใน ARCHITECTURE.md"*.
2. **The AI must:**
   * Read Sections 0, 10, 14, and 21 of `ARCHITECTURE.md` first.
   * Verify the base commit hash and check that all required files for Round `N` are present (if any file is missing, stop and ask — rule R7/R10).
   * Implement ONLY Round `N`'s scope (rule R4) and obey R9 strictly (no new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, or `TokKind` enum members).
   * Run the pre-flight checklist of 14.6 (verify no duplicate `of "name":` labels in `09`/`13` and every new builtin has a well-formed one-line `BuiltinDocs` row in `16` and is in `NashBuiltinFuncs`).
3. **Deliver** one self-contained patch script `tools/patch_bin<N>_<topic>.py` containing the code edits, new tests (`tests/new/n4XX_*.nash` + `.expected`) via `p.new_file(...)`, and the update to `ARCHITECTURE.md` (revision line, history, 21.6 status board, and notes for Round `N+1`), followed by the standard **HAND-OFF NOTE** (14.5).


### 21.8 Hardening and performance follow-up: rounds A, B, C — review, decisions, plan and status

**Read this subsection first when you start or continue any of the rounds below in a fresh chat.** It is the shared memory of this follow-up (rule R8: every round's patch MUST update 21.8.7 and any finding or decision here that changed). Section 21 rounds 1-4 and rev 96 are finished; this is new work on top of them.

**Origin and trust level.** After rev 96 the maintainer had an independent review (by Gemini) of `03e, 04, 05, 06, 08, 09, 10, 13, 16` and this file. The author of this subsection re-read the relevant code at base `95df045` (branch `dev-byte_uint8`). **Nothing was compiled or run**: statuses below say what was read in the source (VERIFIED), what the file already lists as a known limitation (DOCUMENTED) and what is only a claim (UNVERIFIED). The author of each round re-verifies the findings of his round before coding (R7).

#### 21.8.1 Findings

| # | Finding | Status | Round |
|---|---|---|---|
| 1 | Typed JSON decoding has no range check for sized integers: the `tkInt` branch of `jsonNodeToTypedVal` and of `fjpParseTypedVal` (05) builds `Val(vInt: int(...))` without looking at `intBits` / `isUnsigned`, so `fromJson("999999", byte)` yields a byte that is 999999; Table keys use `parseInt(k)` the same way | VERIFIED | A |
| 2 | A JSON integer above `high(int)` cannot be read as `uint64` (reviewer: `fjpParseNumberToken` reports it as a float, so the error is "JSON expected int"); no `vUns` is set on the typed path | typed path VERIFIED, `fjpParseNumberToken` behaviour UNVERIFIED (the author of A reads it) | A |
| 3 | `defaultVal` (05) returns `Val(kind: vkInt, vInt: 0)` for every `tkInt`, so `var u: uint64` starts without `vUns` | VERIFIED | A |
| 4 | `unpackU64LE` / `unpackU64BE` return a plain `int` (flagless), so a value above 2^63-1 prints negative until it is wrapped in `uint64(...)` | design of round 2 (DOCUMENTED); the effect is the reviewer's claim | A (D4) |
| 5 | `shr` on a signed sized type: `nashShr` (14) shifts the sign-extended 64-bit slot, then `wrapSized` cuts to the width again, so `int8(-1) shr 1` is `-1` (Nim: `127`) | VERIFIED and DOCUMENTED (15: "`shr` on a signed sized type shifts the sign-extended value") | A (D5) |
| 6 | The lexer rewrites `300'u8` to `uint8(300)`, which wraps to `44` silently, while `var b: byte = 300` is a compile-time TypeError | VERIFIED and DOCUMENTED (15) | A (D3) |
| 7 | Float -> integer in the conversion builtins (`of "byte", ... "uint64"` and `of "int", "parseInt"` in 13) uses `int(v.vFloat)`: undefined for NaN, infinities and values outside the 64-bit range; `uint64(1e20)` raises RangeDefect but `uint64(-1.0)` wraps: not symmetric | VERIFIED | A (D6) |
| 8 | `toHex(int8(-1))` prints 16 digits: the type is erased at run time | DOCUMENTED (15) | A (D7) |
| 9 | Hex literal above `high(int)` with a `'u64` suffix goes through `parseHexInt` (06), whose behaviour depends on the Nim version | UNVERIFIED; rev 96 claims `0xFFFFFFFFFFFFFFFF'u64` is accepted (n421b): verify with the maintainer's Nim, change only if a test fails | A (check) |
| 10 | `==` / `hash` on `Val` ignore `vUns` | VERIFIED, but NOT a bug: see D2 | none |
| 11 | Arithmetic on a sized type is `wrapSized`: the node becomes an `ekCall` of the conversion builtin, so every `+ - *` on a `byte` goes through `evalBuiltin` and its string `case` | VERIFIED; the reviewer's "3-5 times slower than int" is UNVERIFIED (measure first, see B) | B |
| 12 | `seq[byte]` is a `SeqRef` with `data: seq[Val]`; `bytesToVal` (13) builds one `Val` per byte. `Val` is a variant object whose widest branch (`vkEnum`: an int and an `NType` reference) is 16 bytes, so the expected `sizeof(Val)` is 24 bytes per element (24 times the data); NOT measured: C1 prints `sizeof(Val)` first | VERIFIED by reading, size not measured; fixed by C2 for the producers of I4 (rev 104, memory to be measured) | C |
| 13 | Occurrences of `vSeq` in the files of the pack seen by the author: 04 (1), 05 (22), 13 (79), 14 (15), 15 (13), 17 (3); the files `07`, `12`, `18` and later were not seen | VERIFIED counts (they include places that only build a seq) | C |

**Re-verification by the author of round A (rev 98, base `95df045`, read in the sources, not compiled):** findings 1, 3, 5, 6, 7 and 8 are as described. Finding 2: `fjpParseNumberToken` falls through to `parseFloat` for an integer token above `high(int64)` (it returns `isFlt = true`), so the typed int path reported "JSON expected int"; round A reads such a token from the text. Finding 4 and the D4 consequences: only n410 uses `unpackU64*` among the tests the maintainer grepped. Finding 9: not touched (`parseHexInt` is only used for the literal that follows the suffix check; the range check of the suffix uses its own digit loop `litMagnitude`, so it does not depend on the Nim version); run n421 / n421b and the new n426 on the maintainer's Nim 2.4.

#### 21.8.2 Design decisions (do not "fix" these, section 10 style)

* **D1 — R9 holds.** New fields on `Expr` (B) and on `SeqRef` (C) are allowed; no new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, `TokKind` or `FastBinOp` member.
* **D2 — `vUns` stays advisory.** `==` and `hash` on `Val` do not read it. It can be lost (rev 96, 15), so an equality that depends on it would make equal numbers unequal; the static types already keep `Table[int, _]` and `Table[uint64, _]` apart. Round A makes the flag appear in more places (`defaultVal`, `unpackU64*`, JSON); it never makes the flag part of a value's identity.
* **D3 — A suffixed literal out of range is a compile error.** `300'u8` (and `256u8`, `0x1FF'u8`, `-129'i8`, `32768'i16`, ...) is a LexerError in 06; the explicit conversion `byte(300)` keeps wrapping, as designed. Signed edge: `-128'i8` is valid, so the check must know about the unary minus in front (the lexer emits `-` and `int8(128)` as separate tokens): accept the magnitude `2^(bits-1)` only directly after a unary minus. `-5'i8` of n403 must keep passing.
* **D4 — `unpackU64LE` / `unpackU64BE` return `uint64`** (flag set). This is a breaking change for scripts that assign the result to an `int` (write `int(...)`); `unpackU8/I8/U16/I16/U32/I32` stay `int`. Check tests and docs for uses.
* **D5 — `shr` on a signed sized integer is a logical shift of the value's own width** (`int8(-1) shr 1 == 127`, like Nim); `ashr` is unchanged; unsigned sized types and `uint64` are already right. Implementation: mask to the width before the shift, then the normal wrap (rewrite in 10; no VM change). This changes the behaviour written in 15 and in the manual: update both.
* **D6 — Float -> integer conversions are defined for every input.** Truncate toward zero, then follow the integer path (so `byte(300.7)` wraps like `byte(300)`, `uint64(-1.0)` equals `uint64(-1)`); NaN, infinities and values outside the 64-bit range (`-2^63 .. 2^63-1`, for `uint64` `-2^63 .. 2^64-1`) raise `RangeDefect`, for the sized types, `int`, `parseInt`-from-float alike.
* **D7 — `toHex(x)` without `len` takes the width from the static type** (2 digits for 8 bits, 4, 8, and 16 for `uint64`; refined in rev 98: a plain `int` keeps the shortest even form, so `toHex(255)` stays `ff`, see the decision log). The checker supplies it (like `u64div` it is an internal rewrite; no new `ExprKind`); an explicit `len` is unchanged. Runtime stays type-erased.
* **D8 — Packed `seq[byte]` is a representation, not a type.** `SeqRef` gets a mode flag and a `string` buffer. Invariants for C2: (I1) in packed mode `data` is empty and the bytes are in the buffer; (I2) the elements are `0..255` (so no `vUns`); (I3) the flag is an optimisation: EVERY reader accepts both modes, so a producer that forgets to set it is only slower, never wrong; (I4) only code that knows the static type `seq[byte]` creates packed values (`toBytes`, `readBytes`, `readStreamBytes`, `readStreamAllBytes`, `fromHex`, `base64Decode`, `pack*`, `defaultVal` and literals of type `seq[byte]`); (I5) the common operations (length, index read / write, slice, `&`, `add`, `for`, `valToBytes`, printing, JSON, `==`, clone) work on the buffer; rare operations (`sort`, `reversed`, `mitems`, generic callbacks) may first convert the SeqRef to the normal mode IN PLACE (it is a shared reference, so this is safe) — a documented fallback, never the path of the common operations. Only 8-bit elements are packed; `seq[int]`, `seq[uint16]` and friends keep 24 bytes per element.
* **D9 — Order and size.** A, then B, then C; one patch and one fresh chat per round (14.5, 21.7); C is two patches (C1 refactor without behaviour change, C2 the representation); B and C both touch `14`, so they are never open at the same time. Each round must leave `run_tests.py` and `check_sync.py` green.

#### 21.8.3 Round A — `bin-5-hardening` (correctness; small, low risk, the most valuable)

* **Scope:**
  1. (finding 1, 2) 05: range-check sized integers in the typed JSON decoders (`jsonNodeToTypedVal`, `fjpParseTypedVal`) and in Table-key parsing: `RangeDefect` with the same wording style as the string conversions ("... is out of range for byte"); read `uint64` over the full `0 .. 2^64-1` and set `vUns`; a negative value for an unsigned type is an error; `float32` rounds to single precision.
  2. (3) 05: `defaultVal` sets `vUns` for `uint64` (`tkInt`, `isUnsigned`, `intBits >= 64`).
  3. (4, D4) 09 / 13: `unpackU64LE` / `unpackU64BE` typed `uint64` and flagged; fix the tests and docs that assumed `int`.
  4. (5, D5) 10: `shr` on a signed sized type masks to the width first.
  5. (6, D3) 06: LexerError for a suffixed literal out of range (decimal, hex, binary, octal); keep `-5'i8`, `0xFF'u8`, `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` valid.
  6. (7, D6) 13: defined float -> integer conversion (the `of "byte", ...` branch and `of "int", "parseInt"`).
  7. (8, D7) 09 / 10 / 13: `toHex` width from the static type.
  8. (9) check only: run n421b on the maintainer's Nim; change `parseHexInt` only if it fails (use an unsigned parse that works on that version).
  9. Docs (R8): `BuiltinDocs` rows (16) for `unpackU64LE` / `unpackU64BE` / `toHex`; the manual (22, keep lines <= 78 columns) where it describes `shr`, literal suffixes or `toHex`; known limitations (15) and the sized-numeric bullet (15), decision log (17), 21.8.7, revision and history. `Val ==` / `hash` are NOT changed (D2).
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, and `src/04_types_ast.nim`, `src/05_values_json.nim`, `src/06_lexer.nim`, `src/09_typechecker_builtins.nim`, `src/10_typechecker_expr.nim`, `src/13_vm_builtins.nim`, `src/16_runner_docs.nim`, `src/22_pager_manual.nim` (only if the author asks for it), plus the output of `grep -rln -e "300'u8" -e " shr " -e "toHex(" -e "unpackU64" -e "fromJson(" tests/` and the content of those test files (they are the ones the round can break: n401, n403, n405*, n406-n411, n421* are the first candidates). The version of the maintainer's Nim (`nim --version`).
* **Tests reserved:** `n422` fromJson range (one `# expect-error:` file per failing case: `n422b`, `n422c`), `n423` uint64 JSON round trip over the full range, `n424` default and unpacked uint64 print as unsigned, `n425` signed `shr`, `n426` suffixed literal out of range (`n426b`, `n426c`, `n426d`: one error per file), `n427` float conversions (including NaN / infinity errors), `n428` `toHex` widths.
* **Implementation notes (rev 98, for the next sessions):** 05 `jsonIntVal(neg, mag, t, what, line)` is the one range check of the typed JSON decoders (`jsonNodeToTypedVal`, `fjpParseTypedVal`, `jsonIntKey` for Table keys); `fjpParseTypedVal` reads a uint64 token above `high(int)` from the text because `fjpParseNumberToken` reports it as a float. 06 `litMagnitude` / `suffixedLitFits` / `litNegated`: the check runs when the suffix is read, before the token is emitted. 10: the signed `shr` rewrite wraps `binLeft` in an `ekBinary` `and` node (mask of the width) before `wrapSized`; the `toHex` width is appended to `e.callArgs` in the plain call path and in the method-call path (`x.toHex()`, also `x.toHex` through the dot rewrite). 13 `floatToIntSlot` is the float -> integer step of `byte`..`uint64`, `int`. Not done on purpose: `Val ==` / `hash` (D2); `parseHexInt` (finding 9) is untouched.
* **Risk and mitigation:** D4 and D5 change behaviour that tests may pin: the author lists every test he edits in the HAND-OFF NOTE; the lexer signed edge (D3) is the delicate part, so n426 includes `-128'i8` (valid) and `128'i8` (error).

#### 21.8.4 Round B — `bin-6-inline-wrap` (speed of sized arithmetic; no behaviour change)

* **Scope:** `wrapSized` (10) stops wrapping the node in an `ekCall` of the conversion builtin; instead the arithmetic node (`ekBinary`, `ekUnary`) carries two small fields on `Expr` (04): `wrapBits: int8` (0 none; 8, 16, 32 the width; 64 only the `uint64` flag; a negative marker such as `-32` for `float32`) and `wrapUns: bool`. `evalExpr` (14) applies the same two's-complement wrap as `wrapToBits` (13) once after the fast op (one comparison with 0 on the path of plain `int` / `float`), sets `vUns` for `uint64`, rounds for `float32`. `b += 1` is already `b = b + 1` (10), so it is covered. Results must be bit-for-bit identical to the old path: this round changes speed only.
* **Baseline (before the change, maintainer, `-d:danger`, best of the runs, seconds, 3000000 iterations):** int 0.638, byte 1.688, uint32 1.662, uint64 1.684, float 0.635, float32 1.609.
* **After (rev 100, same conditions):** int 0.648, byte 0.845, uint32 0.845, uint64 0.844, float 0.647, float32 0.795. The sized integer loops take about half the time (2.6-2.7 times the `int` loop before, 1.3 times now), `float32` went from 2.5 to 1.2 times `float`; `int` / `float` differ by under 2 percent.
* **Implementation notes (rev 100):** `evalExpr` (14) tests `e.wrapBits != 0` at the entry of the `ekUnary` / `ekBinary` cases and hands the node to `evalWrapped`; the plain fast ops are unchanged. checkExpr (10) clears `wrapBits` before it checks a node again. A compound assignment checks its target more than once: a checker rewrite that adds a literal or calls an internal builtin must set `Expr.lowered` (rev 102).
* **Note from round A (rev 98):** the signed `shr` of 10 now builds an `and` node (mask of the width) around `binLeft` before `wrapSized`; when the wrap moves into the node, keep that mask (it is part of the value, not of the wrap), and `toHex` of a sized int gets its width from the checker (`e.callArgs`), so it does not depend on `wrapSized`.
* **Method:** (1) FIRST add `tests/bench/` scripts (an `int` loop and the same loop on `byte`, `uint32`, `uint64`) and give the maintainer the timings before and after; the 3-5 times figure of the review is a guess. (2) The fast-op branches of `evalExpr` return directly, so the wrap goes at the entry of the `ekBinary` / `ekUnary` cases (a small inner proc), not at the end of each branch. (3) grep every other place that builds or recognises the old call (`wrapSized`, `sizedConvName`, constant folding, `ekCall` pattern matches) and keep them working.
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `src/13_vm_builtins.nim`, `src/14_vm_eval.nim`, `src/15_vm_exec.nim`, and the output of `grep -rn -e wrapSized -e sizedConvName -e fastOp src/ nash.nim` (for the files not sent), the numbers of a bench run on the current build.
* **Tests reserved:** all existing tests unchanged and green (n400-n428); `n430` a table of sized expressions (`+ - * and or xor not shl shr` on `byte`, `int16`, `uint32`, `uint64`, `float32`) whose expected output is produced by the OLD build before the patch.
* **Acceptance:** same output on every test; the bench shows the speed-up (target: a sized loop close to the `int` loop; report the numbers, do not promise them); the `int` loop is not slower by more than the measurement noise.

#### 21.8.5 Round C — packed `seq[byte]` (memory and bulk speed; two patches)

* **C1 — `bin-7a-seq-accessors` (refactor only, zero behaviour change).** Add accessor procs for `SeqRef` (length, get, set, add, slice, append, to / from a `seq[Val]`, clone) in 05 and route EVERY use of `.vSeq.data` / `SeqRef(data: ...)` outside the accessors through them (about 70 places that are not plain construction, plus the constructions that should become `newSeqVal(items)`). `echo sizeof(Val)` once and report it (finding 12). Acceptance: all tests green, no new behaviour, bench / memory numbers of `readBytes` of a 10 MB file recorded as the baseline (`/usr/bin/time -v`).
  * **Files:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/05_values_json.nim`, `src/13_vm_builtins.nim`, `src/14_vm_eval.nim`, `src/15_vm_exec.nim`, `src/17_repl_highlight.nim`, and EVERY other file listed by `grep -rl vSeq src/ nash.nim` (the author must ask for them if one is missing: R7, R10).
  * **Tests reserved:** none new (a pure refactor); `n440` only if the author adds an accessor edge case (empty seq, slice past the end).
* **C2 — `bin-7b-packed-bytes` (the representation, D8).** `SeqRef` gets the packed mode; switch the producers of I4; teach the common operations of I5 (the accessors of C1 make most of this local); implement the in-place conversion fallback and use it for the rare operations; `valToBytes` returns the buffer without a loop; `bytesToVal` is a single assignment. Update 21.2 (the seq representation), 15 (memory bullet) and the manual.
  * **Files:** the same set as C1 (after C1 is merged, so the maintainer sends the post-C1 versions) and the `grep -rl vSeq` list again.
  * **Tests reserved:** `n441` packed / unpacked equivalence (index, slice, `&`, `add`, `for`, `==`, `$`, JSON) on the same data, `n442` a `seq[byte]` of 100000 elements built by `readBytes` + modified in place, `n443` fallback operations (`sort`, `reversed`, `mitems`) on a packed seq, `n444` a `seq[byte]` produced by a generic path that does not set the flag (`map`, `filter`) behaves the same.
  * **Acceptance:** all tests green; the 10 MB `readBytes` measurement of C1 repeated: the element storage drops from about 24 to 1 byte per element (target: about 24 times less; report the real numbers).

**C1 as delivered (rev 103).** Accessor block before `func ==` in 05: templates `sqLen`, `sqGet`, `sqSet`, `sqAdd`, `sqAddAll`, `sqPop`, `sqDelete`, `sqInsert`, `sqHas`, `sqSame`, `sqElems`, `sqAssign`; iterator `sqItems`; `newSeqVal`; `sqBytes` (used by `valToBytes` and `binWindow`). After `cloneElems`: `sqSliceVal`, `sqConcatVal`. No `.vSeq.data` / `SeqRef(data: ...)` is left outside these blocks in 04, 05, 13, 14, 15, 17; the maintainer's `grep -rnE "vSeq|SeqRef" src/ nash.nim` showed no other file. `vSeq.shared` and reference comparison of `vSeq` stay direct (they do not read elements).

**Baseline before C1** (maintainer, `-d:danger`, `/usr/bin/time -v`; script `let b = readBytes("/tmp/big.bin")` + `echo b.len`, file of 10485760 random bytes): maximum RSS 260232 KB (about 25 bytes per input byte), user 0.08 s, system 0.11 s, elapsed 0.19 s, 64202 minor page faults. `sizeof(Val)`: not yet reported (`nim c -d:danger -d:nashSizeofVal ...`, then run any script).

**Notes for C2.**
* `sqGet` is a template over `data[i]`; in packed mode it has to build a `Val`, so it becomes an inline proc. `sqItems` then has to yield a built value: check that `lent Val` still compiles, or return `Val`.
* I5 lists `&` and `add` as common operations, but two sites still go through `sqElems` (which would unpack): `&=` in `applyAssignOp` (15) and the append branch of `add(seq, seq)` (13, together with `sqAddAll`). Give them their own accessors.
* `sqSliceVal`, `sqConcatVal`, `sqSame`, `sqHas` need a packed path and must also work when only one side is packed. `cloneDeep` (05) builds its copy with `newSeqVal`: keep a packed source packed.
* `bytesToVal` (13) is still the one-`Val`-per-byte producer.

**C2 as delivered (rev 104).** The accessor block of 05 now holds procs (not templates): `sqLen`, `sqGet`, `sqSet`, `sqAdd`, `sqPop`, `sqDelete`, `sqInsert`, `sqHas`, `sqSame`, `sqAppend` (replaces `sqAddAll`), `sqCopyElems`, `sqElems` (returns `lent seq[Val]`, converts a packed seq in place), `sqAssign`, `sqBytes`, `sqUnpack`, `sqPackable`, `sqIsPacked`; the template `sqEach` (replaces the iterator `sqItems`); `newSeqVal`, `newBytesVal`, `newBytesFromVals`, `byteVal`, `isByteInt`, `isBytesSeqType`; a forward declaration of `==` on `Val` (the seq procs compare `seq[Val]`). After `cloneElems`: `sqSliceVal`, `sqConcatNew` (`clone` true for `sqConcatVal`, false for `sqConcatRaw`, which keeps the old `&=` behaviour of sharing nested elements). `SeqRef` (04) gets `buf: string` and `isPacked: bool` (D1: fields only; about 24 bytes more per `SeqRef`, which matters only for programs with millions of tiny seqs). Producers that make a packed seq: `bytesToVal` (13: `toBytes`, `readBytes`, `readStreamBytes`, `readStreamAllBytes`, `fromHex`, `base64Decode`, `pack*`), `defaultVal` for `seq[byte]` (05), `ekSeqLit` with `isBytesSeqType(e.typ)` and byte elements (14). Operations that keep the mode: index read and write, `add`, `insert`, `pop`, `delete`, `add(seq, seq)`, `&`, `&=`, slice, `cloneDeep` / value copies, `sort` (through `sqAssign`), `in`, `==`, `for`, printing, JSON output, `valToBytes` / `binWindow` (a buffer copy). Everything else (`map`, `filter`, `sorted`, `reversed`, `deduplicate`, `zip`, typed JSON, `..` ranges) builds an ordinary seq (I3).
* **What was verified (without the whole code base).** The real text of the accessor block and of `sqSliceVal` / `sqConcatNew` was compiled on Nim 2.4.3 in a harness with stub `Val` / `SeqRef` / `NType` types and run against a `seq[int]` model: 3000 random sequences, 75000 operations (add / insert / delete / pop / set with bytes and non-bytes, `in`, append of packed / ordinary / the seq itself, slice, `&` in every mode combination, sort through `sqCopyElems` + `sqAssign`, `sqElems`, mixed equality, `sqBytes` windows, `sqEach`), in debug, in `-d:danger` and under AddressSanitizer: no difference. The edits to 13, 14, 15 and 17 and the four tests were NOT compiled or run: nothing of 04 / 05 / 13 / 14 / 15 / 17 was built together.
* **Confirmed green** (maintainer): 366 passed, 0 failed, 0 skipped.
* **Memory after C2** (maintainer, same script and command as the baseline): maximum RSS 24360 KB (baseline 260232 KB, 10.7 times less), user 0.00 s, system 0.01 s, elapsed 0.01 s (baseline 0.08 / 0.11 / 0.19), 5320 minor page faults (baseline 64202). The RSS includes the interpreter, so it is not the cost per element. The difference, 235872 KB for 10240 KiB of input, is about 23 bytes per element, which fits 24 -> 1 (inferred; `sizeof(Val)` itself was never printed). The 24360 KB still held the 10 MB of input twice for a moment: `bytesToVal` took a plain `string`, so `newBytesVal` copied what `binReadFileSlice` had returned (rev 108 makes the parameter `sink`). If a later measurement still shows about twice the input plus the interpreter, the next place to look is `binReadFileSlice` in `03e_binary.nim` (not sent so far).
* **Memory after `bin-7c-bytes-sink`** (maintainer, same script and command): maximum RSS 14024 KB (baseline 260232 KB, 18.6 times less; C2 alone 24360 KB), minor page faults 2760 (baseline 64202), elapsed 0.01 s. 14024 KB is the 10240 KiB of input once plus about 3.8 MB for the interpreter, so the transient second copy is gone and `binReadFileSlice` does not add one. The prediction of rev 108 (about 14 MB) held.
* **Not done in C2 (left for the maintainer's decision).** The manual (22) was not sent: if it says that a `seq[byte]` costs 24 bytes per element, change it as in the known-limitations bullet (15); `interfaces.txt` needs regeneration (the C1 templates became procs, new procs were added).

#### 21.8.6 What the three rounds do and do not give (expectations, not measurements)

* **Memory:** `seq[byte]` element storage 24 -> 1 byte (about 24 times less, plus a fixed header per sequence); a 10 MB file read with `readBytes` needs about 10 MB instead of about 240 MB (plus a transient copy while converting). `seq[int]`, `seq[uint16]`, `seq[Val]` of other types are NOT changed.
* **Speed:** A has none (correctness). B removes the builtin dispatch from sized arithmetic. C makes `toBytes` / `readBytes` / `fromHex` / `base64Decode` / `pack*` a single allocation and a buffer copy, and `valToBytes` free; an index read still builds a `Val` (a plain int, no heap), so per-element loops stay at interpreter speed.
* **Feature completeness (binary scripting):** after A-C Nash has sized integers with Nim semantics, literal suffixes, endian pack / unpack, hex / Base64, random-access `FileStream`, and compact byte buffers: comparable in function to Python's `bytes` / `bytearray` + `struct` for protocol work, file headers and small to medium binary files.
* **Not covered (possible later rounds, not planned):** native `crc32` / `sha256` / `md5` (needed for fast checksums and crypto: a script loop over bytes stays interpreter-slow), a `b"..."` bytes literal, zero-copy slice views (`memoryview`), packed `seq[uint16]` / `seq[int32]`, destructor-style auto-close of `FileStream` (needs `defer`), per-module type registries (section 15).

#### 21.8.7 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-bin-hardening-plan` | delivered (rev 97, base `95df045`) | — | This subsection; nothing compiled or run |
| A | `bin-5-hardening` | done (rev 98, base `95df045`), confirmed green: 357 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows | n422, n422b-d, n423, n424, n425, n426, n426b-f, n427, n427b-d, n428 | Files and scope: 21.8.3; decisions D2-D7 (D7 refined, see the decision log); the maintainer's green run decides the test count; then a docs-only patch records it |
| B | `bin-6-inline-wrap` | done (rev 100), confirmed green: 360 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows; step 1 = `bin-6a-bench-baseline` (rev 99) | n430, n430b, n430c | 21.8.4; benchmark numbers before and after are part of the hand-off |
| C1 | `bin-7a-seq-accessors` | done (rev 103, base `988d8f5` + `bin-6c-recheck-lowered`), confirmed green: 362 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows | n440 | 21.8.5 (notes and baseline) |
| C2 | `bin-7b-packed-bytes` | done (rev 104, base `988d8f5` + C1), confirmed green: 366 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows; max RSS 260232 -> 24360 KB | n441, n442, n443, n444; n445 (rev 105) | 21.8.5 ("C2 as delivered"); invariants I1-I5 (D8) |

**Branch status (rev 106).** Rounds A, B, C1 and C2 are done and confirmed green (367 passed). The work of section 21 and of 21.8 is complete
for its planned scope; branch `dev-byte_uint8` is NOT yet recorded as merged. Check before the merge to `master`:

* `python3 tools/run_repl_tests.py` (last reported at rev 93).
* `python3 tools/run_bench.py`, compared with 21.8.4 (the seq accessors changed after the last measurement).
* Regenerate `interfaces.txt` (C2 turned accessor templates into procs and added procs).
* Done (rev 107): the manual (22); a callback that grows the seq it is mapped over (checked in the REPL, now n446).
* After the merge: build and run all tests again on `master`.

Not in scope (possible later work, 21.8.6): native `crc32` / `sha256` / `md5`, a `b"..."` literal, slice views, packed wider integer seqs,
automatic closing of a `FileStream`.

#### 21.8.8 How to continue in a fresh chat (hand-off for rounds A, B, C1, C2)

1. **Maintainer gives the AI:** the files listed for the round in 21.8.3 / 21.8.4 / 21.8.5 (ALWAYS including `ARCHITECTURE.md`, `interfaces.txt` and `tools.txt`: `patch_engine.py`, `patch_template.py`, `check_sync.py`, `run_tests.py`), the commit hash of the pack, and the prompt: *"ทำ Round A (`bin-5-hardening`) ของ Section 21.8 ใน ARCHITECTURE.md"* (likewise Round B `bin-6-inline-wrap`, Round C1 `bin-7a-seq-accessors`, Round C2 `bin-7b-packed-bytes`).
2. **The AI must:** read sections 0, 10, 14 and 21 (especially 21.2 and 21.8) first; check the base hash and that every listed file is present (if one is missing: stop and ask, R7 / R10); re-verify the findings of the round in the files before coding (the statuses of 21.8.1 are only as good as the reading that produced them); implement ONLY that round (R4) and obey R9 and D1-D9; run the pre-flight checklist of 14.6; keep the patch within what one answer can hold (if a round does not fit, split it and update 21.8.7 first).
3. **Deliver** `tools/patch_bin<N>_<topic>.py` with the code edits, the new tests (`tests/new/n4XX_*.nash` + `.expected`, or `# expect-error:` files) via `p.new_file(...)`, and the update of `ARCHITECTURE.md` (revision line, history, 21.8.7, notes for the next round, and every finding / decision that changed), then the standard HAND-OFF NOTE (14.5) that lists every existing test the patch edits and anything the AI could not verify without a compiler.
4. **After the maintainer's green run** a docs-only patch `tools/patch_docs_<topic>.py` records the result: the test count in "Last verified state" and the state in 21.8.7 change only then (14.4).

---
