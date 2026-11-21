#!/usr/bin/env nash
# ==============================================================================
# Nash Comprehensive Unit Test Suite (test_all.nsh)
# ==============================================================================

var totalTests = 0
var passedTests = 0
var failedTests: seq[string] = []
var curSuite = "General"

proc suite(name: string) =
  curSuite = name
  echo &"\n=== [{name}] ==="

proc check(cond: bool, label: string) =
  totalTests += 1
  if cond:
    passedTests += 1
    echo &"  [PASS] {label}"
  else:
    let full = &"{curSuite} :: {label}"
    failedTests.add(full)
    echo &"  [FAIL] {label}"

# ==============================================================================
# Pre-declare Types & Helper Procs at Top Level
# ==============================================================================
type
  LogLevel = enum
    llDebug, llInfo, llWarn, llError

  Endpoint = tuple[host: string, port: int]

  TaskKind = enum
    tkPing, tkExec, tkNoop

  TaskSpec = object
    title: string
    case kind: TaskKind
    of tkPing:
      targetHost: string
      timeoutMs: int
    of tkExec:
      cmd: string
      retries: int
    else:
      note: string

proc addWithDefault(x: int, step: int = 10): int =
  x + step

proc mutateInPlace(val: var int, factor: int = 2) =
  val *= factor

proc buildGreeting(names: seq[string]): string =
  # ทดสอบตัวแปร result อัตโนมัติ
  result = "Hi:"
  for n in names:
    result &= " " & n

proc classifyScore(s: int): string =
  # ทดสอบ case range + implicit return
  case s
  of 80 .. 100: "A"
  of 70 .. 79: "B"
  of 50 .. 69: "C"
  else: "F"

proc levelLabel(lv: LogLevel): string =
  # ทดสอบ exhaustive enum case
  case lv
  of llDebug: "DBG"
  of llInfo: "INF"
  of llWarn, llError: "ALT"

proc makeCounter(startVal: int): proc(): int =
  var cur = startVal
  return proc(): int =
    cur += 1
    cur

proc fib(n: int): int =
  if n <= 1: n else: fib(n - 1) + fib(n - 2)

proc customBadge(s: string): string =
  &"<{s.strip.toUpper}>"

# ==============================================================================
# 1. Primitives, Operators, Strings & Slicing
# ==============================================================================
suite("1. Primitives, Strings & Slicing")

check(1_000 + 2_345 == 3345, "integer underscore literal and '+'")
check(17 div 5 == 3 and 17 mod 5 == 2, "'div' and 'mod' operators")
check(10 / 4 == 2.5, "'/' float division on ints")
check((if 5 > 3: "yes" else: "no") == "yes", "inline if-else expression")

let user = "nash"
check(&"hello {user} #{2 + 3}" == "hello nash #5", "&\"...\" string interpolation")
check(fmt"user={user.toUpper()}" == "user=NASH", "fmt\"...\" interpolation with call")
check(r"C:\new\tab" == "C:\\new\\tab", "r\"...\" raw string literal")

let multi = """line1
line2"""
check(multi.splitLines.len == 2, "\"\"\"...\"\"\" multiline string")
check('A' == "A" and ord('A') == 65 and chr(66) == "B", "char literal, ord(), chr()")

let word = "abcdef"
check(word[0] == "a" and word[^1] == "f", "string index and backwards ^index")
check(word[1 .. 3] == "bcd", "string inclusive slice [1..3]")
check(word[1 ..< 4] == "bcd", "string exclusive slice [1..<4]")
check(word[1 .. ^2] == "bcde", "string backwards slice [1..^2]")

# ==============================================================================
# 2. Seq, strutils, sequtils & Parenthesis-less UFCS
# ==============================================================================
suite("2. Seq, strutils, sequtils & UFCS")

var nums = [10, 20, 30, 40, 50]
nums.add(60)
check(nums.len == 6 and nums[^1] == 60, "seq literal, add, len, ^1")
check(nums.pop() == 60 and nums.len == 5, "seq pop()")
nums.delete(1)
check(nums == @[10, 30, 40, 50], "seq delete(idx) and @[...] equality")
check(nums[1 .. ^2] == @[30, 40], "seq slicing [1..^2]")

let doubled = [1, 2, 3, 4].map((x: int) => x * 2)
check(doubled == @[2, 4, 6, 8], "seq.map with arrow lambda =>")

