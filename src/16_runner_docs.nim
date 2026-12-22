# ==============================================================================
# 8. Runner, IPython-Style Interactive REPL & Command Line Interface
# ==============================================================================
const
  NashVersion = "0.2.3"
  CReset    = "\x1b[0m"
  CBold     = "\x1b[1m"
  CDim      = "\x1b[2m"
  CItalic   = "\x1b[3m"
  CUnder    = "\x1b[4m"
  CRed      = "\x1b[31m"
  CGreen    = "\x1b[32m"
  CYellow   = "\x1b[33m"
  CBlue     = "\x1b[34m"
  CMagenta  = "\x1b[35m"
  CCyan     = "\x1b[36m"
  CWhite    = "\x1b[37m"
  CBgGray   = "\x1b[48;5;236m"
  CFgGray   = "\x1b[38;5;244m"
  CFgOrange = "\x1b[38;5;208m"

  NashKeywords = [
    "var", "let", "const", "type", "enum", "tuple", "object",
    "case", "of", "if", "elif", "else", "while", "for", "in", "notin",
    "proc", "return", "break", "continue", "discard", "echo", "block",
    "try", "except", "finally", "raise", "import", "defer", "nil", "ref",
    "and", "or", "not", "div", "mod", "fromJson", "from", "include", "export", "template",
    "func", "iterator", "yield", "converter", "shl", "shr", "ashr", "xor"
  ]

  NashBuiltinTypes = [
    "int", "float", "bool", "string", "void", "seq", "Table",
    "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64",
    "JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set", "Rune", "HtmlNode",
    "DateTime", "Duration", "TimeInterval", "Timezone", "Month", "WeekDay", "FileStream", "FloatFormatMode"
  ]

  NashBuiltinFuncs = [
    "readLine", "readKey", "readPassword",
    "sh", "shOut", "shExec", "quoteShell", "expandTilde", "absolutePath",
    "parentDir", "extractFilename", "joinPath", "splitFile",
    "re", "escapeRe", "match", "findBounds", "findAll", "search",
    "startProcess", "startShell", "running", "wait", "exitCode", "pid",
    "readStdout", "readStderr", "readStdoutAll", "readStderrAll",
    "writeStdin", "closeStdin", "kill", "terminate", "close",
    "readFile", "writeFile", "appendFile", "readLines", "writeLines",
    "copyFile", "moveFile", "removeFile", "createDir", "removeDir",
    "fileExists", "dirExists", "listFiles", "listDir", "walkFiles", "globMatch", "globFilter",
    "getEnv", "putEnv", "getCurrentDir", "setCurrentDir", "args", "quit",
    "getScriptPath", "getNashBinPath", "getScrLibPath",
    "toJson", "toJsonPretty", "parseJson", "toJsonNode",
    "getStr", "getInt", "getFloat", "getBool",
    "len", "ord", "chr", "int", "parseInt", "float", "parseFloat", "bool", "parseBool",
    "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64",
    "toBytes", "fromBytes", "toHex", "fromHex", "base64Encode", "base64Decode", "base64DecodeStr", "bitnot", "bswap16", "bswap32", "bswap64", "rotl32", "rotr32",
    "packU16LE", "packU16BE", "packU32LE", "packU32BE", "packU64LE", "packU64BE", "packI16LE", "packI16BE", "packI32LE", "packI32BE", "packI64LE", "packI64BE", "packF32LE", "packF32BE", "packF64LE", "packF64BE",
    "unpackU16LE", "unpackU16BE", "unpackU32LE", "unpackU32BE", "unpackU64LE", "unpackU64BE", "unpackI16LE", "unpackI16BE", "unpackI32LE", "unpackI32BE", "unpackI64LE", "unpackI64BE", "unpackF32LE", "unpackF32BE", "unpackF64LE", "unpackF64BE",
    "strip", "toLower", "toLowerAscii", "toUpper", "toUpperAscii",
    "isEmptyOrWhitespace", "splitLines", "splitWhitespace", "split", "join",
    "replace", "startsWith", "endsWith", "find", "repeat", "contains", "count",
    "add", "pop", "delete", "insert", "deduplicate", "reversed", "sort", "sorted", "concat", "zip",
    "map", "filter", "any", "all", "foldl",
    "hasKey", "getOrDefault", "del", "clear", "keys", "values",
    "sleep", "findExe", "fileSize", "fileMtime", "walkDirRec", "parseArgs",
    "isNil", "newRef", "deref",
    "initHashSet", "initOrderedSet", "toHashSet", "toOrderedSet", "toSeq", "incl", "excl", "containsOrIncl",
    "missingOrExcl", "card", "union", "intersection", "difference", "symmetricDifference", "disjoint",
    "isSubset", "isStrictSubset", "mitems", "mpairs", "mvalues",
    "toRunes", "runes", "runeLen", "runeAt", "runeAtPos", "runeSubStr", "Rune", "isAlpha", "isUpper", "isLower",
    "isTitle", "isWhiteSpace", "isCombining", "validateUtf8",
    "parseHtml", "loadHtml", "tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml", "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText",
    "select", "selectFirst", "matches", "closest",
    "texts", "attrValues", "filterSel", "notSel", "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent",
    "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove",
    "append", "prepend", "before", "after", "replaceWith", "newElement", "newText", "cloneNode", "parseHtmlFragment", "prettyHtml", "fromHtmlTable", "htmlToJson",
    "now", "utcNow", "epochTime", "utc", "local", "fixedZone", "initDateTime", "initDuration", "initTimeInterval", "fromUnix", "toUnix", "inZone", "toUtc", "toLocal", "isLeapYear", "getDaysInMonth", "getDaysInYear", "getDayOfWeek", "getDayOfYear", "isoWeek", "monthNumber", "toMonth", "isNegative", "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds", "format", "parse", "parseIso",
    "readBytes", "writeBytes", "appendBytes", "openStream", "flush", "atEnd", "getPosition", "setPosition", "seek",
    "streamSize", "readStreamBytes", "readStreamStr", "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr",
    "abs", "min", "max", "sin", "cos", "tan", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "arcsinh", "arccosh", "arctanh", "exp", "ln", "log", "log2", "log10", "pow", "sqrt", "cbrt", "hypot", "arctan2", "floor", "ceil", "round", "trunc", "isNaN", "isInf", "degToRad", "radToDeg",
    "floorDiv", "floorMod", "euclDiv", "euclMod", "divmod", "gcd", "lcm", "sgn", "clamp", "isqrt",
    "formatFloat",
    "randomize", "rand", "sample", "shuffle", "gauss",
    "sum", "prod", "mean", "median", "variance", "varianceS", "stddev", "stddevS", "dot", "cumsum", "linspace", "argmin", "argmax"
  ]

  NashColonCmds = [
    ":help", ":full_help",
    ":type", ":time", ":timeit", ":history", ":hist", ":load", ":save",
    ":edit", ":clear", ":cls", ":pwd", ":cd", ":ls", ":reset", ":ast",
    ":modules", ":complete"
  ]

  NashMagicCmds = [
    "%help", "%full_help",
    "%history", "%hist", "%load", "%save", "%edit", "%clear", "%cls",
    "%pwd", "%cd", "%ls", "%reset", "%ast",
    "%modules", "%complete"
  ]

type
  BuiltinDoc = object
    name: string
    sig: string
    category: string
    desc: string

