# คู่มือการใช้งานภาษา Nash (Nash Language & Interactive Shell Manual)
**Nash Version 2.2** — Statically-Typed Scripting Language & IPython-Grade Interactive Shell

---

## สารบัญ (Table of Contents)
1. [บทนำและปรัชญาของภาษา (Introduction & Philosophy)](#1-บทนำและปรัชญาของภาษา)
2. [การคอมไพล์และการติดตั้ง (Compilation & Installation)](#2-การคอมไพล์และการติดตั้ง)
3. [การเรียกใช้งานและ Command-Line Switches (CLI Usage)](#3-การเรียกใช้งานและ-command-line-switches)
4. [ไวยากรณ์พื้นฐานและโครงสร้างภาษา (Syntax & Structure)](#4-ไวยากรณ์พื้นฐานและโครงสร้างภาษา)
5. [ระบบชนิดข้อมูล (Unified Type System)](#5-ระบบชนิดข้อมูล)
   - 5.1 ชนิดข้อมูลปฐมภูมิ (Primitives)
   - 5.2 ลำดับ (Sequences: `seq[T]`)
   - 5.3 ตารางแฮช (Tables: `Table[K, V]`)
   - 5.4 ทูเพิล (Tuples)
   - 5.5 ออบเจกต์ (Objects & Variant Case Objects)
   - 5.6 แจกแจงค่า (Enums)
   - 5.7 ระบบอ้างอิงและค่าว่าง (Reference Semantics: `ref T` & `nil`)
   - 5.8 ชนิดข้อมูลในตัวอื่น ๆ (`JsonNode`, `Regex`, `Process`)
6. [การควบคุมลำดับการทำงาน (Control Flow)](#6-การควบคุมลำดับการทำงาน)
   - 6.1 `if` / `elif` / `else` และ Inline If
   - 6.2 ลูป `while`
   - 6.3 ลูป `for` และการแจกแจงค่า
   - 6.4 การจับคู่เงื่อนไข `case` / `of` / `else`
   - 6.5 การจัดการข้อผิดพลาด `try` / `except` / `finally` / `raise`
   - 6.6 การคืนทรัพยากรด้วย `defer`
   - 6.7 บล็อกคำสั่งและการกระโดด (`block`, `break`, `continue`, `return`, `discard`)
7. [ฟังก์ชันและกระบวนการ (Procedures & Closures)](#7-ฟังก์ชันและกระบวนการ)
   - 7.1 การประกาศ `proc` และค่าเริ่มต้น
   - 7.2 พารามิเตอร์แบบ `var` (Pass-by-Reference)
   - 7.3 ตัวแปรส่งกลับปริยาย `result`
   - 7.4 Arrow Lambdas และ Closures
   - 7.5 Uniform Function Call Syntax (UFCS)
8. [การทำงานร่วมกับเชลล์ระบบ (First-Class Shell Execution)](#8-การทำงานร่วมกับเชลล์ระบบ)
   - 8.1 ไวยากรณ์ Bang (`!cmd` และ `!?cmd`)
   - 8.2 สตริงคำสั่งเชลล์ (`$"cmd"`, `$$"cmd"`, `$$?"cmd"`)
   - 8.3 การแทรกค่าตัวแปรในคำสั่ง (`{expr}`)
   - 8.4 สตริงแบบพิเศษ (`&""`, `r""`, Triple-Quotes)
9. [โหมด Interactive Shell / REPL สไตล์ IPython](#9-โหมด-interactive-shell--repl-สไตล์-ipython)
   - 9.1 ตัวแก้ไขบล็อกโค้ด 2 มิติ (2D Multi-line Block Editor)
   - 9.2 คีย์ลัดและการควบคุม Terminal
   - 9.3 ระบบเติมคำอัตโนมัติและคำใบ้ประวัติ (Autocomplete & Ghost Suggestions)
   - 9.4 ประวัติเซลล์และผลลัพธ์ (`In[N]`, `Out[N]`, `_`, `__`, `___`, `_N`)
   - 9.5 การสืบค้นและแสดงเอกสาร (Introspection: `?obj`, `obj?`)
   - 9.6 คำสั่งพิเศษ Colon (:) และ Magic (%) Commands
   - 9.7 โปรแกรมเลื่อนอ่านคู่มือ (Interactive Pager: `:full_help`)
10. [สารบบฟังก์ชัน Built-in ทั้งหมด (Exhaustive Standard Library Reference)](#10-สารบบฟังก์ชัน-built-in-ทั้งหมด)
    - 10.1 Terminal & I/O
    - 10.2 Shell & Process Management
    - 10.3 File & Directory Helpers
    - 10.4 Path Operations
    - 10.5 System, Environment & Arguments
    - 10.6 Reference Operations (`ref` & `nil`)
    - 10.7 Regular Expressions (PCRE Engine)
    - 10.8 JSON Serialization & Parsing
    - 10.9 Sequence & Functional Utilities
    - 10.10 Table Operations
    - 10.11 String Utilities & Conversions
11. [การนำเข้าโมดูล (Module System & Imports)](#11-การนำเข้าโมดูล)
12. [ตัวอย่างสคริปต์การใช้งานจริง (Practical Examples)](#12-ตัวอย่างสคริปต์การใช้งานจริง)

---

## 1. บทนำและปรัชญาของภาษา

**Nash** ออกแบบมาเพื่ออุดช่องว่างระหว่าง **Shell Scripting (Bash/Zsh)** และ **ภาษาโปรแกรมระดับสูง (Nim/Python)** 
* **Static Type Safety:** ตรวจสอบชนิดข้อมูลล่วงหน้าก่อนรัน (Compile-time Type Checking) ช่วยป้องกันบั๊กพิมพ์ผิดหรือ Type Mismatch ในสคริปต์ระบบ
* **Indentation-based:** โค้ดสะอาด กระชับ ใช้การย่อหน้า (2 spaces) สไตล์ Nim
* **Native Shell Ergonomics:** เรียกคำสั่ง Bash/POSIX ได้โดยตรงผ่านเครื่องหมาย `!` หรือสตริง `$"..."` พร้อมแทรกตัวแปร Nash เข้าไปในคำสั่งได้อย่างเป็นธรรมชาติ
* **IPython-Grade REPL:** มีหน้าจอคอนโซลแบบอินเทอร์แอคทีฟระดับโปร พร้อมระบบแก้ไขโค้ดหลายบรรทัด ไฮไลต์สี เติมคำอัตโนมัติ และคำสั่งวัดประสิทธิภาพ (`:time`, `:timeit`)
* **Self-Contained Engine:** มี Regular Expression Engine (PCRE-compatible), Process Engine และ JSON Parser ในตัวโดยไม่ต้องพึ่งพาไลบรารีภายนอก

---

## 2. การคอมไพล์และการติดตั้ง

ไฟล์ต้นฉบับ `nash_smart_console_added.nim` พัฒนาด้วยภาษา Nim สามารถคอมไพล์เป็นไบนารีตัวเดียว (Single Native Executable) ได้ทันที:

```bash
# คอมไพล์แบบ Optimize ความเร็วสูงสุด
nim c -d:release --opt:speed nash_smart_console_added.nim

# เปลี่ยนชื่อให้เรียกใช้งานง่าย
mv nash_smart_console_added /usr/local/bin/nash
```

เมื่อคอมไพล์เสร็จ คุณจะได้ไบนารี `nash` ที่สามารถพกพาไปรันได้ทันทีโดยไม่ต้องมี runtime เพิ่มเติม

---

## 3. การเรียกใช้งานและ Command-Line Switches

คำสั่ง `nash` รองรับรูปแบบการใช้งานและอาร์กิวเมนต์ต่าง ๆ ดังนี้:

| คำสั่ง / สวิตช์ | คำอธิบาย |
|:---|:---|
| `nash` | เปิดเข้าสู่หน้าต่าง Interactive REPL (หากต่อกับ Terminal) หรืออ่านโค้ดจาก stdin |
| `nash script.nash [args...]` | รันไฟล์สคริปต์ Nash (อาร์กิวเมนต์ที่ส่งต่อสามารถอ่านได้ผ่าน `args()`) |
| `nash --check script.nash` | ทำการตรวจสอบ Type Check สคริปต์และโมดูลที่ import ทั้งหมดโดยไม่รันจริง |
| `nash -e 'code'` หรือ `nash -c 'code'` | ประมวลผลคำสั่งโค้ดสั้น ๆ จาก command line ทันที |
| `nash -i script.nash [args...]` | รันสคริปต์ก่อน แล้วคงสถานะทั้งหมดเปิดเข้าสู่ REPL ต่อทันที |
| `nash -` | อ่านและรันสคริปต์จาก Standard Input |
| `echo 'echo "hi"' | nash` | รองรับการรับโค้ดผ่าน Linux Pipe |
| `nash -h` หรือ `nash --help` | แสดงข้อความช่วยเหลือและรูปแบบคำสั่ง |
| `nash -v` หรือ `nash --version` | แสดงเวอร์ชันของ Nash |

---

## 4. ไวยากรณ์พื้นฐานและโครงสร้างภาษา

### 4.1 การย่อหน้าและคอมเมนต์
Nash ใช้การย่อหน้าด้วย **Space 2 ช่อง** (ห้ามใช้ Tab) ในการแบ่งบล็อกคำสั่ง และใช้เครื่องหมาย `#` สำหรับคอมเมนต์:

```nim
# นี่คือคอมเมนต์
let greeting = "Hello, Nash!"
if greeting.len > 0:
  echo greeting
```

### 4.2 การประกาศตัวแปร (`var`, `let`, `const`)
* `var`: ตัวแปรที่สามารถแก้ไขค่าได้ (Mutable)
* `let`: ตัวแปรที่กำหนดค่าครั้งเดียว ไม่สามารถแก้ไขได้ (Immutable)
* `const`: ค่าคงที่ระดับคอมไพล์

```nim
var counter: int = 0
counter += 1

let appName = "DeployTool" # Type inference อัตโนมัติเป็น string
const MaxRetries = 3

# ประกาศหลายตัวแปรพร้อมกันในบล็อก
var
  host = "localhost"
  port = 8080
  isActive = true
```

### 4.3 การ Unpack Tuple
สามารถแยกค่าออกจาก Tuple ได้อย่างสะดวก:
```nim
let pair = ("admin", 404)
let (user, code) = pair
echo user, " got status: ", code
```

---

## 5. ระบบชนิดข้อมูล (Unified Type System)

### 5.1 ชนิดข้อมูลปฐมภูมิ (Primitives)
* `int`: เลขจำนวนเต็ม 64-bit (รองรับ `+`, `-`, `*`, `div`, `mod`)
* `float`: เลขทศนิยม 64-bit (รองรับ `+`, `-`, `*`, `/`)
* `bool`: ค่าความจริง `true` หรือ `false` (รองรับ `and`, `or`, `not`)
* `string`: ข้อความ UTF-8 (รองรับการต่อสตริงด้วย `&`)
* `void`: ชนิดข้อมูลว่างเปล่า (ไม่มีค่าส่งกลับ)

### 5.2 ลำดับ (Sequences: `seq[T]`)
อาเรย์แบบยืดหยุ่นที่เก็บข้อมูลชนิดเดียวกันทั้งหมด:
```nim
var numbers = @[1, 2, 3, 4]
numbers.add(5)
echo numbers[0]     # เข้าถึงตัวแรก: 1
echo numbers[^1]    # เข้าถึงตัวสุดท้าย: 5
echo numbers[1..3]  # สไลซ์ค่า: @[2, 3, 4]
```

### 5.3 ตารางแฮช (Tables: `Table[K, V]`)
ตารางจับคู่ Key-Value โดย Key รองรับชนิด `string`, `int`, `bool`, และ `enum`:
```nim
var scores = {"Alice": 95, "Bob": 80}
scores["Charlie"] = 88

if scores.hasKey("Alice"):
  echo "Alice score: ", scores["Alice"]
```

### 5.4 ทูเพิล (Tuples)
กลุ่มของข้อมูลที่มีโครงสร้าง รองรับทั้งแบบตั้งชื่อฟิลด์และไม่ตั้งชื่อ:
```nim
let serverInfo = (host: "127.0.0.1", port: 9000, secure: true)
echo serverInfo.host, ":", serverInfo.port

let coords = (10, 20)
echo coords[0], ", ", coords[1]
```

### 5.5 ออบเจกต์ (Objects & Variant Case Objects)
การประกาศโครงสร้างข้อมูลแบบ Custom Struct และ Case Object:
```nim
type
  FileItem = object
    name: string
    size: int
    isDir: bool

let f = FileItem(name: "main.nash", size: 1024, isDir: false)
echo f.name

# Variant Object (จำแนกฟิลด์ตามค่า enum)
type
  NodeKind = enum nkText, nkNumber
  AstNode = object
    case kind: NodeKind:
    of nkText:
      textVal: string
    of nkNumber:
      numVal: int
```

### 5.6 แจกแจงค่า (Enums)
```nim
type
  LogLevel = enum
    lvlDebug, lvlInfo, lvlWarn, lvlError

let current = lvlInfo
echo current         # แสดง "lvlInfo"
echo ord(current)    # ลำดับ ordinal: 1
```

### 5.7 ระบบอ้างอิงและค่าว่าง (Reference Semantics: `ref T` & `nil`)
ตามค่าเริ่มต้น Nash ใช้ **Value Semantics** (คัดลอกค่าอิสระ) แต่หากต้องการใช้การอ้างอิงหน่วยความจำร่วมกัน (Shared Heap Mutation) สไตล์ Nim สามารถใช้ `ref`:
```nim
type
  Config = ref object
    timeout: int
    debug: bool

var c: Config = nil
echo c.isNil()        # true

c = Config(timeout: 30, debug: true)
let alias = c        # ชี้ไปยังหน่วยความจำเดียวกัน
alias.timeout = 60
echo c.timeout       # 60 (เปลี่ยนแปลงตามกัน)

let cloned = c.deref() # Deep copy ค่าออกมาเป็นอิสระ
```

ฟังก์ชันในกลุ่ม Reference:
* `newRef(val)`: ห่อหุ้มค่าลงในฮีปเรเฟอเรนซ์
* `deref(refVal)`: ถอดการอ้างอิงออก คัดลอกค่าทั้งหมดเป็นอิสระ
* `isNil(refVal)`: ตรวจสอบว่าตัวแปรชี้ไปที่ `nil` หรือไม่

---

## 6. การควบคุมลำดับการทำงาน (Control Flow)

### 6.1 `if` / `elif` / `else`
```nim
let status = 404
if status == 200:
  echo "OK"
elif status == 404:
  echo "Not Found"
else:
  echo "Other Status"

# Inline if expression
let label = if status == 200: "Success" else: "Failure"
```

### 6.2 ลูป `while`
```nim
var i = 0
while i < 3:
  echo "Count: ", i
  i += 1
```

### 6.3 ลูป `for`
รองรับทั้ง Range และการวนลูปอ่านสมาชิกในคอนเทนเนอร์:
```nim
# ตัวเลขแบบรวมจุดปลาย (0 ถึง 3)
for n in 0..3:
  echo n

# ตัวเลขแบบไม่รวมจุดปลาย (0 ถึง 2)
for n in 0..<3:
  echo n

# วนลูปอ่านสมาชิกใน seq
let items = @["alpha", "beta", "gamma"]
for item in items:
  echo item

# วนลูปอ่าน index และ value
for idx, item in items:
  echo idx, ": ", item

# วนลูปอ่านตาราง Key-Value
for key, val in {"a": 1, "b": 2}:
  echo key, " -> ", val
```

### 6.4 การจับคู่เงื่อนไข `case` / `of` / `else`
```nim
let x = 7
case x:
of 1..5:
  echo "ระหว่าง 1 ถึง 5"
of 6, 7, 8:
  echo "6, 7 หรือ 8"
else:
  echo "อื่น ๆ"
```

### 6.5 การจัดการข้อผิดพลาด `try` / `except` / `finally` / `raise`
```nim
try:
  let content = readFile("non_existent.txt")
except as err:
  echo "เกิดข้อผิดพลาด: ", err
finally:
  echo "ส่วนนี้ทำงานเสมอ"

# การโยน Error
if counter < 0:
  raise "Counter cannot be negative"
```

### 6.6 การคืนทรัพยากรด้วย `defer`
คำสั่ง `defer` จะการันตีว่าจะทำงานเสมอเมื่อออกจากบล็อกคำสั่งปัจจุบัน (คล้ายกับ Nim และ Go) โดยคอมไพเลอร์จะแปลงไปเป็น `try ... finally` อัตโนมัติ:

```nim
proc processDataFile(path: string) =
  echo "กำลังเปิดไฟล์: ", path
  defer:
    echo "ปิดการเชื่อมต่อและทำความสะอาดทรัพยากรเรียบร้อย"
  
  # โค้ดประมวลผล ไม่ว่าจะเกิด error หรือสั่ง return ก่อน
  # บล็อก defer ด้านบนจะถูกเรียกเสมอ
  if not fileExists(path):
    return
  echo "ประมวลผลขนาด: ", fileSize(path)
```

---

## 7. ฟังก์ชันและกระบวนการ (Procedures & Closures)

### 7.1 การประกาศ `proc`
```nim
proc addNumbers(a: int, b: int = 10): int =
  return a + b

echo addNumbers(5)      # 15
echo addNumbers(5, 20)  # 25
```

### 7.2 พารามิเตอร์แบบ `var` (In-Place Mutation)
```nim
proc increment(val: var int) =
  val += 1

var count = 10
increment(count)
echo count # 11
```

### 7.3 ตัวแปรส่งกลับ `result`
ภายใน proc ที่มีชนิดคืนค่า จะมีตัวแปร `result` ถูกเตรียมไว้ให้ล่วงหน้า สามารถกำหนดค่าให้ `result` แล้วจบฟังก์ชันได้โดยไม่ต้องเขียน `return`:
```nim
proc makeHeader(title: string): string =
  result = "=== " & title & " ==="

echo makeHeader("Dashboard")
```

### 7.4 Arrow Lambdas และ Closures
รองรับฟังก์ชันระดับ First-Class และ Anonymous Lambda สั้น ๆ ด้วย `=>`:
```nim
let double = (x: int) => x * 2
echo double(10) # 20

let nums = @[1, 2, 3, 4]
let evens = nums.filter((x: int) => x mod 2 == 0)
let squared = nums.map((x: int) => x * x)
```

### 7.5 Uniform Function Call Syntax (UFCS)
ใน Nash คุณสามารถเรียกฟังก์ชันในรูป `x.fn(y)` หรือ `fn(x, y)` ได้เหมือนกัน ช่วยให้เขียนโค้ดต่อกันเป็น Pipeline ได้อย่างสวยงาม:
```nim
let text = "  Nash Language  "
echo text.strip().toLower()  # เทียบเท่า toLower(strip(text))
```

---

## 8. การทำงานร่วมกับเชลล์ระบบ (First-Class Shell Execution)

### 8.1 ไวยากรณ์ Bang (`!` และ `!?`)
หัวใจสำคัญของ Nash คือการสั่งรันคำสั่งเชลล์ระบบได้อย่างรวดเร็ว:

```nim
# 1. Statement: รันคำสั่งแบบต่อตรงกับหน้าจอ Terminal คืนค่า exit code
!ls -la
var code = !ping -c 1 127.0.0.1
echo "Ping exit code: ", code

# 2. Expression: จับ stdout ออกมาเป็นตัวแปร string
var files = !find . -name "*.nash"
echo "Found files:
", files

# 3. Merged Capture: จับทั้ง stdout+stderr และ exit code ในรูป Tuple
var res = !?curl -s https://example.com/api
echo "HTTP Output: ", res.output
echo "Curl Code: ", res.code
```

### 8.2 สตริงคำสั่งเชลล์แบบ Quoted
* `$"cmd"` : รันคำสั่ง คืนค่าเป็น Exit Code (`int`)
* `$$"cmd"` : ดึง Standard Output เป็นข้อความ (`string`)
* `$$?"cmd"` : ดึงทั้ง Output และ Exit Code เป็น `tuple[output: string, code: int]`

### 8.3 การแทรกค่าตัวแปรในคำสั่ง (`{expr}`)
ทุกคำสั่งเชลล์สามารถแทรกตัวแปรหรือนิพจน์ใด ๆ ของ Nash เข้าไปได้ด้วยปีกกา `{}`:
```nim
let buildDir = "/tmp/build"
let target = "release"
!mkdir -p {buildDir}
!echo "Compiling {target} into {buildDir}"
```

### 8.4 รูปแบบสตริงแบบอื่น ๆ
* Formatted String: `&"Value of x is {x}"`
* Raw String: `r"C:\Windows\System32"` (ไม่ตีความ Escape sequence)
* Multi-line Triple String: ใช้เครื่องหมายคำพูด 3 ตัวสำหรับข้อความหลายบรรทัด

---

## 9. โหมด Interactive Shell / REPL สไตล์ IPython

เมื่อพิมพ์คำสั่ง `nash` เปล่า ๆ จะเข้าสู่ **Smart REPL Console**:

```text
Nash 2.2 -- IPython-grade interactive scripting shell.
Type :full_help for interactive manual, obj? for introspection, !cmd {var} for shell, Tab for completion.

In [1]: var x = @[10, 20, 30]
Out[1]: @[10, 20, 30]  # : seq[int]

In [2]: x.map((n: int) => n * 2)
Out[2]: @[20, 40, 60]  # : seq[int]
```

### 9.1 ตัวแก้ไขบล็อกโค้ด 2 มิติ (2D Multi-line Editor)
* หากบรรทัดลงท้ายด้วย `:` (เช่น `for`, `if`, `proc`, `type`, `defer:`) เมื่อกด **Enter** คอนโซลจะเข้าสู่โหมดบล็อกหลายบรรทัดพร้อมใส่ Indent ให้อัตโนมัติ
* สามารถใช้ **ลูกศร ขึ้น/ลง/ซ้าย/ขวา** เลื่อนเคอร์เซอร์ไปแก้ไขโค้ดบรรทัดก่อนหน้าในบล็อกเดียวกันได้อย่างอิสระ
* กด **Enter** ที่บรรทัดว่างสุดท้ายเพื่อสั่งรันบล็อก หรือกด **Alt+Enter** เพื่อบังคับรันจากบรรทัดใดก็ได้ทันที

### 9.2 คีย์ลัดหลักในคอนโซล
* `Tab` / `Shift+Tab`: เปิดเมนู Autocomplete วนลูปเลือกคำสั่ง
* `Ctrl+R`: ค้นหาประวัติคำสั่งย้อนหลัง (Reverse-i-Search)
* `ลูกศรขวา` (ที่ท้ายบรรทัด): ตอบรับคำใบ้ประวัติสีเทา (Ghost Suggestion)
* `Ctrl+A` / `Ctrl+E`: กระโดดไปต้นบรรทัด / ท้ายบรรทัด
* `Ctrl+W` / `Ctrl+K`: ลบคำถอยหลัง / ลบข้อความไปจนสุดบรรทัด
* `Ctrl+U` / `Ctrl+Y`: ลบข้อความไปต้นบรรทัด / วางข้อความที่เพิ่งลบ (Yank)
* `Ctrl+L`: ล้างหน้าจอ Terminal
* `Ctrl+C`: ยกเลิกคำสั่งที่กำลังพิมพ์
* `Ctrl+D`: ออกจาก REPL (เมื่อบรรทัดว่าง)

### 9.3 ตัวแปรผลลัพธ์ย้อนหลัง
* `_` : เก็บผลลัพธ์ของเซลล์ล่าสุด
* `__` : เก็บผลลัพธ์ของเซลล์ก่อนหน้า
* `___` : เก็บผลลัพธ์ของเซลล์ 3 ลำดับก่อนหน้า
* `_N` : เข้าถึงผลลัพธ์ของ `Out[N]` โดยตรง เช่น `_1 + 5`

### 9.4 การสืบค้นข้อมูลในตัว (Introspection: `?`)
เพียงเติม `?` ไว้หน้าหรือหลังชื่อตัวแปร ฟังก์ชัน หรือคีย์เวิร์ด:
```text
In [3]: fileSize?
Built-in:   fileSize  [File I/O]
Signature:  fileSize(path: string): int
Docstring:  Return size of the file in bytes.

In [4]: ?scores
Variable:   var scores
Type:       Table[string, int]
Value:      {"Alice": 95, "Bob": 80}
```

### 9.5 คำสั่งพิเศษ Colon (:) และ Magic (%)
สามารถใช้เครื่องหมาย `:` หรือ `%` ได้เหมือนกัน:

| คำสั่ง | คำอธิบาย |
|:---|:---|
| `:full_help` | เปิดคู่มือฉบับเต็มพร้อมตัวเลื่อนหน้า (Interactive Pager) |
| `:help [topic]` | แสดงคำสั่งลัดหรือความช่วยเหลือเฉพาะเรื่อง |
| `:whos` | แสดงตารางตัวแปรทั้งหมดในเซสชัน ชนิดข้อมูล และค่าปัจจุบัน |
| `:procs` | แสดงรายชื่อฟังก์ชันและ Signature ทั้งหมดที่ผู้ใช้ประกาศไว้ |
| `:types` | แสดงรายชื่อ Custom Types ทั้งหมดในเซสชัน |
| `:vars` | แสดงรายการตัวแปร Global และค่าปัจจุบัน |
| `:type <expr>` | ตรวจสอบ Static Type ของนิพจน์โดยไม่ต้องสั่งรันจริง |
| `:time <stmt>` | จับเวลา Wall-clock ของคำสั่งหรือฟังก์ชันที่รัน |
| `:timeit <expr>` | เบนช์มาร์กความเร็วระดับไมโครวินาทีด้วยการวนลูปอัตโนมัติหลายรอบ |
| `:history [n]` | แสดงประวัติคำสั่งล่าสุด `n` รายการ |
| `:save <file.nash>` | บันทึกประวัติคำสั่งทั้งหมดในเซสชันออกเป็นไฟล์สคริปต์ |
| `:load <file.nash>` | รันไฟล์สคริปต์เข้ามาในเซสชันปัจจุบันทันที |
| `:edit [file]` | เปิด `$EDITOR` (เช่น nano, vi) เขียนโค้ด เมื่อเซฟจะถูกนำมารันใน REPL |
| `:pwd` / `:cd <dir>` / `:ls [dir]` | นำทางและดูรายชื่อไฟล์ในโฟลเดอร์ทำงาน |
| `:clear` หรือ `:cls` | ล้างหน้าจอ Terminal |
| `:reset` | ล้างสถานะ ตัวแปร และฟังก์ชันทั้งหมดใน REPL เริ่มใหม่ |
| `:q` หรือ `:quit` | ออกจาก REPL |

---

## 10. สารบบฟังก์ชัน Built-in ทั้งหมด (81 ฟังก์ชัน)

### 10.1 Terminal & I/O
1. `readLine(prompt: string = ""): string` — อ่านข้อความหนึ่งบรรทัดจาก stdin
2. `readKey(prompt: string = ""): string` — อ่านการกดปุ่มแป้นพิมพ์ 1 ตัวอักษร
3. `readPassword(prompt: string = ""): string` — อ่านรหัสผ่านโดยไม่แสดงผลตัวอักษรบนหน้าจอ
4. `echo(args...)` — แสดงผลค่าต่าง ๆ ออกทาง Standard Output

### 10.2 Shell & Process Management
5. `sh(cmd: string): int` — รันคำสั่งเชลล์แบบ interactive คืนค่า exit code
6. `shOut(cmd: string): string` — รันคำสั่งเชลล์และดึงข้อความ stdout
7. `shExec(cmd: string): tuple[output: string, code: int]` — รันคำสั่งเชลล์ ดึงข้อความรวม stdout+stderr และ exit code
8. `quoteShell(s: string): string` — ใส่เครื่องหมาย Escape ข้อความให้ปลอดภัยสำหรับคำสั่ง POSIX Shell
9. `startProcess(cmd, args = @[], cwd = "", mergeStderr = false): Process` — เปิดโพรเซสเบื้องหลังแบบอะซิงโครนัส
10. `startShell(cmd: string): Process` — รันคำสั่งเชลล์เบื้องหลังในรูปโพรเซส handle
11. `running(p: Process): bool` — ตรวจสอบว่าโพรเซสยังทำงานอยู่หรือไม่
12. `wait(p: Process, timeoutMs = -1): int` — รอจนกว่าโพรเซสจะเสร็จและคืนค่า exit code (-1 เมื่อหมดเวลา)
13. `exitCode(p: Process): int` — อ่านค่า exit code ของโพรเซสที่จบแล้ว
14. `pid(p: Process): int` — อ่านหมายเลข Process ID ของระบบปฏิบัติการ
15. `readStdout(p: Process): string` — อ่านข้อมูล stdout ที่มีอยู่ในบัฟเฟอร์แบบ Non-blocking
16. `readStderr(p: Process): string` — อ่านข้อมูล stderr ที่มีอยู่ในบัฟเฟอร์แบบ Non-blocking
17. `readStdoutAll(p: Process): string` — อ่าน stdout ทั้งหมดจนกระทั่งโพรเซสจบการทำงาน
18. `readStderrAll(p: Process): string` — อ่าน stderr ทั้งหมดจนกระทั่งโพรเซสจบการทำงาน
19. `writeStdin(p: Process, data: string)` — เขียนข้อมูลส่งเข้า stdin ของโพรเซสลูก
20. `closeStdin(p: Process)` — ปิดสตรีม stdin ของโพรเซสลูก
21. `terminate(p: Process)` — ส่งสัญญาณขอหยุดการทำงาน (SIGTERM)
22. `kill(p: Process)` — บังคับหยุดการทำงานทันที (SIGKILL)
23. `close(p: Process)` — ปิด handle ของโพรเซสและคืนทรัพยากร

### 10.3 File & Directory Helpers
24. `readFile(path: string): string` — อ่านเนื้อหาไฟล์ทั้งหมดเป็นข้อความ
25. `writeFile(path: string, content: string)` — เขียนข้อความทับลงไฟล์
26. `appendFile(path: string, content: string)` — เขียนข้อความต่อท้ายไฟล์เดิม
27. `readLines(path: string): seq[string]` — อ่านเนื้อหาไฟล์แยกออกมาเป็นรายการบรรทัด
28. `writeLines(path: string, lines: seq[string])` — เขียนรายการข้อความลงไฟล์โดยคั่นด้วยขึ้นบรรทัดใหม่
29. `copyFile(src: string, dest: string)` — คัดลอกไฟล์
30. `moveFile(src: string, dest: string)` — ย้ายหรือเปลี่ยนชื่อไฟล์
31. `removeFile(path: string)` — ลบไฟล์
32. `createDir(path: string)` — สร้างโฟลเดอร์ (รวมถึงโฟลเดอร์แม่ที่ขาดอยู่)
33. `removeDir(path: string)` — ลบโฟลเดอร์และเนื้อหาภายในทั้งหมด
34. `fileExists(path: string): bool` — ตรวจสอบว่ามีไฟล์อยู่จริงหรือไม่
35. `dirExists(path: string): bool` — ตรวจสอบว่ามีโฟลเดอร์อยู่จริงหรือไม่
36. `fileSize(path: string): int` — คืนค่าขนาดของไฟล์เป็นไบต์
37. `fileMtime(path: string): int` — คืนค่าเวลาแก้ไขไฟล์ล่าสุดเป็น Unix Timestamp
38. `listFiles(dir = "."): seq[string]` — รายชื่อไฟล์ทั้งหมดในโฟลเดอร์ที่ระบุ
39. `listDir(dir = "."): seq[tuple[kind: string, path: string]]` — รายชื่อไฟล์ โฟลเดอร์ หรือ symlink ในไดเรกทอรี
40. `walkFiles(pattern: string): seq[string]` — ค้นหาไฟล์ตามรูปแบบ Glob เช่น `"*.nash"`
41. `walkDirRec(dir: string, yieldDirs = false): seq[string]` — วนอ่านไฟล์ในโฟลเดอร์แบบ Recursive ทุกระดับชั้น พร้อมเรียงลำดับ

### 10.4 Path Operations
42. `expandTilde(path: string): string` — แปลงเครื่องหมาย `~` ไปเป็น Home Directory ของผู้ใช้
43. `absolutePath(path: string): string` — แปลง Path สัมพัทธ์ให้เป็น Path สัมบูรณ์
44. `parentDir(path: string): string` — หา Path ของโฟลเดอร์แม่
45. `extractFilename(path: string): string` — ตัดเอาเฉพาะชื่อไฟล์ออกจาก Path
46. `joinPath(head: string, tail: string): string` — เชื่อม Path สองส่วนเข้าด้วยกัน (หรือใช้โอเปอเรเตอร์ `a / b`)
47. `splitFile(path: string): tuple[dir, name, ext: string]` — แยกส่วนประกอบ Path ออกเป็น `(dir, name, ext)`

### 10.5 System, Environment & Arguments
48. `getEnv(key: string, default = ""): string` — อ่านค่าตัวแปร Environment
49. `putEnv(key: string, val: string)` — ตั้งค่าตัวแปร Environment
50. `getCurrentDir(): string` — อ่านโฟลเดอร์การทำงานปัจจุบัน
51. `setCurrentDir(dir: string)` — เปลี่ยนโฟลเดอร์การทำงานปัจจุบัน
52. `args(): seq[string]` — ดึงรายการอาร์กิวเมนต์ที่ส่งเข้ามายังสคริปต์
53. `parseArgs(argv = args(), valueOpts = @[]): tuple[opts: Table[string, string], flags: seq[string], rest: seq[string]]` — ตัวช่วยแยกแยะ Flag, Key-Value Options และ Positional Arguments
54. `findExe(exe: string): string` — ค้นหาตำแหน่งไบนารีในระบบตาม PATH
55. `sleep(ms: int)` — หยุดการทำงานชั่วคราวตามจำนวนมิลลิวินาที
56. `quit(code: int = 0)` — สั่งหยุดโปรแกรมทันทีพร้อมรหัสสถานะ

### 10.6 Reference Operations (`ref` & `nil`)
57. `newRef(x: T): ref T` — ห่อหุ้มค่าลงในฮีปเรเฟอเรนซ์เพื่อให้แชร์การแก้ไขค่าร่วมกันได้
58. `deref(r: ref T): T` — ดึงค่าภายในเรเฟอเรนซ์ออกมาเป็นอิสระ (Deep Clone)
59. `isNil(r: ref T): bool` — ตรวจสอบว่าเรเฟอเรนซ์ยังไม่ได้กำหนดค่าหรือเป็น `nil` หรือไม่

### 10.7 Regular Expressions (PCRE Engine)
60. `re(pattern: string, flags = ""): Regex` — คอมไพล์ Regex (แฟล็ก: `i` ตัวพิมพ์เล็ก/ใหญ่, `m` หลายบรรทัด, `s` จุดรวมขึ้นบรรทัดใหม่, `x` อนุญาตช่องว่าง/คอมเมนต์) สามารถเขียนรูปย่อ `re"pattern"` ได้
61. `escapeRe(s: string): string` — แปลงอักขระพิเศษในสตริงไม่ให้ส่งผลต่อ Regex
62. `match(s: string, pat: Regex, start = 0): bool` — ตรวจสอบว่า Regex แมตช์สตริงที่ตำแหน่ง `start` หรือไม่
63. `search(s: string, pat: Regex, start = 0): tuple[found: bool, text: string, first, last: int, groups: seq[string], named: Table[string, string]]` — ค้นหา Regex แบบละเอียดพร้อมคืนกลุ่ม Captures และ Named Captures
64. `findAll(s: string, pat: Regex): seq[string]` — ดึงทุกจุดที่แมตช์ Regex ออกมาเป็นรายการสตริง
65. `findBounds(s: string, pat: Regex, start = 0): tuple[first, last: int]` — หาตำแหน่ง Index เริ่มต้นและสิ้นสุดที่แมตช์
66. `replace(s: string, pat: Regex, by: string): string` — แทนที่ข้อความด้วย Regex รองรับตัวแทน `$1` หรือ `${name}`
67. `split(s: string, pat: Regex): seq[string]` — ตัดแบ่งสตริงด้วยตัวคั่น Regex

### 10.8 JSON Serialization & Parsing
68. `toJson(v: any, pretty = false): string` — แปลงค่า Nash ใด ๆ ออกมาเป็น JSON String
69. `toJsonPretty(v: any): string` — แปลงค่า Nash ออกมาเป็น JSON String แบบจัดหน้าสวยงาม
70. `parseJson(s: string): JsonNode` — แปลงสตริง JSON เป็น `JsonNode` แบบ Dynamic
71. `fromJson(s: string, T: type): T` — ถอดรหัส JSON สู่ชนิดข้อมูล Strong Type ของ Nash โดยตรง
72. `toJsonNode(v: any): JsonNode` — แปลงค่า Nash สู่ `JsonNode`
73. `getStr` / `getInt` / `getFloat` / `getBool(jn: JsonNode, default): T` — อ่านค่าชนิดข้อมูลต่าง ๆ จาก `JsonNode`

### 10.9 Sequence & Functional Utilities
74. `add(s: var seq[T], item: T)` — เพิ่มสมาชิกต่อท้าย Sequence
75. `pop(s: var seq[T]): T` — ดึงสมาชิกตัวสุดท้ายออกและคืนค่านั้น
76. `delete(s: var seq[T], idx: int)` — ลบสมาชิก ณ ตำแหน่ง Index ที่ระบุ
77. `deduplicate(s: seq[T]): seq[T]` — ตัดสมาชิกที่ซ้ำกันออก
78. `reversed(s: seq[T]): seq[T]` — กลับลำดับสมาชิกหน้าไปหลัง
79. `concat(a, b: seq[T]): seq[T]` — รวมสอง Sequence เข้าด้วยกัน (หรือใช้ `a & b`)
80. `zip(a: seq[A], b: seq[B]): seq[tuple[a: A, b: B]]` — จับคู่สมาชิกสอง Sequence เข้าด้วยกัน
81. `map(xs, proc(x): R): seq[R]` — แปลงสมาชิกทุกตัวด้วยฟังก์ชันที่ส่งเข้า
82. `filter(xs, proc(x): bool): seq[T]` — คัดกรองเอาเฉพาะสมาชิกที่ตรงเงื่อนไข
83. `any(xs, proc(x): bool): bool` — คืนค่าจริงหากมีสมาชิกอย่างน้อยหนึ่งตัวตรงเงื่อนไข
84. `all(xs, proc(x): bool): bool` — คืนค่าจริงหากสมาชิกทุกตัวตรงเงื่อนไข
85. `foldl(xs, init, proc(acc, x): R): R` — ทบสะสมค่าจากซ้ายไปขวา

### 10.10 Table Operations
86. `hasKey(t: Table[K, V], k: K): bool` — ตรวจสอบว่ามี Key อยู่ในตารางหรือไม่
87. `getOrDefault(t: Table[K, V], k: K, default: V): V` — อ่านค่าตาม Key หรือคืนค่า Default
88. `del(t: var Table[K, V], k: K)` — ลบ Key ออกจากตาราง
89. `clear(t: var Table[K, V])` — ล้างข้อมูลทั้งหมดในตาราง
90. `keys(t: Table[K, V]): seq[K]` — รายการ Key ทั้งหมดในตาราง
91. `values(t: Table[K, V]): seq[V]` — รายการ Value ทั้งหมดในตาราง

### 10.11 String Utilities & Conversions
92. `len(x): int` — หาความยาวของ String, Sequence, Table หรือ Tuple
93. `strip(s: string): string` — ตัดช่องว่างหน้าและหลังข้อความ
94. `toLower` / `toUpper(s: string): string` — แปลงตัวพิมพ์เล็ก / พิมพ์ใหญ่
95. `isEmptyOrWhitespace(s: string): bool` — ตรวจสอบว่าข้อความว่างหรือมีแต่ช่องว่างหรือไม่
96. `splitLines(s: string): seq[string]` — ตัดแบ่งข้อความตามการขึ้นบรรทัดใหม่
97. `splitWhitespace(s: string): seq[string]` — ตัดแบ่งข้อความตามช่องว่าง
98. `split(s: string, sep = ""): seq[string]` — ตัดแบ่งข้อความตามตัวคั่น
99. `join(xs: seq[string], sep = ""): string` — รวมรายการสตริงเข้าด้วยกันโดยคั่นด้วย `sep`
100. `replace(s: string, sub: string, by: string): string` — ค้นหาและแทนที่ข้อความ
101. `startsWith` / `endsWith(s: string, sub: string): bool` — ตรวจสอบคำขึ้นต้นหรือลงท้าย
102. `find(s: string, sub: string): int` — หาตำแหน่ง Index แรกของข้อความ (-1 หากไม่พบ)
103. `repeat(s: string, n: int): string` — ทำซ้ำข้อความ `n` ครั้ง
104. `contains(s: string, sub: string): bool` — ตรวจสอบว่ามีข้อความย่อยอยู่ข้างในหรือไม่
105. `count(s: string, sub: string): int` — นับจำนวนครั้งที่พบข้อความย่อย
106. `ord(c): int` — หาค่ารหัส ASCII หรือลำดับของ Enum
107. `chr(i: int): string` — แปลงรหัสตัวเลขอักขระกลับมาเป็นสตริง
108. `parseInt` / `parseFloat` / `parseBool(s: string)` — แปลงสตริงเป็นตัวเลขหรือค่าความจริง
109. `int(v)` / `float(v)` / `bool(v)` — แปลงชนิดข้อมูลแบบ Type Cast

---

## 11. การนำเข้าโมดูล (Module System & Imports)

Nash รองรับการแยกโค้ดออกเป็นหลายไฟล์ผ่านคำสั่ง `import`:

```nim
# นำเข้าไฟล์ utils.nash หรือ utils.nsh ที่อยู่ในไดเรกทอรีเดียวกัน
import utils

# นำเข้าไฟล์จากโฟลเดอร์ย่อย
import helpers/network
```

* คอมไพเลอร์จะค้นหาไฟล์ที่มีนามสกุล `.nash` หรือ `.nsh` โดยอัตโนมัติ
* มีระบบตรวจจับและป้องกันการเกิด **Circular Import**
* สคริปต์ที่ถูกนำเข้าจะถูก Type-check และคอมไพล์เพียงครั้งเดียวต่อเซสชัน

---

## 12. ตัวอย่างสคริปต์การใช้งานจริง (Practical Examples)

### ตัวอย่างที่ 1: ตรวจสอบและรายงานขนาดไฟล์ในโฟลเดอร์ (File Auditor)
```nim
# audit.nash
let targetDir = getCurrentDir()
echo "=== เริ่มตรวจสอบไดเรกทอรี: ", targetDir, " ==="

let files = walkDirRec(targetDir)
var totalBytes = 0
var largeFiles: seq[string] = @[]

for path in files:
  let sz = fileSize(path)
  totalBytes += sz
  if sz > 1_000_000: # มากกว่า 1 MB
    largeFiles.add(&"{path} ({sz div 1024} KB)")

echo &"พบไฟล์ทั้งหมด: {files.len} ไฟล์ รวม {totalBytes div 1024} KB"
if largeFiles.len > 0:
  echo "ไฟล์ขนาดใหญ่ (> 1MB):"
  for lf in largeFiles:
    echo "  - ", lf
```

### ตัวอย่างที่ 2: สคริปต์สำรองฐานข้อมูลพร้อมการันตี Defer Cleanup
```nim
# backup.nash
proc performBackup(dbName: string, outDir: string) =
  let tmpSql = outDir / &"{dbName}_temp.sql"
  
  # รับประกันว่าไม่ว่าจะเกิดอะไรขึ้น ไฟล์ชั่วคราวจะถูกลบทิ้งเสมอ
  defer:
    if fileExists(tmpSql):
      echo "ทำความสะอาด: ลบไฟล์ชั่วคราว ", tmpSql
      removeFile(tmpSql)

  echo "กำลัง Dump ฐานข้อมูล..."
  let dumpRes = !pg_dump {dbName} -f {tmpSql}
  if dumpRes != 0:
    raise "pg_dump ล้มเหลว!"

  let zipFile = outDir / &"{dbName}_backup.tar.gz"
  !tar -czf {zipFile} {tmpSql}
  echo "สำรองข้อมูลสำเร็จ: ", zipFile, " ขนาด: ", fileSize(zipFile), " bytes"

performBackup("production_db", "/var/backups")
```

### ตัวอย่างที่ 3: สคริปต์ Command-Line Tool พร้อม parseArgs
```nim
# cli_tool.nash
let (opts, flags, rest) = parseArgs(args(), @["config", "env"])

if "help" in flags or "-h" in flags:
  echo "การใช้งาน: cli_tool [--config=file] [--env=prod] [--dry-run] [targets...]"
  quit(0)

let envName = opts.getOrDefault("env", "development")
let isDryRun = "dry-run" in flags

echo &"โหมด: {envName}, Dry Run: {isDryRun}"
echo "Targets ที่ต้องประมวลผล: ", rest.join(", ")
```

---
*คู่มือฉบับนี้จัดทำขึ้นสำหรับ Nash Version 2.2 เพื่อให้ครอบคลุมการทำงานทุกฟังก์ชัน ไวยากรณ์ และเครื่องมือทั้งหมดของภาษา Nash อย่างครบถ้วนสมบูรณ์*