let evens = [1, 2, 3, 4, 5, 6].filter((x: int) => x mod 2 == 0)
check(evens == @[2, 4, 6], "seq.filter with arrow lambda")

let total = [1, 2, 3, 4, 5].foldl(0, (acc: int, x: int) => acc + x)
check(total == 15, "seq.foldl")
check([2, 4, 6].all((x: int) => x mod 2 == 0), "seq.all")
check([1, 3, 4].any((x: int) => x mod 2 == 0), "seq.any")
check([1, 2, 2, 3, 1].deduplicate == @[1, 2, 3], "seq.deduplicate (parenthesis-less UFCS)")
check([1, 2, 3].reversed == @[3, 2, 1], "seq.reversed")

let zipped = ["a", "b"].zip([100, 200])
check(zipped.len == 2 and zipped[1].a == "b" and zipped[1].b == 200, "seq.zip")

check("  hello world  ".strip.splitWhitespace.join("-") == "hello-world", "strutils UFCS chain")
check("nash_script.nsh".startsWith("nash") and "nash_script.nsh".endsWith(".nsh"), "startsWith / endsWith")
check("banana".count("na") == 2 and "banana".replace("na", "NA") == "baNANA", "count / replace")
check("  nash  ".customBadge == "<NASH>", "user-defined proc parenthesis-less UFCS")

# ==============================================================================
# 3. Built-in Table (Python-dict style)
# ==============================================================================
suite("3. Built-in Table")

var cfg = {"host": "127.0.0.1", "port": "8080"}
cfg["mode"] = "prod"
check(cfg.len == 3 and "host" in cfg and "missing" notin cfg, "Table literal, [], in, notin")
check(cfg.hasKey("mode") and cfg.getOrDefault("timeout", "30") == "30", "hasKey & getOrDefault")

var keyJoin = ""
var sumLen = 0
for k, v in cfg:
  keyJoin &= k & ","
  sumLen += v.len
check(keyJoin == "host,port,mode," and sumLen == 17, "Table preserves insertion order in for k, v")

cfg.del("port")
check(cfg.len == 2 and not cfg.hasKey("port"), "Table.del")

var emptyTab: Table[string, int] = {:}
emptyTab["ok"] = 1
check(emptyTab["ok"] == 1, "Empty Table {:} initialization")

# ==============================================================================
# 4. Enum, Tuple & Case Object (Variant Safety)
# ==============================================================================
suite("4. Enum, Tuple & Case Object")

check(ord(llDebug) == 0 and ord(llError) == 3, "enum ord()")
check(llDebug < llWarn and $llWarn == "llWarn", "enum comparison and $ stringify")
check(levelLabel(llInfo) == "INF" and levelLabel(llError) == "ALT", "exhaustive enum case")

var ep: Endpoint = (host: "db.local", port: 5432)
ep.port += 1
let (epHost, epPort) = ep
check(epHost == "db.local" and epPort == 5433 and ep[0] == "db.local", "named tuple, field mutation, unpacking, index")

# Value semantics check on Tuple & Object
var epCopy = ep
epCopy.port = 9999
check(ep.port == 5433 and epCopy.port == 9999, "tuple value copy semantics")

var t1 = TaskSpec(title: "Healthcheck", kind: tkPing, targetHost: "10.0.0.1", timeoutMs: 500)
check(t1.kind == tkPing and t1.targetHost == "10.0.0.1", "case object construction & active field read")

var blockedInactiveRead = false
try:
  discard t1.retries
except err:
  blockedInactiveRead = true
check(blockedInactiveRead, "case object blocks reading inactive branch field at runtime")

# Switching discriminator resets active fields safely
t1.kind = tkExec
t1.cmd = "uptime"
t1.retries = 3
check(t1.kind == tkExec and t1.cmd == "uptime" and t1.retries == 3, "case object discriminator switch")

let tElse = TaskSpec(title: "Skip", kind: tkNoop, note: "nothing to do")
check(tElse.note == "nothing to do", "case object 'else' branch")

# ==============================================================================
# 5. Procs, Default/Var Params, Closures, Loops, Blocks & Exceptions
# ==============================================================================
suite("5. Procs, Closures, Blocks & Exceptions")

check(addWithDefault(5) == 15 and addWithDefault(5, 3) == 8, "default parameter values")

var counterVal = 7
mutateInPlace(counterVal)
mutateInPlace(counterVal, 3)
check(counterVal == 42, "'var' mutable parameter write-back")

