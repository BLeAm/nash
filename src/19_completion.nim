# ==============================================================================
# 8d. Context-Aware Autocompletion & Ghost Autosuggestions
# ==============================================================================
const
  StrMethods = ["len", "strip", "toLower", "toLowerAscii", "toUpper", "toUpperAscii",
                "isEmptyOrWhitespace", "splitLines", "splitWhitespace", "split", "join",
                "replace", "startsWith", "endsWith", "find", "repeat", "contains", "count",
                "match", "search", "findAll", "findBounds", "escapeRe", "parseInt", "parseFloat",
                "parseBool", "parseJson", "fromJson", "reversed", "toRunes", "runes", "runeLen", "runeAt",
                "runeAtPos", "runeSubStr", "isAlpha", "isUpper", "isLower", "isTitle", "isWhiteSpace",
                "isCombining", "validateUtf8", "insert", "globMatch"]
  SeqMethods = ["len", "add", "pop", "delete", "insert", "deduplicate", "reversed", "sort", "sorted", "concat", "zip",
                "map", "filter", "any", "all", "foldl", "find", "contains", "toHashSet","count", "join"]
  TabMethods = ["len", "hasKey", "getOrDefault", "del", "clear", "keys", "values", "toJson", "toJsonPretty"]
  SetMethods = ["len", "card", "incl", "excl", "contains", "containsOrIncl", "missingOrExcl", "union",
                "intersection", "difference", "symmetricDifference", "disjoint", "isSubset", "isStrictSubset",
                "items", "toSeq", "sort", "sorted", "add", "pop", "del", "map", "filter", "any", "all", "foldl", "clear", "toJson",
                "toJsonPretty"]
  JsonMethods = ["len", "hasKey", "del", "keys", "getStr", "getInt", "getFloat", "getBool", "add", "toJson", "toJsonPretty"]
  ProcHandleMethods = ["running", "wait", "exitCode", "pid", "readStdout", "readStderr",
                       "readStdoutAll", "readStderrAll", "writeStdin", "closeStdin", "kill", "terminate", "close"]
  HtmlMethods = ["tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml",
                 "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText",
                 "select", "selectFirst", "matches", "closest",
                 "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent",
                 "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove",
                 "append", "prepend", "before", "after", "replaceWith", "cloneNode", "prettyHtml", "fromHtmlTable", "htmlToJson"]
  # offered after a `seq[HtmlNode]` receiver, in addition to SeqMethods
  HtmlSeqMethods = ["select", "selectFirst", "texts", "attrValues", "filterSel", "notSel",
                    "siblings", "parents", "nextAll", "prevAll", "descendants",
                    "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove", "htmlToJson"]

# Binary helpers (03e, section 21). The 16 unpack* read from a string or a seq[byte]; the others are offered after one of the two.
# NOTE(design): extraMethodsForType skips string receivers (it would flood `s.<Tab>`), so the string names are listed here.
const
  BinUnpackMethods = ["unpackU16LE", "unpackU16BE", "unpackI16LE", "unpackI16BE", "unpackU32LE", "unpackU32BE",
                      "unpackI32LE", "unpackI32BE", "unpackU64LE", "unpackU64BE", "unpackI64LE", "unpackI64BE",
                      "unpackF32LE", "unpackF32BE", "unpackF64LE", "unpackF64BE"]
  BinStrMethods = ["toBytes", "toHex", "fromHex", "base64Encode", "base64Decode", "base64DecodeStr"]
  BinSeqMethods = ["fromBytes", "toHex", "base64Encode"]
  # CONTRACT(19->16): every BuiltinDocs row whose first parameter is a FileStream is listed here (tools/check_sync.py, check 8).
  FileStreamMethods = ["close", "flush", "atEnd", "getPosition", "setPosition", "seek", "streamSize",
                       "readStreamBytes", "readStreamStr", "readStreamLine", "readStreamAllBytes",
                       "writeStreamBytes", "writeStreamStr"]

# `byte` = `uint8`: an unsigned integer type of 8 bits (04, NType.intBits / isUnsigned).
proc isByteType(t: NType): bool =
  not t.isNil and t.kind == tkInt and t.isUnsigned and t.intBits == 8

