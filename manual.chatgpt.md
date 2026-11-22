# Nash Manual

> **Nash 2.3 — language, scripting interpreter, and interactive shell**
>
> This manual is written from a source-level analysis of `nash_merged_claude2.nim`. It documents the implementation in that file, rather than assuming full compatibility with Nim, Bash, PCRE, or another language. Where a feature is only partially implemented, that limitation is called out.

## 1. What Nash is

Nash is a statically typed, indentation-sensitive scripting language and interpreter implemented in Nim. It combines:

- a Nim-inspired language: declarations, typed collections, procedures, objects, enums, control flow, lambdas and imports;
- shell integration: execute commands, interpolate Nash expressions into command lines, capture output and inspect exit codes;
- a built-in library for files, directories, environment variables, JSON, regular expressions, strings, sequences, tables and subprocesses;
- an IPython-style interactive REPL with persistent state, result history, introspection, timing, completion and a multi-line editor.

Nash is an interpreter with a front-end that parses and statically type-checks code before executing it on a register/slot virtual machine. It is not a transpiler to Nim and does not expose the full Nim standard library or grammar.

### 1.1 Version and implementation model

The source declares `NashVersion = "2.3"`.

The execution pipeline is:

1. **Lexing** — source is converted to tokens; indentation produces `INDENT`/`DEDENT` tokens.
2. **Parsing** — tokens become statements and expressions.
3. **Static checking** — names, types, calls, assignments, control flow and imports are checked.
4. **Execution** — checked AST nodes execute on Nash's register-slot VM.

A script is checked before its statements execute. A compile/type error therefore prevents that script's execution from starting. Runtime errors occur during VM execution. The `--check` mode performs the front-end checks without executing the program.

### 1.2 Design characteristics

- **Static types:** variables and expressions have resolved types; assignments and procedure calls are checked.
- **Type inference:** a variable can infer its type from its initializer.
- **Indentation defines blocks:** a colon followed by a newline starts an indented block.
- **Value semantics by default:** sequences, tables, tuples and ordinary objects are copied on assignment; `ref` types share an instance.
- **Shell-oriented:** command execution is part of the language, not just a REPL escape hatch.
- **Interactive persistence:** REPL declarations and values remain available across cells until reset or exit.

## 2. Running Nash

The executable is invoked as `nash`.

```text
nash                       start the interactive REPL
nash script.nash [args]    run a script
nash --check script.nash   parse and type-check script and imports only
nash -e 'code' [args]      execute source supplied on the command line
nash -c 'code' [args]      alias for -e
nash -i script.nash        run a script, then enter the REPL
nash -                     read source from standard input
echo 'echo 1' | nash       non-interactive stdin is treated as a script
nash -h | --help           show command-line help
nash -v | --version        show version
```

### 2.1 Choosing the execution mode

| Invocation | Behaviour |
|---|---|
| `nash` in a terminal | Starts the interactive REPL. |
| `nash` with stdin redirected or piped | Reads all stdin and runs it as a script. |
| `nash file.nash` | Runs the named script. |
| `nash -e '...'` / `-c` | Runs the supplied source string. |
| `nash -` | Reads a script from stdin, with remaining arguments passed to `args()`. |
| `nash --check file.nash` | Checks source and imports; does not run it. |
| `nash -i file.nash` | Runs the script and then starts a REPL with the same type-checker/VM state. |

The script's arguments are available through `args(): seq[string]`. The script path itself is not included in that sequence by the VM's `scriptArgs` setup.

### 2.2 Exit status

The script runner returns:

- `0` on successful execution;
- `2` for Nash compile/parse/type-check errors;
- `1` for Nash runtime errors and other caught runtime exceptions.

`--check` returns `0` when checking succeeds and `2` on a check/compile error. CLI usage errors and missing script files use status `2`.

### 2.3 File extensions

Imports resolve a supplied module name as either `.nash` or `.nsh` unless the import string already ends with one of those extensions.

## 3. Source layout, whitespace and comments

### 3.1 Indentation

Nash uses indentation to delimit blocks. Use spaces, not tabs, for indentation. A tab at the beginning of an indented line is a lexer error. Indentation must return to a previously established indentation level; inconsistent indentation is rejected.

```nash
if score >= 80:
    echo "pass"
    echo "well done"
else:
    echo "try again"
```

A block can also be written as a single statement after the colon:

```nash
if ready: echo "go"
```

The parser supports newlines inside parentheses, brackets and braces without treating those newlines as statement boundaries. This is useful for long calls and literals.

### 3.2 Comments

`#` begins a line comment. It is recognized both at the start of a line and within a line outside string literals.

```nash
# A comment
var count = 3  # inline comment
```

### 3.3 Case sensitivity and identifiers

Identifiers consist of ASCII letters, digits and underscores, and cannot start with a digit. Keywords are reserved. The lexer recognises the keywords listed in the syntax reference below. The implementation's identifier lexer is ASCII-oriented.

### 3.4 Statement boundaries

A newline normally terminates a statement. Semicolon-separated statements are not part of the implemented grammar. Parentheses/brackets/braces suppress newline tokens while open.

## 4. Lexical forms and literals

### 4.1 Numbers

```nash
var whole = 42
var underscored = 1_000_000
var ratio = 3.14159
var negative = -12
```

Integer and decimal floating-point literals are supported. Underscores in numeric literals are removed before conversion. The lexer recognises a decimal point as part of a float when it is followed by a digit. Exponent notation and hexadecimal/binary integer literals are not implemented by this lexer.

### 4.2 Booleans and nil

```nash
var enabled = true
var disabled = false
var missing = nil
```

`true` and `false` are boolean literals. `nil` is the nil value used with reference types.

### 4.3 Strings

Double-quoted strings support escapes and may span lines when written with triple quotes:

```nash
var name = "Nash"
var message = "first line\nsecond line"
var multi = """A multi-line
string literal."""
```

The escaped-string reader recognises `\\n`, `\\r`, `\\t`, `\\e`, `\\\\`, `\\\"` and `\\'`. For any other escaped character, the backslash is discarded and the following character is inserted literally. Triple-quoted strings preserve newlines and do not run this escape-processing path.

Single-quoted literals are character-like string values. The lexer reads one source byte (or one supported escaped byte) and stores it as a Nash string; this is not a Unicode-aware character literal:

```nash
var letter = 'A'
var newline = '\n'
```

They are not a distinct `char` type.

### 4.4 Raw strings

Prefix a string with `r` to suppress normal escape processing:

```nash
var pathPattern = r"C:\temp\new"
var regexText = r"\d{4}-\d{2}-\d{2}"
```

Raw strings are particularly useful for regular expressions and Windows-style paths.

### 4.5 Interpolated strings

Both `&"..."` and `fmt"..."` create interpolated strings. An expression enclosed in braces is evaluated and converted to text:

```nash
var user = "Ada"
var count = 3
echo &"Hello {user}; count = {count}"
echo fmt"twice = {count * 2}"
```

Interpolation is parsed as Nash expressions, not shell interpolation. Use `&` to concatenate ordinary strings.

### 4.6 Regular-expression literals

`re"pattern"` is syntactic sugar for `re("pattern")`:

```nash
var datePattern = re"\d{4}-\d{2}-\d{2}"
var insensitive = re"hello"  # use re("hello", "i") to set flags
```

The pattern is read as a raw string. Flags are supplied with the `re()` function, not appended to the literal.

## 5. Types

### 5.1 Built-in types