check(buildGreeting(["Ada", "Nim"]) == "Hi: Ada Nim", "implicit 'result' variable")
check(classifyScore(85) == "A" and classifyScore(72) == "B" and classifyScore(40) == "F", "case range & implicit return")
check(fib(12) == 144, "recursive proc calls")

let c1 = makeCounter(10)
let c2 = makeCounter(100)
check(c1() == 11 and c1() == 12 and c2() == 101, "escaping closures keep independent state")

# Zero-allocation range loop test
var rangeSum = 0
for i in 1 .. 1000:
  rangeSum += i
check(rangeSum == 500_500, "zero-allocation 'for i in 1..1000' loop")

# Labeled block & break
var hitPair = ""
block outerSearch:
  for a in 1 .. 5:
    for b in 1 .. 5:
      if a * b == 12:
        hitPair = &"{a}x{b}"
        break outerSearch
check(hitPair == "3x4", "labeled 'block' with 'break label'")

let blkVal = block:
  let base = 20
  base * 2 + 2
check(blkVal == 42, "'block:' expression value")

# try / except / finally / raise
var finallyRan = false
var caughtMsg = ""
try:
  raise "custom failure"
except e:
  caughtMsg = e
finally:
  finallyRan = true
check(finallyRan and caughtMsg.contains("custom failure"), "try / except / finally / raise")

# ==============================================================================
# 6. Regular Expressions (Self-contained PCRE-flavoured Engine)
# ==============================================================================
suite("6. Regular Expressions (re\"...\")")

check("2026-11-20".contains(re"^\d{4}-\d{2}-\d{2}$"), "regex contains with anchors & quantifiers")
check(not "2026-1-2".contains(re"^\d{4}-\d{2}-\d{2}$"), "regex negative match")
check("item=42; price=99".find(re"\d+") == 5, "regex find position")
check("a,  b,   c,d".split(re",\s*") == @["a", "b", "c", "d"], "regex split")
check("user12 and user345".replace(re"user(\d+)", "id#$1") == "id#12 and id#345", "regex replace with capture group $1")

# ==============================================================================
# 7. JSON Encode / Decode (Typed & Dynamic JsonNode)
# ==============================================================================
suite("7. JSON Encode & Decode")

let origTask = TaskSpec(title: "Deploy", kind: tkExec, cmd: "systemctl restart app", retries: 2)
let jsonText = origTask.toJson()
let decodedTask = jsonText.fromJson(TaskSpec)
check(decodedTask == origTask, "Typed JSON round-trip on case object")

let mapJson = {"alpha": 10, "beta": 20}.toJsonPretty()
let decodedMap = fromJson(mapJson, Table[string, int])
check(decodedMap["alpha"] == 10 and decodedMap["beta"] == 20, "Typed JSON round-trip on Table[string, int]")

let dyn = parseJson("""{"service": "nash", "ports": [80, 443], "active": true}""")
check(dyn["service"].getStr() == "nash" and dyn["ports"][1].getInt() == 443 and dyn["active"].getBool(), "Dynamic parseJson & JsonNode access")

# ==============================================================================
# 8. File, Directory & Path Operations
# ==============================================================================
suite("8. File, Directory & Path I/O")

let tmpBase = "/tmp" / &"nash_unit_test_{$$\"echo $$\"}"
createDir(tmpBase)
check(dirExists(tmpBase), "createDir & dirExists & '/' path operator")

let sampleFile = tmpBase / "notes.txt"
writeFile(sampleFile, "first\n")
appendFile(sampleFile, "second\n")
check(fileExists(sampleFile), "writeFile, appendFile & fileExists")
check(readLines(sampleFile) == @["first", "second"], "readLines")

let copiedFile = tmpBase / "notes_copy.txt"
copyFile(sampleFile, copiedFile)
check(fileExists(copiedFile) and readFile(copiedFile).strip == "first\nsecond", "copyFile & readFile")

let sp = splitFile(copiedFile)
check(sp.name == "notes_copy" and sp.ext == ".txt", "splitFile tuple")
check(listFiles(tmpBase).len == 2, "listFiles")

removeFile(copiedFile)
check(not fileExists(copiedFile), "removeFile")

# ==============================================================================
# 9. Shell Integration ($"...", $$"...", $$?"...")
# ==============================================================================
suite("9. Shell Execution & Interpolation")