proc methodsForType(t: NType): seq[string] =
  if t.isNil: return @[]
  case t.kind
  of tkStr:
    result = @StrMethods
    for m in BinStrMethods: result.add(m)
    for m in BinUnpackMethods: result.add(m)
  of tkSeq:
    result = @SeqMethods
    if isByteType(t.seqElem):
      for m in BinSeqMethods: result.add(m)
      for m in BinUnpackMethods: result.add(m)
    if not t.seqElem.isNil and t.seqElem.kind == tkStr: result.add("globFilter")
    if not t.seqElem.isNil and t.seqElem.kind == tkHtml:
      for m in HtmlSeqMethods: result.add(m)
  of tkTable: result = (if t.tabIsSet: @SetMethods else: @TabMethods)
  of tkJson: result = @JsonMethods
  of tkProcess: result = @ProcHandleMethods
  of tkHtml: result = @HtmlMethods
  of tkTuple:
    result.add("len")
    for f in t.tupFields:
      if f.name.len > 0: result.add(f.name)
  of tkObject:
    for f in t.objFields: result.add(f.name)
    if isFileStreamType(t):
      for m in FileStreamMethods: result.add(m)
  of tkEnum:
    for m in t.enumMembers: result.add(m)
  else: discard

proc completeFilePath(prefix: string): seq[string] =
  let expanded = if prefix.startsWith("~"): expandTilde(prefix) else: prefix
  var dirPart = ""
  var basePrefix = expanded
  let lastSlash = expanded.rfind('/')
  if lastSlash >= 0:
    dirPart = expanded[0 .. lastSlash]
    basePrefix = expanded[lastSlash + 1 .. ^1]
  let searchDir = if dirPart.len == 0: "." else: dirPart
  if not dirExists(searchDir): return @[]
  var userDirPart = ""
  let userSlash = prefix.rfind('/')
  if userSlash >= 0: userDirPart = prefix[0 .. userSlash]
  try:
    for kind, path in walkDir(searchDir):
      let name = extractFilename(path)
      if not name.startsWith(".") or basePrefix.startsWith("."):
        if name.startsWith(basePrefix):
          let suffix = if kind in {pcDir, pcLinkToDir}: "/" else: ""
          result.add(userDirPart & name & suffix)
    result.sort()
  except OSError:
    discard

# ---- `!cmd` / `!?cmd` completion ----
# NOTE(design): command and variable names come from bash (`compgen -c` / `compgen -v`), so Tab offers what the user's shell
# knows; file names use the native completeFilePath (no process per Tab press).
const MaxShellCompletions = 300

# NOTE(design): findGhostSuggestion (20) clears this while it calls getCompletions: the ghost hint is recomputed on every key
# press and must not start a bash process each time.
var shellCompletionAllowed = true

proc bashCompgen(kind, word: string): seq[string] =
  if word.len == 0 or findExe("bash").len == 0: return @[]
  try:
    let script = "compgen -" & kind & " -- " & quoteShell(word)
    let (outp, _) = execCmdEx("bash -c " & quoteShell(script) & " 2>/dev/null")
    for ln in outp.splitLines():
      let s = ln.strip()
      if s.len > 0 and s notin result:
        result.add(s)
        if result.len >= MaxShellCompletions: break
    result.sort()
  except CatchableError:
    discard

# `my\ file` -> `my file`
proc shellUnescape(s: string): string =
  var i = 0
  while i < s.len:
    if s[i] == '\\' and i + 1 < s.len: inc i
    result.add(s[i])
    inc i

# `my file` -> `my\ file` (a leading `~` is kept as typed)
proc shellEscapeFragment(s: string): string =
  for c in s:
    if c in {' ', '\t', '\'', '"', '\\', '(', ')', '&', ';', '|', '<', '>', '*', '?', '$', '`', '[', ']'}:
      result.add('\\')
    result.add(c)

# Is the word starting at `wordStart` the name of a command? (first word, after | ; & ( or after sudo/env/xargs/...)
proc shellIsCommandPosition(head: string, lo, wordStart: int): bool =
  var j = wordStart - 1
  while j >= lo and head[j] in {' ', '\t'}: dec j
  if j < lo: return true
  if head[j] in {'|', ';', '&', '('}: return true
  var k = j
  while k >= lo and head[k] notin {' ', '\t', '|', ';', '&', '(', '<', '>'}: dec k
  head[k + 1 .. j] in ["sudo", "env", "time", "exec", "nohup", "command", "xargs", "watch", "nice", "doas", "builtin"]

