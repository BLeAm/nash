#!/usr/bin/env python3
"""
docs-bin-hardening-plan: documentation only (no source change, no build needed).

Records, in ARCHITECTURE.md, the review of the binary / sized-integer work after rev 96 and the plan for three follow-up
rounds (A: hardening, B: inline wrap, C: packed seq[byte]): findings, decisions, per-round scope, files the maintainer must
send, tests reserved, expected results, status board and hand-off prompts. Touches: Revision line, history (rev 97),
work board (14.9), decision log (17), and a new subsection 21.8.

Run from the repository root:  python3 tools/patch_docs_bin_hardening_plan.py --dry-run   then without the flag.
Base commit seen by the author: 95df045 (branch dev-byte_uint8).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin-hardening-plan",
          title="ARCHITECTURE.md: review findings and the plan for rounds A-C (hardening, inline wrap, packed seq[byte])",
          requires=[])

# ---------------------------------------------------------------- revision line and history
p.edit("ARCHITECTURE.md", "revision line",
"**Revision 95** (2026-12-09).",
"**Revision 97** (2026-12-10).")

p.edit("ARCHITECTURE.md", "history entry rev 97 (after rev 96)",
"""tests n421, n421b, n421c (not yet run by the maintainer: expected 336 + 3 = 339 tests; `check_sync.py` unchanged because the internal builtins are not typed in 09).
""",
"""tests n421, n421b, n421c (not yet run by the maintainer: expected 336 + 3 = 339 tests; `check_sync.py` unchanged because the internal builtins are not typed in 09).
rev 97 = docs only, `docs-bin-hardening-plan`: review of the binary / sized-integer work against the sources at `95df045` and the plan for three follow-up rounds (A `bin-5-hardening`, B `bin-6-inline-wrap`, C `bin-7a-seq-accessors` + `bin-7b-packed-bytes`) in the new subsection 21.8 (findings, decisions D1-D9, files to send per round, reserved tests, status board); work board 14.9 and decision log 17 updated. The header said revision 95 although rev 96 was already in the history: now 97. No source change.
""")

# ---------------------------------------------------------------- work board 14.9
p.edit("ARCHITECTURE.md", "work board 14.9: binary row mentions the follow-up rounds",
"""round 4 `bin-4-repl-manual` done (rev 94, 336 tests green); section 21 finished |
""",
"""round 4 `bin-4-repl-manual` done (rev 94, 336 tests green); section 21 finished |
| Binary follow-up: hardening of sized ints / JSON / uint64 (A `bin-5-hardening`), inline wrap of sized arithmetic (B `bin-6-inline-wrap`), packed `seq[byte]` storage (C `bin-7a-seq-accessors`, `bin-7b-packed-bytes`); plan in 21.8 | Claude (planned; any assistant) | dev-byte_uint8 | A: 04, 05, 06, 09, 10, 13, 16; B: 04, 10, 11, 13, 14, 15; C: every file that touches `vSeq` (04, 05, 13, 14, 15, 17 + others found by grep) | planned (rev 97); state per round: 21.8.7 |
""")

# ---------------------------------------------------------------- decision log 17
p.edit("ARCHITECTURE.md", "decision log: rev 97 rows",
"""`float32` printing (`0.1'f32` shows 64-bit digits) could use the same mechanism |
""",
"""`float32` printing (`0.1'f32` shows 64-bit digits) could use the same mechanism |
| (rev 97, section 21.8) `Val.vUns` stays advisory: `==` and `hash` on `Val` do NOT read it | the flag can be lost (see the row above), so an equality that depends on it would make equal numbers unequal; the static types already keep `Table[int, _]` and `Table[uint64, _]` apart | If a future `any`-typed container appears, compare by static type, not by the flag |
| (rev 97, section 21.8) Planned: a suffixed literal out of range (`300'u8`) is a LexerError, `shr` on a signed sized type is a logical shift of its own width, float -> integer conversions are defined for every input (RangeDefect outside the 64-bit range), `toHex` takes its width from the static type, `unpackU64LE/BE` return `uint64` (round A) | these were known limitations (15) or reviewer findings verified in the sources; each follows Nim or removes a silent wrong value | `300'u8` and `shr` change documented behaviour: tests n401 / n403 may need edits; `byte(300)` (explicit conversion) keeps wrapping by design |
| (rev 97, section 21.8) Planned: packed storage for `seq[byte]` is a representation optimisation of `SeqRef` (a mode flag + a `string`), NOT a type: every reader accepts both modes, only the producers decide; no new `ValKind` / `TypeKind` (R9); done in two patches, first all accesses through accessor procs with no behaviour change (C1), then the new representation (C2) | `vSeq` is touched in about 130 places in six files (some files not yet seen), so changing the representation and the access sites in one patch cannot be reviewed without a compiler | C1 is the safety net: if C2 fails, C1 stays and costs nothing |
""")

# ---------------------------------------------------------------- new subsection 21.8 at the end of the file
SECTION = r"""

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
| 12 | `seq[byte]` is a `SeqRef` with `data: seq[Val]`; `bytesToVal` (13) builds one `Val` per byte. `Val` is a variant object whose widest branch (`vkEnum`: an int and an `NType` reference) is 16 bytes, so the expected `sizeof(Val)` is 24 bytes per element (24 times the data); NOT measured: C1 prints `sizeof(Val)` first | VERIFIED by reading, size not measured | C |
| 13 | Occurrences of `vSeq` in the files of the pack seen by the author: 04 (1), 05 (22), 13 (79), 14 (15), 15 (13), 17 (3); the files `07`, `12`, `18` and later were not seen | VERIFIED counts (they include places that only build a seq) | C |