| Type | Meaning |
|---|---|
| `int` | Integer |
| `float` | Floating-point number |
| `bool` | Boolean |
| `string` | String |
| `void` | No value / procedure return with no result |
| `any` | Dynamic/unknown type used internally in selected contexts |
| `nil` | Nil value |
| `seq[T]` | Sequence whose elements have type `T` |
| `Table[K, V]` | Ordered table mapping keys of type `K` to values of type `V` |
| `tuple[...]` | Fixed set of typed fields |
| user enum | Named enumeration |
| user object | User-defined record/object |
| `ref T` | Shared reference to a supported aggregate type |
| `JsonNode` | Dynamic JSON value |
| `Regex` | Compiled Nash regular expression |
| `Process` | Managed subprocess handle |
| `proc(...): T` | Procedure/function type |

`any` is not a general escape hatch that disables all checking. It appears in selected type-checker paths, especially empty literals and dynamic JSON-related operations.

### 5.2 Type annotations and inference

A declaration needs either a type annotation or an initializer:

```nash
var attempts: int
var title: string = "Nash"
var retries = 3             # inferred as int
let ratio: float = 0.5
```

An uninitialized variable must have an explicit type. An empty sequence or empty table also needs an explicit type because its element/key/value type cannot be inferred:

```nash
var names: seq[string] = @[]
var counts: Table[string, int] = {}
```

### 5.3 `var`, `let` and `const`

- `var` declares a mutable binding.
- `let` declares an immutable binding.
- `const` is parsed with the same immutable-binding behaviour as `let` in this implementation.

```nash
var total = 0
total = total + 1

let label = "fixed"
# label = "changed"  # rejected

const limit = 100
```

The checker prevents assignment to immutable bindings and immutable l-values. Mutation helpers such as `add`, `pop`, `delete`, `clear` and `del` also check whether their target is mutable where applicable.

### 5.4 Sequence types and literals

```nash
var scores: seq[int] = @[10, 20, 30]
var names = ["Ada", "Linus", "Grace"]
var empty: seq[string] = @[]
```

Both `@[...]` and `[...]` are accepted as sequence literals. Elements must resolve to a compatible common type.

### 5.5 Table types and literals

```nash
var ages: Table[string, int] = {
    "Ada": 36,
    "Grace": 85
}
var emptyMap: Table[string, int] = {}
```

A table literal uses `{key: value, ...}`. Empty `{}` is accepted as an empty table literal, but its declared variable needs a type annotation. Tables preserve insertion order internally.

### 5.6 Tuple types and literals

Tuple types can use named or positional fields:

```nash
type Point = tuple[x: float, y: float]
type Pair = tuple[int, string]

var p: Point = (x: 1.5, y: 2.0)
var pair: Pair = (7, "seven")
```

Tuple literals support named fields `(name: value, ...)` or positional elements `(value, ...)`. Parentheses around a single expression do not create a one-element tuple.

Tuple unpacking is supported in declarations:

```nash
var (code, output) = (0, "ok")
```

The initializer must be a tuple with exactly the same number of fields as the declared names.

### 5.7 Enums

```nash
type Color = enum
    Red
    Green
    Blue

var selected: Color = Green
if selected == Green:
    echo "green"
```

An enum declaration requires at least one member. Members are introduced as enum constants and are immutable. Enum values have a distinct enum type; comparisons and `case` branches must use matching types.

### 5.8 Objects

```nash
type Person = object
    name: string
    age: int

var p: Person
p.name = "Ada"
p.age = 36
echo p.name
```

Object declarations support common fields and one optional discriminated `case` section. Fields must be unique. Object fields are statically typed.

#### Variant/discriminated objects

A discriminant can be an enum, `int` or `bool`. Branch-specific fields are available only for the corresponding discriminant tags:

```nash
type ShapeKind = enum
    Circle
    Rectangle

type Shape = object
    case kind: ShapeKind
    of Circle:
        radius: float
    of Rectangle:
        width, height: float
    else:
        note: string
```

Only one `case` section is supported per object. Each branch's fields are associated with its tag set (or `else`). The checker validates enum tags against the declared enum. This is a tagged/variant record feature, not a general pattern-matching system.

### 5.9 Reference types

`ref` can be applied to `seq`, `Table`, tuple and object types:

```nash
type Node = ref object
    value: int
    next: Node

var a = newRef(@[1, 2, 3])
var b = a
b[0] = 99
echo a[0]        # shared reference observes the mutation
echo isNil(a)
```

`newRef(x)` wraps a sequence, table, tuple or object in a shared reference. `isNil(r)` checks whether it is nil. `deref(r)` returns an independent value copy of the referenced value.

The parser explicitly rejects `ptr`/`pointer` and `array`; use `ref` and `seq[T]` respectively. References are not supported for primitive scalar types or JSON/process/regex values.

### 5.10 Procedure types

```nash
type IntTransform = proc(int): int
```

Procedure types can name parameter types (and optional `var` parameter modes) and a return type. A procedure without an explicit return annotation defaults to `void`.

## 6. Variables, assignment and value semantics

### 6.1 Declaration

```nash
var counter = 0
let greeting: string = "hello"
var name: string
```

### 6.2 Assignment operators

Supported assignment operators:

- `=` — assignment;
- `+=`, `-=`, `*=` — numeric compound assignment for matching `int` or `float`;
- `&=` — append/concatenate strings or concatenate matching sequence types.

```nash
var n = 10
n += 5
n *= 2

var text = "N"
text &= "ash"

var xs = @[1, 2]
xs &= @[3, 4]
```

The checker enforces matching operand types for compound assignments.

### 6.3 Copying versus sharing

Sequences, tables, tuples and ordinary objects use value-copy semantics when assigned. A `ref` aggregate uses shared-reference semantics. This distinction matters when passing values to procedures, returning values, or storing them in another variable.

Use `newRef` when shared mutation is intended. Use `deref` when an independent copy of the referenced value is wanted.

## 7. Expressions and operators

### 7.1 Arithmetic

| Operator | Meaning |
|---|---|
| unary `-` | Negation |
| `+` | Addition |
| `-` | Subtraction |
| `*` | Multiplication |
| `/` | Division |
| `div` | Integer division |
| `mod` | Modulo/remainder |

`+`, `-`, `*`, `/` are available for compatible numeric values; string and sequence concatenation is performed with `&`. `div` and `mod` are separate keyword operators.

### 7.2 Comparisons

```nash
a == b
a != b
a < b
a <= b
a > b
a >= b
```

Comparison operands must be compatible. Equality is implemented for Nash values, including aggregate values and enum values.

### 7.3 Boolean operators

```nash
not ready
ready and connected
failed or cancelled
x notin values
x in values
```

`and` and `or` are short-circuit operators in the expression evaluator. Conditions for `if` and `while` must be `bool`; Nash does not implicitly treat arbitrary values as truthy/falsy.

### 7.4 Concatenation

`&` concatenates strings or compatible sequences. The `/` operator between strings is a path-join operator (equivalent in intent to `joinPath`):

```nash
var full = "hello" & " " & "world"
var path = "src" / "main.nim"
```

### 7.5 Ranges

- `a .. b` is an inclusive range.
- `a ..< b` is an exclusive-upper-bound range.

They are used in `for` loops and slicing. Range expressions are not general first-class range values in the type system.

```nash
for i in 0 .. 4:
    echo i       # 0, 1, 2, 3, 4

for i in 0 ..< 4:
    echo i       # 0, 1, 2, 3
```

### 7.6 Inline conditional expression

```nash
var label = if score >= 50: "pass" else: "fail"
```

Both branches must produce compatible types.

### 7.7 Operator precedence

From lower to higher precedence:

1. `or`
2. `and`
3. `in`, `notin`, `==`, `!=`, `<`, `<=`, `>`, `>=`
4. `..`, `..<`
5. `&`
6. `+`, `-`
7. `*`, `/`, `div`, `mod`
8. unary `not`, `$`, `-`
9. postfix field access, indexing/slicing and calls