# `head` is the line up to the cursor, `bangEnd` the index of the first character after `!` / `!?`.
proc completeShellEscape(head: string, bangEnd: int): tuple[replaceStart: int, matches: seq[string]] =
  var ws = head.len
  while ws > bangEnd and head[ws - 1] notin {' ', '\t', '|', ';', '&', '<', '>', '('}:
    dec ws
  var word = head[ws .. ^1]
  var quote = '\0'
  if word.len > 0 and word[0] in {'"', '\''}:
    quote = word[0]
    word = word[1 .. ^1]
    inc ws
  if '{' in word:
    return (head.len, @[])                       # `{expr}` is a Nash interpolation, not a shell word
  if quote == '\0' and word.len > 1 and word[0] == '$':
    var vars: seq[string]
    if shellCompletionAllowed:
      for v in bashCompgen("v", word[1 .. ^1]): vars.add("$" & v)
    return (ws, vars)
  let pathLike = '/' in word or word.startsWith("~") or word.startsWith(".")
  if quote == '\0' and not pathLike and shellIsCommandPosition(head, bangEnd, ws):
    if not shellCompletionAllowed: return (ws, @[])
    return (ws, bashCompgen("c", word))
  var files = completeFilePath(if quote == '\0': shellUnescape(word) else: word)
  if quote == '\0':
    for i in 0 ..< files.len: files[i] = shellEscapeFragment(files[i])
  (ws, files)

# ---- module completion ----
# NOTE(design): the names a module offers after `alias.` (completion, `?alias`, `:modules`). Compiler-made `_for_tN` names and the
# built-in Month/WeekDay constants that every module scope is seeded with are hidden.
# NOTE(design): section 25, T3. The names the compiler makes are never shown to the person: `_for_tN` (loop temporaries, 07) and
# `_tm<N>_x` (a name declared by a template body, renamed per expansion, 10). Every list of names (here, `?alias`, `:modules`,
# `:whos`) asks this proc.
proc isCompilerGenName(name: string): bool =
  if name.startsWith("_for_t"): return true
  if not name.startsWith("_tm"): return false
  var i = 3
  while i < name.len and name[i] in {'0'..'9'}: inc i
  result = i > 3 and i < name.len and name[i] == '_'

proc addMemberName(res: var seq[string], name: string) =
  if name.len > 0 and not isCompilerGenName(name) and name notin res: res.add(name)

# CONTRACT(19->07): the pragma names that `{.` offers; 07 (`supportedPragmas`) accepts exactly these (tools/check_sync.py, check 9).
const NashPragmaNames = ["inject", "gensym", "dirty", "inline", "noinline", "noSideEffect"]

# The templates a module EXPORTS (`ModuleInfo.templates`, D8 of section 25); a native module has none.
proc moduleTemplateNames(m: ModuleInfo): seq[string] =
  if m.isNil or m.isNative: return @[]
  for name, _ in m.templates:
    addMemberName(result, name)

# The template names the current module can call: its own, its exported ones and the registry, kept only when `visibleTemplates` (10)
# agrees (an import filter or a private template of another module hides a name). Sorted.
proc visibleTemplateNames(tc: TypeChecker): seq[string] =
  if tc.isNil or tc.curModule.isNil: return @[]
  var seen: seq[string]
  for name, _ in tc.templates: seen.add(name)
  for name, _ in tc.curModule.ownTemplates: seen.add(name)
  for name, _ in tc.curModule.templates: seen.add(name)
  for name in seen:
    if name notin result and not isCompilerGenName(name) and visibleTemplates(tc, name).len > 0: result.add(name)
  result.sort()

