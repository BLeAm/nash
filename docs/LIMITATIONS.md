# Nash — Known limitations and roadmap backlog (15)

> Part of the Nash documentation set; the section map is in [../ARCHITECTURE.md](../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.

## 15. Known limitations / roadmap

Not implemented: closure iterators (`.next`), generic type aliases and default type
arguments, generic procs nested in procs, user `++`/`--`, upcasting of
`ref` objects (a `ref ValueError` where `ref Exception` is expected), per-module
type and converter registries (modules have namespaces since section 19, but types, generic types and converters are still global; see the module list below), `$("cmd")` as a shell call (intentionally not supported — it is string conversion).

Known looseness (accepted for now; revisit when convenient):

* Sized numeric types (section 21, rev 88): arithmetic WRAPS around (`byte(200) + byte(100)` is 44, Nim's `-d:danger` behaviour; there is no overflow error; plain 64-bit `int` wraps the same way, `9223372036854775807 + 1` is `-9223372036854775808`, which differs from Nim's default where it raises `OverflowDefect`) and is a little slower than `int` arithmetic (the wrap is done in the VM node, rev 100); `uint64` lives in a signed 64-bit slot and its results carry the flag `Val.vUns` (rev 96), so `<` `<=` `>` `>=`, `div`, `mod`, `/`, `$` / `echo` (also inside a seq, tuple or object), `float(x)`, `sort` and JSON output read a value above 2^63-1 as unsigned (`shr` was always a logical shift); a value that lost the flag (a slot rebuilt by another builtin from `vInt`, or changed in place from an unflagged zero) shows as a signed number again, and `int(x)` of a value above 2^63-1 gives the negative bit pattern; an unsuffixed int literal above `high(int)` is still an error, while `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` are accepted (a decimal literal above 2^64-1 is a LexerError); `shr` on a signed sized type is a logical shift of the type's own width (`int8(-1) shr 1` is 127, rev 98); a suffixed literal that does not fit its type is a LexerError (`300'u8`, `0x1FF'u8`, `128'i8`; `-128'i8` and `0xFF'i8`, the bit pattern -1 as in Nim, are accepted; `-9223372036854775808'i64` is not; an explicit `byte(300)` still wraps as designed); a float converted to an integer type is cut toward zero first, and NaN, an infinity or a value outside the 64-bit range is a RangeDefect (rev 98); `float32` values are rounded to single precision but stored and printed as 64-bit floats (`0.1'f32` prints `0.10000000149011612`); sized values never convert implicitly except literals (no `byte` -> `int` widening: write `int(b)`); since rev 90 `add` / `insert` / `contains` / `find` / `count` convert an int literal for a seq of a sized type and `chr` takes any integer type, but other builtins that take an `int` (indexing with a `byte`, `repeat`, ...) still do not accept sized values (write `int(b)`); `\x` was a plain `x` before rev 88 and `\x` without two hex digits is now a LexerError.
* Binary helpers (section 21, rev 90): a `seq[byte]` made by `toBytes` / `readBytes` / `readStreamBytes` / `readStreamAllBytes` / `fromHex` / `base64Decode` / `pack*`, a `seq[byte]` literal or a `var x: seq[byte]` is packed since rev 104 (one byte per element); one made by another path (`map`, `filter`, `sorted`, `reversed`, `deduplicate`, `zip`, typed JSON, a slice of a non-packed seq) is an ordinary seq of about 24 bytes per element, which is correct and only larger (use the chunked `FileStream` for very big files); `unpackU64*` returns a `uint64` since rev 98 (write `int(...)` for an int); typed JSON integers are range-checked since rev 98 (`fromJson("300", byte)` is a RangeDefect), but a JSON integer above `high(int)` is read as `uint64` only by the typed text path (`fromJson(text, T)`), not from an already parsed `json` value; `pack*` is strict (RangeDefect, no silent truncation) while sized arithmetic wraps; `toHex` of a sized int takes its width from the static type since rev 98 (`toHex(int8(-1))` is `ff`, `toHex(uint64(255))` has 16 digits; a plain `int` keeps the shortest even form; pass `len` for another width); `toHex(x, len)` accepts `len` for ints only; Base64 has no URL-safe alphabet; `add(seq[T], seq[T])` now appends where it used to be a TypeError.
* FileStream (section 21, rev 92): there is no finalizer, a stream that is never closed keeps its file open (use `defer: close(s)`); the handle table only grows (an id is never reused, a closed slot is just `nil`); `closed` is set only by `close` on that object, not by the table; `readBytes` / `readStreamAllBytes` build a `seq[byte]` of the whole range (one `Val` per byte), so read big files in chunks with `readStreamBytes`; since rev 93 n419 / n419b cover `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func`.
* Unicode: `Rune` is an alias of `string`, so any string is accepted where a `Rune` is expected (no check that it holds one code point), `runes` builds
  the whole seq at once, and there are no grapheme-cluster functions, `unicode.split`/`strip`/`align` variants or `lastRune`; `chr` still only covers 0..255 (use `Rune(code)`).

* HTML (deliberate, section 18.2): entity names without the closing `;` (`&copy`, `&nbsp`) are not decoded (a `&` that is not part of a complete `&name;` or numeric
  entity stays as written); the named table is the HTML 4 set; `:nth-child(an+b of S)` / `:nth-last-child(an+b of S)` (CSS Level 4) are an "unsupported" selector error
  (`:nth-child(an+b)` itself works, and `select("tr.active")[1]` or `:eq(1)` covers the usual need).

* Sets: `keys`, `hasKey`, `values`, `pairs`, `getOrDefault` still typecheck on a set (it is a table underneath);
  `{}` is an empty Table, an empty set needs `initHashSet[T]()`; elements are int, string, bool, enum, float or
  tuple only (no objects/seqs); `fromJson` into a set is not supported; `pop` removes the newest element and
  `filter` returns a set (Nim: arbitrary element / a seq); there is no operator for `symmetricDifference`
  (`-+-` is not lexed as one token); `set[T]`, `OrderedSet[T]` and `HashSet[T]` are the same type and always
  print as `HashSet[T]`; `insert`/`delete` are not provided for sets (`delete` on a seq means an index).
* `sort` / `sorted`: no `order` / `SortOrder` argument and no `cmp` builtin (descending = `sorted(xs).reversed` or a compare lambda; for strings write `(a, b) => (if a < b: 1 elif a > b: -1 else: 0)`); the default order ignores a user-defined `<` (objects need a compare proc); NaN floats compare inconsistently (as with Nim's `cmp`); `sorted` of a set returns a seq, not a set.
* Named arguments: for builtins the names and defaults come from the `sig` text, so a wrong sig breaks the named call of that builtin
  (the positional call still works); `f(x: 1)` and `Point(x = 1)` are accepted although Nim rejects them (tightening needs
  `callNamed` to remember which form was written); a skipped parameter is filled with the callee's own default
  `Expr`, evaluated in the caller's frame, so defaults should be constants or globals (as before).
* The REPL keeps hand-written lists of builtin names (`NashBuiltinFuncs`, `NashBuiltinTypes` in 16): every new
  builtin must be added there too (recipe in 11) until the work-board task for the exported lists is done.
* Modules (section 19; the full list with the rounds that found each gap is in the Round 10 notes of 19.6): `tc.types`, `tc.genericTypes`, `tc.genericProcs` and
  `tc.convs` are global, so two modules must not declare types of the same name (only the clash of two IMPORTED unqualified names is reported), an unqualified
  type ignores `from M import` / `except`, and a converter applies everywhere once its module is loaded; `export` forwards whole modules only; `object of m.Parent`
  is not parsed; `import a as m` + `import b as m` lets the last module win for qualified variables; generic procs of two modules with equal instance signatures
  resolve to the first; `NASH_PATH`, the application's `std/` and absolute paths have no automatic test; in the REPL `from M import <Tab>` does not complete names.
* `when` exists only as `when isMainModule:` (section 22): no other condition, no `elif` / `else`, `isMainModule` is not a value, the REPL highlighter and completion do not know it (D10); a `defer:` in its body ends with the body; the body of a generic proc is kept or dropped by the module that defines the generic (`HomeContext`, 10; not tested).

Known performance costs (found by reading the code, NOT profiled; profile before changing them): every read of a `string` variable
copies the buffer (`Val` holds a Nim `string`, string literals are copied on each evaluation); `return <local>` deep-copies the value
(`cloneFor`); `execStmt` returns an `ExecSig` (about 48 bytes, with a `string` and a `Val`) for every statement; builtins are dispatched
by `case name` at run time; `captureActiveFrames` copies the slots of every active frame when a closure is created; a local declared
inside a block keeps its slot until the proc ends (only the end of a call releases it, section 10 item 13); object fields are found by
NAME (linear `FieldMap` lookup), a typechecker-assigned slot index would remove the lookup but has to cope with case objects,
inheritance and the optional `msg` of exceptions.

`mitems` / `mpairs` / `mvalues` work on a seq or a Table only (not on strings or sets); the iterator-call form is recognised only as the
iterable of a `for` (a user iterator of the same name wins); a closure that captures the mutable loop variable and assigns to it is not
written back.

Planned order (language side): next is the native standard-library modules project (`import times/json/html/re`, 5 rounds, section 20; planned, not started); the Nim-grade import/namespace system is done (10 rounds, section 19; its open gaps are listed above and in the Round 10 notes);
named arguments for procs and builtins, and `set[T]`/`HashSet[T]`, are done too. REPL side: fix `TcSnapshot`, keyword lists, Tab menu
(the `:full_help` manual is done: keep it in sync, section 13).

---