Binary operators are parsed left-associatively by the precedence-climbing parser. Parentheses should be used when an expression's intended grouping is not obvious.

### 7.8 String conversion with `$`

Unary `$` converts a value to its string representation. It is useful for building command arguments and messages:

```nash
var count = 12
echo "count = " & $count
```

## 8. Indexing, fields and slicing

### 8.1 Indexing

```nash
var xs = @[10, 20, 30]
echo xs[0]
xs[1] = 99

var text = "Nash"
echo text[0]
```

Sequences and strings use zero-based indexing. Tables use keys:

```nash
var config = {"host": "localhost"}
echo config["host"]
config["port"] = 8080
```

JSON values can be indexed by key or index as appropriate to the JSON node.

### 8.2 Indexing from the end

A caret before the index marks an index counted from the end:

```nash
echo xs[^1]       # final element
```

The same syntax is supported for slice endpoints.

### 8.3 Slicing

```nash
var xs = @[0, 1, 2, 3, 4]
echo xs[1..3]      # inclusive end
echo xs[1..<3]     # exclusive end
echo xs[^3..^1]
```

`..` includes the upper endpoint; `..<` excludes it. A caret marks an endpoint relative to the end. Slicing is implemented for sequence and string values. Check runtime bounds carefully; the implementation does not promise Python's complete slicing semantics.

### 8.4 Field access and methods

The dot operator reads object/tuple fields and exposes supported built-in methods through the evaluator's UFCS-style dispatch:

```nash
person.name
items.add(value)
```

The actual available methods depend on the receiver type and the built-in method dispatcher; this is not unrestricted reflection or a user-defined method declaration system.

## 9. Procedures, parameters, lambdas and closures

### 9.1 Procedure declaration

```nash
proc add(a: int, b: int): int =
    return a + b

echo add(2, 3)
```

A procedure declaration has the form:

```nash
proc name(parameters): ReturnType =
    statements
```

If the return type is omitted, it is `void`.

### 9.2 Expression-bodied procedures

A single expression can be used as the procedure body:

```nash
proc square(x: int): int = x * x
```

For a non-void procedure, a final expression statement whose type matches the declared return type is treated as the return value. An explicit `return` is also available.

### 9.3 `result` and `return`

For non-void procedures, Nash allocates a mutable `result` slot. A bare `return` returns the current `result`; `return expression` returns the expression:

```nash
proc increment(x: int): int =
    result = x + 1
    return
```

### 9.4 Default parameters

Parameters may have default expressions. Required parameters cannot follow a defaulted parameter. A `var` parameter cannot have a default value.

```nash
proc greet(name: string, punctuation: string = "!"): string =
    "Hello, " & name & punctuation

echo greet("Ada")
echo greet("Ada", "?")
```

### 9.5 Named arguments

Calls can include named arguments:

```nash
proc connect(host: string, port: int): string =
    host & ":" & $port

echo connect(host: "localhost", port: 8080)
```

The checker validates the call against the declared procedure signature. Avoid mixing positional and named forms in ways that rely on undocumented ordering.

### 9.6 `var` parameters

A `var` parameter is declared with `var` before its type:

```nash
proc increment(x: var int) =
    x += 1

var n = 10
increment(n)
```

The caller must provide a mutable l-value of the required type. A `var` parameter is intended for in-place mutation rather than copy-in/copy-out of an arbitrary expression.

### 9.7 Anonymous procedures

Nash supports explicit anonymous `proc` expressions:

```nash
var doubler = proc(x: int): int =
    return x * 2
```

### 9.8 Arrow lambdas

Arrow syntax is concise and supports inferred return types:

```nash
var doubled = map(@[1, 2, 3], (x: int) => x * 2)
var evens = filter(@[1, 2, 3, 4], (x: int) => x mod 2 == 0)
```

The lambda parameter list uses `(name: Type, ...) => expression`. The implementation also supports closures that capture outer frames; captured values are retained for the closure's use.

## 10. Control flow

### 10.1 `if` / `elif` / `else`

```nash
if score >= 90:
    echo "A"
elif score >= 80:
    echo "B"
else:
    echo "Keep going"
```

Conditions must be boolean.

### 10.2 `while`

```nash
var i = 0
while i < 5:
    echo i
    i += 1
```

### 10.3 `for`

One loop variable iterates over:

- a sequence's elements;
- a string's characters (represented as strings);
- a table's keys;
- JSON array/object iteration values according to the JSON iterator.

```nash
for name in names:
    echo name
```

Two loop variables are supported for tables, sequences and JSON:

```nash
for key, value in config:
    echo key & " = " & $value

for index, value in names:
    echo $index & ": " & value
```

For a sequence, the pair is index and element. For a table, it is key and value. For JSON, it is the JSON iterator's key/index and node representation.

### 10.4 `case`

```nash
case color:
    of Red:
        echo "red"
    of Green, Blue:
        echo "cool"
    else:
        echo "other"
```

`case` supports comma-separated patterns and `a..b` ranges. Range patterns are type-checked for matching `int`, enum or string types. For enums, a `case` without `else` must cover every enum member; otherwise checking fails.

### 10.5 `break`, labels and `continue`

`break` exits the nearest enclosing loop or block. A labelled block can be exited by naming it:

```nash
block search:
    for item in items:
        if item == target:
            break search
```

`continue` advances to the next loop iteration and is valid only inside a loop. `break label` must refer to an enclosing labelled block. A block expression cannot be escaped by an outer `break`/`continue`.

### 10.6 Blocks and block expressions

```nash
block:
    echo "inside"
```

A block can be labelled. A block expression can produce a value through the block's `break` mechanism as implemented by the evaluator:

```nash
var found = block search:
    for x in xs:
        if x > 10:
            break search x
    break search 0
```

Use the same label on the `break` that supplies the block-expression result. The block-expression feature is distinct from ordinary loop `break`.

### 10.7 `try`, `except`, `finally`

```nash
try:
    var value = parseInt("not a number")
except:
    echo "operation failed"
finally:
    echo "cleanup"
```

An exception variable can be bound:

```nash
try:
    raise "something went wrong"
except err:
    echo err
```

The parser also accepts a named exception form with `as`, but Nash's runtime errors are surfaced as strings to the handler. A `try` must contain at least an `except` or `finally` clause. `finally` runs when control leaves the protected block, including through an error.

### 10.8 `raise`

```nash
raise "invalid input"
```

The raised message must be a string.

### 10.9 `defer`

`defer:` registers a block to run when the surrounding statement block is exited:

```nash
proc work() =
    defer:
        echo "cleanup"
    echo "working"
```

The parser rewrites a defer into a `try/finally` around the statements that follow it in that block. Consequently, the deferred code runs on normal exit and exceptional exit. Put `defer` inside a block; it is not a standalone top-level construct.

### 10.10 `discard`

`discard` explicitly ignores an expression/result:

```nash
discard someProcedure()
```

## 11. Imports and modules

```nash
import "helpers"
import "path/to/module.nash"
import helpers, "other.nsh"
```

An import can be a quoted path or an identifier/path-like module name. For a name without a recognised extension, Nash tries `.nash` and `.nsh`.

Resolution checks the directory of the currently importing module and the process's current working directory. Nested imports resolve relative to the importing module's directory as well as the current directory.

Imports are allowed only at top level. Nash tracks loaded modules and avoids loading the same absolute path more than once. Circular imports are detected and reported. Imported source is parsed and type-checked as part of the importing program; its declarations become available in the shared type-checking/runtime environment.