# CONTRACT(19->21): `?alias` and `:modules` (21) count and group the same tables: exportScope(m), m.types, m.genericTypes, m.genericProcs,
# m.templates.
proc moduleMemberNames(mods: seq[ModuleInfo]): seq[string] =
  for m in mods:
    if m.isNil: continue
    if m.isNative:
      # CONTRACT(19->08b): a native module has no scope entry for its builtins; its names are the registry of 08b
      # (builtins, type names and the enum constants of its enum types).
      for name in nativeMembers(m.nativeName): addMemberName(result, name)
      for tn in nativeTypeNames(m.nativeName):
        addMemberName(result, tn)
        let nt = nativeTypeValue(tn)
        if not nt.isNil and nt.kind == tkEnum:
          for c in nt.enumMembers: addMemberName(result, c)
      continue
    let ex = exportScope(m)
    if not ex.isNil:
      for name, info in ex.syms:
        if info.isEnumConst and $info.typ in ["Month", "WeekDay", "FloatFormatMode"]: continue
        addMemberName(result, name)
      for name, _ in ex.overloads: addMemberName(result, name)
    for name, _ in m.types: addMemberName(result, name)
    for name, _ in m.genericTypes: addMemberName(result, name)
    for name, _ in m.genericProcs: addMemberName(result, name)
    for name in moduleTemplateNames(m): addMemberName(result, name)
  result.sort()

# NOTE(design): the identifier completion offers a native stdlib name (08b) only when the current module may use it
# unqualified (the predicates of the type checker).
proc sameNativeRef(a, b: NType): bool =
  cast[pointer](a) == cast[pointer](b)

proc nativeNameShown(tc: TypeChecker, name: string): bool =
  if tc.isNil or tc.curModule.isNil: return true
  let owner = nativeTypeOwner(name)
  if owner.len > 0: return nativeOwnerVisible(tc, owner, name)
  nativeVisible(tc, name)

# Receiver kinds skipped by extraMethodsForType: plain types already have curated lists in methodsForType, and every
# builtin taking a string/int first (readFile, getEnv, fromUnix, isLeapYear, ...) would only flood `s.<Tab>`.
const extraMethodsSkipKinds = {tkAny, tkInt, tkFloat, tkBool, tkStr, tkVoid, tkNil, tkProc}

proc docFirstParamTypes(sig: string): seq[string] =
  ## Type(s) of the first parameter in a BuiltinDocs sig text.
  ## "format(dt: DateTime, pattern: string): string" -> @["DateTime"]
  ## "f(n: HtmlNode | seq[HtmlNode])"                  -> @["HtmlNode", "seq[HtmlNode]"]
  ## "now(): DateTime"                                 -> @[]
  let lp = sig.find('(')
  if lp < 0: return
  var i = lp + 1
  var depth = 0
  var seg = ""
  while i < sig.len:
    let c = sig[i]
    if c in {'[', '('}: inc depth
    elif c in {']', ')'}:
      if depth == 0: break
      dec depth
    elif c == ',' and depth == 0: break
    seg.add c
    inc i
  let colon = seg.find(':')
  if colon < 0: return
  var ty = seg[colon + 1 .. ^1]
  let eq = ty.find('=')
  if eq >= 0: ty = ty[0 ..< eq]
  ty = ty.strip
  if ty.startsWith("var "): ty = ty[4 .. ^1].strip
  for part in ty.split('|'):
    let pt = part.strip
    if pt.len > 0: result.add pt

proc tmRecvFits(code: string, t: NType): bool =
  if tmTypeFits(code, t): return true
  let want = tmCodeType(code)
  want.kind == t.kind and $want == $t

proc extraMethodsForType(tc: TypeChecker, t: NType): seq[string] =
  ## Builtins callable as `x.f(...)` (UFCS) whose first parameter accepts t:
  ##  A) native times procs, typed exactly via tmSigOf (04b)
  ##  B) any other builtin whose BuiltinDocs sig (16) names t's type as its first parameter
  if t.isNil or t.kind in extraMethodsSkipKinds: return
  for name in NativeTimesBuiltins:
    let sig = tmSigOf(name)
    if sig.params.len == 0: continue                  # now, utc, epochTime, ...: no receiver
    if not tmRecvFits(sig.params[0], t): continue
    if not nativeNameShown(tc, name): continue        # times not imported -> hidden like the names themselves
    if name notin result: result.add(name)
  let tn = $t
  if tn.len == 0 or tn == "?": return
  for d in BuiltinDocs:
    if d.name.len == 0 or d.name[0] notin {'a'..'z', 'A'..'Z', '_'}: continue   # operators: $, ==, [] ...
    if d.name in result: continue
    if tn notin docFirstParamTypes(d.sig): continue
    if not nativeNameShown(tc, d.name): continue
    result.add(d.name)