const BuiltinDocs = [
  BuiltinDoc(name: "readLine", sig: "readLine(prompt: string = \"\"): string", category: "I/O", desc: "Read a line of text from standard input."),
  BuiltinDoc(name: "readKey", sig: "readKey(prompt: string = \"\"): string", category: "I/O", desc: "Read a single keystroke from standard input."),
  BuiltinDoc(name: "readPassword", sig: "readPassword(prompt: string = \"\"): string", category: "I/O", desc: "Read a password from standard input without echoing characters."),
  BuiltinDoc(name: "sh", sig: "sh(cmd: string): int", category: "Shell", desc: "Run a shell command attached to the terminal and return its exit code (same as $\"cmd\")."),
  BuiltinDoc(name: "shOut", sig: "shOut(cmd: string): string", category: "Shell", desc: "Run a shell command and capture its standard output (same as $$\"cmd\")."),
  BuiltinDoc(name: "shExec", sig: "shExec(cmd: string): tuple[output: string, code: int]", category: "Shell", desc: "Run a shell command and capture merged stdout+stderr and exit code (same as $$?\"cmd\")."),
  BuiltinDoc(name: "quoteShell", sig: "quoteShell(s: string): string", category: "Shell", desc: "Safely quote a string for use in a shell command line."),
  BuiltinDoc(name: "expandTilde", sig: "expandTilde(path: string): string", category: "OS/Path", desc: "Expand leading '~' to the user's home directory."),
  BuiltinDoc(name: "absolutePath", sig: "absolutePath(path: string): string", category: "OS/Path", desc: "Return the absolute path of a file or directory."),
  BuiltinDoc(name: "parentDir", sig: "parentDir(path: string): string", category: "OS/Path", desc: "Return the parent directory of a path."),
  BuiltinDoc(name: "extractFilename", sig: "extractFilename(path: string): string", category: "OS/Path", desc: "Extract the filename component from a path."),
  BuiltinDoc(name: "joinPath", sig: "joinPath(head: string, tail: string): string", category: "OS/Path", desc: "Join two path segments (can also use `a / b`)."),
  BuiltinDoc(name: "splitFile", sig: "splitFile(path: string): tuple[dir, name, ext: string]", category: "OS/Path", desc: "Split a path into (dir, name, ext)."),
  BuiltinDoc(name: "re", sig: "re(pattern: string, flags: string = \"\"): Regex", category: "Regex", desc: "Compile a PCRE-flavoured regular expression. Flags: i, m, s, x. Sugar: re\"pattern\"."),
  BuiltinDoc(name: "escapeRe", sig: "escapeRe(s: string): string", category: "Regex", desc: "Escape special regular expression characters in a string."),
  BuiltinDoc(name: "match", sig: "match(s: string, pattern: Regex, start: int = 0): bool", category: "Regex", desc: "Return true if regex matches `s` anchored at `start`."),
  BuiltinDoc(name: "search", sig: "search(s: string, pattern: Regex, start: int = 0): tuple[found: bool, text: string, first, last: int, groups: seq[string], named: Table[string, string]]", category: "Regex", desc: "Search `s` for regex match and return full match details, capture groups, and named groups."),
  BuiltinDoc(name: "findAll", sig: "findAll(s: string, pattern: Regex): seq[string]", category: "Regex", desc: "Return all non-overlapping matches of `pattern` in `s`."),
  BuiltinDoc(name: "findBounds", sig: "findBounds(s: string, pattern: Regex, start: int = 0): tuple[first, last: int]", category: "Regex", desc: "Return (first, last) byte indices of the first match, or (-1, -1)."),
  BuiltinDoc(name: "startProcess", sig: "startProcess(cmd: string, args: seq[string] = @[], cwd: string = \"\", mergeStderr: bool = false): Process", category: "Process", desc: "Start a background process with non-blocking pipes."),
  BuiltinDoc(name: "startShell", sig: "startShell(cmd: string): Process", category: "Process", desc: "Start a shell command asynchronously as a Process handle."),
  BuiltinDoc(name: "running", sig: "running(p: Process): bool", category: "Process", desc: "Check whether a Process is still running."),
  BuiltinDoc(name: "wait", sig: "wait(p: Process, timeoutMs: int = -1): int", category: "Process", desc: "Wait for a Process to exit and return its exit code (-1 on timeout)."),
  BuiltinDoc(name: "exitCode", sig: "exitCode(p: Process): int", category: "Process", desc: "Return the exit code of a finished Process."),
  BuiltinDoc(name: "pid", sig: "pid(p: Process): int", category: "Process", desc: "Return the OS process ID of a Process."),
  BuiltinDoc(name: "readStdout", sig: "readStdout(p: Process): string", category: "Process", desc: "Non-blocking read of currently available bytes on process stdout."),
  BuiltinDoc(name: "readStderr", sig: "readStderr(p: Process): string", category: "Process", desc: "Non-blocking read of currently available bytes on process stderr."),
  BuiltinDoc(name: "readStdoutAll", sig: "readStdoutAll(p: Process): string", category: "Process", desc: "Read all stdout from a Process until EOF."),
  BuiltinDoc(name: "readStderrAll", sig: "readStderrAll(p: Process): string", category: "Process", desc: "Read all stderr from a Process until EOF."),
  BuiltinDoc(name: "writeStdin", sig: "writeStdin(p: Process, data: string)", category: "Process", desc: "Write string data to process stdin and flush."),
  BuiltinDoc(name: "closeStdin", sig: "closeStdin(p: Process)", category: "Process", desc: "Close the stdin stream of a Process."),
  BuiltinDoc(name: "kill", sig: "kill(p: Process)", category: "Process", desc: "Forcefully kill a Process (SIGKILL)."),
  BuiltinDoc(name: "terminate", sig: "terminate(p: Process)", category: "Process", desc: "Gracefully terminate a Process (SIGTERM)."),
  BuiltinDoc(name: "close", sig: "close(h: Process | FileStream)", category: "Process", desc: "Close a Process (release its handles) or a FileStream (sets `closed`; closing twice does nothing)."),
  BuiltinDoc(name: "readFile", sig: "readFile(path: string): string", category: "File I/O", desc: "Read the entire contents of a file as a string."),
  BuiltinDoc(name: "writeFile", sig: "writeFile(path: string, content: string)", category: "File I/O", desc: "Write a string to a file, overwriting existing content."),
  BuiltinDoc(name: "appendFile", sig: "appendFile(path: string, content: string)", category: "File I/O", desc: "Append a string to the end of a file."),
  BuiltinDoc(name: "readLines", sig: "readLines(path: string): seq[string]", category: "File I/O", desc: "Read all lines of a file into a seq[string]."),
  BuiltinDoc(name: "writeLines", sig: "writeLines(path: string, lines: seq[string])", category: "File I/O", desc: "Write a seq[string] as newline-terminated lines to a file."),
  BuiltinDoc(name: "copyFile", sig: "copyFile(src: string, dest: string)", category: "File I/O", desc: "Copy a file from `src` to `dest`."),
  BuiltinDoc(name: "moveFile", sig: "moveFile(src: string, dest: string)", category: "File I/O", desc: "Move or rename a file from `src` to `dest`."),
  BuiltinDoc(name: "removeFile", sig: "removeFile(path: string)", category: "File I/O", desc: "Delete a file."),
  BuiltinDoc(name: "createDir", sig: "createDir(path: string)", category: "File I/O", desc: "Create a directory (and any missing parent directories)."),
  BuiltinDoc(name: "removeDir", sig: "removeDir(path: string)", category: "File I/O", desc: "Recursively remove a directory."),
  BuiltinDoc(name: "fileExists", sig: "fileExists(path: string): bool", category: "File I/O", desc: "Return true if the file exists."),
  BuiltinDoc(name: "dirExists", sig: "dirExists(path: string): bool", category: "File I/O", desc: "Return true if the directory exists."),
  BuiltinDoc(name: "listFiles", sig: "listFiles(dir: string = \".\"): seq[string]", category: "File I/O", desc: "List all files in `dir`."),
  BuiltinDoc(name: "listDir", sig: "listDir(dir: string = \".\"): seq[tuple[kind: string, path: string]]", category: "File I/O", desc: "List entries in `dir` with kind (\"file\", \"dir\", \"symlink\") and path."),
  BuiltinDoc(name: "walkFiles", sig: "walkFiles(pattern: string): seq[string]", category: "File I/O", desc: "Return the files that match a glob pattern, sorted. Wildcards: * ? [a-z] [!x] [[:digit:]]; ** = any directory depth (skips hidden directories); *** = any depth including hidden directories and files; {a,b} and {1..9} brace expansion; extended patterns ?(a|b) *(a|b) +(a|b) @(a|b) !(a|b); a leading dot must be written; a backslash escapes. See :full_help section 10."),
  BuiltinDoc(name: "globMatch", sig: "globMatch(word: string, pattern: string | seq[string]): bool", category: "File I/O", desc: "True when `word` (a path or any text) matches the glob pattern; with a seq of patterns, when any one matches. Same pattern language and path rules as walkFiles (braces, extglob, **, ***) but nothing is read from the disk: * and ? stay inside one path part, ** crosses directories (not hidden ones), *** crosses hidden ones too, a leading dot must be written otherwise. See :full_help section 10."),
  BuiltinDoc(name: "globFilter", sig: "globFilter(words: seq[string], pattern: string | seq[string]): seq[string]", category: "File I/O", desc: "The words that match the glob pattern (or any pattern of a seq), in their original order. Same rules as globMatch."),
  BuiltinDoc(name: "getEnv", sig: "getEnv(key: string, default: string = \"\"): string", category: "OS/Env", desc: "Get an environment variable or return `default`."),
  BuiltinDoc(name: "putEnv", sig: "putEnv(key: string, val: string)", category: "OS/Env", desc: "Set an environment variable."),
  BuiltinDoc(name: "getCurrentDir", sig: "getCurrentDir(): string", category: "OS/Env", desc: "Return the current working directory."),
  BuiltinDoc(name: "setCurrentDir", sig: "setCurrentDir(dir: string)", category: "OS/Env", desc: "Change the current working directory."),
  BuiltinDoc(name: "getScriptPath", sig: "getScriptPath(followSymlink: bool = true): string", category: "OS/Env", desc: "Return the absolute directory of the main script (REPL, -e and stdin: the directory nash was started in). Symlinks are resolved unless followSymlink is false."),
  BuiltinDoc(name: "getNashBinPath", sig: "getNashBinPath(followSymlink: bool = true): string", category: "OS/Env", desc: "Return the absolute directory that holds the nash binary. With followSymlink = false, return the directory of the path nash was invoked through (argv[0] or the matching $PATH entry)."),
  BuiltinDoc(name: "getScrLibPath", sig: "getScrLibPath(followSymlink: bool = true): string", category: "OS/Env", desc: "Return the absolute directory of the file that contains this call, e.g. of an imported library. Symlinks are resolved unless followSymlink is false."),
  BuiltinDoc(name: "args", sig: "args(): seq[string]", category: "OS/Env", desc: "Return command-line arguments passed to the script."),
  BuiltinDoc(name: "quit", sig: "quit(code: int = 0)", category: "OS/Env", desc: "Exit the interpreter immediately with the given status code."),
  BuiltinDoc(name: "toJson", sig: "toJson(v: any, pretty: bool = false): string", category: "JSON", desc: "Serialize any Nash value to a JSON string."),
  BuiltinDoc(name: "toJsonPretty", sig: "toJsonPretty(v: any): string", category: "JSON", desc: "Serialize any Nash value to a pretty-printed JSON string."),
  BuiltinDoc(name: "parseJson", sig: "parseJson(s: string): JsonNode", category: "JSON", desc: "Parse a JSON string into a dynamic JsonNode."),
  BuiltinDoc(name: "fromJson", sig: "fromJson(s: string, T: type): T", category: "JSON", desc: "Parse a JSON string directly into a strongly-typed Nash type `T`."),
  BuiltinDoc(name: "len", sig: "len(x: string | seq[T] | Table[K,V] | tuple | JsonNode): int", category: "Core", desc: "Return the number of elements or byte length."),
  BuiltinDoc(name: "strip", sig: "strip(s: string): string", category: "String", desc: "Strip leading and trailing whitespace from `s`."),
  BuiltinDoc(name: "split", sig: "split(s: string, sep: string | Regex = \"\"): seq[string]", category: "String", desc: "Split `s` by `sep` (or whitespace if omitted)."),
  BuiltinDoc(name: "join", sig: "join(xs: seq[string], sep: string = \"\"): string", category: "String", desc: "Join a seq of strings with `sep`."),
  BuiltinDoc(name: "replace", sig: "replace(s: string, sub: string | Regex, by: string): string", category: "String", desc: "Replace occurrences of `sub` in `s` with `by` (supports $1, ${name} with Regex)."),
  BuiltinDoc(name: "add", sig: "add(s: var seq[T] | var string, item: T | seq[T] | string)", category: "Seq", desc: "Append `item` to a mutable seq (or JsonNode array). A seq[T] argument appends all its items (`packet.add(packU16BE(1))`); an int literal converts to a sized element type (`xs.add(1)` for a seq[byte]). On a `var` string it appends the text (`s.add(\"ab\")`)."),
  BuiltinDoc(name: "pop", sig: "pop(s: var seq[T]): T", category: "Seq", desc: "Remove and return the last element of a mutable seq."),
  BuiltinDoc(name: "map", sig: "map(xs: seq[T], fn: proc(x: T): R): seq[R]", category: "Seq/Functional", desc: "Transform each element of `xs` using `fn` (supports `(x: int) => x * 2`)."),
  BuiltinDoc(name: "filter", sig: "filter(xs: seq[T], fn: proc(x: T): bool): seq[T]", category: "Seq/Functional", desc: "Keep elements of `xs` where `fn(x)` is true."),
  BuiltinDoc(name: "foldl", sig: "foldl(xs: seq[T], init: R, fn: proc(acc: R, x: T): R): R", category: "Seq/Functional", desc: "Left-fold `xs` starting from `init` using `fn`."),
  BuiltinDoc(name: "hasKey", sig: "hasKey(t: Table[K,V] | JsonNode, k: K): bool", category: "Table/JSON", desc: "Return true if key `k` exists in `t`."),
  BuiltinDoc(name: "keys", sig: "keys(t: Table[K,V] | JsonNode): seq[K]", category: "Table/JSON", desc: "Return all keys of a Table or JsonNode object."),
  BuiltinDoc(name: "values", sig: "values(t: Table[K,V]): seq[V]", category: "Table/JSON", desc: "Return all values of a Table."),
  BuiltinDoc(name: "sleep", sig: "sleep(ms: int)", category: "OS/Env", desc: "Pause execution for the given number of milliseconds."),
  BuiltinDoc(name: "findExe", sig: "findExe(name: string): string", category: "OS/Env", desc: "Locate an executable on PATH (empty string when not found)."),
  BuiltinDoc(name: "fileSize", sig: "fileSize(path: string): int", category: "File I/O", desc: "Size of a file in bytes."),
  BuiltinDoc(name: "fileMtime", sig: "fileMtime(path: string): int", category: "File I/O", desc: "Last modification time of a file as a Unix timestamp (seconds)."),
  BuiltinDoc(name: "walkDirRec", sig: "walkDirRec(dir: string, yieldDirs: bool = false): seq[string]", category: "File I/O", desc: "Recursively list files below `dir` (sorted); include directories when yieldDirs is true."),
  BuiltinDoc(name: "parseArgs", sig: "parseArgs(argv: seq[string] = args(), valueOpts: seq[string] = @[]): tuple[opts: Table[string, string], flags: seq[string], rest: seq[string]]", category: "OS/Env", desc: "Parse --key=value, --flag, -abc and positional arguments. Names listed in valueOpts take the next argument as value."),
  BuiltinDoc(name: "parseHtml", sig: "parseHtml(s: string): HtmlNode", category: "HTML", desc: "Parse HTML text into a document node. Never fails: unclosed tags, stray end tags and bad attributes are tolerated."),
  BuiltinDoc(name: "loadHtml", sig: "loadHtml(path: string, timeout: int = 30): HtmlNode", category: "HTML", desc: "Read an HTML file and parse it (see parseHtml). A path that starts with http:// or https:// is fetched with `curl` instead (redirects followed, at most `timeout` seconds, 50 MB, only http/https): a failed download is an IOError, a timeout outside 1..3600 a ValueError. curl must be on PATH."),
  BuiltinDoc(name: "tag", sig: "tag(n: HtmlNode): string", category: "HTML", desc: "Lower-case element name; empty string for text, comment, doctype and document nodes."),
  BuiltinDoc(name: "nodeKind", sig: "nodeKind(n: HtmlNode): string", category: "HTML", desc: "One of \"document\", \"element\", \"text\", \"comment\", \"doctype\"."),
  BuiltinDoc(name: "attr", sig: "attr(n: HtmlNode, name: string, fallback: string = \"\"): string", category: "HTML", desc: "Attribute value (name is case-insensitive); `fallback` when the attribute is missing."),
  BuiltinDoc(name: "hasAttr", sig: "hasAttr(n: HtmlNode, name: string): bool", category: "HTML", desc: "True when the element has the attribute (also for valueless attributes such as `hidden`)."),
  BuiltinDoc(name: "attrs", sig: "attrs(n: HtmlNode): Table[string, string]", category: "HTML", desc: "Copy of all attributes in source order (names lower-case)."),
  BuiltinDoc(name: "classes", sig: "classes(n: HtmlNode): seq[string]", category: "HTML", desc: "The whitespace-separated tokens of the class attribute."),
  BuiltinDoc(name: "hasClass", sig: "hasClass(n: HtmlNode, cls: string): bool", category: "HTML", desc: "True when the class attribute contains the token `cls`."),
  BuiltinDoc(name: "text", sig: "text(n: HtmlNode): string", category: "HTML", desc: "Text of all descendant text nodes (like jQuery .text()); a text or comment node gives its own content."),
  BuiltinDoc(name: "innerHtml", sig: "innerHtml(n: HtmlNode): string", category: "HTML", desc: "HTML of the children of `n`."),
  BuiltinDoc(name: "outerHtml", sig: "outerHtml(n: HtmlNode): string", category: "HTML", desc: "HTML of `n` itself (also what echo and $ print). Text and attribute values are re-escaped."),
  BuiltinDoc(name: "children", sig: "children(n: HtmlNode): seq[HtmlNode]", category: "HTML", desc: "Child ELEMENTS of `n` in document order."),
  BuiltinDoc(name: "childNodes", sig: "childNodes(n: HtmlNode): seq[HtmlNode]", category: "HTML", desc: "All child nodes of `n` (elements, text, comments)."),
  BuiltinDoc(name: "parent", sig: "parent(n: HtmlNode): HtmlNode", category: "HTML", desc: "Parent node, nil for the document node or a detached node."),
  BuiltinDoc(name: "nextSibling", sig: "nextSibling(n: HtmlNode): HtmlNode", category: "HTML", desc: "Next sibling ELEMENT, or nil."),
  BuiltinDoc(name: "prevSibling", sig: "prevSibling(n: HtmlNode): HtmlNode", category: "HTML", desc: "Previous sibling ELEMENT, or nil."),
  BuiltinDoc(name: "isElement", sig: "isElement(n: HtmlNode): bool", category: "HTML", desc: "True for element nodes."),
  BuiltinDoc(name: "isText", sig: "isText(n: HtmlNode): bool", category: "HTML", desc: "True for text nodes."),
  BuiltinDoc(name: "select", sig: "select(n: HtmlNode | seq[HtmlNode], css: string): seq[HtmlNode]", category: "HTML", desc: "All descendants of `n` (of every node of a list: merged, in document order, without repeats) that match the CSS selector, in document order (like querySelectorAll). Supports type, #id, .class, [attr] with = ~= |= ^= $= *= != and an i flag, combinators (space > + ~), groups (a, b), :first-child :last-child :only-child :nth-child() :nth-last-child() the -of-type forms :empty :root :not() :is() :has() :contains(), the jQuery list pseudo-classes :eq(n) :first :last :gt(n) :lt(n) :even :odd (only in the last part of the selector; they index the matches of that part, per receiver) and :header :input :checked :disabled. A bad selector raises ValueError."),
  BuiltinDoc(name: "selectFirst", sig: "selectFirst(n: HtmlNode | seq[HtmlNode], css: string): HtmlNode", category: "HTML", desc: "The first descendant of `n` (for a list: the first match in document order) that matches the CSS selector, or nil (see select)."),
  BuiltinDoc(name: "matches", sig: "matches(n: HtmlNode, css: string): bool", category: "HTML", desc: "True when the element `n` itself matches the CSS selector (false for text, comment and document nodes)."),
  BuiltinDoc(name: "closest", sig: "closest(n: HtmlNode, css: string): HtmlNode", category: "HTML", desc: "The nearest element that matches the CSS selector, starting with `n` itself and walking up through its ancestors; nil when none does."),
  BuiltinDoc(name: "texts", sig: "texts(xs: seq[HtmlNode]): seq[string]", category: "HTML", desc: "The text of every node of the list (see text), in list order."),
  BuiltinDoc(name: "attrValues", sig: "attrValues(xs: seq[HtmlNode], name: string): seq[string]", category: "HTML", desc: "The value of the attribute `name` for every node of the list that has it; nodes without it are skipped."),
  BuiltinDoc(name: "filterSel", sig: "filterSel(xs: seq[HtmlNode], css: string): seq[HtmlNode]", category: "HTML", desc: "The nodes of the list that match the CSS selector, in list order (jQuery .filter). A positional pseudo-class such as :first or :even counts within the list."),
  BuiltinDoc(name: "notSel", sig: "notSel(xs: seq[HtmlNode], css: string): seq[HtmlNode]", category: "HTML", desc: "The nodes of the list that do NOT match the CSS selector, in list order (jQuery .not); nodes that are not elements are kept."),
  BuiltinDoc(name: "siblings", sig: "siblings(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The sibling ELEMENTS of `n`, without `n` itself, in document order. For a list: the siblings of every node, merged without repeats."),
  BuiltinDoc(name: "parents", sig: "parents(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The ancestor ELEMENTS of `n`, nearest first (the document node is not included). For a list: all ancestors without repeats, in reverse document order (like jQuery)."),
  BuiltinDoc(name: "nextAll", sig: "nextAll(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The following sibling ELEMENTS of `n` in document order. For a list: merged without repeats."),
  BuiltinDoc(name: "prevAll", sig: "prevAll(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The preceding sibling ELEMENTS of `n`, nearest first. For a list: merged without repeats, in reverse document order (like jQuery)."),
  BuiltinDoc(name: "descendants", sig: "descendants(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "All descendant ELEMENTS of `n` in document order (`n` itself excluded). For a list: merged without repeats."),
  BuiltinDoc(name: "rootNode", sig: "rootNode(n: HtmlNode): HtmlNode", category: "HTML", desc: "The top of the tree that contains `n`: the document node of a parsed page, or `n` itself when it has no parent."),
  BuiltinDoc(name: "indexInParent", sig: "indexInParent(n: HtmlNode): int", category: "HTML", desc: "0-based position of the element `n` among the ELEMENT children of its parent; -1 for a node that is not an element or has no parent."),
  BuiltinDoc(name: "setAttr", sig: "setAttr(n: var HtmlNode | var seq[HtmlNode], name: string, value: string)", category: "HTML", desc: "Set the attribute `name` (lower-cased) of an element, or of every element of a list, to `value`: an existing attribute keeps its place, a new one goes last. Needs a `var` receiver. A node that is not an element, or a name that is empty or holds white space, `=`, `<`, `>`, `/` or a quote, raises ValueError."),
  BuiltinDoc(name: "removeAttr", sig: "removeAttr(n: var HtmlNode | var seq[HtmlNode], name: string)", category: "HTML", desc: "Remove the attribute `name` of an element or of every element of a list; nothing happens when it is absent. Needs a `var` receiver."),
  BuiltinDoc(name: "addClass", sig: "addClass(n: var HtmlNode | var seq[HtmlNode], cls: string)", category: "HTML", desc: "Add the class names of `cls` (separated by white space) that the element does not have yet, at the end of its class attribute (created when missing). Needs a `var` receiver."),
  BuiltinDoc(name: "removeClass", sig: "removeClass(n: var HtmlNode | var seq[HtmlNode], cls: string)", category: "HTML", desc: "Remove the class names of `cls`; the class attribute disappears when no class is left. Needs a `var` receiver."),
  BuiltinDoc(name: "toggleClass", sig: "toggleClass(n: var HtmlNode | var seq[HtmlNode], cls: string)", category: "HTML", desc: "Toggle every class name of `cls`: remove it when the element has it, add it otherwise. Needs a `var` receiver."),
  BuiltinDoc(name: "setText", sig: "setText(n: var HtmlNode | var seq[HtmlNode], text: string)", category: "HTML", desc: "Replace the content of an element or document node by ONE text node holding `text` (no child for an empty string); the text is escaped on output, never parsed as HTML. For a text, comment or doctype node it replaces the payload. A void element raises ValueError. Needs a `var` receiver."),
  BuiltinDoc(name: "setHtml", sig: "setHtml(n: var HtmlNode | var seq[HtmlNode], html: string)", category: "HTML", desc: "Replace the content of an element (or document) by the nodes parsed from `html` (the parser of parseHtml); script, style, textarea and title take the string as one text node. A text or comment node and a void element raise ValueError. Needs a `var` receiver."),
  BuiltinDoc(name: "remove", sig: "remove(n: var HtmlNode | var seq[HtmlNode])", category: "HTML", desc: "Take the node (every node of a list) out of its parent; it keeps its content and can be inserted again, a node without parent is left alone. Needs a `var` receiver."),
  BuiltinDoc(name: "append", sig: "append(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as the LAST child(ren) of the element or document `n`. A node that already has a parent is MOVED. ValueError when `what` is `n` or one of its ancestors, is a document node, or when `n` is a void, text or comment node; a failing call changes nothing. Needs a `var` receiver."),
  BuiltinDoc(name: "prepend", sig: "prepend(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as the FIRST child(ren) of `n`; same rules as append."),
  BuiltinDoc(name: "before", sig: "before(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as sibling(s) right before `n` (ValueError when `n` has no parent or `what` is `n` itself); same moving and cycle rules as append."),
  BuiltinDoc(name: "after", sig: "after(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as sibling(s) right after `n`; same rules as before."),
  BuiltinDoc(name: "replaceWith", sig: "replaceWith(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Put `what` in the place of `n` in its parent and detach `n` (ValueError when `n` has no parent or `what` is `n` itself); same moving and cycle rules as append."),
  BuiltinDoc(name: "newElement", sig: "newElement(tag: string): HtmlNode", category: "HTML", desc: "A new DETACHED element (no parent, no children). The tag is lower-cased and must be letters, digits and `-`, starting with a letter, else ValueError."),
  BuiltinDoc(name: "newText", sig: "newText(text: string): HtmlNode", category: "HTML", desc: "A new detached text node holding `text` (escaped on output)."),
  BuiltinDoc(name: "cloneNode", sig: "cloneNode(n: HtmlNode, deep: bool = true): HtmlNode", category: "HTML", desc: "A detached copy of `n` (no parent): with `deep` (default) the whole subtree is copied, otherwise only the node and its attributes."),
  BuiltinDoc(name: "parseHtmlFragment", sig: "parseHtmlFragment(html: string): seq[HtmlNode]", category: "HTML", desc: "Parse `html` like parseHtml and return its top-level nodes, DETACHED (parent nil), ready for append, prepend, before, after and replaceWith."),
  BuiltinDoc(name: "prettyHtml", sig: "prettyHtml(n: HtmlNode, indent: int = 2): string", category: "HTML", desc: "Indented HTML for reading: one node per line, children indented by `indent` spaces (negative: ValueError). White-space-only text is dropped, other text trimmed and collapsed; void elements, script, style, textarea, title and pre are written unchanged. It may render differently from the input."),
  BuiltinDoc(name: "fromHtmlTable", sig: "fromHtmlTable(n: HtmlNode, expandSpans: bool = true): seq[seq[string]]", category: "HTML", desc: "Read a <table> element as rows of cell texts (text of each td/th, white space collapsed): the rows are its tr elements (also inside thead/tbody/tfoot; a nested table is part of its cell, not of the rows), header cells are ordinary cells of the first row. With expandSpans (default) a cell with colspan/rowspan fills every position it covers, like pandas.read_html; with false every cell gives exactly one entry. Any other node is a ValueError."),
  BuiltinDoc(name: "htmlToJson", sig: "htmlToJson(n: HtmlNode | seq[HtmlNode]): JsonNode", category: "HTML", desc: "The tree below `n` as JSON: an element is {\"type\": \"element\", \"tag\", \"attrs\": {name: value}, \"children\": [...]}, text, comment and doctype nodes are {\"type\", \"text\"}, a document is {\"type\": \"document\", \"children\"}. A list gives a JSON array."),
  BuiltinDoc(name: "isNil", sig: "isNil(r: ref T): bool", category: "Ref", desc: "True when a `ref` value is nil."),
  BuiltinDoc(name: "newRef", sig: "newRef(x: T): ref T", category: "Ref", desc: "Wrap a seq, Table, tuple or object in a shared `ref` instance (reference semantics)."),
  BuiltinDoc(name: "deref", sig: "deref(r: ref T): T", category: "Ref", desc: "Return an independent value copy of what a `ref` points to."),
  BuiltinDoc(name: "newException", sig: "newException(T, msg: string): ref T", category: "Exceptions", desc: "Create an exception object of type T (ValueError, IOError, or your own `object of CatchableError`). Use with `raise`."),
  BuiltinDoc(name: "getCurrentException", sig: "getCurrentException(): ref Exception", category: "Exceptions", desc: "The exception being handled by the innermost `except` branch (nil outside one)."),
  BuiltinDoc(name: "getCurrentExceptionMsg", sig: "getCurrentExceptionMsg(): string", category: "Exceptions", desc: "Message of the exception being handled by the innermost `except` branch (empty outside one)."),
  BuiltinDoc(name: "countup", sig: "countup(a: int, b: int, step: int = 1)", category: "Iteration", desc: "a, a+step, ... up to b. Allocation-free inside `for i in countup(1, 10, 2)`."),
  BuiltinDoc(name: "countdown", sig: "countdown(a: int, b: int, step: int = 1)", category: "Iteration", desc: "a, a-step, ... down to b. Allocation-free inside `for i in countdown(10, 1, 2)`."),
  BuiltinDoc(name: "pairs", sig: "pairs(x: seq[T] | string | Table[K,V]): seq[tuple]", category: "Iteration", desc: "(index, item) or (key, value) pairs: `for i, x in pairs(xs)`, `for k, v in pairs(t)`."),
  BuiltinDoc(name: "enumerate", sig: "enumerate(x: seq[T] | string, start: int = 0): seq[tuple[int, T]]", category: "Iteration", desc: "Like pairs with a custom first index: `for i, x in enumerate(xs, 1)`."),
  BuiltinDoc(name: "zip", sig: "zip(a: seq[A], b: seq[B]): seq[tuple[A, B]]", category: "Iteration", desc: "Pair up two seqs (shortest wins): `for x, y in zip(xs, ys)`."),
  BuiltinDoc(name: "items", sig: "items(x: seq[T] | string): seq[T]", category: "Iteration", desc: "The elements of a seq or the characters of a string."),
  BuiltinDoc(name: "mitems", sig: "mitems(x: var seq[T]): T", category: "Iteration", desc: "Mutable iteration, only as the iterator of a `for` loop: `for x in mitems(xs): x = x * 2` writes every change back into `xs`."),
  BuiltinDoc(name: "mpairs", sig: "mpairs(x: var seq[T] | var Table[K,V]): tuple", category: "Iteration", desc: "Like pairs, but the second loop variable is written back: `for i, x in mpairs(xs): x += i`, `for k, v in mpairs(t): v += 1`."),
  BuiltinDoc(name: "mvalues", sig: "mvalues(t: var Table[K,V]): V", category: "Iteration", desc: "Mutable iteration over the values of a Table: `for v in mvalues(t): v = v * 2`."),
  BuiltinDoc(name: "int", sig: "int(x: int | float | bool | string): int", category: "Conversion", desc: "Convert to int (floats are truncated, strings are parsed)."),
  BuiltinDoc(name: "float", sig: "float(x: int | float | string): float", category: "Conversion", desc: "Convert to float (strings are parsed)."),
  BuiltinDoc(name: "byte", sig: "byte(x: int | float | bool | enum | string): byte", category: "Conversion", desc: "Convert to byte (the same type as uint8, 0..255): integers wrap around, floats are truncated, strings are parsed and range-checked."),
  BuiltinDoc(name: "uint8", sig: "uint8(x: int | float | bool | enum | string): uint8", category: "Conversion", desc: "Convert to uint8 (= byte, 0..255): integers wrap around, floats are truncated, strings are parsed and range-checked. `0xFF'u8` is `uint8(0xFF)`."),
  BuiltinDoc(name: "int8", sig: "int8(x: int | float | bool | enum | string): int8", category: "Conversion", desc: "Convert to int8 (-128..127): integers wrap around (two's complement), floats are truncated, strings are parsed and range-checked."),
  BuiltinDoc(name: "int16", sig: "int16(x: int | float | bool | enum | string): int16", category: "Conversion", desc: "Convert to int16 (-32768..32767): integers wrap around, floats are truncated, strings are parsed and range-checked."),
  BuiltinDoc(name: "uint16", sig: "uint16(x: int | float | bool | enum | string): uint16", category: "Conversion", desc: "Convert to uint16 (0..65535): integers wrap around, floats are truncated, strings are parsed and range-checked."),
  BuiltinDoc(name: "int32", sig: "int32(x: int | float | bool | enum | string): int32", category: "Conversion", desc: "Convert to int32: integers wrap around (two's complement), floats are truncated, strings are parsed and range-checked."),
  BuiltinDoc(name: "uint32", sig: "uint32(x: int | float | bool | enum | string): uint32", category: "Conversion", desc: "Convert to uint32 (0..4294967295): integers wrap around, floats are truncated, strings are parsed and range-checked."),
  BuiltinDoc(name: "int64", sig: "int64(x: int | float | bool | enum | string): int", category: "Conversion", desc: "Convert to int64, which is the same type as int (64-bit): floats are truncated, strings are parsed."),
  BuiltinDoc(name: "uint64", sig: "uint64(x: int | float | bool | enum | string): uint64", category: "Conversion", desc: "Convert to uint64: the 64-bit pattern is kept (the value is stored in a signed 64-bit slot, so `<` and `div` treat values above 2^63-1 as negative)."),
  BuiltinDoc(name: "uint", sig: "uint(x: int | float | bool | enum | string): uint64", category: "Conversion", desc: "Convert to uint, which is the same type as uint64 (see uint64)."),
  BuiltinDoc(name: "float32", sig: "float32(x: int | float | bool | enum | string): float32", category: "Conversion", desc: "Convert to float32: the value is rounded to single precision (it is stored and printed as a 64-bit float)."),
  BuiltinDoc(name: "float64", sig: "float64(x: int | float | bool | enum | string): float", category: "Conversion", desc: "Convert to float64, which is the same type as float."),
  BuiltinDoc(name: "toBytes", sig: "toBytes(s: string): seq[byte]", category: "Binary", desc: "The bytes of a string as a seq[byte] (a string may hold any binary data). Inverse of fromBytes."),
  BuiltinDoc(name: "fromBytes", sig: "fromBytes(bs: seq[byte]): string", category: "Binary", desc: "The string made of the bytes of a seq[byte]. Inverse of toBytes; a literal seq such as `@[72, 105]` is accepted."),
  BuiltinDoc(name: "toHex", sig: "toHex(x: string | seq[byte] | int, len: int = 0): string", category: "Binary", desc: "Lower-case hex, two digits per byte, no prefix: `toHex(@[1, 255])` is `01ff`. For an int: the 64-bit two's complement pattern, the shortest even number of digits when `len` is 0 (`toHex(255)` is `ff`), else exactly `len` digits (0..64), cut or zero-padded on the left (`toHex(255, 4)` is `00ff`). A sized int (`byte`, `int16`, `uint32`, `uint64`, ...) without `len` uses the width of its type (2, 4, 8 or 16 digits): `toHex(int8(-1))` is `ff`, `toHex(uint16(5))` is `0005`."),
  BuiltinDoc(name: "fromHex", sig: "fromHex(s: string): seq[byte]", category: "Binary", desc: "Decode hex text into bytes. White space between digits is ignored; raises ValueError on an odd number of digits or a character that is not a hex digit."),
  BuiltinDoc(name: "base64Encode", sig: "base64Encode(x: string | seq[byte]): string", category: "Binary", desc: "Standard Base64 (RFC 4648, with = padding) of a string or of the bytes of a seq[byte]."),
  BuiltinDoc(name: "base64Decode", sig: "base64Decode(s: string): seq[byte]", category: "Binary", desc: "Decode Base64 text into bytes. White space is ignored and the = padding is optional; raises ValueError on a character outside the alphabet or an impossible length."),
  BuiltinDoc(name: "base64DecodeStr", sig: "base64DecodeStr(s: string): string", category: "Binary", desc: "Like base64Decode, but the result is a string."),
  BuiltinDoc(name: "bitnot", sig: "bitnot(x: int): int", category: "Binary", desc: "Bitwise complement (the same as `not x` on an int)."),
  BuiltinDoc(name: "bswap16", sig: "bswap16(x: int): int", category: "Binary", desc: "Swap the two bytes of the low 16 bits of x (the result is 0..65535)."),
  BuiltinDoc(name: "bswap32", sig: "bswap32(x: int): int", category: "Binary", desc: "Reverse the four bytes of the low 32 bits of x (the result is 0..4294967295)."),
  BuiltinDoc(name: "bswap64", sig: "bswap64(x: int): int", category: "Binary", desc: "Reverse the eight bytes of x (the result is the 64-bit pattern as an int)."),
  BuiltinDoc(name: "rotl32", sig: "rotl32(x: int, n: int): int", category: "Binary", desc: "Rotate the low 32 bits of x left by n bits (n modulo 32, a negative n rotates right); the result is 0..4294967295."),
  BuiltinDoc(name: "rotr32", sig: "rotr32(x: int, n: int): int", category: "Binary", desc: "Rotate the low 32 bits of x right by n bits (n modulo 32, a negative n rotates left); the result is 0..4294967295."),
  BuiltinDoc(name: "packU16LE", sig: "packU16LE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a unsigned 16-bit integer (2 bytes, little endian). Accepts 0..65535; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packU16BE", sig: "packU16BE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a unsigned 16-bit integer (2 bytes, big endian). Accepts 0..65535; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packU32LE", sig: "packU32LE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a unsigned 32-bit integer (4 bytes, little endian). Accepts 0..4294967295; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packU32BE", sig: "packU32BE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a unsigned 32-bit integer (4 bytes, big endian). Accepts 0..4294967295; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packU64LE", sig: "packU64LE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a unsigned 64-bit integer (8 bytes, little endian). Accepts any int (a negative U64 value is stored as its 64-bit pattern); raises RangeDefect otherwise."),
  BuiltinDoc(name: "packU64BE", sig: "packU64BE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a unsigned 64-bit integer (8 bytes, big endian). Accepts any int (a negative U64 value is stored as its 64-bit pattern); raises RangeDefect otherwise."),
  BuiltinDoc(name: "packI16LE", sig: "packI16LE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a signed 16-bit integer (2 bytes, little endian). Accepts -32768..32767; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packI16BE", sig: "packI16BE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a signed 16-bit integer (2 bytes, big endian). Accepts -32768..32767; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packI32LE", sig: "packI32LE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a signed 32-bit integer (4 bytes, little endian). Accepts -2147483648..2147483647; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packI32BE", sig: "packI32BE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a signed 32-bit integer (4 bytes, big endian). Accepts -2147483648..2147483647; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packI64LE", sig: "packI64LE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a signed 64-bit integer (8 bytes, little endian). Accepts any int; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packI64BE", sig: "packI64BE(v: int): seq[byte]", category: "Binary", desc: "Serialize v as a signed 64-bit integer (8 bytes, big endian). Accepts any int; raises RangeDefect otherwise."),
  BuiltinDoc(name: "packF32LE", sig: "packF32LE(v: float | int): seq[byte]", category: "Binary", desc: "Serialize v as an IEEE 754 float32 (4 bytes, little endian); v is rounded to single precision."),
  BuiltinDoc(name: "packF32BE", sig: "packF32BE(v: float | int): seq[byte]", category: "Binary", desc: "Serialize v as an IEEE 754 float32 (4 bytes, big endian); v is rounded to single precision."),
  BuiltinDoc(name: "packF64LE", sig: "packF64LE(v: float | int): seq[byte]", category: "Binary", desc: "Serialize v as an IEEE 754 float64 (8 bytes, little endian)."),
  BuiltinDoc(name: "packF64BE", sig: "packF64BE(v: float | int): seq[byte]", category: "Binary", desc: "Serialize v as an IEEE 754 float64 (8 bytes, big endian)."),
  BuiltinDoc(name: "unpackU16LE", sig: "unpackU16LE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a unsigned 16-bit integer (2 bytes, little endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackU16BE", sig: "unpackU16BE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a unsigned 16-bit integer (2 bytes, big endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackU32LE", sig: "unpackU32LE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a unsigned 32-bit integer (4 bytes, little endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackU32BE", sig: "unpackU32BE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a unsigned 32-bit integer (4 bytes, big endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackU64LE", sig: "unpackU64LE(buf: seq[byte] | string, offset: int = 0): uint64", category: "Binary", desc: "Read an unsigned 64-bit integer (8 bytes, little endian) at `offset` of a seq[byte] or a string; the result is a uint64 (printed and compared as unsigned above 2^63-1; `int(x)` gives the signed bit pattern). Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackU64BE", sig: "unpackU64BE(buf: seq[byte] | string, offset: int = 0): uint64", category: "Binary", desc: "Read an unsigned 64-bit integer (8 bytes, big endian) at `offset` of a seq[byte] or a string; the result is a uint64 (printed and compared as unsigned above 2^63-1; `int(x)` gives the signed bit pattern). Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackI16LE", sig: "unpackI16LE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a signed 16-bit integer (2 bytes, little endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackI16BE", sig: "unpackI16BE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a signed 16-bit integer (2 bytes, big endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackI32LE", sig: "unpackI32LE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a signed 32-bit integer (4 bytes, little endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackI32BE", sig: "unpackI32BE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a signed 32-bit integer (4 bytes, big endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackI64LE", sig: "unpackI64LE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a signed 64-bit integer (8 bytes, little endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackI64BE", sig: "unpackI64BE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a signed 64-bit integer (8 bytes, big endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackF32LE", sig: "unpackF32LE(buf: seq[byte] | string, offset: int = 0): float", category: "Binary", desc: "Read an IEEE 754 float32 (4 bytes, little endian) at `offset`; the result is a float. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackF32BE", sig: "unpackF32BE(buf: seq[byte] | string, offset: int = 0): float", category: "Binary", desc: "Read an IEEE 754 float32 (4 bytes, big endian) at `offset`; the result is a float. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackF64LE", sig: "unpackF64LE(buf: seq[byte] | string, offset: int = 0): float", category: "Binary", desc: "Read an IEEE 754 float64 (8 bytes, little endian) at `offset`; the result is a float. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "unpackF64BE", sig: "unpackF64BE(buf: seq[byte] | string, offset: int = 0): float", category: "Binary", desc: "Read an IEEE 754 float64 (8 bytes, big endian) at `offset`; the result is a float. Raises IndexDefect when the buffer is too short."),
  BuiltinDoc(name: "readBytes", sig: "readBytes(path: string, offset: int = 0, count: int = -1): seq[byte]", category: "File I/O", desc: "Read `count` bytes of a file from `offset` (a negative count reads to the end; a count past the end gives what is there). IndexDefect for an offset past the end."),
  BuiltinDoc(name: "writeBytes", sig: "writeBytes(path: string, data: seq[byte])", category: "File I/O", desc: "Write bytes to a file, overwriting existing content."),
  BuiltinDoc(name: "appendBytes", sig: "appendBytes(path: string, data: seq[byte])", category: "File I/O", desc: "Append bytes to the end of a file."),
  BuiltinDoc(name: "openStream", sig: "openStream(path: string, mode: string = \"rb\"): FileStream", category: "File I/O", desc: "Open a file for random-access I/O. Modes: r/rb, w/wb, a/ab, r+/rb+ (file must exist), w+/wb+. ValueError for an unknown mode, IOError when the file cannot be opened."),
  BuiltinDoc(name: "flush", sig: "flush(fs: FileStream)", category: "File I/O", desc: "Flush buffered writes of a FileStream to the file."),
  BuiltinDoc(name: "atEnd", sig: "atEnd(fs: FileStream): bool", category: "File I/O", desc: "True when the position of a FileStream is at (or past) the end of the file."),
  BuiltinDoc(name: "getPosition", sig: "getPosition(fs: FileStream): int", category: "File I/O", desc: "The current byte position of a FileStream."),
  BuiltinDoc(name: "setPosition", sig: "setPosition(fs: FileStream, pos: int)", category: "File I/O", desc: "Move a FileStream to byte `pos` from the start (IndexDefect when negative)."),
  BuiltinDoc(name: "seek", sig: "seek(fs: FileStream, pos: int)", category: "File I/O", desc: "Alias of setPosition."),
  BuiltinDoc(name: "streamSize", sig: "streamSize(fs: FileStream): int", category: "File I/O", desc: "The size in bytes of the file behind a FileStream."),
  BuiltinDoc(name: "readStreamBytes", sig: "readStreamBytes(fs: FileStream, count: int): seq[byte]", category: "File I/O", desc: "Read up to `count` bytes (fewer near the end of the file, none at the end)."),
  BuiltinDoc(name: "readStreamStr", sig: "readStreamStr(fs: FileStream, count: int): string", category: "File I/O", desc: "Read up to `count` bytes as a string."),
  BuiltinDoc(name: "readStreamLine", sig: "readStreamLine(fs: FileStream): string", category: "File I/O", desc: "Read one line without its line ending; IOError at the end of the file."),
  BuiltinDoc(name: "readStreamAllBytes", sig: "readStreamAllBytes(fs: FileStream): seq[byte]", category: "File I/O", desc: "Read every byte from the current position to the end of the file."),
  BuiltinDoc(name: "writeStreamBytes", sig: "writeStreamBytes(fs: FileStream, data: seq[byte])", category: "File I/O", desc: "Write bytes at the current position of a FileStream."),
  BuiltinDoc(name: "writeStreamStr", sig: "writeStreamStr(fs: FileStream, s: string)", category: "File I/O", desc: "Write a string at the current position of a FileStream."),
  BuiltinDoc(name: "bool", sig: "bool(x: bool | int | string): bool", category: "Conversion", desc: "Convert to bool (an int is true when non-zero, strings are parsed)."),
  BuiltinDoc(name: "parseInt", sig: "parseInt(s: string): int", category: "Conversion", desc: "Parse a string as int (raises ValueError when it is not a number)."),
  BuiltinDoc(name: "parseFloat", sig: "parseFloat(s: string): float", category: "Conversion", desc: "Parse a string as float (raises ValueError when it is not a number)."),
  BuiltinDoc(name: "parseBool", sig: "parseBool(s: string): bool", category: "Conversion", desc: "Parse \"true\"/\"false\"/\"yes\"/\"no\"/\"1\"/\"0\"... as bool (raises ValueError otherwise)."),
  BuiltinDoc(name: "chr", sig: "chr(code: int): string", category: "Conversion", desc: "The one-character string for a byte value 0..255; `code` may be a byte or any other integer type."),
  BuiltinDoc(name: "ord", sig: "ord(x: enum | int | bool | string): int", category: "Conversion", desc: "Ordinal value of an enum, bool or int; of a non-empty string the first byte (ASCII) or, for a non-ASCII first character, its Unicode code point."),
  BuiltinDoc(name: "toRunes", sig: "toRunes(s: string): seq[Rune]", category: "Unicode", desc: "Split `s` into its code points. A Rune is a string that holds exactly one code point (Nash has no char type)."),
  BuiltinDoc(name: "runes", sig: "runes(s: string): seq[Rune]", category: "Unicode", desc: "Same as toRunes; written `for r in s.runes:` (Nim's iterator, here an ordinary seq)."),
  BuiltinDoc(name: "runeLen", sig: "runeLen(s: string): int", category: "Unicode", desc: "Number of code points in `s` (len(s) is the number of bytes)."),
  BuiltinDoc(name: "runeAt", sig: "runeAt(s: string, i: int): Rune", category: "Unicode", desc: "The Rune that starts at BYTE index `i` of `s` (IndexDefect when `i` is out of range)."),
  BuiltinDoc(name: "runeAtPos", sig: "runeAtPos(s: string, pos: int): Rune", category: "Unicode", desc: "The Rune at code point position `pos` (IndexDefect when out of range)."),
  BuiltinDoc(name: "runeSubStr", sig: "runeSubStr(s: string, pos: int, len: int = 9223372036854775807): string", category: "Unicode", desc: "`len` code points of `s` starting at code point position `pos` (default: up to the end; a negative `pos` counts from the end)."),
  BuiltinDoc(name: "Rune", sig: "Rune(code: int): Rune", category: "Unicode", desc: "The Rune (a one-code-point string) for a Unicode code point 0..0x10FFFF; ord(r) gives the code point back."),
  BuiltinDoc(name: "isAlpha", sig: "isAlpha(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a letter (false for an empty string)."),
  BuiltinDoc(name: "isUpper", sig: "isUpper(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is an upper-case letter (false for an empty string)."),
  BuiltinDoc(name: "isLower", sig: "isLower(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a lower-case letter (false for an empty string)."),
  BuiltinDoc(name: "isTitle", sig: "isTitle(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a title-case letter (false for an empty string)."),
  BuiltinDoc(name: "isWhiteSpace", sig: "isWhiteSpace(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is Unicode white space (false for an empty string)."),
  BuiltinDoc(name: "isCombining", sig: "isCombining(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a combining mark, e.g. a Thai vowel or tone mark (false for an empty string)."),
  BuiltinDoc(name: "validateUtf8", sig: "validateUtf8(s: string): int", category: "Unicode", desc: "-1 when `s` is valid UTF-8, otherwise the byte position of the first invalid byte."),
  BuiltinDoc(name: "startsWith", sig: "startsWith(s: string, prefix: string | Regex): bool", category: "String", desc: "True when `s` begins with `prefix`."),
  BuiltinDoc(name: "endsWith", sig: "endsWith(s: string, suffix: string | Regex): bool", category: "String", desc: "True when `s` ends with `suffix`."),
  BuiltinDoc(name: "toLower", sig: "toLower(s: string): string", category: "String", desc: "Lower-case copy of `s` (Unicode aware; see toLowerAscii)."),
  BuiltinDoc(name: "toLowerAscii", sig: "toLowerAscii(s: string): string", category: "String", desc: "Lower-case copy of `s` (ASCII letters only)."),
  BuiltinDoc(name: "toUpper", sig: "toUpper(s: string): string", category: "String", desc: "Upper-case copy of `s` (Unicode aware; see toUpperAscii)."),
  BuiltinDoc(name: "toUpperAscii", sig: "toUpperAscii(s: string): string", category: "String", desc: "Upper-case copy of `s` (ASCII letters only)."),
  BuiltinDoc(name: "isEmptyOrWhitespace", sig: "isEmptyOrWhitespace(s: string): bool", category: "String", desc: "True when `s` is empty or contains only whitespace."),
  BuiltinDoc(name: "splitLines", sig: "splitLines(s: string): seq[string]", category: "String", desc: "Split `s` into lines."),
  BuiltinDoc(name: "splitWhitespace", sig: "splitWhitespace(s: string): seq[string]", category: "String", desc: "Split `s` at runs of whitespace."),
  BuiltinDoc(name: "repeat", sig: "repeat(s: string, n: int): string", category: "String", desc: "`s` repeated `n` times (empty when n <= 0)."),
  BuiltinDoc(name: "find", sig: "find(x: string | seq[T], item: string | Regex | T, start: int = 0): int", category: "String/Seq", desc: "Index of the first match, or -1. `start` is only allowed with a Regex."),
  BuiltinDoc(name: "contains", sig: "contains(x: string | seq[T], item: string | Regex | T): bool", category: "String/Seq", desc: "True when `item` occurs in `x`. A user-defined `contains` makes `item in x` work for your own types."),
  BuiltinDoc(name: "count", sig: "count(x: string | seq[T], item: string | Regex | T): int", category: "String/Seq", desc: "Number of occurrences of `item` in `x`."),
  BuiltinDoc(name: "concat", sig: "concat(a: seq[T], b: seq[T]): seq[T]", category: "Seq", desc: "A new seq with the elements of `a` followed by those of `b`."),
  BuiltinDoc(name: "reversed", sig: "reversed(xs: seq[T] | string): seq[T] | string", category: "Seq", desc: "A reversed copy of `xs`; a string is reversed by code points (not bytes)."),
  BuiltinDoc(name: "deduplicate", sig: "deduplicate(xs: seq[T]): seq[T]", category: "Seq", desc: "A copy of `xs` without repeated elements."),
  BuiltinDoc(name: "sort", sig: "sort(s: var seq[T] | var HashSet[T], cmp: proc(a: T, b: T): int)", category: "Seq", desc: "Sort a seq or a set in place, ascending and stable. Without `cmp`, T must be int, float, string, bool, enum or a tuple of those (strings compare by bytes, tuples field by field); with `cmp` (negative, 0 or positive) any T works. A sorted set keeps that order as its insertion order. Descending: xs.sort((a, b) => b - a), or sorted(xs).reversed. If `cmp` raises, `s` is unchanged."),
  BuiltinDoc(name: "sorted", sig: "sorted(xs: seq[T] | HashSet[T], cmp: proc(a: T, b: T): int): seq[T]", category: "Seq", desc: "A new sorted seq (also from a set); `xs` is not changed. Same order rules as `sort`."),
  BuiltinDoc(name: "delete", sig: "delete(s: var seq[T], i: int)", category: "Seq", desc: "Remove the element at index `i` (raises IndexDefect when out of range)."),
  BuiltinDoc(name: "insert", sig: "insert(s: var seq[T] | var string, item: T | string, i: int = 0)", category: "String/Seq", desc: "Insert `item` before index `i` of a mutable seq, or of a string variable (then `item` is a string); default 0, `i == len(s)` appends, IndexDefect when out of range."),
  BuiltinDoc(name: "any", sig: "any(xs: seq[T], pred: proc(x: T): bool): bool", category: "Seq/Functional", desc: "True when `pred` holds for at least one element."),
  BuiltinDoc(name: "all", sig: "all(xs: seq[T], pred: proc(x: T): bool): bool", category: "Seq/Functional", desc: "True when `pred` holds for every element."),
  BuiltinDoc(name: "getOrDefault", sig: "getOrDefault(t: Table[K,V], key: K, default: V): V", category: "Table/JSON", desc: "The value for `key`, or `default` when the key is missing."),
  BuiltinDoc(name: "del", sig: "del(t: var Table[K,V] | JsonNode, key: K | string)", category: "Table/JSON", desc: "Remove `key` from a Table or a JSON object."),
  BuiltinDoc(name: "clear", sig: "clear(t: var Table[K,V])", category: "Table/JSON", desc: "Remove every entry of a Table."),
  BuiltinDoc(name: "initHashSet", sig: "initHashSet(): HashSet[T]", category: "Set", desc: "Always call it WITH the element type in brackets: initHashSet[int]() (a bare initHashSet() is an error). set[T] and OrderedSet[T] are the same type; elements keep insertion order."),
  BuiltinDoc(name: "initOrderedSet", sig: "initOrderedSet(): HashSet[T]", category: "Set", desc: "Same as initHashSet, with the element type in brackets: initOrderedSet[string]()."),
  BuiltinDoc(name: "toHashSet", sig: "toHashSet(xs: seq[T]): HashSet[T]", category: "Set", desc: "A set with the distinct elements of `xs`. T: int, string, bool, enum, float or tuple. A literal {1, 2, 3} also makes a set."),
  BuiltinDoc(name: "toOrderedSet", sig: "toOrderedSet(xs: seq[T]): HashSet[T]", category: "Set", desc: "Same as toHashSet."),
  BuiltinDoc(name: "incl", sig: "incl(s: var HashSet[T], x: T)", category: "Set", desc: "Add `x` to the set."),
  BuiltinDoc(name: "excl", sig: "excl(s: var HashSet[T], x: T)", category: "Set", desc: "Remove `x` from the set (no error when it is missing)."),
  BuiltinDoc(name: "containsOrIncl", sig: "containsOrIncl(s: var HashSet[T], x: T): bool", category: "Set", desc: "Add `x`; returns true when it was already in the set."),
  BuiltinDoc(name: "missingOrExcl", sig: "missingOrExcl(s: var HashSet[T], x: T): bool", category: "Set", desc: "Remove `x`; returns true when it was NOT in the set."),
  BuiltinDoc(name: "card", sig: "card(s: HashSet[T]): int", category: "Set", desc: "Number of elements (same as len)."),
  BuiltinDoc(name: "toSeq", sig: "toSeq(s: HashSet[T]): seq[T]", category: "Set", desc: "The elements as a new seq (a copy: changing it does not change the set). Also accepts a seq. add, pop, map, filter, any, all and foldl work on sets too: add = incl, pop removes the newest element, map/filter return a new set."),
  BuiltinDoc(name: "union", sig: "union(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements of `a` or `b` (operator: a + b)."),
  BuiltinDoc(name: "intersection", sig: "intersection(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements in both `a` and `b` (operator: a * b)."),
  BuiltinDoc(name: "difference", sig: "difference(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements of `a` that are not in `b` (operator: a - b)."),
  BuiltinDoc(name: "symmetricDifference", sig: "symmetricDifference(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements in exactly one of `a` and `b`."),
  BuiltinDoc(name: "disjoint", sig: "disjoint(a: HashSet[T], b: HashSet[T]): bool", category: "Set", desc: "True when `a` and `b` share no element."),
  BuiltinDoc(name: "isSubset", sig: "isSubset(a: HashSet[T], b: HashSet[T]): bool", category: "Set", desc: "True when every element of `a` is in `b` (operator: a <= b; a >= b swaps the arguments)."),
  BuiltinDoc(name: "isStrictSubset", sig: "isStrictSubset(a: HashSet[T], b: HashSet[T]): bool", category: "Set", desc: "Subset that is not equal to `b` (operator: a < b; a > b swaps the arguments)."),
  BuiltinDoc(name: "getStr", sig: "getStr(n: JsonNode, default: string = \"\"): string", category: "JSON", desc: "The string value of a JSON node, or `default`."),
  BuiltinDoc(name: "getInt", sig: "getInt(n: JsonNode, default: int = 0): int", category: "JSON", desc: "The int value of a JSON node, or `default`."),
  BuiltinDoc(name: "getFloat", sig: "getFloat(n: JsonNode, default: float = 0.0): float", category: "JSON", desc: "The float value of a JSON node, or `default`."),
  BuiltinDoc(name: "getBool", sig: "getBool(n: JsonNode, default: bool = false): bool", category: "JSON", desc: "The bool value of a JSON node, or `default`."),
  BuiltinDoc(name: "toJsonNode", sig: "toJsonNode(x: any): JsonNode", category: "JSON", desc: "Convert any Nash value to a JsonNode."),
  BuiltinDoc(name: "now", sig: "now(): DateTime", category: "Date/Time", desc: "The current time in the machine's local time zone (DST aware)."),
  BuiltinDoc(name: "utcNow", sig: "utcNow(): DateTime", category: "Date/Time", desc: "The current time in UTC."),
  BuiltinDoc(name: "epochTime", sig: "epochTime(): float", category: "Date/Time", desc: "Seconds since 1970-01-01 UTC as a float (sub-second resolution)."),
  BuiltinDoc(name: "utc", sig: "utc(): Timezone", category: "Date/Time", desc: "The UTC time zone."),
  BuiltinDoc(name: "local", sig: "local(): Timezone", category: "Date/Time", desc: "The local time zone of this machine; its offset follows DST."),
  BuiltinDoc(name: "fixedZone", sig: "fixedZone(seconds: int): Timezone", category: "Date/Time", desc: "A zone with a fixed offset of `seconds` EAST of UTC (+07:00 is 25200). |seconds| must be below 86400."),
  BuiltinDoc(name: "initDateTime", sig: "initDateTime(monthday: int, month: Month, year: int, hour: int = 0, minute: int = 0, second: int = 0, nanosecond: int = 0, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "A DateTime from wall-clock fields in `zone` (ValueError for an impossible date or time). Fields: year month monthday hour minute second nanosecond weekday yearday isDst utcOffset (seconds WEST, as in Nim) zone. Month is mJan..mDec."),
  BuiltinDoc(name: "initDuration", sig: "initDuration(nanoseconds: int = 0, microseconds: int = 0, milliseconds: int = 0, seconds: int = 0, minutes: int = 0, hours: int = 0, days: int = 0, weeks: int = 0): Duration", category: "Date/Time", desc: "An exact length of time. Operators: d + d, d - d, -d, d * n, n * d, < <= == > >= !=; dt + d, dt - d; dt - dt is a Duration."),
  BuiltinDoc(name: "initTimeInterval", sig: "initTimeInterval(nanoseconds: int = 0, microseconds: int = 0, milliseconds: int = 0, seconds: int = 0, minutes: int = 0, hours: int = 0, days: int = 0, weeks: int = 0, months: int = 0, years: int = 0): TimeInterval", category: "Date/Time", desc: "A calendar interval: dt + initTimeInterval(months = 1) clamps the day to the month (Jan 31 + 1 month = Feb 28/29), days and weeks keep the wall-clock time. Operators: ti + ti, ti - ti, -ti, dt + ti, dt - ti."),
  BuiltinDoc(name: "fromUnix", sig: "fromUnix(secs: int, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "The DateTime for `secs` seconds since 1970-01-01 UTC shown in `zone`."),
  BuiltinDoc(name: "toUnix", sig: "toUnix(dt: DateTime): int", category: "Date/Time", desc: "Whole seconds since 1970-01-01 UTC of the instant `dt` denotes."),
  BuiltinDoc(name: "inZone", sig: "inZone(dt: DateTime, zone: Timezone): DateTime", category: "Date/Time", desc: "The same instant shown in another zone."),
  BuiltinDoc(name: "toUtc", sig: "toUtc(dt: DateTime): DateTime", category: "Date/Time", desc: "The same instant in UTC."),
  BuiltinDoc(name: "toLocal", sig: "toLocal(dt: DateTime): DateTime", category: "Date/Time", desc: "The same instant in the machine's local zone."),
  BuiltinDoc(name: "isLeapYear", sig: "isLeapYear(year: int): bool", category: "Date/Time", desc: "True for a leap year of the proleptic Gregorian calendar."),
  BuiltinDoc(name: "getDaysInMonth", sig: "getDaysInMonth(month: Month, year: int): int", category: "Date/Time", desc: "Number of days of a month."),
  BuiltinDoc(name: "getDaysInYear", sig: "getDaysInYear(year: int): int", category: "Date/Time", desc: "365 or 366."),
  BuiltinDoc(name: "getDayOfWeek", sig: "getDayOfWeek(monthday: int, month: Month, year: int): WeekDay", category: "Date/Time", desc: "The weekday of a date (dMon..dSun); ValueError for an impossible date."),
  BuiltinDoc(name: "getDayOfYear", sig: "getDayOfYear(monthday: int, month: Month, year: int): int", category: "Date/Time", desc: "1-based day of the year of a date."),
  BuiltinDoc(name: "isoWeek", sig: "isoWeek(dt: DateTime): tuple[year: int, week: int]", category: "Date/Time", desc: "ISO 8601 week-based year and week number (weeks start on Monday)."),
  BuiltinDoc(name: "monthNumber", sig: "monthNumber(month: Month): int", category: "Date/Time", desc: "1 for mJan ... 12 for mDec (ord(month) is 0-based)."),
  BuiltinDoc(name: "toMonth", sig: "toMonth(n: int): Month", category: "Date/Time", desc: "The Month for 1..12 (ValueError otherwise)."),
  BuiltinDoc(name: "isNegative", sig: "isNegative(d: Duration): bool", category: "Date/Time", desc: "True when the duration is below zero."),
  BuiltinDoc(name: "inWeeks", sig: "inWeeks(d: Duration): int", category: "Date/Time", desc: "Whole weeks (all in* procs truncate towards zero)."),
  BuiltinDoc(name: "inDays", sig: "inDays(d: Duration): int", category: "Date/Time", desc: "Whole days."),
  BuiltinDoc(name: "inHours", sig: "inHours(d: Duration): int", category: "Date/Time", desc: "Whole hours."),
  BuiltinDoc(name: "inMinutes", sig: "inMinutes(d: Duration): int", category: "Date/Time", desc: "Whole minutes."),
  BuiltinDoc(name: "inSeconds", sig: "inSeconds(d: Duration): int", category: "Date/Time", desc: "Whole seconds."),
  BuiltinDoc(name: "inMilliseconds", sig: "inMilliseconds(d: Duration): int", category: "Date/Time", desc: "Whole milliseconds."),
  BuiltinDoc(name: "inMicroseconds", sig: "inMicroseconds(d: Duration): int", category: "Date/Time", desc: "Whole microseconds."),
  BuiltinDoc(name: "inNanoseconds", sig: "inNanoseconds(d: Duration): int", category: "Date/Time", desc: "Nanoseconds (an int holds about 292 years)."),
  BuiltinDoc(name: "format", sig: "format(dt: DateTime, pattern: string): string", category: "Date/Time", desc: "Format with tokens yyyy yy y MMMM MMM MM M dddd ddd dd d HH H hh h mm m ss s tt t f..fffffffff zzz zz z; quote literal text with 'single quotes' ('' is a quote)."),
  BuiltinDoc(name: "parse", sig: "parse(s: string, pattern: string, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "Parse text with the same tokens as format; a zzz in the text overrides `zone`. Raises ValueError on mismatch or an impossible date."),
  BuiltinDoc(name: "parseIso", sig: "parseIso(s: string, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "Parse ISO 8601: 2024-03-05, 2024-03-05T14:30[:15[.fff]][Z|+07:00|+0700]; a space may replace the T."),
  BuiltinDoc(name: "abs", sig: "abs(x: int | float): int | float", category: "Numbers", desc: "Absolute value of an int or a float (no import). abs(low(int)) is not defined."),
  BuiltinDoc(name: "min", sig: "min(a: int | float | seq[T], b: int | float): int | float", category: "Numbers", desc: "Smaller of two ints or two floats (an int literal converts to float), or min(xs) of a seq[int] / seq[float] (empty: ValueError). NaN if a value is NaN. No import."),
  BuiltinDoc(name: "max", sig: "max(a: int | float | seq[T], b: int | float): int | float", category: "Numbers", desc: "Larger of two ints or two floats (an int literal converts to float), or max(xs) of a seq[int] / seq[float] (empty: ValueError). NaN if a value is NaN. No import."),
  BuiltinDoc(name: "sum", sig: "sum(xs: seq[int] | seq[float]): int | float", category: "Numbers", desc: "Sum from left to right (no import); 0 or 0.0 for an empty seq. An int sum wraps like +."),
  BuiltinDoc(name: "sin", sig: "sin(x: float): float", category: "Math", desc: "Sine of x (radians)."),
  BuiltinDoc(name: "cos", sig: "cos(x: float): float", category: "Math", desc: "Cosine of x (radians)."),
  BuiltinDoc(name: "tan", sig: "tan(x: float): float", category: "Math", desc: "Tangent of x (radians)."),
  BuiltinDoc(name: "arcsin", sig: "arcsin(x: float): float", category: "Math", desc: "Inverse sine in radians; NaN outside [-1, 1]."),
  BuiltinDoc(name: "arccos", sig: "arccos(x: float): float", category: "Math", desc: "Inverse cosine in radians; NaN outside [-1, 1]."),
  BuiltinDoc(name: "arctan", sig: "arctan(x: float): float", category: "Math", desc: "Inverse tangent in radians."),
  BuiltinDoc(name: "arctan2", sig: "arctan2(y: float, x: float): float", category: "Math", desc: "Angle of the point (x, y) in radians, in [-PI, PI]; uses the signs of both arguments."),
  BuiltinDoc(name: "sinh", sig: "sinh(x: float): float", category: "Math", desc: "Hyperbolic sine."),
  BuiltinDoc(name: "cosh", sig: "cosh(x: float): float", category: "Math", desc: "Hyperbolic cosine."),
  BuiltinDoc(name: "tanh", sig: "tanh(x: float): float", category: "Math", desc: "Hyperbolic tangent."),
  BuiltinDoc(name: "arcsinh", sig: "arcsinh(x: float): float", category: "Math", desc: "Inverse hyperbolic sine."),
  BuiltinDoc(name: "arccosh", sig: "arccosh(x: float): float", category: "Math", desc: "Inverse hyperbolic cosine; NaN below 1."),
  BuiltinDoc(name: "arctanh", sig: "arctanh(x: float): float", category: "Math", desc: "Inverse hyperbolic tangent; NaN outside [-1, 1]."),
  BuiltinDoc(name: "exp", sig: "exp(x: float): float", category: "Math", desc: "e raised to x."),
  BuiltinDoc(name: "ln", sig: "ln(x: float): float", category: "Math", desc: "Natural logarithm; -Inf for 0.0, NaN for a negative x."),
  BuiltinDoc(name: "log", sig: "log(x: float, base: float): float", category: "Math", desc: "Logarithm of x to the given base, computed as ln(x) / ln(base)."),
  BuiltinDoc(name: "log2", sig: "log2(x: float): float", category: "Math", desc: "Base-2 logarithm."),
  BuiltinDoc(name: "log10", sig: "log10(x: float): float", category: "Math", desc: "Base-10 logarithm."),
  BuiltinDoc(name: "pow", sig: "pow(x: float, y: float): float", category: "Math", desc: "x raised to y (IEEE: pow(0.0, -1.0) is Inf, no error)."),
  BuiltinDoc(name: "sqrt", sig: "sqrt(x: float): float", category: "Math", desc: "Square root; NaN for a negative x, no error."),
  BuiltinDoc(name: "cbrt", sig: "cbrt(x: float): float", category: "Math", desc: "Cube root (also of a negative x)."),
  BuiltinDoc(name: "hypot", sig: "hypot(x: float, y: float): float", category: "Math", desc: "sqrt(x*x + y*y) without intermediate overflow."),
  BuiltinDoc(name: "floor", sig: "floor(x: float): float", category: "Math", desc: "Largest whole number <= x, as a float."),
  BuiltinDoc(name: "ceil", sig: "ceil(x: float): float", category: "Math", desc: "Smallest whole number >= x, as a float."),
  BuiltinDoc(name: "round", sig: "round(x: float, places: int = 0): float", category: "Math", desc: "Round to places decimals (negative: tens, hundreds); halves go away from zero. Binary floats apply: round(2.675, 2) is 2.68 but formatFloat gives 2.67."),
  BuiltinDoc(name: "randomize", sig: "randomize(seed: int)", category: "Random", desc: "Seed the generator: the same seed gives the same sequence on every machine. randomize() seeds from the clock, which also happens by itself on first use."),
  BuiltinDoc(name: "rand", sig: "rand(max: int | float): int | float", category: "Random", desc: "int: 0 .. max inclusive; float: 0.0 up to but not max. rand(a, b) is an int in a .. b inclusive. Not cryptographic; not the sequence of Nim std/random."),
  BuiltinDoc(name: "sample", sig: "sample(xs: seq[T]): T", category: "Random", desc: "One element of xs, chosen uniformly; an empty seq raises IndexDefect."),
  BuiltinDoc(name: "shuffle", sig: "shuffle(xs: var seq[T])", category: "Random", desc: "Shuffle xs in place (Fisher-Yates)."),
  BuiltinDoc(name: "gauss", sig: "gauss(mu: float = 0.0, sigma: float = 1.0): float", category: "Random", desc: "Normally distributed float with mean mu and standard deviation sigma (Marsaglia polar method). sigma must be finite and >= 0, else RangeDefect. A seed gives the same sequence, but ln comes from libm, so the last digits can differ between machines."),
  BuiltinDoc(name: "formatFloat", sig: "formatFloat(x: float, mode: FloatFormatMode = ffDefault, precision: int = 16): string", category: "Numbers", desc: "Float as text (no import): ffDefault, ffDecimal or ffScientific; precision -1..32, else RangeDefect."),
  BuiltinDoc(name: "trunc", sig: "trunc(x: float): float", category: "Math", desc: "x without its fractional part (toward zero), as a float."),
  BuiltinDoc(name: "isNaN", sig: "isNaN(x: float): bool", category: "Math", desc: "True when x is NaN."),
  BuiltinDoc(name: "isInf", sig: "isInf(x: float): bool", category: "Math", desc: "True when x is Inf or NegInf."),
  BuiltinDoc(name: "degToRad", sig: "degToRad(x: float): float", category: "Math", desc: "Degrees to radians."),
  BuiltinDoc(name: "radToDeg", sig: "radToDeg(x: float): float", category: "Math", desc: "Radians to degrees."),
  BuiltinDoc(name: "floorDiv", sig: "floorDiv(a: int, b: int): int", category: "Math", desc: "Quotient rounded down: floorDiv(-7, 2) is -4. A zero divisor raises DivByZeroDefect."),
  BuiltinDoc(name: "floorMod", sig: "floorMod(a: int, b: int): int", category: "Math", desc: "Remainder of floorDiv, with the sign of the divisor: floorMod(-7, 2) is 1."),
  BuiltinDoc(name: "euclDiv", sig: "euclDiv(a: int, b: int): int", category: "Math", desc: "Euclidean quotient: a == b * euclDiv(a, b) + euclMod(a, b)."),
  BuiltinDoc(name: "euclMod", sig: "euclMod(a: int, b: int): int", category: "Math", desc: "Euclidean remainder, never negative: euclMod(-7, -2) is 1."),
  BuiltinDoc(name: "divmod", sig: "divmod(a: int, b: int): (int, int)", category: "Math", desc: "(a div b, a mod b): truncates toward zero like the operators, unlike Python: divmod(-7, 2) is (-3, -1)."),
  BuiltinDoc(name: "gcd", sig: "gcd(a: int, b: int): int", category: "Math", desc: "Greatest common divisor, never negative; gcd(0, 0) is 0. RangeDefect when it does not fit int."),
  BuiltinDoc(name: "lcm", sig: "lcm(a: int, b: int): int", category: "Math", desc: "Least common multiple, never negative; 0 when an argument is 0. RangeDefect when it does not fit int."),
  BuiltinDoc(name: "sgn", sig: "sgn(x: int | float): int", category: "Math", desc: "-1, 0 or 1 by the sign of x (0 for NaN)."),
  BuiltinDoc(name: "clamp", sig: "clamp(x: int | float, a: int | float, b: int | float): int | float", category: "Math", desc: "x limited to a .. b (three ints or three floats). RangeDefect when a > b."),
  BuiltinDoc(name: "isqrt", sig: "isqrt(n: int): int", category: "Math", desc: "Integer square root, rounded down. RangeDefect for a negative n."),
  BuiltinDoc(name: "prod", sig: "prod(xs: seq[int] | seq[float]): int | float", category: "Stats", desc: "Product of the elements; 1 or 1.0 for an empty seq. An int product wraps like *."),
  BuiltinDoc(name: "mean", sig: "mean(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Arithmetic mean. ValueError for an empty seq."),
  BuiltinDoc(name: "median", sig: "median(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Middle value of a sorted copy (xs is not changed); the average of the two middle values for an even length. NaN if an element is NaN. ValueError for an empty seq."),
  BuiltinDoc(name: "variance", sig: "variance(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Population variance (divides by n). ValueError for an empty seq."),
  BuiltinDoc(name: "varianceS", sig: "varianceS(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Sample variance (divides by n - 1). ValueError for fewer than two elements."),
  BuiltinDoc(name: "stddev", sig: "stddev(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Population standard deviation. ValueError for an empty seq."),
  BuiltinDoc(name: "stddevS", sig: "stddevS(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Sample standard deviation. ValueError for fewer than two elements."),
  BuiltinDoc(name: "dot", sig: "dot(a: seq[int] | seq[float], b: seq[int] | seq[float]): int | float", category: "Stats", desc: "Sum of a[i] * b[i]; both seqs have the same element type. ValueError when the lengths differ."),
  BuiltinDoc(name: "cumsum", sig: "cumsum(xs: seq[int] | seq[float]): seq[int] | seq[float]", category: "Stats", desc: "Running sums as a new seq of the same element type."),
  BuiltinDoc(name: "linspace", sig: "linspace(a: float, b: float, n: int, endpoint: bool = true): seq[float]", category: "Stats", desc: "n evenly spaced values from a to b; with endpoint the last one is exactly b, without it b is left out. n = 1 gives @[a]; a negative n is a ValueError."),
  BuiltinDoc(name: "argmin", sig: "argmin(xs: seq[int] | seq[float]): int", category: "Stats", desc: "Index of the first smallest element (of the first NaN if there is one). ValueError for an empty seq."),
  BuiltinDoc(name: "argmax", sig: "argmax(xs: seq[int] | seq[float]): int", category: "Stats", desc: "Index of the first largest element (of the first NaN if there is one). ValueError for an empty seq.")
]

# CONTRACT(16->17,19,22): the REPL reads builtin names/parameters from here instead of keeping its own lists.
proc nashBuiltinNames(): seq[string] =
  for d in BuiltinDocs:
    if d.name notin result: result.add(d.name)

# Parameter names of a builtin read from its signature text:
#   "countup(a: int, b: int, step: int = 1)" -> @["a", "b", "step"]
proc nashBuiltinParams(name: string): seq[string] =
  for d in BuiltinDocs:
    if d.name != name: continue
    let open = d.sig.find('(')
    if open < 0: return
    var depth = 0
    var inStr = false
    var cur = ""
    var i = open + 1
    while i < d.sig.len:
      let c = d.sig[i]
      if inStr:
        cur.add(c)
        if c == '"': inStr = false
      elif c == '"':
        cur.add(c)
        inStr = true
      elif c in {'(', '[', '{'}:
        inc depth
        cur.add(c)
      elif c in {')', ']', '}'}:
        if depth == 0: break
        dec depth
        cur.add(c)
      elif c == ',' and depth == 0:
        let nm = cur.strip().split({':', '=', ' '})[0]
        if nm.len > 0: result.add(nm)
        cur = ""
      else:
        cur.add(c)
      inc i
    let lastNm = cur.strip().split({':', '=', ' '})[0]
    if lastNm.len > 0: result.add(lastNm)
    return

# One parameter declaration of a sig text: "step: int = 1" -> name "step", default "1"; "sep: string | Regex = \"\"" -> default "\"\"".
proc parseBuiltinParamDecl(part: string): BuiltinParamInfo =
  var depth = 0
  var inStr = false
  var eq = -1
  for i in 0 ..< part.len:
    let c = part[i]
    if inStr:
      if c == '"': inStr = false
    elif c == '"': inStr = true
    elif c in {'(', '[', '{'}: inc depth
    elif c in {')', ']', '}'}: dec depth
    elif c == '=' and depth == 0:
      eq = i
      break
  let head = (if eq >= 0: part[0 ..< eq] else: part).strip()
  result.name = head.split({':', ' '})[0]
  if eq >= 0:
    result.hasDefault = true
    result.defaultText = part[eq + 1 .. ^1].strip()

# CONTRACT(16->10): named arguments of builtins use these names/defaults; a `sig` must list its parameters as
# `name: type` or `name: type = default` with a default that parses as a Nash expression.
proc nashBuiltinParamInfo(name: string): seq[BuiltinParamInfo] =
  for d in BuiltinDocs:
    if d.name != name: continue
    let lp = d.sig.find('(')
    if lp < 0: return
    var depth = 0
    var inStr = false
    var cur = ""
    var i = lp + 1
    while i < d.sig.len:
      let c = d.sig[i]
      if inStr:
        cur.add(c)
        if c == '"': inStr = false
      elif c == '"':
        cur.add(c)
        inStr = true
      elif c in {'(', '[', '{'}:
        inc depth
        cur.add(c)
      elif c in {')', ']', '}'}:
        if depth == 0: break
        dec depth
        cur.add(c)
      elif c == ',' and depth == 0:
        if cur.strip().len > 0: result.add(parseBuiltinParamDecl(cur.strip()))
        cur = ""
      else:
        cur.add(c)
      inc i
    if cur.strip().len > 0: result.add(parseBuiltinParamDecl(cur.strip()))
    return

proc reportError(ex: ref Exception) =
  let useColor = stderr.isatty()
  let msg = if ex of NashCompileError or ex of NashRuntimeError: ex.msg
            elif ex of NashThrown:
              "Error: unhandled exception: " & ex.msg & " [" & excTypeNameOf(NashThrown(ex).val) & "]"
            else: "[" & $ex.name & "] " & ex.msg
  if useColor:
    stderr.writeLine(CBold & CRed & msg & CReset)
  else:
    stderr.writeLine(msg)

proc execTop(vm: VM, stmts: seq[Stmt]) =
  for st in stmts:
    let sig = vm.execStmt(0, nil, st)
    if sig.kind != sigNone: break

proc runInto(tc: TypeChecker, vm: VM, src, path: string) =
  let savedFile = tc.curFile
  tc.curFile = path
  try:
    let stmts = parseProgram(src, path)
    for st in stmts: tc.checkStmt(st)
    vm.syncWithTypeChecker(tc)
    vm.execTop(stmts)
  finally:
    tc.curFile = savedFile

proc runScript(src, path: string, scriptArgs: seq[string]): int =
  let absPath = if path.len > 0: absolutePath(path) else: ""
  let baseDir = if absPath.len > 0: parentDir(realFileOf(absPath)) else: getCurrentDir()
  let tc = newTypeChecker(baseDir)
  if absPath.len > 0:
    tc.loadedModules[absPath] = true
    tc.loadingStack.add(absPath)
  tc.registerMainModule(absPath)
  let vm = newVM(tc, scriptArgs)
  try:
    runInto(tc, vm, src, absPath)
    return 0
  except NashCompileError as ex:
    reportError(ex)
    return 2
  except NashRuntimeError as ex:
    reportError(ex)
    return 1
  except CatchableError as ex:
    reportError(ex)
    return 1

proc checkScript(src, path: string): int =
  let absPath = if path.len > 0: absolutePath(path) else: ""
  let baseDir = if absPath.len > 0: parentDir(realFileOf(absPath)) else: getCurrentDir()
  let tc = newTypeChecker(baseDir)
  if absPath.len > 0:
    tc.loadedModules[absPath] = true
    tc.loadingStack.add(absPath)
  tc.registerMainModule(absPath)
  tc.curFile = absPath
  try:
    let stmts = parseProgram(src, absPath)
    for st in stmts: tc.checkStmt(st)
    echo "Type check passed."
    return 0
  except CatchableError as ex:
    reportError(ex)
    return 2

