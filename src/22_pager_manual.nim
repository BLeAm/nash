# ==============================================================================
# 8f. Interactive Pager & Comprehensive Full Manual (:full_help)
# ==============================================================================
# ---- search inside the pager: vim style  /text <Enter>, ?text <Enter>, n, N ----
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

# ---- :full_help manual ----
# NOTE(design): the builtin reference is generated from BuiltinDocs and the reserved words from nashKeywords(), so they cannot fall
# behind; the rest is ManualSource and must be updated together with the feature (ARCHITECTURE.md section 13).
# Markup: `## ` heading, `### ` subheading, ``` toggles a code block, `  key  text` rows get a bold key,
# TRIPLEQ stands for three double quotes, @@KEYWORDS@@ / @@BUILTINS@@ are replaced by generated text.
const ManualSource = """
## 1. OVERVIEW
  Nash is a scripting language that is as close to Nim as possible, written
  in Nim: indentation-based syntax, static types with inference (checked
  before the program runs), a tree-walking VM, first-class shell integration
  and an IPython-style interactive shell (REPL).
  Design rules: Nim syntax and semantics wherever possible; seq, Table,
  tuple and object are VALUES (copied on assignment); only `ref object` and
  newRef(x) give reference semantics; int is 64-bit (sized types: 4).
  This manual: the shell (2), the language (3-9), the builtin reference
  (10, generated from the same table as `?name`), shell commands (11),
  the REPL (12), limits (13), editors and formatter (14). Press q to
  leave. Search like vim: /text
  Enter (? searches backwards), then n / N for the next / previous match;
  Esc clears the highlight.

## 2. COMMAND LINE
  nash                       start the REPL (stdin is a terminal)
  nash script.nash [args]    run a script; args() returns the arguments
  nash --check script.nash   type-check a script and its imports, no run
  nash --lsp                 language server on stdin / stdout (14)
  nash --fmt file.nash ...   format files in place (-: stdin to stdout) (14)
  nash --fmt-check file...   exit 1 if --fmt would change a file
  nash -e 'code' [args]      run code from the command line (-c is the same)
  nash -i script.nash        run a script, then stay in the REPL
  nash -                     read the script from stdin
  echo 'echo 1' | nash       piped input is run as a script
  nash -h, --help            usage            nash -v, --version   version
  Exit status: 0 ok; 1 runtime error or unhandled exception; 2 compile
  error (syntax or type error), unreadable file, bad option. Errors are
  written to stderr. quit(code) exits with `code`.
  getScriptPath() is the directory of the main script, also when an
  imported module calls it; in the REPL, with -e and with stdin it is the
  directory nash was started in (`-i script.nash`: the script's).
  getNashBinPath() is the directory of the nash binary. Both are absolute.
  getScrLibPath() is the directory of the file the call is written in: in
  an imported library it is the library's directory. Code without a file
  (REPL, -e, stdin) gets the same value as getScriptPath(); an `include`d
  file counts as the file that includes it.

## 3. SOURCE BASICS
  Blocks         indentation (spaces only, tabs are an error); a block
                 follows a line that ends with ':' or '='.
  Comments       '#' up to the end of the line.
  Statements     one per line; ';' separates statements on one line like a
                 line break (`echo 1; echo 2`). Lines continue freely inside
                 (), [] and {}; ';' is an error in [] and {}. A () that
                 holds statements is a statement-list expression (5).
                 A line that starts with '.' and is indented deeper than
                 its block continues the line before (method chains).
  echo           `echo a, b` prints the values joined WITHOUT a separator
                 and ends the line.
  Reserved words:
@@KEYWORDS@@
  Contextual words: as (in `except T as e` and `import M as A`), ref.

### Literals
```
42   1_000_000   0xFF   0b1010   0o17        # int (64-bit)
3.14   0.5                                    # float
0xFF'u8   42'i32   1.5'f32   7u16             # sized literals (section 4)
"\x89PNG\r\n"                                 # \xHH: one byte in a string
true  false   nil                             # bool, nil
"text\n"      r"raw \d"      TRIPLEQtwo linesTRIPLEQ
&"x = {x + 1}"                                # interpolation, {{ }}
&"{ratio:.2f}"                                # float spec .Nf .Ne .Ng
'say "hi"'    &'{d["k"]}'    r'C:\dir'        # '...' = "...": no \" needed
re"^\d+$"                                     # Regex (flags: i m s x)
@[1, 2, 3]    {"a": 1, "b": 2}    {1, 2, 3}   # seq, Table, set
(1, "x")      (name: "a", age: 3)             # tuple, named tuple
```
  String escapes: \n \r \t \e \\ \" \' and \xHH (one byte, two hex digits:
  "\x00\xFF" is two bytes). A raw string r"..." keeps
  backslashes (write "" for a quote). '...' is the same as "..." (also
  &'..', r'..', re'..'; in r'..' write '' for a quote): use it when the text
  contains a double quote. There is no char type: 'a' is the string "a".
  Unicode: strings are UTF-8 bytes; len, indexing and slices count bytes. A
  Rune is a string that holds ONE code point (type Rune = string). Use
  toRunes / runes (for r in s.runes), runeLen, runeAt, runeAtPos, runeSubStr,
  Rune(0x0E01), ord(r) (the code point), isAlpha isUpper isLower isTitle
  isWhiteSpace isCombining, reversed(s), validateUtf8. toUpper / toLower are
  Unicode aware; toUpperAscii / toLowerAscii change ASCII letters only.
  Integers: `div`/`mod` are integer
  division; `/` on numbers is float division and on two strings joins
  paths ("a" / "b" is "a/b"). int and float do not mix implicitly (use
  float(x) or int(x)), except that an int literal converts where a float
  is expected: 100 / 2 / 2, x * 2, 3 < 3.5, t += 1. `/` also accepts
  any mix of int and float variables (the result is a float).

## 4. VARIABLES AND TYPES
```
var n = 1                 # mutable, type inferred (int)
let s: string = "hi"      # immutable, explicit type
const Limit = 100         # compile-time constant
let (a, b) = (1, "x")     # tuple destructuring
var x, y: int = 0         # several names: same type (and same value)
let p, q = "hi"           # the value is evaluated once for each name
```
  Types: int float bool string void | seq[T] | Table[K, V] | HashSet[T]
  (also OrderedSet[T], set[T]: one type, insertion order) | tuple[a: int,
  b: string] | (string, int) (an unnamed tuple, also tuple[string, int]) |
  object | enum | ref object | proc(x: int): int | JsonNode | Regex |
  Process | HtmlNode. User types: `type Name = ...` (also generic, see 6).
  Sized numbers: byte (= uint8), int8 int16 int32 uint16 uint32 uint64
  (uint = uint64) and float32; int64 is int, float64 is float. An int
  literal fits where a sized type is expected (var b: byte = 255) and out
  of range is a compile error; 0xFF'u8, 7'i16 and 1.5'f32 are typed
  literals; a suffixed literal that does not fit is an error (300'u8,
  128'i8; -128'i8 is fine). byte(x), int16(x) ... convert and wrap around
  (byte(300) is 44; a float is cut toward zero first, and NaN, inf or a
  value beyond 64 bits is a RangeDefect), and so do + - * and or xor not
  shl on a sized type. shr on a signed sized type shifts the bits of its
  own width (int8(-1) shr 1 is 127). Two different
  sized types, or int and byte, never mix: write int(b). seq[byte] is the
  type of binary data (see 7).
  Value semantics: `var b = a` copies a seq/Table/tuple/object. For sharing
  use `type Node = ref object` or newRef(x); isNil(r), deref(r).
  Conversions: int(x) float(x) bool(x) $x (to string) parseInt parseFloat
  parseBool chr ord; toJson/parseJson/fromJson for JSON (section 10).

### Operators (lowest to highest precedence)
  or  xor                          level 1
  and                              level 2
  ==  !=  <  <=  >  >=  in  notin  of     level 3
  ..  ..<                          level 4 (range, a seq[int])
  &                                level 5 (string/seq concatenation)
  +  -                             level 6
  *  /  div  mod  shl  shr  ashr   level 7
  Prefix: not  -  $x (to string).  Indexing: xs[i], xs[^1] (from the end),
  xs[1..3], xs[1..<3], xs[1..^1] (slices). `x op= y` for + - * etc.
  shl/shr are logical, ashr arithmetic. Custom operators (`**`, `|>`, `<->`)
  can be defined; their precedence follows the first character.

## 5. CONTROL FLOW
```
if x > 0:
  echo "pos"
elif x < 0:
  echo "neg"
else:
  echo "zero"
let kind = if x > 0: "pos" else: "other"      # also as an expression
let sign = if x > 0: 1 elif x < 0: -1 else: 0   # elif works as well
if name.endsWith ".py":                       # a command call as condition
  echo "python"
while n < 10:
  echo n
  n += 1
for i in 0..<5: echo i                        # range
for x in xs: echo x                           # seq or string elements
for i, x in pairs(xs): echo i, x              # index and item
for i, x in enumerate(xs, 1): echo i, x       # custom first index
for x, y in zip(xs, ys): echo x, y
for k, v in pairs(table): echo k, v
for i in countup(1, 10, 2): echo i            # also countdown
for (a, b) in listOfPairs: echo a, b          # destructuring
for x in mitems(xs): x = x * 2                # mutable iteration
case n
of 1, 2: echo "small"
of 3..5: echo "medium"
else: echo "large"                            # also an expression
block outer:
  for i in 0..9:
    if i == 3: break outer                    # labelled break, continue
```
  `case` over an enum must be exhaustive or have `else`. A `case`/`if` used
  as a value needs `else` (enum cases may be exhaustive). `discard expr`
  evaluates and ignores a value. `defer:` runs its block when the
  enclosing block is left. mitems/mpairs/mvalues work on a `var` seq/Table
  and only as the iterator of `for`.
  A () that holds statements (a var/let/echo/... line, ';' or several
  lines) is an expression whose value is its last expression. Unlike a
  `block` it opens no scope: the names it declares stay visible after it.
```
var a = (
  var b = 1
  var c = 2
  b + c
)
echo a, " ", b, " ", c                        # 3 1 2
var d = (var e = 5; e * 2)                    # one line: d is 10, e is 5
```

## 6. PROCEDURES
```
proc add2(a: int, b: int = 1): int =          # default argument
  a + b                                       # last expression = result
proc inc3(x: var int) = x += 3                # var parameter
proc area(w, h: float): float =
  result = w * h                              # or assign `result`
func sq(x: int): int = x * x                  # pure: no side effects
iterator evens(n: int): int =                 # inline iterator
  for i in 0..<n:
    if i mod 2 == 0: yield i
converter toStr(x: int): string = $x          # implicit conversion
proc `+`(a, b: Point): Point =                # operator overloading
  Point(x: a.x + b.x, y: a.y + b.y)
proc first[T](xs: seq[T]): T = xs[0]          # generic proc
```
  Overloading by parameter types; the best match wins, a tie is an error.
  User procs shadow builtins of the same name when their types fit.
  Doc string: a string literal alone on the first line of a block body,
  followed by more statements (or in a proc that returns nothing), is the
  documentation of the proc; `?name` prints it. As the only statement of a
  proc that returns a value it is the result, not a doc; a one-line body
  (`proc f() = "x"`) is never a doc. Only fmt"..." / &"..." interpolate.
  Calls: f(a, b)   x.f(a) (UFCS)   foo a, b (command call at the start of
  a statement, after = var let return discard, as an if/elif/while
  condition, after `in` of a for loop, as an argument of echo and as the
  right operand of an operator: `if 2 == plusOne 1:`, `echo plusOne 1`).
  A name directly followed by a quote is a call with a raw string:
  f"text" is f(r"text"), fTRIPLEQtextTRIPLEQ is a triple-quoted one.
  The callee may be any
  method chain: "a.bak".endsWith ".bak", names().filter (e) => e.len > 2.
  Named arguments (procs, builtins, object construction):
```
add2(1, b = 5)        "a,b".split(sep = ",")      xs.add(item = 3)
Point(x: 1, y: 2)     for i in countup(1, 9, step = 2): echo i
```
  Skipped parameters get their default; a parameter may not be given twice.
  Named arguments are not supported for newException, fromJson, initHashSet
  and mitems/mpairs/mvalues.
  Lambdas and closures:
```
let double = (x: int) => x * 2                # typed
let inc = x => x + 1                          # untyped: needs a known type
let ys = xs.map((x: int) => x * 2)
let big = xs.filter (x) => x > 4              # command call with a lambda
let f = proc(x: int): int = x + 1
```
  An untyped lambda gets its parameter types from the context (argument of
  map/filter/any/all/foldl or of a user proc, a declared variable type,
  return). Closures capture the variables of the enclosing proc.
  Generic types: `type Box[T] = object` + `Box[int](v: 1)`; explicit
  instantiation f[int](x). Generic procs cannot be nested inside procs.

### Templates
  A template is source text with parameters. A call is replaced by the
  body, with the arguments pasted in, and the result is checked like
  hand-written code: the VM never sees a template. Declare it at the top
  level (a template inside a proc is an error).
```
template sq(x: untyped): untyped = x * x      # sq(1+2) is (1+2) * (1+2)
template twice(body: untyped) =               # a statement template
  body
  body
template show(x: untyped) =
  let tmp = x                                 # hygienic: tmp stays hidden
  echo tmp, " ", tmp
template mkVar(n: untyped, v: int) =
  var n {.inject.} = v                        # n is the caller's own name
template counter(n: untyped) {.dirty.} =      # dirty: no name is renamed
  var n = 0
twice: echo "hi"                              # block argument (`:` form)
twice do: echo "hi"                           # the same with `do:`
show 1 + 2
```
  Parameters: `untyped` (any source), `typed` or an ordinary type (the
  argument is checked against it), defaults and named arguments. The
  result type is `untyped`, omitted, or a type the expansion must have. An
  argument is pasted at EVERY use of its parameter, so a side effect
  repeats: sq(next()) calls next() twice. An argument of several tokens is
  put in ( ) when it lands inside an expression.
  Calls: t(a, b)   t a, b   x.t(a) (x is the first argument)   t   and a
  trailing block `t a:` + indented statements, which the last `untyped`
  parameter receives (statement, or after `=`). `do:` is the same block
  spelled the Nim way: `t(a) do:`, `t a do:`, `x.t do:`, `t do:`. No
  parameters follow `do` (`do (a, b):` is an error); `do` is an ordinary
  name everywhere else.
  Generic: `template each[T](xs: seq[T], body: untyped)` binds T from a
  typed argument (each(nums): with nums: seq[int] gives T = int) or from
  each[int](nums): . T can be used in the other parameter types, in the
  result type and in the body. A constraint limits T: [T: SomeInteger] or
  [T: SomeInteger | SomeFloat] (SomeInteger, SomeFloat, SomeNumber,
  Ordinal, or the name of a type). A type that does not satisfy it is a
  TypeError; among several overloads it only makes that one not match.
  Variadic: the last ordinary parameter may be `varargs[untyped]`. It
  takes every remaining argument, in order, with the commas kept, and is
  pasted as that list: `template log(a: varargs[untyped]) = echo a` makes
  log 1, 2 into echo 1, 2. No argument pastes nothing (g(a) becomes g()).
  An argument of several tokens is put in ( ). A typed element such as
  varargs[int] is an error, and only an `untyped` block parameter may
  follow it (`t a, b:`). A fixed overload beats a variadic one.
  Type parameter: `template mk(T: typedesc, name: untyped, v: T)` takes
  a TYPE as its argument: mk(int, a, 5), mk(seq[string], xs, @["a"]). T is
  bound to it while the call is checked, so T can be used in the other
  parameter types, in the result type and in the body (`var name: T = v`).
  The type is also pasted where T is written, so T(x) in the body is
  float(x) for the argument float. A default is allowed (`T: typedesc =
  int`). An argument that is not a type is an error, and among overloads
  a typedesc parameter beats an `untyped` one for a type. There is no
  default(T) or sizeof(T) in Nash.
  Hygiene: a name the body declares (var let const, for variables, except
  e, local procs, lambda parameters) is renamed per expansion, also inside
  fmt"..." / &"..." / shell `{...}` interpolations, so it can neither clash
  with nor capture a name of the caller (parameters are substituted there
  too). `{.inject.}` after a declared name keeps it, `{.gensym.}` renames
  it inside a dirty template, `{.dirty.}` on the template renames nothing,
  and a declaration marked with `*` is injected. Free names of the body (a
  proc or variable it only uses) resolve at the CALL site, not where the
  template is written. The pragmas inline, noinline and noSideEffect are
  accepted and ignored; any other pragma name is an error.
  Declarations: a template may declare procs, vars and types at the top
  level (`proc n*(): int = 5`); they belong to the caller's scope.
  Overloading: templates of one name may differ in parameter count and
  types (`untyped` matches anything). A proc whose parameters accept the
  arguments wins over a template of the same name (not with a block). The
  same signature again replaces the template, also in the REPL. Equal best
  matches are `ambiguous call to template`.
  Modules: `template f*` is exported like a proc; import, from ... import,
  except, import nil, export, include and `m.f(a)` work as for procs.
  Errors point at the call line; an error inside an expansion ends with
  (in template 'name'). Expansions nest up to 100 deep.
  REPL: ?name and ?alias.name show the signature (parameters, defaults,
  pragmas) and the doc string, :procs lists templates after the procs,
  ?alias has a `templates` line, Tab completes the names (also after
  `template ` and inside `{.`), and a failed input removes the template it
  declared.

## 7. DATA TYPES
```
type Color = enum red, green, blue
type Point = object
  x, y: int
type Dog = object of Animal                   # inheritance
type Node = ref object                        # reference semantics
  value: int
  next: Node
let p = Point(x: 1, y: 2)                     # construction: named fields
var t = {"a": 1}; t["b"] = 2                  # Table
var s = {1, 2}; s.incl(3); echo 2 in s        # HashSet
let u = {1, 2} + {3}                          # + - * < <= > >= on sets
```
  Table: t[k], t[k] = v, hasKey, getOrDefault, del, clear, keys, values,
  pairs, len, `k in t`. Sets: incl excl contains card union intersection
  difference symmetricDifference disjoint isSubset isStrictSubset toSeq;
  elements are int, string, bool, enum, float or tuple. Variant objects
  use `case kind: T` with `of` branches inside the object. `{}` is an empty
  Table; an empty set is initHashSet[int](). seq: add insert pop delete
  reversed deduplicate concat find contains count map sort sorted
  filter, any, all, foldl, zip, join, len (sort and sorted also take a
  set: sort(xs), xs.sort((a, b) => b - a), sorted(xs)). Strings: strip
  split join replace
  startsWith endsWith find contains count repeat toLower toUpper insert ...
  (see section 10 for every signature).
  Dates and times: DateTime, Duration, TimeInterval, Timezone and the enums
  Month (mJan..mDec), WeekDay (dMon..dSun) need `import times`. now()
  utcNow() initDateTime(5, mMar, 2024) fromUnix(t) format(dt, "yyyy-MM-dd")
  parse(s, pattern) parseIso(s) inZone(dt, fixedZone(3600)) ... ; operators
  + - * < <= == > >= != work on them: dt + initDuration(days = 1), dt +
  initTimeInterval(months = 1), dt2 - dt1 is a Duration. Fields: dt.year
  .month .monthday .hour .minute .second .nanosecond .weekday .yearday
  .utcOffset (seconds WEST, as in Nim) .zone. echo dt prints ISO 8601.
  Numbers: abs(x), min(a, b) and max(a, b) take ints or floats (two of
  the same kind; an int literal beside a float converts: max(x, 0)) and
  need no import. `import math` adds the constants PI E TAU Inf NegInf
  NaN and, on floats: sin cos tan arcsin arccos arctan arctan2 sinh cosh
  tanh arcsinh arccosh arctanh exp ln log(x, base) log2 log10 pow sqrt
  cbrt hypot floor ceil round trunc isNaN isInf degToRad radToDeg. IEEE
  rules, nothing raises: sqrt(-1.0) is NaN, ln(0.0) is -Inf. floor, ceil,
  round (halves away from zero) and trunc return floats. An int literal
  converts (sqrt(16)); an int variable does not (sqrt(float(n))). div and
  mod are unchanged.
  Integers (also `import math`): floorDiv floorMod (round down), euclDiv
  euclMod (remainder >= 0), divmod(a, b) = (a div b, a mod b) (truncates,
  unlike Python), gcd lcm (never negative), isqrt, and on ints or floats
  sgn(x) (an int) and clamp(x, a, b). A zero divisor raises
  DivByZeroDefect; a result that does not fit, a negative isqrt argument
  or clamp bounds with a > b raise RangeDefect.
  Random numbers (`import random`): randomize(seed) or randomize();
  rand(max) is 0 .. max inclusive for an int and 0.0 up to max for a
  float; rand(a, b) is a .. b inclusive; sample(xs); shuffle(xs) on a
  `var` seq. A seed gives the same sequence on every machine. Without
  randomize the seed comes from the clock (unlike Nim). rand(1..6) is not
  supported, and the generator (xoshiro256**) is not for secrets.
  gauss(mu, sigma) is a normally distributed float (defaults 0.0 and 1.0;
  sigma must be finite and >= 0). It uses libm's ln, so its last digits
  can differ between machines, unlike rand.
  Statistics on a seq[int] or seq[float]: sum(xs), min(xs) and max(xs)
  need no import. `import stats` adds prod cumsum (same element type),
  dot(a, b), argmin argmax (an index), linspace(a, b, n, endpoint = true)
  and, as floats, mean median variance stddev (population) and varianceS
  stddevS (sample, n - 1). An empty seq is a ValueError, except for sum
  (0), prod (1) and cumsum (empty). int sums wrap. A NaN element makes
  min, max and median NaN; argmin and argmax give its index.
  Float text (no import): formatFloat(x, mode, precision) with ffDefault
  (C %g), ffDecimal or ffScientific; precision -1..32, default 16. So
  formatFloat(3.14159, ffDecimal, 2) is 3.14, and ffDecimal with 0 keeps
  the dot (3.). `import math` also has round(x, places). echo and $ print
  floats as before. In fmt"..." write {x:.3f} (also .Ne, .Ng) for a float.

### HTML (HtmlNode)
```
import html
let doc = parseHtml("<ul id=a><li class=x>One</li><li>Two</li></ul>")
for li in doc.select("#a > li"): echo li.text         # CSS selector
echo doc.selectFirst("li.x").attr("class")            # x
var ul = doc.selectFirst("ul")
ul.append(newElement("li"))                           # mutators need `var`
let page = loadHtml("page.html")                      # a file ...
let web = loadHtml("https://example.com", 10)         # ... or a URL (curl)
let rows = fromHtmlTable(page.selectFirst("table"))   # seq[seq[string]]
echo doc.htmlToJson                                   # the tree as JsonNode
```
  One reference type for every node (document, element, text, comment,
  doctype); nil is allowed. parseHtml never fails (lenient, not the HTML5
  algorithm). A query gives a plain seq[HtmlNode]: select selectFirst
  matches closest filterSel notSel texts attrValues; traversal: children
  parent siblings nextAll prevAll parents descendants. Selectors: type
  #id .class [a=v] (also ^= $= *= ~= |= !=) and the combinators ` ` > + ~,
  groups `a, b`, :not :is :has :contains :nth-child ... and the jQuery
  :first :last :eq(n) :gt(n) :lt(n) :even :odd :header :input :checked
  :disabled; a bad selector is a ValueError. Changing: setAttr removeAttr
  addClass removeClass toggleClass setText setHtml remove append prepend
  before after replaceWith cloneNode (a `var` receiver; an attached node
  is moved). Building: newElement newText parseHtmlFragment. prettyHtml
  is for reading. Table cells: colspan/rowspan fill every covered position
  (fromHtmlTable(t, false): one entry per cell). A URL needs `curl`.

### Binary data (byte, seq[byte])
```
let magic = "\x89PNG\r\n"                 # \xHH: a byte in a string
var buf: seq[byte] = magic.toBytes()      # string -> seq[byte]
echo fromBytes(buf) == magic              # true
var pkt: seq[byte] = @[]
pkt.add(packU16BE(0x1234))                # 12 34
pkt.add(packI32LE(-42))                   # d6 ff ff ff
echo toHex(pkt)                           # 1234d6ffffff
echo unpackU16BE(pkt, 0)                  # 4660
echo unpackI32LE(pkt, 2)                  # -42
echo base64Encode("hi")                   # aGk=
echo fromBytes(fromHex("48 69"))          # Hi
```
  A string may hold any bytes: toBytes(s) gives a seq[byte], fromBytes(bs)
  the string back. pack<T><E>(v) writes a number as a seq[byte]: T is U16
  I16 U32 I32 U64 I64 F32 F64, E is LE or BE (little / big endian):
  packU16BE(0x1234) is @[0x12, 0x34]. unpack<T><E>(buf, offset = 0) reads
  one back from a seq[byte] or a string and gives an int (float for F32
  and F64, uint64 for U64). pack raises
  RangeDefect for a value that does not fit (it never truncates), unpack
  raises IndexDefect past the end. toHex(x) (lower case; also toHex(n, len)
  for an int; a sized int has the width of its type: toHex(int8(-1)) is ff)
  and fromHex(s); base64Encode(x), base64Decode(s) (a seq[byte])
  and base64DecodeStr(s) (a string): bad input is a ValueError. bitnot
  bswap16 bswap32 bswap64 rotl32 rotr32 work on ints. xs.add(ys) appends
  all of ys when ys is a seq of the same type.

### Files as bytes and FileStream
```
writeBytes("a.bin", @[1, 2, 3])           # a whole file from a seq[byte]
appendBytes("a.bin", packU16LE(7))        # 01 02 03 07 00
let all = readBytes("a.bin")              # seq[byte]
let part = readBytes("a.bin", 1, 2)       # offset 1, count 2: 02 03
var s = openStream("a.bin", "r+")         # random access
defer: close(s)
echo streamSize(s), " ", getPosition(s)   # 5 0
setPosition(s, 3)                         # also seek(s, 3)
echo unpackU16LE(readStreamBytes(s, 2))   # 7
echo atEnd(s)                             # true
```
  readBytes(path, offset = 0, count = -1), writeBytes(path, data) and
  appendBytes(path, data) work on whole files or a slice (a seq[byte]).
  openStream(path, mode = "rb") opens a FileStream; modes r/rb, w/wb, a/ab,
  r+/rb+ (the file must exist) and w+/wb+; a bad mode is a ValueError, a
  file that cannot be opened an IOError. Reading: readStreamBytes(s, n),
  readStreamStr(s, n) (fewer near the end, none at the end, no error),
  readStreamLine(s) (IOError at the end), readStreamAllBytes(s), atEnd(s).
  Writing: writeStreamBytes(s, data), writeStreamStr(s, text), flush(s).
  Position: getPosition(s), setPosition(s, pos) (also seek; a negative pos
  is an IndexDefect), streamSize(s). close(s) closes it (twice is fine; the
  field s.closed tells); using a closed stream is an IOError. A stream
  that is never closed keeps its file open: use `defer: close(s)`.

## 8. ERRORS AND EXCEPTIONS
```
try:
  raise newException(ValueError, "bad")
except ValueError, KeyError as e:             # several types, `as`
  echo e.msg
except CatchableError:
  echo getCurrentExceptionMsg()
finally:
  echo "always"
type MyErr = object of CatchableError         # own exception type
```
  Hierarchy: Exception > CatchableError (IOError > EOFError, OSError >
  LibraryError, ValueError > JsonParsingError, KeyError,
  ResourceExhaustedError) and Defect (ArithmeticDefect > DivByZeroDefect,
  OverflowDefect, IndexDefect, FieldDefect, RangeDefect, AssertionDefect,
  NilAccessDefect, ReraiseDefect). A bare `raise` re-raises the current
  exception. Legacy forms still work: `raise "msg"` (a CatchableError) and
  `except e:` (lower-case, no type; e is the message string). Very deep
  recursion raises ResourceExhaustedError instead of crashing.
  Compile-time problems (syntax, TypeError, ImportError) stop the program
  before it runs; `nash --check` reports them without running anything.

## 9. MODULES
  A module is a .nash (or .nsh) file checked in its own scope. `m.name` is
  resolved before the program runs, so modules cost nothing at run time.
```
import helpers                  # helpers.f(1) and f(1)
import lib/util, "dir/x.nash"   # a path; the modules are named util, x
import lib/math as m            # m.sin(x)
import util except tmp, Tmp     # every exported name but these
from lib/math import sin, cos   # sin, cos unqualified; math.cos(x) too
from lib/math as m import nil   # qualified only: m.sin(x)
include "snippets/head.nash"    # the file's text, in THIS scope
export util                     # re-export (also: export util except a)
```
  Qualified      m.x (read, assign, m.x += 1), m.f(a), m.f[int](a), m.T,
                 m.Box[int], m.Obj(x: 1), m.Color.red, `except m.Err`,
                 `x of m.T`. A local variable named like a module hides
                 the module name in that scope.
  Visibility     a module that marks one declaration with `*` (proc,
                 iterator, func, converter, var, let, const, type, field:
                 `id*: int`) exports ONLY the marked ones; a module
                 without any `*` exports everything. A private object
                 field cannot be read or built outside its module. The
                 main script is never strict.
  Names          a name declared in the current file hides an imported
                 one. Procs of one name from several modules form one
                 overload set (the same signature twice is an `ambiguous
                 call`). A variable or type that two imports provide is an
                 `Ambiguous identifier` / `Ambiguous type` error: write
                 m.x, or use except / from import.
  Search         `import foo/bar` tries foo/bar.nash, foo/bar.nsh, then
                 foo/bar/bar.nash in: the importing file's directory, its
                 lib/, the current directory, the NASH_PATH directories,
                 std/ and lib/ next to the nash binary. "./x" and "../x"
                 are relative to the importing file only, an absolute path
                 is used as is. `Module not found` lists the directories.
  Symlinks       a script or module reached through a symbolic link imports
                 from the directory of the REAL file: a script linked into
                 ~/bin finds the lib/ next to its target, not ~/bin/lib.
                 `include` does the same. Several links to one file are one
                 module, usable under each name written in an import.
  Rules          import, include and export are top-level only. A module
                 runs once however often it is imported; a circular import
                 or include is an error. `include` shares the private names
                 of the including file and runs again at every execution.
                 `export M` needs M imported first and forwards ALL of its
                 exports.
  Native         times, json, html, math, random and stats are native: no
                 file is read. Their builtins, types and constants need an
                 import.
                 They take every import form above (`import times`,
                 `from json import toJson`, `import html as h`) and work
                 qualified: times.now, html.HtmlNode, times.Month.mJan.
                 `import html as h` offers h.parseHtml but not parseHtml.
                 Without the import: `Unknown proc 'parseHtml' (builtin of
                 module 'html': add 'import html')`. Each file needs its
                 own import, or imports a module that does `export html`.
  Main program   `when isMainModule:` is the one use of `when` (a special
                 form: no other condition, no else, not a value). Its body
                 runs only in the program you started: the script, `-e`
                 code, stdin, every REPL line and what `:load` runs. In an
                 imported module it is parsed but not checked and not run;
                 an `include`d file follows the file that includes it. The
                 body opens no scope: its names stay visible after it.
  REPL           alias.<Tab>, import <Tab>, ?alias, ?alias.name, :modules
                 and :complete: see section 12.

## 10. BUILTIN REFERENCE (generated from BuiltinDocs)
  `?name` or `:help name` shows one entry. A user proc with the same name
  and fitting argument types takes precedence. Every builtin accepts named
  arguments (section 6) except those listed there.
### walkFiles: file patterns (glob)
  walkFiles(pattern) returns the FILES whose path matches `pattern`, as a
  seq[string] sorted by path. The pattern is a path: every part between
  slashes is matched against the entries of one directory. Paths keep the
  form of the pattern ("src/*.nash" gives "src/a.nash", "./x/*" gives
  "./x/a"). No match is an empty seq, not an error. Only files (and
  symbolic links to files) are listed, never directories. Nash has its own
  matcher, so a pattern means the same on every platform.
### 1. Wildcards (inside one path part, they never match a slash)
  *             any run of characters, also none: *.nash  a*  *test*
  ?             exactly one character: file?.txt (file1.txt, not file.txt)
  [abc]         one character of the set: [abc].txt
  [a-z]         one character of a range; mix freely: [a-cx-z0-9]
  [!abc]        one character NOT in the set ([^abc] works too)
  [[:digit:]]   one character of a class: alpha digit alnum upper lower
                space blank punct xdigit cntrl graph print
  A name that starts with a dot is hidden: it is not matched by * ? [..]
  or **, so "*.txt" skips ".notes.txt". Write the dot yourself to include
  hidden names: ".*.txt", ".config/*". The entries . and .. never match.
### 2. Alternatives and sequences: {..} (brace expansion)
  {a,b,c}       a or b or c: src/*.{nash,nsh}  {lib,tests}/*.nash
  {1..5}        a number sequence 1 2 3 4 5; {5..1} counts down
  {1..10..3}    with a step: 1 4 7 10
  {01..10}      zero padded when an end has a leading zero: 01 02 .. 10
  {a..e}        a letter sequence: a b c d e
  Braces nest ({a,b{1,2}}) and may be used several times in one pattern.
  The pattern is first expanded into plain patterns, in the order written,
  and each of them is searched: "{b,a}.txt" lists b.txt before a.txt. The
  files of one expanded pattern are sorted, a file found twice is listed
  once, and a name that does not exist simply gives nothing (the braces do
  not invent files). A { that opens no valid expression stays an ordinary
  character: "{x}" (no comma, no sequence), "{}" and "{a,b" are literal.
  One pattern may expand to at most 10000 patterns, else walkFiles raises
  ValueError ("brace expansion produces more than 10000 patterns").
### 3. Extended patterns: ?(..) *(..) +(..) @(..) !(..)
  Like Bash extglob (always on). The alternatives are separated by | and
  are patterns themselves: they may hold * ? [..] and other extended
  patterns.
  ?(a|b)        zero or one of the alternatives
  *(a|b)        zero or more of them, one after the other
  +(a|b)        one or more of them
  @(a|b)        exactly one of them
  !(a|b)        any text that is NOT a whole alternative
  Examples for the files foo.c foo.h bar.c bar.h readme:
```
*.@(c|h)         bar.c bar.h foo.c foo.h    # one of two endings
!(*.h)           bar.c foo.c readme         # everything but .h files
!(foo).c         bar.c                      # a stem other than foo
*.!(h)           bar.c foo.c                # an ending other than h
+([a-z]).h       bar.h foo.h                # letters only, 1 or more
ba?(r).c         bar.c                      # "ba" then optionally "r"
```
  A ( without a preceding ? * + @ ! is an ordinary character, so
  "f(1).txt" is the file f(1).txt. The five forms need a closing ): with
  none, the characters stay ordinary ("*(x" is * then "(x"). Note the
  change for old scripts: "*(1)" used to mean * followed by "(1)".
### 4. Any depth: **
  A path part that is exactly ** stands for zero or more directories.
  A ** at the end lists every file below. Hidden directories are not
  entered, and a symbolic link to a directory is not followed (so a link
  cannot make a loop). "a**b" is just * twice, not recursive.
  A path part that is exactly *** works like ** but ALSO goes into hidden
  directories, and at the end it lists hidden files too: "tests/***" is
  every file below tests, whatever its name and however deep. Symbolic
  links to directories are still not followed. "a***b" is just * twice.
  In the middle of a pattern *** only changes which directories are
  crossed: the part after it still needs a literal dot to match a hidden
  name ("tests/***/*.gcda" finds x.gcda inside tests/.cache/, but a file
  named .x.gcda needs "tests/***/.*.gcda").
```
**/*.nim              every .nim file below the current directory
src/**/*.{nash,nsh}   nash files of src and of every directory below it
tests/**/n3[0-9]*.nash
src/**                every file below src
tests/***             every file below tests, hidden ones too
tests/***/*.gcda      .gcda files at any depth, also in hidden directories
```
### 5. Special characters in names
  A backslash makes the next character literal: "a\*b.txt" is the file
  a*b.txt, "x\{1,2\}" the file x{1,2}, "f\(1\).txt" the file f(1).txt,
  "\?(x)" a ? and then (x). A set works as well: "a[*]b.txt". On Windows
  a backslash is a path separator like /, so use sets ("a[*]b") there. In
  a Nash string write the backslash twice ("a\\*b.txt") or use r"a\*b.txt".
### 6. Using walkFiles
```
for f in walkFiles("src/**/*.nash"):
  echo f
let logs = walkFiles("logs/app-{2024,2025}-??.log")
if walkFiles("build/*.o").len == 0:
  echo "nothing built yet"
let rest = walkFiles("docs/!(*.md)")       # all files of docs but .md
```
  Differences from a shell: there is no ~ or $VAR expansion (use
  expandTilde and getEnv), only existing files come back (no directories,
  no pattern text left over when nothing matches), the matching is case
  sensitive, and the Zsh extras (qualifiers like *(.), (#i), <1-9>, ^pat)
  are not supported. Our *** (see 4) is not Zsh's ***/, which follows
  links. A pattern that ends with / lists nothing. A directory that
  cannot be read (no permission) is skipped without an error, like in a
  shell.
  For directories use listDir, or walkDirRec(root, true) and filter.
### 7. Matching text: globMatch and globFilter
  The same patterns work on words you already have; nothing is read from
  the disk. globMatch(word, pattern) gives a bool, globFilter(words,
  pattern) keeps the matching words of a seq[string] in their original
  order (no sorting, no duplicate removal). A pattern may also be a
  seq[string]: a word matches when ANY of the patterns matches (an empty
  seq matches nothing).
```
globMatch("src/lib/a.nim", "src/**/*.nim")   # true
globMatch("src/lib/a.nim", "*.nim")          # false: * stays in one part
globMatch("a.nims", "*.{nim,nims}")          # true
globMatch(".env", "*")                       # false: write the dot
globMatch("notes.txt", @["*.md", "*.txt"])   # true: any pattern
"main.nim".globMatch("*.nim")                # method style
let srcs = names.globFilter("src/**/*.{nim,nims}")
```
  The rules are those of walkFiles applied to a path: the word is cut at
  / and every part is matched against the parts of the pattern; ** takes
  whole directories; a name that starts with a dot is only matched by a
  pattern part that starts with a dot (*** is the exception: it takes
  hidden parts too); braces and extended patterns work.
  So for an existing file, globMatch(path, p) is true exactly when
  walkFiles(p) lists it. Matching is plain text: "./a.nim" and "a.nim"
  are different words, and a word is never looked up on disk. An empty
  word matches nothing. A pattern that ends with / matches only words
  that end with /. On Windows a backslash counts as / in words and
  patterns. One pattern may expand to at most 10000 patterns, else
  ValueError.
@@BUILTINS@@

## 11. SHELL INTEGRATION
  Statement form (first thing on a line) - runs in the terminal:
```
!ls -la {dirName}            # streams to the terminal, exit code ignored
!?make test                  # (output, code): printed in the REPL
```
  Expression forms - the REST OF THE LINE is the command:
```
var files = !find . -name "*.nim"    # string: captured stdout
var r = !?git status                 # tuple[output: string, code: int]
```
  String forms (usable inside larger expressions):
```
let code = $"make"           # int: exit code, output goes to the terminal
let text = $$"git log -1"    # string: captured stdout
let (output, status) = $$?"ls /nope"   # merged stdout+stderr and exit code
```
  Functions: sh(cmd) = $"cmd", shOut(cmd) = $$"cmd", shExec(cmd) = $$?"cmd".
  Interpolation: {expr} inside the command is evaluated as Nash and
  inserted as text; write {{ and }} for literal braces; ${VAR} and $VAR
  are left to the shell. Quote untrusted values with quoteShell(x).
  `$(expr)` is NOT a shell call: it converts expr to a string.
  Background processes: startProcess(cmd, args), startShell(cmd), running,
  wait, exitCode, pid, readStdout, readStderr, writeStdin, closeStdin, kill,
  terminate, close (Process type, see section 10).

## 12. THE INTERACTIVE SHELL (REPL)
### Input
  Enter submits a single line; a line that opens a block (ends with ':' or
  '=', or has an open bracket) continues on the next line, and an empty line
  at the end submits the whole block. Alt+Enter submits from anywhere
  inside a block. Lines starting with !, :, % or ? are submitted at once.
  Every cell is numbered: In [N]. A value is printed with its type.
### Keys
  Up / Down         move inside a block; at its top/bottom they walk the
                    history (filtered by what is already typed)
  Left / Right      move; Right at the end of the line accepts the ghost hint
  Ctrl+Left/Right   move by word (Alt+B / Alt+F)
  Home/End, Ctrl+A/E   start / end of line
  Backspace         deletes; at column 0 joins with the line above; removes
                    paired brackets and one indent level at a time
  Ctrl+W / Ctrl+K   delete word backward / delete to the end of the line
  Ctrl+U / Ctrl+Y   delete to the start of the line / paste what was deleted
  Ctrl+R            reverse incremental history search
  Ctrl+L            clear the screen
  Ctrl+C            cancel the current input        Ctrl+D   exit
  History is kept in ~/.nash_history.
### Tab completion (Tab / Shift+Tab cycle through the menu)
  keywords, builtins, types, your variables, procs, templates and types
                    (times, json, html names once imported)
  template <Tab>    the template names (to redefine or overload one)
  f(x) d<Tab>       `do` after a call (the block marker of `f(x) do:`)
  {.<Tab>           pragma names: inject gensym dirty inline noinline
                    noSideEffect
  obj.<Tab>         fields, enum members, methods of the value's type, and
                    user procs whose first parameter has that type
  alias.<Tab>       the exported names of an imported module (a local
                    variable of that name wins); for times, json and
                    html: their builtins, types and enum constants
  import <Tab>      module files (without extension) and directories of the
                    search path (section 9); also include, from, export.
                    times, json, html (and std/times ...) are offered too,
                    but not after include
  from M import <Tab>  names of a native module, or of a file module
                    that this session has already loaded
  :<Tab> %<Tab>     REPL commands            :load :cd :ls :edit :save   paths
  inside "..."      file names
  !<Tab>            shell escape: command names (first word, after | ; & (
                    and after sudo/env/xargs...) come from bash `compgen -c`,
                    $VARS from `compgen -v`, file names from the file system:
                    `!gi<Tab>` `!ls ~/Do<Tab>` `!echo $HO<Tab>`. Needs bash on
                    PATH for names; files work without it. A grey ghost hint
                    from the history is shown while you type (Right accepts).
### Values and introspection
  _  __  ___        the last three expression values (typed)
  _N                the value of Out[N], e.g. `_3 + 10`
  name?  ?name      type, signature, value or documentation of a symbol,
                    builtin, type or expression (`xs?` lists its methods)
                    a user proc or template: parameter names, defaults,
                    pragmas, doc string
  ?alias            an imported module: file, import filters, its exports
                    (a native module shows `built in` as its file)
  ?alias.name       one member: signature, value, type or documentation
### Commands (':' or '%' prefix, e.g. :whos or %whos)
  :help [topic]     quick help, or the same as `?topic`
  :full_help        this manual (pager keys: j k Space b g G / ? n N q)
  :whos             table of all variables (kind, type, value)
  :vars             variables as `var name: type = value`
  :procs            user procs and templates: signature and first line
                    of the doc string
  :types            user types (enums, objects, aliases)
  :modules          loaded modules: alias, number of exports and notes
                    (native, strict (*), qualified only, from:, except:,
                    re-exports, indirect)
  :type <expr>      static type of an expression without running it
  :time <stmt>      wall-clock time of a statement or expression
  :timeit <expr>    benchmark with automatic loop scaling
  :history [n]      last n inputs (default 25); also :hist
  :save <file>      write the inputs of this session to a .nash file
  :load <file>      run a file inside this session (its names stay defined)
  :edit [file]      write code in $EDITOR (nano or vi if unset); run on exit
  :pwd  :cd [dir]  :ls [dir]     working directory (:cd alone goes home)
  :clear  :cls      clear the screen
  :reset            forget all variables, procs and types
  :ast <code>       statement kinds of the parsed code
  :complete <line>  print the Tab completions of a line (no terminal
                    needed; put the line in double quotes to keep spaces)
  :q  :quit  :exit  leave (also Ctrl+D)
  A failed input (also a failed import or :load) is rolled back: the
  session keeps its previous state.

## 13. KNOWN LIMITS
  No closure iterators, no generic type aliases, no upcasting of ref
  objects, no `$("cmd")` shell call (use sh("cmd") or $"cmd").
  Sized numbers: byte and the other sized types wrap around on overflow
  (there is no overflow error; plain int wraps too: the largest int + 1
  is the smallest), are a little slower than int, and
  never convert implicitly except literals (write int(b)). uint64 lives in
  a signed 64-bit slot; its results carry an unsigned flag, so printing and
  comparing read values above 2^63-1 as unsigned (int(x) gives the signed
  bit pattern); an unsuffixed literal above high(int) is an error. float32
  is rounded to single precision but stored and printed as a 64-bit float.
  byte(300) wraps to 44, but the literal 300'u8 is a compile error.
  A seq[byte] from toBytes, readBytes, stream reads, fromHex, base64Decode
  or pack* takes one byte per element, and so do its slices and copies. One
  built by map, filter, sorted, reversed, zip, deduplicate or typed JSON
  takes one value (several bytes) per element. Read very big files in
  chunks with a FileStream. A FileStream that is never closed
  keeps its file open (use `defer: close(s)`); there is no finalizer.
  Modules: names, procs and variables are per module, but TYPES and
  converters are not: all modules share one type registry, so two modules
  must not declare a type of the same name, an unqualified type ignores
  `from M import` / `except`, and a converter works everywhere once its
  module is loaded. `export` forwards whole modules only (there is no
  `export m.sin`), and `from M import a` followed by `export M` still
  forwards all of M. `object of m.Parent` is not parsed. With `import a as
  m` and `import b as m` the last module wins for qualified variables. A
  generic proc of two modules with the same instance signature resolves to
  the first. `./` and `../` need `/`. Symbolic links are not followed on
  Windows (not tested). In the REPL, `from M import <Tab>` knows only
  loaded modules, and a
  module that fails at RUN time stays loaded (importing it again is a no-op).
  `when` exists only as `when isMainModule:`. `isMainModule` is not a value
  (`if isMainModule:` is an error), there is no elif or else, and a `defer:`
  inside the body ends with the body.
  Sets: `{}` is an empty Table; keys/hasKey/values still typecheck on a set;
  `pop` removes the newest element; `-+-` has no operator form
  (use symmetricDifference). Default values of skipped named arguments are
  evaluated in the caller's frame, so keep them constants.
  Date/time: zones are UTC, the machine's local zone (DST aware) and fixed
  offsets only (no named zones); ord(mMar) is 2 (Nim: 3), use monthNumber;
  assigning to a DateTime field does not update the derived fields.
  HTML: no <html>/<head>/<body>/<tbody> is invented and misnested
  formatting tags are not re-parented; entities are the HTML 4 names (and
  &apos;) and need their `;`; `:hover` and pseudo-elements are errors;
  loadHtml(url) shells out to curl (no cookies, headers or POST).
  walkFiles: Nash matches the patterns itself (see section 10): no ~ or
  $VAR, no Zsh qualifiers; ** skips hidden and symlinked directories, ***
  skips only the symlinked ones; matching is case sensitive; one pattern
  may expand to at most 10000 patterns; extended patterns are always on,
  so a literal (
  after ? * + @ ! needs a backslash.
  Native modules: a type NAME needs the import, a VALUE of that type does
  not; `x of DateTime` is not checked for the import; `from times import
  now` does not offer DateTime.
  Untyped lambdas cannot be inferred inside seq/table literals, object
  construction, case/if branches or as the body of another lambda: annotate
  the parameters there. Command-call syntax is not allowed inside a larger
  expression and not as `foo x:` blocks; `foo -x` is a subtraction.
  Templates: substitution only. There is no macro, quote do, bind, mixin,
  static, `when` in a body, a typed varargs (varargs[int]) or a
  template operator: each is an error. An unknown constraint name is an
  error. A typedesc parameter is a type name and a pasted copy. A type
  name is called like its builtin conversion: T(x) and F(x) work for int,
  float, bool and the sized numbers, also for an alias (type F = float)
  and a generic parameter; no other type is callable like that (an
  object takes named fields). T is fixed by a typed argument or
  f[int](x) only (not by an untyped one or the result type); f[int](x)
  works for a plain name,
  not m.f[int](x). A
  template is declared at the top level only, and a trailing block is
  parsed at statement level and after `=`, `return`, `yield`, `discard`,
  once per call (no `do (a, b):`, no `t x, do:`). Free names of a
  body resolve at the call site (Nim: where the template is written), so a
  template of a module that calls a private helper of that module fails
  where the helper is not visible. Renaming goes by NAME, not by scope: a
  name the body declares is renamed everywhere in it. A local type of a
  body and the parameters of its local named procs keep their names (they
  leak). An argument that is not `untyped` is checked on a separate parse,
  so an int literal is not converted for a float parameter. An error may
  show a generated name such as _tm3_t0. ?name never shows the body of a
  template. A varargs[untyped] list is pasted, it is not a seq (no a.len,
  no `for x in a`; write @[a] for that), and an argument written
  name = value is a named argument, not a list element.

## 14. EDITORS AND FORMATTER

### Language server
  `nash --lsp` is a language server inside the nash binary. It parses and
  type-checks your files and never runs them. It offers diagnostics while
  you type (also with unsaved imports), completion, signature help, hover,
  go to definition / declaration / type, outline, links, references,
  highlight, rename, workspace symbols, call hierarchy, semantic tokens,
  folding, selection ranges, inlay hints, a quick fix that adds a missing
  `import`, and formatting (whole file, range, on Enter).

### Editors
  Clients are in the editors/ directory of the sources.
  VSCode        editors/vscode; setting nash.path. On-type formatting
                needs editor.formatOnType.
  Neovim        editors/neovim: filetype, syntax and server start.
  ned           editors/ned/nash.nims; setting plugins.nash.path. Install
                it as a regular file (not a symlink) and grant the "shell"
                permission when ned asks.
  Any other LSP client can start `nash --lsp` over stdio.

### Formatter
  Indents blocks by 2 spaces (whatever the editor's tab size), normalises
  spacing and keeps your line breaks and comments. At most one blank line
  in a row. It returns a file unchanged when it cannot keep the meaning.

### Limits of the server
  Bodies of templates, and of generic procs that are never instantiated,
  have no hover, references or local completion. Only the first error of a
  top-level statement is shown. Templates have no signature help.
"""