# Fast-path direct exec (no shell metacharacters)
let echoed = $$"printf hello_fast_path"
check(echoed == "hello_fast_path", "$$\"...\" fast-path direct execution")

# Real bash pipeline + {nimVar} interpolation + ${BASH_VAR} preservation
let prefix = "ITEM"
let piped = $$"BAZ=ok; printf '{prefix}_1\n{prefix}_2\n' | wc -l | tr -d ' ' && printf ':%s' \"${BAZ}\""
check(piped.contains("2:ok"), "$$\"...\" pipeline + {nimVar} + ${BASH_VAR}")

let okCode = $"true"
let failCode = $"false"
check(okCode == 0 and failCode != 0, "$\"...\" exit code capture")

let (bothOut, bothCode) = $$?"printf 'status_check'; exit 7"
check(bothOut == "status_check" and bothCode == 7, "$$?\"...\" captures both output and non-zero exit code")

# ==============================================================================
# 10. Multi-file 'import' & Static Type-Checker Rejection Tests
# ==============================================================================
suite("10. Module 'import' & Static Type Checker Enforcement")

var nashBin = getEnv("NASH_BIN", "")
if nashBin.len == 0:
  let cliArgs = args()
  if cliArgs.len > 0 and fileExists(cliArgs[0]):
    nashBin = cliArgs[0]
  elif fileExists("./nash"):
    nashBin = "./nash"
  elif fileExists("./nsh"):
    nashBin = "./nsh"

if nashBin.len > 0:
  # 10.1 ทดสอบ import ข้ามไฟล์และป้องกันโหลดซ้ำ
  let modPath = tmpBase / "math_mod.nsh"
  let appPath = tmpBase / "app_main.nsh"
  writeFile(modPath, """
type ModStatus = enum msReady, msBusy
var initCount = 0
initCount += 1
proc triple(x: int): int = x * 3
""")
  writeFile(appPath, """
import math_mod
import math_mod
echo &"{msReady}:{initCount}:{triple(7)}"
""")
  let (impOut, impCode) = $$?"{nashBin.quoteShell()} {appPath.quoteShell()}"
  check(impCode == 0 and impOut.strip == "msReady:1:21", "multi-file 'import' & deduplication")

  # 10.2 ทดสอบว่า Static Type Checker บล็อกสิ่งที่ห้ามใช้และโค้ดผิด Type ก่อนรันเชลล์จริง
  let (_, ptrCode) = $$?"{nashBin.quoteShell()} -e 'var p: ptr int'"
  check(ptrCode != 0, "rejects forbidden 'ptr' type")

  let (_, refCode) = $$?"{nashBin.quoteShell()} -e 'var r: ref int'"
  check(refCode != 0, "rejects forbidden 'ref' type")

  let (_, arrCode) = $$?"{nashBin.quoteShell()} -e 'var a: array'"
  check(arrCode != 0, "rejects forbidden 'array' type")

  let (_, letMutCode) = $$?"{nashBin.quoteShell()} -e 'let x = 10\nx = 20'"
  check(letMutCode != 0, "rejects mutating immutable 'let' variable")

  let (_, nonExhCode) = $$?"{nashBin.quoteShell()} -e 'type E = enum eA, eB\nlet v = eA\ncase v\nof eA: echo 1'"
  check(nonExhCode != 0, "rejects non-exhaustive enum 'case' without else")

  let sideEffectMarker = tmpBase / "should_not_exist.txt"
  let (_, preRunCheckCode) = $$?"{nashBin.quoteShell()} -e 'discard $\"touch {sideEffectMarker}\"\nlet bad: int = \"str\"'"
  check(preRunCheckCode != 0 and not fileExists(sideEffectMarker), "type error prevents shell side-effects from running")
else:
  echo "  [SKIP] Binary not found at ./nash (pass path via: ./nash test_all.nsh ./nash)"

# Cleanup temporary files
for f in listFiles(tmpBase):
  removeFile(f)
removeDir(tmpBase)

# ==============================================================================
# Final Summary
# ==============================================================================
echo "\n" & "=".repeat(54)
echo &"Result: {passedTests}/{totalTests} passed"
if failedTests.len > 0:
  echo "Failed cases:"
  for f in failedTests:
    echo "  - ", f
  quit(1)
else:
  echo "ALL TESTS PASSED!"
  quit(0)