#### 21.8.2 Design decisions (do not "fix" these, section 10 style)

* **D1 — R9 holds.** New fields on `Expr` (B) and on `SeqRef` (C) are allowed; no new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, `TokKind` or `FastBinOp` member.
* **D2 — `vUns` stays advisory.** `==` and `hash` on `Val` do not read it. It can be lost (rev 96, 15), so an equality that depends on it would make equal numbers unequal; the static types already keep `Table[int, _]` and `Table[uint64, _]` apart. Round A makes the flag appear in more places (`defaultVal`, `unpackU64*`, JSON); it never makes the flag part of a value's identity.
* **D3 — A suffixed literal out of range is a compile error.** `300'u8` (and `256u8`, `0x1FF'u8`, `-129'i8`, `32768'i16`, ...) is a LexerError in 06; the explicit conversion `byte(300)` keeps wrapping, as designed. Signed edge: `-128'i8` is valid, so the check must know about the unary minus in front (the lexer emits `-` and `int8(128)` as separate tokens): accept the magnitude `2^(bits-1)` only directly after a unary minus. `-5'i8` of n403 must keep passing.
* **D4 — `unpackU64LE` / `unpackU64BE` return `uint64`** (flag set). This is a breaking change for scripts that assign the result to an `int` (write `int(...)`); `unpackU8/I8/U16/I16/U32/I32` stay `int`. Check tests and docs for uses.
* **D5 — `shr` on a signed sized integer is a logical shift of the value's own width** (`int8(-1) shr 1 == 127`, like Nim); `ashr` is unchanged; unsigned sized types and `uint64` are already right. Implementation: mask to the width before the shift, then the normal wrap (rewrite in 10; no VM change). This changes the behaviour written in 15 and in the manual: update both.
* **D6 — Float -> integer conversions are defined for every input.** Truncate toward zero, then follow the integer path (so `byte(300.7)` wraps like `byte(300)`, `uint64(-1.0)` equals `uint64(-1)`); NaN, infinities and values outside the 64-bit range (`-2^63 .. 2^63-1`, for `uint64` `-2^63 .. 2^64-1`) raise `RangeDefect`, for the sized types, `int`, `parseInt`-from-float alike.
* **D7 — `toHex(x)` without `len` takes the width from the static type** (2 digits for 8 bits, 4, 8, and 16 for 64 bits / `int`). The checker supplies it (like `u64div` it is an internal rewrite; no new `ExprKind`); an explicit `len` is unchanged. Runtime stays type-erased.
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
* **Risk and mitigation:** D4 and D5 change behaviour that tests may pin: the author lists every test he edits in the HAND-OFF NOTE; the lexer signed edge (D3) is the delicate part, so n426 includes `-128'i8` (valid) and `128'i8` (error).

#### 21.8.4 Round B — `bin-6-inline-wrap` (speed of sized arithmetic; no behaviour change)

* **Scope:** `wrapSized` (10) stops wrapping the node in an `ekCall` of the conversion builtin; instead the arithmetic node (`ekBinary`, `ekUnary`) carries two small fields on `Expr` (04): `wrapBits: int8` (0 none; 8, 16, 32 the width; 64 only the `uint64` flag; a negative marker such as `-32` for `float32`) and `wrapUns: bool`. `evalExpr` (14) applies the same two's-complement wrap as `wrapToBits` (13) once after the fast op (one comparison with 0 on the path of plain `int` / `float`), sets `vUns` for `uint64`, rounds for `float32`. `b += 1` is already `b = b + 1` (10), so it is covered. Results must be bit-for-bit identical to the old path: this round changes speed only.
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