There is no package manager, namespace-qualified module syntax or export declaration in the inspected implementation. Treat imported modules as source modules loaded into the Nash program.

## 12. Shell command integration

Shell integration is a central Nash feature. There are three result modes:

1. run and return the exit code;
2. capture standard output as a string;
3. capture merged stdout/stderr and return it with an exit code.

### 12.1 Bang statements

At the beginning of a statement:

```nash
!ls -la
!grep "error" app.log
!?git status --short
```

- `!command ...` runs a shell command attached to the terminal and returns its exit code.
- `!?command ...` captures merged stdout and stderr and returns a tuple containing output and exit code.

A plain bang statement is convenient for interactive command execution. In a REPL, a shell expression in exit-code mode is not printed as a normal expression result.

### 12.2 Shell expressions

Within an expression, use the `$`-quoted forms:

```nash
var status = $"git status --short"
var files = $$"find . -name '*.nash'"
var result = $$?"git status --short"
```

| Syntax | Result | Behaviour |
|---|---|---|
| `$"cmd"` | `int` | Run command attached to terminal; return exit status. |
| `$$"cmd"` | `string` | Capture stdout. |
| `$$?"cmd"` | `tuple[output: string, code: int]` | Capture merged stdout/stderr and exit status. |

The named functions `sh`, `shOut` and `shExec` provide corresponding APIs.

### 12.3 Interpolation in commands

Use `{expression}` to evaluate a Nash expression and substitute its string representation into the command:

```nash
var filename = "report.txt"
var lines = $$"wc -l {quoteShell(filename)}"
!cat {quoteShell(filename)}
```

Interpolation expressions are evaluated by Nash. For values that become shell words, use `quoteShell` when appropriate. Interpolation is textual substitution; it does not automatically make arbitrary input safe for shell syntax.

### 12.4 Shell execution strategy

The implementation has a fast argv path for simple commands and falls back to a shell for commands requiring shell syntax or shell built-ins. Shell-only words include commands such as `cd`, `export`, `source`, `.`, `eval`, `exec`, `set`, `unset` and `ulimit`. Pipes, redirection, expansion and other shell grammar should be treated as shell syntax and may invoke the platform shell.

The actual shell executable is selected by the implementation's shell resolver. Do not assume every host has identical shell syntax or utilities.

### 12.5 Shell built-ins

- `sh(cmd)` — attached command, exit code.
- `shOut(cmd)` — stdout string.
- `shExec(cmd)` — merged output and code.
- `quoteShell(s)` — quote a string for shell use.

### 12.6 Working directory

`setCurrentDir` changes the Nash process's working directory. In an interactive session, `:cd` changes the current directory for subsequent commands. A shell's own `cd` runs in the shell process used for that command; use Nash's `setCurrentDir`/`:cd` when you want the interpreter's working directory to change persistently.

## 13. Regular expressions

Nash includes an internal backtracking regular-expression engine. It is described in the source as PCRE-flavoured, but it is a Nash implementation, not a binding to the PCRE library. It has no external regex dependency.

### 13.1 Compile a pattern

```nash
var digits = re"\d+"
var insensitive = re("hello", "i")
```

Flags:

| Flag | Meaning |
|---|---|
| `i` | Case-insensitive |
| `m` | Multiline anchors |
| `s` | Dot matches newline |
| `x` | Extended mode: ignore pattern whitespace and `#` comments outside character classes |

Unknown flags produce a runtime error.

### 13.2 Supported pattern features

The parser/matcher implements:

- literals and escaped literals;
- `.`;
- character classes, negated classes and ranges: `[abc]`, `[^0-9]`, `[a-z]`;
- shorthand classes: `\d`, `\D`, `\w`, `\W`, `\s`, `\S`;
- POSIX classes inside character classes, including `[:alpha:]`, `[:digit:]`, `[:alnum:]`, `[:upper:]`, `[:lower:]`, `[:space:]`, `[:blank:]`, `[:punct:]`, `[:xdigit:]`, `[:word:]`, `[:cntrl:]`, `[:print:]` and `[:graph:]`;
- grouping and capturing groups: `( ... )`;
- non-capturing groups: `(?: ... )` and `(?> ... )` (the latter is parsed as a non-capturing group, not a true atomic group);
- alternation: `a|b`;
- greedy and lazy quantifiers: `*`, `+`, `?`, `{n}`, `{n,}`, `{n,m}`, with optional lazy `?`;
- a trailing possessive `+` after a quantifier is accepted but treated as greedy;
- numbered and named backreferences;
- named capture forms `(?<name>...)`, `(?'name'...)` and `(?P<name>...)`;
- positive/negative lookahead and lookbehind;
- anchors `^`, `$`, `\A`, `\z`, `\Z`;
- word boundaries `\b`, `\B`;
- escapes such as `\n`, `\t`, `\r`, `\f`, `\v`, `\a`, `\e`, `\0`, `\xHH` and `\x{...}`;
- quoted literal regions `\Q ... \E`;
- inline flag groups for `i`, `m`, `s`, `x`.

### 13.3 Unsupported regex escapes

The implementation explicitly rejects several PCRE-style escapes, including `\p`, `\P`, `\R`, `\X`, `\G`, `\C`, `\K`, `\h`, `\H`, `\N`, `\u`, `\U`, `\L` and `\l`. Do not assume full PCRE compatibility, Unicode property support or all PCRE extensions.

The engine operates over UTF-8 bytes with selected code-point handling. Character-class shorthand semantics are not equivalent to a complete Unicode property database; `\w` and word-boundary logic have implementation-specific behaviour.

### 13.4 Regex API

```nash
re(pattern: string, flags: string = ""): Regex
escapeRe(s: string): string
match(s: string, pattern: Regex, start: int = 0): bool
findBounds(s: string, pattern: Regex, start: int = 0): tuple[first, last: int]
findAll(s: string, pattern: Regex): seq[string]
search(s: string, pattern: Regex, start: int = 0): tuple[found: bool, text: string, first, last: int, groups: seq[string], named: Table[string, string]]
```

- `match` attempts a match anchored at the supplied start position.
- `search` scans for the first match at or after `start` and returns the match text, byte bounds, capture groups and named captures.
- `findBounds` returns the first/last byte indices, or `(-1, -1)` when there is no match.
- `findAll` returns non-overlapping match strings.
- `escapeRe` escapes regex metacharacters in literal text.

The source's capture bounds are byte-oriented. For non-ASCII text, do not interpret them as Unicode character indices.

### 13.5 Regex replacement and string helpers

`replace(string, Regex, replacement)` supports numbered `$1` and named `${name}` capture substitutions. `split` also accepts a `Regex` separator. `startsWith`, `endsWith`, `contains`, `count` and `find` accept regex patterns in their supported string overloads.

```nash
var text = "item-12 item-34"
var pattern = re"item-(\d+)"
echo findAll(text, pattern)
echo replace(text, pattern, "id=$1")
```

## 14. JSON

Nash offers both a dynamic `JsonNode` representation and conversion to/from typed Nash values.

### 14.1 Dynamic JSON

```nash
var doc = parseJson("{\"name\":\"Ada\",\"active\":true}")
echo getStr(doc["name"])
echo getBool(doc["active"])
```

Functions:

- `parseJson(s)` — parse JSON text into `JsonNode`.
- `toJsonNode(value)` — convert a Nash value to a `JsonNode`.
- `getStr(node, default = "")`
- `getInt(node, default = 0)`
- `getFloat(node, default = 0.0)`
- `getBool(node, default = false)`
- `hasKey(node, key)`, `keys(node)`, `del(node, key)`.

The typed getters accept a default value. Their result types are fixed by the getter name.

### 14.2 Serialization