proc addExtraMethods(tc: TypeChecker, t: NType, candidates: var seq[string]) =
  for m in extraMethodsForType(tc, t):
    if m notin candidates: candidates.add(m)

# A user type that replaced a native type of the same name in tc.types is not the native one and stays visible.
proc nativeTypeShown(tc: TypeChecker, name: string, t: NType): bool =
  if tc.isNil or tc.curModule.isNil: return true
  let owner = nativeTypeOwner(name)
  if owner.len == 0 or not sameNativeRef(t, nativeTypeValue(name)): return true
  nativeOwnerVisible(tc, owner, name)

# The constants mJan..mDec / dMon..dSun are identified by the enum type (a user enum with such a member is untouched).
proc nativeConstShown(tc: TypeChecker, name: string, info: SymInfo): bool =
  if tc.isNil or tc.curModule.isNil or not info.isEnumConst: return true
  if sameNativeRef(info.typ, nativeTypeValue("Month")) or sameNativeRef(info.typ, nativeTypeValue("WeekDay")):
    return nativeOwnerVisible(tc, "times", name)
  true

# A throw-away ModuleInfo of a native module, enough for moduleMemberNames (the checker's tables are not touched).
proc nativeModuleView(name: string): ModuleInfo =
  ModuleInfo(shortName: name, isNative: true, nativeName: name)

# Module names for `import <prefix>`: .nash / .nsh files without the extension, directories with a trailing `/`.
# The directories are the ones resolveImportPath (11) searches (`./x`, `../x` only the importing file's directory).
proc completeModuleName(prefix: string, tc: TypeChecker, withNative = true): seq[string] =
  var dirPart = ""
  var base = prefix
  let slash = prefix.rfind('/')
  if slash >= 0:
    dirPart = prefix[0 .. slash]
    base = prefix[slash + 1 .. ^1]
  var roots: seq[string]
  if prefix.isAbsolute:
    roots.add("")
  elif tc.isNil:
    roots.add(getCurrentDir())
  elif prefix.startsWith("./") or prefix.startsWith("../"):
    roots.add(if tc.dirStack.len == 0: getCurrentDir() else: tc.dirStack[^1])
  else:
    roots = importSearchDirs(tc)
  for root in roots:
    let searchDir = if dirPart.len == 0: root elif root.len == 0: dirPart else: root / dirPart
    let sd = if searchDir.len == 0: "." else: searchDir
    if not dirExists(sd): continue
    try:
      for kind, path in walkDir(sd):
        let name = extractFilename(path)
        if name.startsWith(".") and not base.startsWith("."): continue
        if kind in {pcDir, pcLinkToDir}:
          if name.startsWith(base):
            let cand = dirPart & name & "/"
            if cand notin result: result.add(cand)
        else:
          let (_, stem, ext) = splitFile(name)
          if ext in [".nash", ".nsh"] and stem.startsWith(base):
            let cand = dirPart & stem
            if cand notin result: result.add(cand)
    except OSError:
      discard
  # Native stdlib modules (08b): `import ti<Tab>` -> times, `import std/js<Tab>` -> std/json. Not after `include` (it reads a file).
  if withNative and (dirPart.len == 0 or dirPart == "std/"):
    for n in nativeModuleNames():
      if n.startsWith(base) and (dirPart & n) notin result: result.add(dirPart & n)
  result.sort()

# The names `from <spec> import` can list: a native module (registry, 08b) or a file module that this session has already
# loaded. Tab never loads, checks or runs a module, so an unloaded file offers nothing.
proc fromImportNames(spec: string, tc: TypeChecker): seq[string] =
  var raw = spec.strip()
  let asPos = raw.find(" as ")
  if asPos >= 0: raw = raw[0 ..< asPos].strip()
  raw = raw.strip(chars = {'"'})
  if raw.len == 0: return @[]
  let natName = resolveNativeModuleName(raw)
  if natName.len > 0:
    return moduleMemberNames(@[nativeModuleView(natName)])
  if tc.isNil: return @[]
  try:
    let absPath = resolveImportPath(tc, raw, 0)
    if absPath notin tc.modules: return @[]
    let m = tc.modules[absPath]
    result = moduleMemberNames(@[m])
    for owner in nativeModuleNames():      # names the module forwards with `export <native>`
      for name in moduleMemberNames(@[nativeModuleView(owner)]):
        if forwardsNative(m, owner, name): addMemberName(result, name)
    result.sort()
  except CatchableError:
    result = @[]