# Splits `text` into lines that fit `width` columns when printed after `indent` spaces.
proc manWrap(text: string, indent: int, width = 78): seq[string] =
  var cur = ""
  for w in text.splitWhitespace():
    if cur.len == 0:
      cur = w
    elif indent + cur.len + 1 + w.len > width:
      result.add(cur)
      cur = w
    else:
      cur.add(" " & w)
  if cur.len > 0: result.add(cur)

proc manBuiltinReference(): string =
  var cats: seq[string]
  for d in BuiltinDocs:
    if d.category notin cats: cats.add(d.category)
  cats.sort()
  for c in cats:
    result.add("\n  " & CBold & CCyan & c & CReset & "\n")
    var docs: seq[BuiltinDoc]
    for d in BuiltinDocs:
      if d.category == c: docs.add(d)
    docs.sort(proc (a, b: BuiltinDoc): int = cmp(a.name, b.name))
    for d in docs:
      let sigLines = manWrap(d.sig, 8)
      for i, l in sigLines:
        result.add((if i == 0: "    " else: "        ") & CYellow & l & CReset & "\n")
      for l in manWrap(d.desc, 8):
        result.add("        " & l & "\n")

proc renderManual(src: string): string =
  var inCode = false
  for raw in src.splitLines():
    let line = raw.replace("TRIPLEQ", "\"\"\"")
    if line.startsWith("```"):
      inCode = not inCode
    elif inCode:
      result.add("    " & CGreen & line & CReset & "\n")
    elif line.startsWith("## "):
      result.add("\n" & CBold & CYellow & line[3 .. ^1] & CReset & "\n")
    elif line.startsWith("### "):
      result.add(CBold & CCyan & line[4 .. ^1] & CReset & "\n")
    elif line == "@@BUILTINS@@":
      result.add(manBuiltinReference())
    elif line == "@@KEYWORDS@@":
      for l in manWrap(nashKeywords().join(", "), 4):
        result.add("    " & l & "\n")
    else:
      var done = false
      if line.len > 3 and line.startsWith("  ") and line[2] != ' ':
        let idx = line.find("  ", 3)
        if idx > 2 and idx <= 32:
          result.add("  " & CBold & line[2 ..< idx] & CReset & line[idx .. ^1] & "\n")
          done = true
      if not done: result.add(line & "\n")

proc getFullHelpManual(): string =
  result = CBold & CCyan & "=".repeat(78) & "\n" &
           "  NASH " & NashVersion & " - LANGUAGE, SHELL AND REPL MANUAL\n" &
           "=".repeat(78) & CReset & "\n\n"
  result.add(renderManual(ManualSource))