```nash
var json = toJson(value)
var pretty = toJsonPretty(value)
var alsoPretty = toJson(value, true)
```

`toJson` serializes Nash values to JSON text. Its optional boolean controls pretty formatting. `toJsonPretty` is the explicit pretty-print helper.

### 14.3 Typed deserialization

```nash
type User = object
    name: string
    age: int

var raw = "{\"name\":\"Ada\",\"age\":36}"
var user = fromJson(raw, User)
# Also available as a typed postfix conversion:
var user2 = raw.fromJson(User)
```

`fromJson` takes a string and a type expression and produces that Nash type. It can be used as a function-like form or postfix `.fromJson(Type)` conversion. The target type must be declared/resolvable by Nash.

Typed JSON conversion follows the target Nash type's structure. Invalid or incompatible data raises an error; do not assume missing fields are silently filled in every case.

## 15. Filesystem, paths and environment

### 15.1 File operations

| Function | Signature / effect |
|---|---|
| `readFile(path)` | Read complete file as `string`. |
| `writeFile(path, content)` | Write/overwrite file. |
| `appendFile(path, content)` | Append text. |
| `readLines(path)` | Read as `seq[string]`. |
| `writeLines(path, lines)` | Write a `seq[string]` as newline-terminated lines. |
| `copyFile(src, dest)` | Copy file. |
| `moveFile(src, dest)` | Move/rename file. |
| `removeFile(path)` | Delete file. |
| `fileExists(path)` | Test file existence. |
| `fileSize(path)` | File size in bytes. |
| `fileMtime(path)` | Modification time as Unix timestamp seconds. |

### 15.2 Directory operations

| Function | Signature / effect |
|---|---|
| `createDir(path)` | Create directory and missing parents. |
| `removeDir(path)` | Recursively remove directory. |
| `dirExists(path)` | Test directory existence. |
| `listFiles(dir = ".")` | List files in a directory. |
| `listDir(dir = ".")` | List entries as `(kind, path)` tuples; kind is `file`, `dir` or `symlink`. |
| `walkFiles(pattern)` | List files matching a glob pattern. |
| `walkDirRec(dir, yieldDirs = false)` | Recursively list descendants; sorted; optionally include directories. |

### 15.3 Path functions

- `expandTilde(path)` — expand a leading `~`.
- `absolutePath(path)` — make a path absolute.
- `parentDir(path)` — parent directory.
- `extractFilename(path)` — filename component.
- `joinPath(head, tail)` — join path components.
- `splitFile(path)` — tuple `(dir, name, ext)`.
- `findExe(name)` — locate an executable on `PATH`, or return an empty string.

The `/` operator between strings is also a path join.

### 15.4 Environment and process context

- `getEnv(key, default = "")`
- `putEnv(key, value)`
- `getCurrentDir()`
- `setCurrentDir(dir)`
- `args()`
- `quit(code = 0)`

Environment changes and working-directory changes affect the Nash process and subsequent code in that interpreter process.

## 16. Asynchronous subprocesses

For more control than one-shot shell expressions, Nash exposes a `Process` handle with non-blocking pipe reads.

### 16.1 Starting a process

```nash
var p = startProcess(
    "grep",
    @["Nash"],
    ".",
    false
)
```

Signature:

```nash
startProcess(
    cmd: string,
    args: seq[string] = @[],
    cwd: string = "",
    mergeStderr: bool = false
): Process
```

`startProcess` launches an executable with an argument vector. `cwd` selects its working directory; an empty string uses the default. `mergeStderr` controls whether stderr is merged with stdout.

To start a shell command asynchronously:

```nash
var p = startShell("sleep 1; echo done")
```

`startShell(cmd)` returns a `Process` for a shell command.

### 16.2 Process functions

| Function | Purpose |
|---|---|
| `running(p)` | Whether the process is still running. |
| `wait(p, timeoutMs = -1)` | Wait; return exit code, or `-1` on timeout. |
| `exitCode(p)` | Exit code of a finished process. |
| `pid(p)` | Operating-system process ID. |
| `readStdout(p)` | Read currently available stdout bytes without waiting for all output. |
| `readStderr(p)` | Read currently available stderr bytes. |
| `readStdoutAll(p)` | Read stdout through EOF. |
| `readStderrAll(p)` | Read stderr through EOF. |
| `writeStdin(p, data)` | Write and flush data to stdin. |
| `closeStdin(p)` | Close stdin. |
| `kill(p)` | Forcefully terminate (SIGKILL on POSIX). |
| `terminate(p)` | Request graceful termination (SIGTERM on POSIX). |
| `close(p)` | Close handles and release resources. |

Example:

```nash
var p = startProcess("cat")
writeStdin(p, "hello\n")
closeStdin(p)
var output = readStdoutAll(p)
var code = wait(p)
close(p)
echo output
echo code
```

Pipe reads are non-blocking for `readStdout`/`readStderr`; they return bytes currently available. The `All` variants wait/read until EOF. Manage stdin and close process handles deliberately to avoid waiting indefinitely on a child that is still expecting input.

## 17. Built-in functions reference

This section consolidates the built-ins declared in the source's documentation table and the additional built-ins handled by the static checker/evaluator. Signatures are written in Nash notation. Optional arguments have defaults where shown.

### 17.1 Input/output

| Function | Signature | Description |
|---|---|---|
| `readLine` | `readLine(prompt: string = ""): string` | Read a line from stdin. |
| `readKey` | `readKey(prompt: string = ""): string` | Read one keystroke. |
| `readPassword` | `readPassword(prompt: string = ""): string` | Read without echoing typed characters. |

### 17.2 Shell and paths

| Function | Signature | Description |
|---|---|---|
| `sh` | `sh(cmd: string): int` | Run attached shell command; return status. |
| `shOut` | `shOut(cmd: string): string` | Capture stdout. |
| `shExec` | `shExec(cmd: string): tuple[output: string, code: int]` | Capture merged output and status. |
| `quoteShell` | `quoteShell(s: string): string` | Shell-quote a string. |
| `expandTilde` | `expandTilde(path: string): string` | Expand leading home-directory marker. |
| `absolutePath` | `absolutePath(path: string): string` | Absolute path. |
| `parentDir` | `parentDir(path: string): string` | Parent directory. |
| `extractFilename` | `extractFilename(path: string): string` | Filename component. |
| `joinPath` | `joinPath(head: string, tail: string): string` | Join path components. |
| `splitFile` | `splitFile(path: string): tuple[dir, name, ext: string]` | Split path. |
| `findExe` | `findExe(name: string): string` | Find executable on PATH. |

### 17.3 Regular expressions

| Function | Signature | Description |
|---|---|---|
| `re` | `re(pattern: string, flags: string = ""): Regex` | Compile a regex. |
| `escapeRe` | `escapeRe(s: string): string` | Escape regex metacharacters. |
| `match` | `match(s: string, pattern: Regex, start: int = 0): bool` | Match anchored at `start`. |
| `search` | `search(s: string, pattern: Regex, start: int = 0): tuple[...]` | First search result with captures. |
| `findAll` | `findAll(s: string, pattern: Regex): seq[string]` | All non-overlapping matches. |
| `findBounds` | `findBounds(s: string, pattern: Regex, start: int = 0): tuple[first, last: int]` | Byte bounds of first match. |

### 17.4 Processes