#### 21.8.6 What the three rounds do and do not give (expectations, not measurements)

* **Memory:** `seq[byte]` element storage 24 -> 1 byte (about 24 times less, plus a fixed header per sequence); a 10 MB file read with `readBytes` needs about 10 MB instead of about 240 MB (plus a transient copy while converting). `seq[int]`, `seq[uint16]`, `seq[Val]` of other types are NOT changed.
* **Speed:** A has none (correctness). B removes the builtin dispatch from sized arithmetic. C makes `toBytes` / `readBytes` / `fromHex` / `base64Decode` / `pack*` a single allocation and a buffer copy, and `valToBytes` free; an index read still builds a `Val` (a plain int, no heap), so per-element loops stay at interpreter speed.
* **Feature completeness (binary scripting):** after A-C Nash has sized integers with Nim semantics, literal suffixes, endian pack / unpack, hex / Base64, random-access `FileStream`, and compact byte buffers: comparable in function to Python's `bytes` / `bytearray` + `struct` for protocol work, file headers and small to medium binary files.
* **Not covered (possible later rounds, not planned):** native `crc32` / `sha256` / `md5` (needed for fast checksums and crypto: a script loop over bytes stays interpreter-slow), a `b"..."` bytes literal, zero-copy slice views (`memoryview`), packed `seq[uint16]` / `seq[int32]`, destructor-style auto-close of `FileStream` (needs `defer`), per-module type registries (section 15).

#### 21.8.7 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-bin-hardening-plan` | delivered (rev 97, base `95df045`) | — | This subsection; nothing compiled or run |
| A | `bin-5-hardening` | open | n422 … n428 reserved | Files and scope: 21.8.3; decisions D2-D7 |
| B | `bin-6-inline-wrap` | open (after A) | n430 reserved | 21.8.4; benchmark numbers before and after are part of the hand-off |
| C1 | `bin-7a-seq-accessors` | open (after B) | none new | 21.8.5; baseline memory numbers are part of the hand-off |
| C2 | `bin-7b-packed-bytes` | open (after C1) | n441 … n444 reserved | 21.8.5; invariants I1-I5 (D8) |

#### 21.8.8 How to continue in a fresh chat (hand-off for rounds A, B, C1, C2)

1. **Maintainer gives the AI:** the files listed for the round in 21.8.3 / 21.8.4 / 21.8.5 (ALWAYS including `ARCHITECTURE.md`, `interfaces.txt` and `tools.txt`: `patch_engine.py`, `patch_template.py`, `check_sync.py`, `run_tests.py`), the commit hash of the pack, and the prompt: *"ทำ Round A (`bin-5-hardening`) ของ Section 21.8 ใน ARCHITECTURE.md"* (likewise Round B `bin-6-inline-wrap`, Round C1 `bin-7a-seq-accessors`, Round C2 `bin-7b-packed-bytes`).
2. **The AI must:** read sections 0, 10, 14 and 21 (especially 21.2 and 21.8) first; check the base hash and that every listed file is present (if one is missing: stop and ask, R7 / R10); re-verify the findings of the round in the files before coding (the statuses of 21.8.1 are only as good as the reading that produced them); implement ONLY that round (R4) and obey R9 and D1-D9; run the pre-flight checklist of 14.6; keep the patch within what one answer can hold (if a round does not fit, split it and update 21.8.7 first).
3. **Deliver** `tools/patch_bin<N>_<topic>.py` with the code edits, the new tests (`tests/new/n4XX_*.nash` + `.expected`, or `# expect-error:` files) via `p.new_file(...)`, and the update of `ARCHITECTURE.md` (revision line, history, 21.8.7, notes for the next round, and every finding / decision that changed), then the standard HAND-OFF NOTE (14.5) that lists every existing test the patch edits and anything the AI could not verify without a compiler.
4. **After the maintainer's green run** a docs-only patch `tools/patch_docs_<topic>.py` records the result: the test count in "Last verified state" and the state in 21.8.7 change only then (14.4).
"""

p.edit("ARCHITECTURE.md", "append subsection 21.8 after 21.7",
"""followed by the standard **HAND-OFF NOTE** (14.5).
""",
"""followed by the standard **HAND-OFF NOTE** (14.5).
""" + SECTION)

p.run()