proc getCompletions(line: string, cursor: int, tc: TypeChecker): tuple[replaceStart: int, matches: seq[string]] =
  let head = if cursor <= line.len: line[0 ..< cursor] else: line
  let trimmedHead = head.strip(leading = true, trailing = false)
  let leadLen = head.len - trimmedHead.len

  # 0. Shell escape `!cmd` / `!?cmd` at the start of the line
  if trimmedHead.startsWith("!") and not trimmedHead.startsWith("!="):
    let bangEnd = leadLen + (if trimmedHead.startsWith("!?"): 2 else: 1)
    return completeShellEscape(head, bangEnd)

  # 1. Colon or Magic commands at start of line
  if trimmedHead.startsWith(":") and ' ' notin trimmedHead:
    var m: seq[string]
    for cmd in NashColonCmds:
      if cmd.startsWith(trimmedHead): m.add(cmd)
    m.sort()
    return (leadLen, m)

  if trimmedHead.startsWith("%") and ' ' notin trimmedHead:
    var m: seq[string]
    for cmd in NashMagicCmds:
      if cmd.startsWith(trimmedHead): m.add(cmd)
    m.sort()
    return (leadLen, m)

  # 1a. `from M import a, b<Tab>`: the names of M
  if trimmedHead.startsWith("from "):
    let impPos = trimmedHead.find(" import ")
    if impPos >= 0:
      let listed = trimmedHead[impPos + " import ".len .. ^1].split(',')
      let prefix = listed[^1].strip(leading = true, trailing = false)
      var matches: seq[string]
      if ' ' notin prefix:
        var taken: seq[string]
        for i in 0 ..< listed.high: taken.add(listed[i].strip())
        for name in fromImportNames(trimmedHead["from ".len ..< impPos], tc):
          if name.startsWith(prefix) and name notin taken: matches.add(name)
      return (cursor - prefix.len, matches)

  # 1b. Module names after `import` / `include` / `from` / `export` (only the module position: not after `as`, `except`, `import`)
  for kw in ["import ", "include ", "from ", "export "]:
    if trimmedHead.startsWith(kw):
      let rest = trimmedHead[kw.len .. ^1]
      let segTrim = rest[rest.rfind(',') + 1 .. ^1].strip(leading = true, trailing = false)
      if ' ' notin segTrim and not segTrim.startsWith("\""):
        return (cursor - segTrim.len, completeModuleName(segTrim, tc, kw != "include "))
      break

  # 2. File path completion after :load, %load, :cd, %cd, :edit, %edit, :ls, %ls, or inside string literal
  for fileCmd in [":load ", "%load ", ":cd ", "%cd ", ":edit ", "%edit ", ":ls ", "%ls ", ":save ", "%save "]:
    if trimmedHead.startsWith(fileCmd):
      let argStart = leadLen + fileCmd.len
      let pathPrefix = line[argStart ..< cursor].strip(leading = true, trailing = false)
      let actualStart = cursor - pathPrefix.len
      return (actualStart, completeFilePath(pathPrefix))

  # 2a. `template <prefix>`: the template names, to redefine or overload one (a new name has nothing to complete)
  if trimmedHead.startsWith("template "):
    let rest = trimmedHead["template ".len .. ^1].strip(leading = true, trailing = false)
    var plain = true
    for ch in rest:
      if ch notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: plain = false
    if plain:
      var m: seq[string]
      for name in visibleTemplateNames(tc):
        if name.startsWith(rest): m.add(name)
      return (cursor - rest.len, m)

  # 2b. `{.` opens a pragma list (06: a `{` followed by `.` and then neither `.` nor a digit): offer the pragma names
  let pragOpen = head.rfind("{.")
  if pragOpen >= 0 and head.find(".}", pragOpen + 2) < 0:
    let inList = head[pragOpen + 2 .. ^1]
    let seg = inList[inList.rfind(',') + 1 .. ^1].strip(leading = true, trailing = false)
    var plain = true
    for ch in seg:
      if ch notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: plain = false
    if plain and (inList.len == 0 or inList[0] notin {'.', '0'..'9'}):
      var m: seq[string]
      for pn in NashPragmaNames:
        if pn.startsWith(seg): m.add(pn)
      m.sort()
      return (cursor - seg.len, m)

  # Inside quotes -> file path completion if it looks like a path
  var quoteCount = 0
  var lastQuotePos = -1
  for idx in 0 ..< cursor:
    if line[idx] == '"' and (idx == 0 or line[idx-1] != '\\'):
      inc quoteCount
      lastQuotePos = idx
  if (quoteCount mod 2) == 1 and lastQuotePos >= 0:
    let strPrefix = line[lastQuotePos + 1 ..< cursor]
    let files = completeFilePath(strPrefix)
    if files.len > 0:
      return (lastQuotePos + 1, files)

  # 3. Dot completion: `ident.prefix`
  var tokStart = cursor
  while tokStart > 0 and line[tokStart - 1] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
    dec tokStart
  let wordPrefix = line[tokStart ..< cursor]

  if tokStart > 0 and line[tokStart - 1] == '.':
    var objEnd = tokStart - 1
    var objStart = objEnd
    while objStart > 0 and line[objStart - 1] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
      dec objStart
    let recvName = line[objStart ..< objEnd]
    if recvName.len > 0 and not tc.isNil:
      var candidates: seq[string]
      let aliasMods = tc.lookupModuleAlias(recvName)
      if aliasMods.len > 0:
        candidates = moduleMemberNames(aliasMods)
      elif recvName in tc.types and tc.types[recvName].kind == tkEnum:
        candidates = tc.types[recvName].enumMembers
      else:
        let (ok, info) = tc.scope.lookupSym(recvName)
        if ok:
          candidates = methodsForType(info.typ); addExtraMethods(tc, info.typ, candidates)
          for pname, psym in tc.globalScope.syms:
            if psym.typ.kind == tkProc and psym.typ.procParams.len > 0 and
               sameType(psym.typ.procParams[0].typ, info.typ):
              if pname notin candidates: candidates.add(pname)
      var matches: seq[string]
      for c in candidates:
        if c.startsWith(wordPrefix) and c notin matches:
          matches.add(c)
      matches.sort()
      return (tokStart, matches)

  # 4. General identifier / keyword / builtin / type completion
  if wordPrefix.len == 0:
    return (cursor, @[])

  var pool: seq[string]
  for kw in NashKeywords: pool.add(kw)
  for bt in NashBuiltinTypes:
    if nativeNameShown(tc, bt): pool.add(bt)
  for bf in NashBuiltinFuncs:
    if nativeNameShown(tc, bf): pool.add(bf)
  pool.add("true")
  pool.add("false")
  if not tc.isNil:
    for name, info in tc.globalScope.syms:
      if nativeConstShown(tc, name, info) and not isCompilerGenName(name): pool.add(name)
    for name, t in tc.types:
      if nativeTypeShown(tc, name, t): pool.add(name)
    for name in visibleTemplateNames(tc): pool.add(name)
    if not tc.curModule.isNil:
      for alias, _ in tc.curModule.moduleAliases: pool.add(alias)
      for b in tc.curModule.activeImports:
        if b.isNilImport or b.modInfo.isNil: continue
        if b.modInfo.isNative: continue   # its builtins, types and constants are offered (and gated) above
        for name in moduleMemberNames(@[b.modInfo]):
          if importAllows(b, name): pool.add(name)

  # Section 25, T11 (D18): `do` is a contextual word (not in NashKeywords), so it is offered only where it can start a trailing block:
  # after something that can end a call (`f(x) d<Tab>`, `f x d<Tab>`, `twice d<Tab>`), never at the start of a line.
  let beforeWord = line[0 ..< tokStart].strip(leading = false, trailing = true)
  if beforeWord.len > 0 and beforeWord[^1] in {'a'..'z', 'A'..'Z', '0'..'9', '_', ')', ']', '"'}:
    pool.add("do")

  var matches: seq[string]
  for item in pool:
    if item.startsWith(wordPrefix) and item notin matches:
      matches.add(item)
  matches.sort()
  (tokStart, matches)

proc longestCommonPrefix(strs: seq[string]): string =
  if strs.len == 0: return ""
  result = strs[0]
  for i in 1 ..< strs.len:
    let s = strs[i]
    var j = 0
    while j < result.len and j < s.len and result[j] == s[j]:
      inc j
    result = result[0 ..< j]
    if result.len == 0: break