| Function | Signature | Description |
|---|---|---|
| `startProcess` | `startProcess(cmd: string, args: seq[string] = @[], cwd: string = "", mergeStderr: bool = false): Process` | Start executable with pipes. |
| `startShell` | `startShell(cmd: string): Process` | Start shell command. |
| `running` | `running(p: Process): bool` | Test process state. |
| `wait` | `wait(p: Process, timeoutMs: int = -1): int` | Wait for exit; `-1` on timeout. |
| `exitCode` | `exitCode(p: Process): int` | Finished process exit status. |
| `pid` | `pid(p: Process): int` | Process ID. |
| `readStdout` | `readStdout(p: Process): string` | Available stdout. |
| `readStderr` | `readStderr(p: Process): string` | Available stderr. |
| `readStdoutAll` | `readStdoutAll(p: Process): string` | stdout through EOF. |
| `readStderrAll` | `readStderrAll(p: Process): string` | stderr through EOF. |
| `writeStdin` | `writeStdin(p: Process, data: string)` | Write to child stdin. |
| `closeStdin` | `closeStdin(p: Process)` | Close child stdin. |
| `kill` | `kill(p: Process)` | Force kill. |
| `terminate` | `terminate(p: Process)` | Graceful termination request. |
| `close` | `close(p: Process)` | Release process handles. |

### 17.5 Files and directories

| Function | Signature | Description |
|---|---|---|
| `readFile` | `readFile(path: string): string` | Read whole file. |
| `writeFile` | `writeFile(path: string, content: string)` | Overwrite file. |
| `appendFile` | `appendFile(path: string, content: string)` | Append file. |
| `readLines` | `readLines(path: string): seq[string]` | Read lines. |
| `writeLines` | `writeLines(path: string, lines: seq[string])` | Write lines. |
| `copyFile` | `copyFile(src: string, dest: string)` | Copy. |
| `moveFile` | `moveFile(src: string, dest: string)` | Move/rename. |
| `removeFile` | `removeFile(path: string)` | Delete file. |
| `createDir` | `createDir(path: string)` | Create directory. |
| `removeDir` | `removeDir(path: string)` | Recursively delete directory. |
| `fileExists` | `fileExists(path: string): bool` | File existence. |
| `dirExists` | `dirExists(path: string): bool` | Directory existence. |
| `listFiles` | `listFiles(dir: string = "."): seq[string]` | File names/paths in directory. |
| `listDir` | `listDir(dir: string = "."): seq[tuple[kind: string, path: string]]` | Directory entries with kind. |
| `walkFiles` | `walkFiles(pattern: string): seq[string]` | Glob file listing. |
| `walkDirRec` | `walkDirRec(dir: string, yieldDirs: bool = false): seq[string]` | Recursive listing. |
| `fileSize` | `fileSize(path: string): int` | Size in bytes. |
| `fileMtime` | `fileMtime(path: string): int` | Unix mtime seconds. |

### 17.6 Environment and execution

| Function | Signature | Description |
|---|---|---|
| `getEnv` | `getEnv(key: string, default: string = ""): string` | Read environment variable. |
| `putEnv` | `putEnv(key: string, val: string)` | Set environment variable. |
| `getCurrentDir` | `getCurrentDir(): string` | Current working directory. |
| `setCurrentDir` | `setCurrentDir(dir: string)` | Change working directory. |
| `args` | `args(): seq[string]` | Script arguments. |
| `quit` | `quit(code: int = 0)` | Exit interpreter. |
| `sleep` | `sleep(ms: int)` | Pause for milliseconds. |
| `parseArgs` | `parseArgs(argv: seq[string] = args(), valueOpts: seq[string] = @[]): tuple[opts: Table[string, string], flags: seq[string], rest: seq[string]]` | Parse command-line options. |

`parseArgs` recognises `--key=value`, flags such as `--flag`, short option clusters such as `-abc`, and positional arguments. Names listed in `valueOpts` consume the next argument as their value.

### 17.7 JSON

| Function | Signature | Description |
|---|---|---|
| `toJson` | `toJson(v: any, pretty: bool = false): string` | Serialize Nash value. |
| `toJsonPretty` | `toJsonPretty(v: any): string` | Pretty serialization. |
| `parseJson` | `parseJson(s: string): JsonNode` | Parse JSON text. |
| `toJsonNode` | `toJsonNode(v: any): JsonNode` | Convert Nash value to JSON node. |
| `getStr` | `getStr(node: JsonNode, default: string = ""): string` | Get JSON string. |
| `getInt` | `getInt(node: JsonNode, default: int = 0): int` | Get JSON integer. |
| `getFloat` | `getFloat(node: JsonNode, default: float = 0.0): float` | Get JSON float. |
| `getBool` | `getBool(node: JsonNode, default: bool = false): bool` | Get JSON boolean. |

The source also exposes `fromJson(string, Type): Type` as a special typed conversion expression, rather than an ordinary first-class function call.

### 17.8 Conversion and core helpers

| Function | Signature | Description |
|---|---|---|
| `len` | `len(x): int` | Length of string, sequence, table, tuple or JSON value. String length is byte length. |
| `ord` | `ord(x): int` | Ordinal for enum/int/bool or one-character string. |
| `chr` | `chr(n: int): string` | Character/string from integer code. |
| `int` | `int(x): int` | Convert supported value to int. |
| `parseInt` | `parseInt(s: string): int` | Parse integer text. |
| `float` | `float(x): float` | Convert supported value to float. |
| `parseFloat` | `parseFloat(s: string): float` | Parse float text. |
| `bool` | `bool(x): bool` | Convert supported value to bool. |
| `parseBool` | `parseBool(s: string): bool` | Parse boolean text. |

### 17.9 String helpers

| Function | Signature | Description |
|---|---|---|
| `strip` | `strip(s: string): string` | Trim surrounding whitespace. |
| `toLower` | `toLower(s: string): string` | Lowercase. |
| `toLowerAscii` | `toLowerAscii(s: string): string` | ASCII lowercase. |
| `toUpper` | `toUpper(s: string): string` | Uppercase. |
| `toUpperAscii` | `toUpperAscii(s: string): string` | ASCII uppercase. |
| `isEmptyOrWhitespace` | `isEmptyOrWhitespace(s: string): bool` | Empty/whitespace test. |
| `splitLines` | `splitLines(s: string): seq[string]` | Split into lines. |
| `splitWhitespace` | `splitWhitespace(s: string): seq[string]` | Split on whitespace. |
| `split` | `split(s: string, sep: string \| Regex = ""): seq[string]` | Split by text/regex or whitespace. |
| `join` | `join(xs: seq[string], sep: string = ""): string` | Join strings. |
| `replace` | `replace(s: string, sub: string \| Regex, by: string): string` | Replace text or regex matches. |
| `startsWith` | `startsWith(s: string, prefix: string \| Regex): bool` | Prefix test. |
| `endsWith` | `endsWith(s: string, suffix: string \| Regex): bool` | Suffix test. |
| `find` | `find(s: string, sub: string): int` | Find substring; `find(s, regex, start)` searches regex. |
| `repeat` | `repeat(s: string, n: int): string` | Repeat string. |
| `contains` | `contains(container, value): bool` | String/sequence membership; regex accepted for strings. |
| `count` | `count(container, value): int` | Count occurrences; regex accepted for strings. |

### 17.10 Sequence and functional helpers

