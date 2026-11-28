#!/usr/bin/env python3
"""
Complete :full_help manual. The old text described features wrongly (`var code = !cmd` returns stdout, `_exit_code` does not
exist) and omitted most of the language. The new manual is a markup text (ManualSource) rendered by renderManual; the builtin
reference and the reserved words are generated from BuiltinDocs / nashKeywords().
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-full-help",
          title="complete :full_help manual",
          requires=["claude-bang-completion"])   # revision line chain: patches 1 -> 2 -> 3

# base commit seen by the author: not known (snapshot = code.txt + ARCHITECTURE.md rev 16, 98 tests)

p.edit("src/22_pager_manual.nim", "replace getFullHelpManual by the generated manual",
r'''proc getFullHelpManual(): string =
  result = CBold & CCyan & "==============================================================================\n" &
           "              NASH SCRIPTING LANGUAGE & INTERACTIVE SHELL MANUAL              \n" &
           "==============================================================================" & CReset & "\n\n" &
           CBold & CYellow & "1. OVERVIEW & PHILOSOPHY" & CReset & "\n" &
           "  Nash is a statically-typed, indentation-based scripting language inspired by\n" &
           "  Nim and modern interactive environments like IPython. It combines shell\n" &
           "  scripting ergonomics with compiled static type safety and high performance.\n\n" &
           CBold & CYellow & "2. SHELL EXECUTION SYNTAX" & CReset & "\n" &
           "  Nash supports first-class shell command integration with variable interpolation:\n\n" &
           "  " & CBold & "!cmd [args]" & CReset & "        Run command, stream output to terminal, return exit code.\n" &
           "                     Example: " & CGreen & "var code = !ls -la {dirName}" & CReset & "\n\n" &
           "  " & CBold & "var x = !cmd" & CReset & "      In expression context, captures stdout as string.\n" &
           "                     Example: " & CGreen & "var files = !find . -name \"*.nim\"" & CReset & "\n\n" &
           "  " & CBold & "var x = !?cmd" & CReset & "     Captures merged output (stdout+stderr) and exit code.\n" &
           "                     Returns: " & CCyan & "tuple[output: string, code: int]" & CReset & "\n\n" &
           "  " & CBold & "String Quotes:" & CReset & "     $\"cmd\" (exit code), $$\"cmd\" (stdout), $$?\"cmd\" (output+code).\n\n" &
           CBold & CYellow & "3. VARIABLE INTERPOLATION IN SHELL COMMANDS" & CReset & "\n" &
           "  Any expression inside {expr} is evaluated and substituted into the command:\n" &
           "    " & CGreen & "let filename = \"test.txt\"" & CReset & "\n" &
           "    " & CGreen & "!cat {filename} | wc -l" & CReset & "\n" &
           "    " & CGreen & "let files = !ls -l {getCurrentDir() / \"src\"}" & CReset & "\n\n" &
           CBold & CYellow & "4. INTERACTIVE REPL KEYBINDINGS & 2D MULTI-LINE EDITING" & CReset & "\n" &
           "  Nash features a full 2D cursor-addressable multi-line block editor:\n\n" &
           "  " & CBold & "Arrow Up/Down:" & CReset & "      Navigate between lines within a multi-line block.\n" &
           "                     At line 0 (top), Up searches command history.\n" &
           "                     At bottom line, Down moves forward in history.\n" &
           "  " & CBold & "Arrow Left/Right:" & CReset & "  Move cursor horizontally (wraps around lines).\n" &
           "                     Right at end of line accepts ghost suggestion.\n" &
           "  " & CBold & "Ctrl+Left/Right:" & CReset & "   Jump by words (also Alt+B / Alt+F).\n" &
           "  " & CBold & "Home / End:" & CReset & "        Jump to line start (Ctrl+A) or line end (Ctrl+E).\n" &
           "  " & CBold & "Enter:" & CReset & "             Submits single-line commands immediately.\n" &
           "                     In multi-line blocks, creates a new indented line.\n" &
           "                     An empty line at the end submits the entire block.\n" &
           "  " & CBold & "Alt+Enter:" & CReset & "         Force-submits the block from anywhere inside it.\n" &
           "  " & CBold & "Backspace:" & CReset & "         Deletes character; at col 0 merges with line above;\n" &
           "                     smart-dedents indentation levels and removes paired brackets.\n" &
           "  " & CBold & "Ctrl+R:" & CReset & "            Reverse incremental history search.\n" &
           "  " & CBold & "Ctrl+L:" & CReset & "            Clear terminal screen.\n" &
           "  " & CBold & "Ctrl+C / Ctrl+D:" & CReset & "   Cancel current block / Exit interpreter.\n\n" &
           CBold & CYellow & "5. TAB AUTOCOMPLETION & SUGGESTIONS" & CReset & "\n" &
           "  " & CBold & "Tab / Shift+Tab:" & CReset & "   Inline cycling completion without line breaks.\n" &
           "  " & CBold & "Dot Completion:" & CReset & "    obj.<Tab> introspects fields, enum tags & methods.\n" &
           "  " & CBold & "File Paths:" & CReset & "        Path completion inside quotes or after :cd, :load, :ls.\n" &
           "  " & CBold & "Ghost Hints:" & CReset & "       Inline gray ghost suggestion from history.\n\n" &
           CBold & CYellow & "6. IPYTHON FEATURES & HISTORY VARIABLES" & CReset & "\n" &
           "  " & CBold & "In [N] / Out [N]:" & CReset & "  Numbered prompt cells with formatted output and types.\n" &
           "  " & CBold & "_, __, ___:" & CReset & "        Last 3 expression values (statically typed in session).\n" &
           "  " & CBold & "_N:" & CReset & "                Result of Out[N] (e.g. `_1 + 10`).\n" &
           "  " & CBold & "_exit_code:" & CReset & "        Exit status code of the last shell command.\n" &
           "  " & CBold & "obj? or ?obj:" & CReset & "      Inspect symbol, type, signature, and documentation.\n\n" &
           CBold & CYellow & "7. REPL COLON & MAGIC COMMANDS" & CReset & "\n" &
           "  " & CMagenta & ":full_help / %full_help" & CReset & "  Open this interactive full documentation manual.\n" &
           "  " & CMagenta & ":help / %help [topic]" & CReset & "    Show quick help or inspect a specific topic.\n" &
           "  " & CMagenta & ":whos / %whos" & CReset & "            Display table of all session variables, kinds & values.\n" &
           "  " & CMagenta & ":procs / %procs" & CReset & "          List all user-defined procedures and signatures.\n" &
           "  " & CMagenta & ":types / %types" & CReset & "          List all user-defined types (enums, objects).\n" &
           "  " & CMagenta & ":type <expr>" & CReset & "             Check the static type of an expression without running.\n" &
           "  " & CMagenta & ":time <stmt>" & CReset & "             Measure wall-clock execution time.\n" &
           "  " & CMagenta & ":timeit <expr>" & CReset & "           Benchmark an expression with multi-round loop scaling.\n" &
           "  " & CMagenta & ":history [n]" & CReset & "             Display command history.\n" &
           "  " & CMagenta & ":save <file.nash>" & CReset & "        Export input cells from current session to a file.\n" &
           "  " & CMagenta & ":load <file.nash>" & CReset & "        Execute script file inside the current session.\n" &
           "  " & CMagenta & ":edit [file]" & CReset & "             Open external editor ($EDITOR) and run on save.\n" &
           "  " & CMagenta & ":pwd / :cd / :ls" & CReset & "         Working directory navigation.\n" &
           "  " & CMagenta & ":clear / :cls" & CReset & "            Clear terminal screen.\n" &
           "  " & CMagenta & ":reset" & CReset & "                   Reset all state, types, and variables.\n" &
           "  " & CMagenta & ":q / :quit / :exit" & CReset & "       Exit the REPL.\n\n" &
           CBold & CYellow & "8. LANGUAGE SYNTAX & BUILT-IN LIBRARIES" & CReset & "\n" &
           "  " & CBold & "Types:" & CReset & "        int, float, bool, string, seq[T], Table[K, V], tuple, object, enum, ref T\n" &
           "  " & CBold & "Semantics:" & CReset & "    seq/Table/tuple/object copy on assignment (like Nim); `ref` types share.\n" &
           "                     type Node = ref object / newRef(x) / nil / isNil(r) / deref(r)\n" &
           "  " & CBold & "Control:" & CReset & "      if/elif/else, while, for x in xs, case/of/else, try/except/finally,\n" &
           "                     block [label]: (also as expression), break [label], defer:\n" &
           "  " & CBold & "Strings:" & CReset & "      &\"interpolated {var}\", r\"raw\", \"\"\"multi-line\"\"\"\n" &
           "  " & CBold & "Regex:" & CReset & "        re\"pattern\" (flags: i, m, s, x), match, search, findAll, replace\n" &
           "  " & CBold & "JSON:" & CReset & "         toJson, toJsonPretty, parseJson, fromJson(str, Type)\n" &
           "  " & CBold & "Process:" & CReset & "      startProcess, running, wait, readStdout, writeStdin, kill\n" &
           "  " & CBold & "Filesystem:" & CReset & "   readFile, writeFile, appendFile, readLines, listFiles, walkFiles, walkDirRec,\n" &
           "                     fileSize, fileMtime, findExe, sleep, parseArgs\n" &
           "  " & CBold & "Functional:" & CReset & "   map, filter, any, all, foldl, zip, reversed, deduplicate\n"''',
r'''# ---- :full_help manual ----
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
  newRef(x) give reference semantics; the only integer type is 64-bit int.
  This manual: the shell (2), the language (3-9), the builtin reference
  (10, generated from the same table as `?name`), shell commands (11),
  the REPL (12), limits (13). Press q to leave.

## 2. COMMAND LINE
  nash                       start the REPL (stdin is a terminal)
  nash script.nash [args]    run a script; args() returns the arguments
  nash --check script.nash   type-check a script and its imports, no run
  nash -e 'code' [args]      run code from the command line (-c is the same)
  nash -i script.nash        run a script, then stay in the REPL
  nash -                     read the script from stdin
  echo 'echo 1' | nash       piped input is run as a script
  nash -h, --help            usage            nash -v, --version   version
  Exit status: 0 ok; 1 runtime error or unhandled exception; 2 compile
  error (syntax or type error), unreadable file, bad option. Errors are
  written to stderr. quit(code) exits with `code`.

## 3. SOURCE BASICS
  Blocks         indentation (spaces only, tabs are an error); a block
                 follows a line that ends with ':' or '='.
  Comments       '#' up to the end of the line.
  Statements     one per line; ';' separates statements on one line like a
                 line break (`echo 1; echo 2`). Lines continue freely inside
                 (), [] and {}; ';' is an error there.
  echo           `echo a, b` prints the values joined WITHOUT a separator
                 and ends the line.
  Reserved words:
@@KEYWORDS@@
  Contextual words: as (in `except T as e`), ref.

### Literals
```
42   1_000_000   0xFF   0b1010   0o17        # int (64-bit)
3.14   0.5                                    # float
true  false   nil                             # bool, nil
"text\n"      r"raw \d"      TRIPLEQtwo linesTRIPLEQ
&"x = {x + 1}"                                # interpolation, {{ }}
re"^\d+$"                                     # Regex (flags: i m s x)
@[1, 2, 3]    {"a": 1, "b": 2}    {1, 2, 3}   # seq, Table, set
(1, "x")      (name: "a", age: 3)             # tuple, named tuple
```
  String escapes: \n \r \t \e \\ \" \'. A raw string r"..." keeps
  backslashes (write "" for a quote). Integers: `div`/`mod` are integer
  division; `/` on numbers is float division and on two strings joins
  paths ("a" / "b" is "a/b"). int and float never mix implicitly: use
  float(x) or int(x).

## 4. VARIABLES AND TYPES
```
var n = 1                 # mutable, type inferred (int)
let s: string = "hi"      # immutable, explicit type
const Limit = 100         # compile-time constant
let (a, b) = (1, "x")     # tuple destructuring
```
  Types: int float bool string void | seq[T] | Table[K, V] | HashSet[T]
  (also OrderedSet[T], set[T]: one type, insertion order) | tuple[a: int,
  b: string] | object | enum | ref object | proc(x: int): int | JsonNode |
  Regex | Process. User types: `type Name = ...` (also generic, see 6).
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
  Calls: f(a, b)   x.f(a) (UFCS)   foo a, b (command call at the start of
  a statement or after = var let return discard).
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
  Table; an empty set is initHashSet[int](). seq: add pop delete
  reversed deduplicate concat find contains count map
  filter, any, all, foldl, zip, join, len. Strings: strip split join replace
  startsWith endsWith find contains count repeat toLower toUpper ...
  (see section 10 for every signature).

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
  import helpers      import lib/util      import "dir/file.nash"
  import a, b
  The file is looked up as name.nash then name.nsh, first next to the
  importing file, then in the current directory. Import is allowed only at
  top level, a module is loaded once, a circular import is an error. All
  names of a module are merged into one scope (no namespaces yet): a later
  definition silently wins.

## 10. BUILTIN REFERENCE (generated from BuiltinDocs)
  `?name` or `:help name` shows one entry. A user proc with the same name
  and fitting argument types takes precedence. Every builtin accepts named
  arguments (section 6) except those listed there.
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
  keywords, builtins, types, your variables, procs and types
  obj.<Tab>         fields, enum members, methods of the value's type, and
                    user procs whose first parameter has that type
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
### Commands (':' or '%' prefix, e.g. :whos or %whos)
  :help [topic]     quick help, or the same as `?topic`
  :full_help        this manual
  :whos             table of all variables (kind, type, value)
  :vars             variables as `var name: type = value`
  :procs            user procs and their types
  :types            user types (enums, objects, aliases)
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
  :q  :quit  :exit  leave (also Ctrl+D)
  A failed input is rolled back: the session keeps its previous state.

## 13. KNOWN LIMITS
  No closure iterators, no sized integers (uint8, int32...), no generic type
  aliases, no module namespaces (imports merge names), no upcasting of ref
  objects, no `$("cmd")` shell call (use sh("cmd") or $"cmd").
  Sets: `{}` is an empty Table; keys/hasKey/values still typecheck on a set;
  `pop` removes the newest element; `-+-` has no operator form
  (use symmetricDifference). Default values of skipped named arguments are
  evaluated in the caller's frame, so keep them constants.
  Untyped lambdas cannot be inferred inside seq/table literals, object
  construction, case/if branches or as the body of another lambda: annotate
  the parameters there. Command-call syntax is not allowed inside a larger
  expression and not as `foo x:` blocks; `foo -x` is a subtraction.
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
  result.add(renderManual(ManualSource))''')

A = "ARCHITECTURE.md"
p.edit(A, "revision line", "**Revision 18** (2026-11-28).", "**Revision 19** (2026-11-28).")
p.edit(A, "history entry",
"rev 18 = `!cmd` Tab completion (13, 15, 17). If you were given an older revision",
"rev 18 = `!cmd` Tab completion (13, 15, 17);\nrev 19 = complete `:full_help` manual (13, 15). If you were given an older revision")
p.edit(A, "section 13 manual",
"* Wishlist for this side (not done, or not working yet): a complete `:full_help` manual.",
"* Done: the `:full_help` manual (22) is the markup text `ManualSource` rendered by `renderManual`; the builtin reference and the reserved\n"
"  words are generated from `BuiltinDocs` / `nashKeywords()`. RULE: a change that adds or alters syntax, a REPL command or a key binding\n"
"  updates `ManualSource` in the same patch. Keep its lines within 78 columns (the pager counts lines, not wrapped rows).")
p.edit(A, "section 15 planned order",
"Tab menu,\n`:full_help` manual (write the manual last, after the language side stabilises).",
"Tab menu\n(the `:full_help` manual is done: keep it in sync, section 13).")
p.edit(A, "decision log",
"a process per key press would make typing lag |",
"a process per key press would make typing lag |\n"
"| The `:full_help` manual is a markup text rendered at run time, with builtins and keywords generated from the tables | the hand-written builtin list of the old manual had already fallen behind; generated parts cannot |")

p.run()