| Function | Signature | Description |
|---|---|---|
| `add` | `add(s: var seq[T], item: T)` | Append an element. |
| `pop` | `pop(s: var seq[T]): T` | Remove and return last element. |
| `delete` | `delete(s: var seq[T], index: int)` | Remove element at index. |
| `deduplicate` | `deduplicate(xs: seq[T]): seq[T]` | Remove duplicate elements. |
| `reversed` | `reversed(xs: seq[T]): seq[T]` | Return reversed sequence. |
| `concat` | `concat(a: seq[T], b: seq[T]): seq[T]` | Concatenate same-typed sequences. |
| `zip` | `zip(a: seq[A], b: seq[B]): seq[tuple[a: A, b: B]]` | Pair corresponding elements. |
| `map` | `map(xs: seq[T], fn: proc(x: T): R): seq[R]` | Transform each element. |
| `filter` | `filter(xs: seq[T], fn: proc(x: T): bool): seq[T]` | Keep elements passing predicate. |
| `any` | `any(xs: seq[T], fn: proc(x: T): bool): bool` | Whether any element passes. |
| `all` | `all(xs: seq[T], fn: proc(x: T): bool): bool` | Whether all elements pass. |
| `foldl` | `foldl(xs: seq[T], init: R, fn: proc(acc: R, x: T): R): R` | Left fold/reduction. |

### 17.11 Table and JSON collection helpers

| Function | Signature | Description |
|---|---|---|
| `hasKey` | `hasKey(t: Table[K,V], k: K): bool` | Test table key; JSON object key is a string. |
| `getOrDefault` | `getOrDefault(t: Table[K,V], k: K, default: V): V` | Lookup with fallback. |
| `del` | `del(t: var Table[K,V], k: K)` | Delete table key; JSON object key is a string. |
| `clear` | `clear(t: var Table[K,V])` | Empty a table. |
| `keys` | `keys(t): seq[K]` | Table keys or JSON object keys. |
| `values` | `values(t: Table[K,V]): seq[V]` | Table values. |

### 17.12 Reference helpers

| Function | Signature | Description |
|---|---|---|
| `isNil` | `isNil(r: ref T): bool` | Test reference for nil. |
| `newRef` | `newRef(x: T): ref T` | Wrap supported aggregate in shared reference. |
| `deref` | `deref(r: ref T): T` | Return independent value copy. |

## 18. Interactive REPL

The REPL is designed for incremental exploration. It maintains a persistent type environment and VM state across submitted cells.

### 18.1 Cells and output

The prompt numbers cells as `In [N]`. A final expression statement in a cell is evaluated and displayed as `Out[N]` when it has a value. The displayed value includes a type annotation in a terminal.

```nash
In [1]: var x = 40
In [2]: x + 2
Out[2]: 42  # : int
```

Statements such as declarations, assignments and `echo` execute normally. Expression results are automatically displayed. A shell expression in exit-code mode is intentionally silent as an expression result.

### 18.2 Result history variables

- `_` — most recent expression result;
- `__` — previous expression result;
- `___` — result before that;
- `_N` — result of cell `N`, for example `_3`;
- `_exit_code` — exit status of the last shell command.

The last three result values are shifted when a new value-producing expression is evaluated. `_N` variables allow older cell results to be referenced.

```nash
In [1]: 10 + 5
Out[1]: 15
In [2]: _ * 2
Out[2]: 30
In [3]: _1 + 100
Out[3]: 115
```

### 18.3 REPL commands

Commands begin with `:`. The implementation also recognises `%` aliases for the supported magic commands.

| Command | Purpose |
|---|---|
| `:help [topic]` / `%help [topic]` | Quick help, or help/inspection for a topic. |
| `:full_help` / `%full_help` | Open the full built-in REPL manual in a pager. |
| `:whos` / `%whos` | List session variables, kind, type and value. |
| `:procs` | List user-defined procedures and signatures. |
| `:types` | List user-defined types. |
| `:type expression` | Show the static type of one expression without executing it. |
| `:time statement` | Execute code and report wall-clock time. |
| `:timeit expression` | Benchmark code using repeated runs. |
| `:history [n]` / `:hist [n]` | Display command history, optionally limited to recent entries. |
| `:save file.nash` / `%save` | Save input cells from the session to a script file. |
| `:load file.nash` / `%load` | Execute a script in the current session. |
| `:edit [file]` / `%edit` | Open `$EDITOR`; run edited content when saved. |
| `:pwd` / `%pwd` | Print current working directory. |
| `:cd path` / `%cd` | Change working directory. |
| `:ls [path]` / `%ls` | List directory contents. |
| `:clear`, `:cls` / `%clear`, `%cls` | Clear terminal. |
| `:reset` / `%reset` | Reset session variables, types and state. |
| `:ast` / `%ast` | Show parsed AST for input/source as implemented by the command. |
| `:q`, `:quit`, `:exit` | Exit the REPL. |

The `%` magic aliases are defined for help, full_help, history/hist, load, save, edit, clear/cls, pwd, cd, ls, reset and ast. Not every colon command has a `%` alias.

### 18.4 Inspecting symbols

Append `?` to a symbol or prefix it with `?`:

```text
name?
?name
```

Inspection reports the symbol's type and, where applicable, procedure signature or type information. This is REPL syntax, not a Nash expression operator.

### 18.5 Type inspection

```text
:type 1 + 2
:type map(@[1, 2], (x: int) => x * 2)
```

`:type` expects exactly one expression. It type-checks the expression but does not evaluate it, and restores the checker snapshot afterward.

### 18.6 Timing

`:time` executes the supplied code once and reports wall-clock time.

`:timeit` type-checks the code, executes an initial run, scales the loop count toward roughly 200 ms, then measures five rounds and reports best and mean per-loop times. **The code is executed repeatedly.** Do not use `:timeit` with code that performs non-repeatable or destructive side effects unless repeating those effects is intended.

### 18.7 Multi-line editor

The REPL has a 2D multi-line editor. The built-in full help documents these controls:

| Key | Behaviour |
|---|---|
| Up / Down | Move between lines in a block; at top/bottom, navigate history. |
| Left / Right | Move cursor; wraps across lines. Right at line end accepts ghost suggestion. |
| Ctrl+Left / Ctrl+Right | Move by words; also Alt+B / Alt+F. |
| Home / End | Line start/end; Ctrl+A / Ctrl+E aliases. |
| Enter | Submit a single line; in a block, insert an indented line. Empty final line submits the block. |
| Alt+Enter | Force-submit the block from anywhere. |
| Backspace | Delete; at column zero merge with previous line; smart-dedent and paired-bracket handling. |
| Ctrl+R | Reverse incremental history search. |
| Ctrl+L | Clear screen. |
| Ctrl+C | Cancel current block. |
| Ctrl+D | Exit interpreter. |

### 18.8 Completion and ghost suggestions

- `Tab` / `Shift+Tab` cycle inline completions.
- `obj.` completion inspects known fields, enum tags and supported methods.
- File path completion is available inside quotes and after commands such as `:cd`, `:load` and `:ls`.
- A dim ghost suggestion can appear based on history.
- The completion engine uses the current type-checker environment, so known variables and their types inform member completion.

### 18.9 History persistence

The line editor loads and saves command history through its history-file mechanism. The exact history path is platform/user-environment dependent in the implementation. `:history` shows the current session's stored input history.

### 18.10 REPL transaction behaviour

Before parsing/type-checking a cell, the REPL snapshots type-checker state. If parsing or static checking fails, it restores that snapshot. Runtime failures are reported and VM frame/stack state is cleared for subsequent interaction. This helps keep a failed cell from leaving partial compile-time declarations behind; it does not imply that arbitrary side effects performed before a runtime error are rolled back.

## 19. Error handling and diagnostics

### 19.1 Compile-time errors

Errors raised by lexing, parsing, name resolution, import resolution or type checking are compile errors. Diagnostics include a category and, when available, source filename and line number.

Common examples include:

- invalid indentation or tab indentation;
- malformed strings or syntax;
- unknown identifiers;
- incompatible assignment or return types;
- immutable assignment;
- wrong argument count/type;
- invalid `var` argument;
- invalid loop/case types;
- missing enum cases;
- unsupported type syntax;
- missing/circular imports.

### 19.2 Runtime errors

Runtime errors include invalid operations, failed conversions, regex compilation/matching errors, I/O/process failures and explicit `raise`. Runtime diagnostics include the Nash source line where available.

### 19.3 Exceptions

Use `try`/`except`/`finally` for recoverable errors. `raise` accepts a string message. The exception variable exposed to `except` is a string message, not a rich exception object with a documented public field API.

## 20. Practical examples

### 20.1 A small command-line utility

```nash
var argv = args()
if len(argv) == 0:
    echo "usage: nash count.nash FILE"
    quit(2)

var filename = argv[0]
if not fileExists(filename):
    echo "file not found: " & filename
    quit(1)

var lines = readLines(filename)
echo "lines: " & $len(lines)
```

### 20.2 Parse command-line options

```nash
var parsed = parseArgs(args(), @["output", "format"])
echo parsed.opts
echo parsed.flags
echo parsed.rest
```

Names in `valueOpts` consume the following argument as a value. The function also recognises `--name=value`, flags and short option clusters.

### 20.3 Search files with regex

```nash
var pattern = re("TODO|FIXME", "i")
for file in walkFiles("*.nim"):
    var content = readFile(file)
    var hits = findAll(content, pattern)
    if len(hits) > 0:
        echo file & ": " & $len(hits)
```

For clarity, the regex with flags can also be written `re("TODO|FIXME", "i")`.

### 20.4 Transform a sequence

```nash
var values = @[1, 2, 3, 4, 5, 6]
var evenSquares = map(
    filter(values, (x: int) => x mod 2 == 0),
    (x: int) => x * x
)
echo evenSquares
```

### 20.5 JSON round-trip

```nash
type Config = object
    host: string
    port: int

var cfg: Config
cfg.host = "127.0.0.1"
cfg.port = 8080

var encoded = toJsonPretty(cfg)
echo encoded

var decoded = fromJson(encoded, Config)
echo decoded.host
```

### 20.6 Shell pipeline with captured output

```nash
var root = getCurrentDir()
var result = $$?"find {quoteShell(root)} -type f | wc -l"
echo "files: " & strip(result.output)
echo "exit: " & $result.code
```

### 20.7 Process lifecycle

```nash
var child = startProcess("grep", @["Nash"])
writeStdin(child, "Nash scripting\nother text\n")
closeStdin(child)
var text = readStdoutAll(child)
var status = wait(child)
close(child)
echo text
echo status
```

## 21. Performance and execution characteristics

The source implements a register-slot VM and type-checker-assigned slots for locals/globals. It also includes specialised fast operations for common integer/float arithmetic and comparisons, string/sequence concatenation, path joining and boolean operations. These are implementation optimisations; they do not change the language-level result types.

The regex engine caches compiled patterns (bounded cache, cleared when it grows beyond its threshold). The REPL's `:timeit` is a convenience benchmark, not a substitute for a controlled benchmark harness.

Nash uses the host operating system for processes, filesystem access, environment variables, terminal input and shell execution. Performance and behaviour of those operations therefore depend on the host and available executables.

## 22. Security and operational considerations

- Shell interpolation is text substitution. Quote untrusted values with `quoteShell` or, preferably, use `startProcess` with a separate argument vector when shell syntax is unnecessary.
- `!`, `$"..."`, `$$"..."`, `sh`, `shOut`, `shExec` and `startShell` execute external commands.
- File and directory functions can overwrite, move or recursively delete data. `removeDir` is recursive.
- `quit` terminates the interpreter immediately.
- `kill`/`terminate` affect external processes.
- `:timeit` repeats code; side effects may happen many times.
- Imported modules execute as part of the importing program.
- Nash does not provide a sandbox or permission system in the inspected source. Run untrusted scripts only in an appropriately isolated environment.

## 23. Language reference quick sheet

### Keywords

```text
var let const type enum tuple object
case of
if elif else
while for in notin
proc return break continue
discard echo block
try except finally raise
import defer nil ref
and or not div mod
```

`fromJson` is also recognised specially in expression syntax.

### Literal forms

```nash
123
3.14
true
false
nil
"escaped string"
"""multi-line string"""
r"raw string"
&"interpolated {expression}"
fmt"interpolated {expression}"
re"regex pattern"
@[1, 2, 3]
[1, 2, 3]
{"key": "value"}
(x: 1, y: 2)
```

### Operators

```text
+  -  *  /  div  mod
==  !=  <  <=  >  >=
and  or  not
in  notin
&  /
..  ..<
=  +=  -=  *=  &=
$  (unary string conversion)
```

### Statement forms

```nash
var name: Type = value
let name = value
const name = value
type Name = Type
type Name = enum ...
type Name = object ...

name = value
name += value
echo value
discard expression

if condition:
    ...
elif condition:
    ...
else:
    ...

while condition:
    ...

for item in iterable:
    ...

case value:
    of pattern:
        ...
    else:
        ...

proc name(params): ReturnType =
    ...

try:
    ...
except err:
    ...
finally:
    ...

raise "message"
defer:
    ...
import "module"
block label:
    ...
```

## 24. Implementation boundaries and compatibility notes

The following points are important when learning Nash from a Nim background:

1. **Nash is Nim-inspired, not Nim-compatible.** Its parser implements a defined subset and custom extensions.
2. **No general semicolon statement separators.** Newlines and indentation define statement structure.
3. **No `array`, `ptr` or `pointer` type syntax.** Use `seq[T]` and `ref`.
4. **`ref` is restricted** to sequences, tables, tuples and objects.
5. **Objects support one discriminated `case` section.** This is narrower than Nim's full object/type system.
6. **The regex engine is PCRE-flavoured, not PCRE.** Several escapes/extensions are explicitly unsupported.
7. **String length and regex bounds are byte-oriented** in relevant APIs; do not assume Unicode grapheme indexing.
8. **Shell behaviour is host-dependent.** Shell syntax and commands depend on the platform.
9. **The REPL's automatic output applies to expression statements.** Statements such as `echo` print explicitly.
10. **The REPL's `:timeit` repeats execution.** It can repeat file writes, shell commands and other side effects.
11. **`const` currently behaves as an immutable declaration like `let`.** The source does not implement a separate compile-time constant evaluation system.
12. **The public API is the set implemented in the interpreter.** Do not assume arbitrary Nim modules or standard-library calls are available.

---

## Appendix A. Recommended learning path

1. Start with literals, `echo`, variables and arithmetic.
2. Learn indentation, `if`, `while`, `for` and `case`.
3. Use `seq[T]`, `Table[K,V]`, tuples, enums and objects.
4. Write procedures, use default and `var` parameters, then learn arrow lambdas.
5. Explore string interpolation, file APIs and JSON.
6. Use regex and shell integration for text-processing scripts.
7. Use `Process` for long-running commands and streaming I/O.
8. Use imports to split larger scripts into modules.
9. Use the REPL's `:type`, `:whos`, `:procs`, `:types`, `:time` and `:timeit` during development.
10. Run `nash --check your_script.nash` before deploying a script.

## Appendix B. Minimal end-to-end script

Save as `hello.nash`:

```nash
type Person = object
    name: string
    age: int

proc describe(p: Person): string =
    p.name & " is " & $p.age

var person: Person
person.name = "Ada"
person.age = 36

echo describe(person)

var data = toJsonPretty(person)
writeFile("person.json", data)

var loaded = fromJson(readFile("person.json"), Person)
echo "loaded: " & describe(loaded)

var check = $$?"test -f person.json"
if check.code == 0:
    echo "JSON file created"
```

Run it:

```sh
nash --check hello.nash
nash hello.nash
```

The first command verifies parsing, imports and types without executing the script. The second runs it.
