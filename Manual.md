# คู่มือการใช้งานภาษา Nash และ Interactive Shell ฉบับสมบูรณ์ (Nash Manual)

---

## 1. บทนำและปรัชญาของภาษา Nash (Overview & Philosophy)

**Nash** เป็นภาษาสคริปต์ยุคใหม่ที่ได้รับแรงบันดาลใจหลักมาจากภาษา **Nim** ผสานรวมกับสภาพแวดล้อมการทำงานแบบโต้ตอบ (Interactive Shell / REPL) ระดับสูงสไตล์ **IPython** 

ออกแบบขึ้นมาเพื่อแก้ปัญหาของภาษาสคริปต์แบบดั้งเดิม โดยรวมความสะดวก รวดเร็ว และไวยากรณ์ที่กระชับของการเขียน Shell script เข้ากับความปลอดภัย ความถูกต้อง และประสิทธิภาพของระบบตรวจสอบชนิดข้อมูลแบบสถิต (Static Type System)

### สถาปัตยกรรมภายในของ Nash (Engine Architecture)
Nash ถูกพัฒนาขึ้นอย่างพิถีพิถันโดยแบ่งออกเป็น 3 เลเยอร์หลัก:
1. **Indentation-Aware Lexer & Parser**: วิเคราะห์โครงสร้างโค้ดด้วยระดับการย่นระยะ (Indentation) เช่นเดียวกับ Nim และ Python ไม่อนุญาตให้ใช้ Tab ในการจัดย่อหน้า (ต้องใช้ Space เท่านั้น) รองรับไวยากรณ์สมัยใหม่ เช่น String Interpolation (`&"..."`), Raw Strings (`r"..."`), Multiline Strings (`"""..."""`), Regex Literals (`re"..."`) และ Arrow Lambdas (`(x) => expr`)
2. **Static Type Checker & Fast-Ops Optimizer**: ตรวจสอบความถูกต้องของ Type ทั้งหมดก่อนการประมวลผล มีระบบ Type Inference (คาดเดาชนิดข้อมูลอัตโนมัติ), Converter System, Overload Resolution และสแกนตำแหน่งหน่วยความจำล่วงหน้าแบบ Static Register-Slot Allocation ทำให้ลดภาระการค้นหาตัวแปรขณะรัน
3. **Register-Slot Tree-Walking VM**: Virtual Machine ที่ใช้ Register Slot ในการประมวลผลคำสั่ง ควบคู่กับระบบ unboxed stack value representation (`Val`) รองรับ Fast Zero-allocation range loop สำหรับคำสั่งลูปคำนวณ

### โมเดลหน่วยความจำ: Value Semantics vs. Reference Semantics
Nash ยึดถือปรัชญาการจัดการหน่วยความจำของ Nim อย่างเคร่งครัด:
- **Value Semantics (คัดลอกค่าเมื่อกำหนดค่า/ส่งพารามิเตอร์)**: ชนิดข้อมูลพื้นฐานรวมถึง คอนเทนเนอร์หลัก ได้แก่ `seq[T]`, `Table[K, V]`, `tuple` และ `object` จะมีพฤติกรรมคัดลอกค่า (Copy-on-assignment) เพื่อป้องกันปัญหา Side-effect ที่ไม่ตั้งใจ
- **Reference Semantics (แชร์หน่วยความจำผ่าน Ref)**: เมื่อต้องการแชร์ออบเจกต์หรือสร้างโครงสร้างข้อมูลแบบวงรอบ (Recursive Data Structure) สามารถใช้ `ref object` หรือฟังก์ชันบริหารจัดการ `ref` ระดับ Built-in ได้แก่:
  - `ref object`: ประกาศออบเจกต์ชนิดอ้างอิงหน่วยความจำ
  - `newRef(x)`: ห่อหุ้ม Value ชนิด seq, Table, tuple หรือ object ให้กลายเป็น `ref T`
  - `deref(r)`: คัดลอกค่าแยกเป็นอิสระจาก `ref T`
  - `isNil(r)`: ตรวจสอบว่า `ref` เป็นค่าว่าง (`nil`) หรือไม่

---

## 2. การติดตั้งและการใช้งานคำสั่ง CLI (Getting Started & CLI Usage)

คำสั่ง `nash` รองรับโหมดการทำงานหลากหลายรูปแบบ ทั้งการรัน REPL, การรันไฟล์สคริปต์, การตรวจสอบ Type เชิงสถิต และการประมวลผลผ่าน Pipe

```bash
# 1. เข้าสู่หน้าจอ Interactive REPL (IPython-Style)
nash

# 2. รันไฟล์สคริปต์ Nash (พร้อมส่งอาร์กิวเมนต์)
nash script.nash arg1 arg2

# 3. ตรวจสอบชนิดข้อมูล (Type-check) โดยไม่รันสคริปต์
nash --check script.nash

# 4. ประมวลผลคำสั่ง Nash สั้นๆ ผ่าน Command Line (-e หรือ -c)
nash -e 'echo "Current directory: " & getCurrentDir()'

# 5. รันสคริปต์ก่อน แล้วเข้าสู่หน้าจอ REPL ต่อทันที (-i)
nash -i script.nash

# 6. ประมวลผลสคริปต์ผ่าน Standard Input (Piped Mode)
cat script.nash | nash
# หรือ
nash -
```

### การรับอาร์กิวเมนต์จาก Command Line ในสคริปต์
สามารถเข้าถึงอาร์กิวเมนต์ที่ส่งเข้ามายังสคริปต์ได้ผ่านฟังก์ชัน `args()` หรือใช้ฟังก์ชันช่วยวิเคราะห์อาร์กิวเมนต์แบบสำเร็จรูป `parseArgs()`:

```nash
# ดึงรายการอาร์กิวเมนต์ทั้งหมด
let myArgs = args()
echo "Arguments: ", myArgs

# วิเคราะห์ Flag และ Option (--key=value, -f, ฯลฯ)
let parsed = parseArgs(args(), @["output", "config"])
echo "Options: ", parsed.opts     # Table[string, string]
echo "Flags:   ", parsed.flags    # seq[string]
echo "Rest:    ", parsed.rest     # seq[string]
```

---

## 3. คู่มือไวยากรณ์ภาษา Nash (Language Reference)

### 3.1 ระบบชนิดข้อมูล (Type System)

Nash มีระบบ Type แบบ Static Strict มีชนิดข้อมูลครอบคลุมดังนี้:

| กลุ่มชนิดข้อมูล | ชนิดข้อมูลใน Nash | ตัวอย่างไวยากรณ์ / การใช้งาน |
| :--- | :--- | :--- |
| **Primitive Types** | `int`, `float`, `bool`, `string`, `void`, `nil` | `10`, `3.14`, `true`, `"Nash"`, `nil` |
| **Containers** | `seq[T]` | `@[1, 2, 3]`, `newSeq[string]()` |
| | `Table[K, V]` | `{"key": "value"}`, `{:}` (Table เปล่า) |
| | `tuple` | `(name: "Alice", age: 30)` หรือ `(10, "OK")` |
| **Custom Types** | `enum` | `type Status = enum sActive, sInactive` |
| | `object` | `type User = object name: string age: int` |
| | `ref object` | `type Node = ref object val: int next: Node` |
| | Case / Variant Object | `type Shape = object case kind: ShapeKind ...` |
| | Generics | `type Box[T] = object val: T` |
| **Special Types** | `JsonNode` | อ่านและจัดการข้อมูล JSON แบบไดนามิก |
| | `Regex` | คอมไพล์ Regex สไตล์ PCRE ด้วย `re"pattern"` |
| | `Process` | แฮนเดิลจัดการกระบวนการ Asynchronous |

#### ตัวอย่างการประกาศชนิดข้อมูลแบบ Custom

```nash
# 1. Enumeration
type Role = enum
  rAdmin,
  rUser,
  rGuest

# 2. Flat Struct / Object
type Person = object
  name: string
  age: int
  role: Role

# 3. Object Inheritance (สืบทอดคลาสจาก Parent)
type CustomError = object of CatchableError
  errorCode: int

# 4. Case Object (Algebraic Data Type / Tagged Union)
type ShapeKind = enum skCircle, skRectangle

type Shape = object
  case kind: ShapeKind
  of skCircle:
    radius: float
  of skRectangle:
    width: float
    height: float

# 5. Generic Object
type Box[T] = object
  value: T
```

---

### 3.2 ตัวแปรและการประกาศ (Variables & Declarations)

- `var`: ประกาศตัวแปรแบบเปลี่ยนแปลงค่าได้ (Mutable)
- `let`: ประกาศตัวแปรแบบอ่านได้อย่างเดียว (Immutable / Read-only)
- `const`: ประกาศค่าคงที่
- **Tuple Unpacking**: กระจายค่าจาก Tuple เข้าสู่ตัวแปรหลายตัวพร้อมกัน

```nash
var count: int = 10
count += 1              # OK

let appName = "Nash"    # Type Inference เป็น string
# appName = "New"       # Error: Cannot assign to immutable target

# Tuple Unpacking
let (status, msg) = (200, "OK")
echo "Status: ", status, " Msg: ", msg
```

---

### 3.3 นิพจน์ ตัวดำเนินการ และการจัดการข้อความ (Expressions & Operators)

#### ตัวดำเนินการทางคณิตศาสตร์ ตรรกศาสตร์ และบิต
- **คณิตศาสตร์**: `+`, `-`, `*`, `/` (float division), `div` (integer division), `mod`
- **ตรรกศาสตร์**: `and`, `or`, `not`
- **ระดับบิต (Bitwise)**: `and`, `or`, `xor`, `shl` (Shift left), `shr` (Logical shift right), `ashr` (Arithmetic shift right)
- **ช่วงข้อมูล (Ranges)**: `..` (รวมขอบขวา เช่น `1..5`), `..<` (ไม่รวมขอบขวา เช่น `1..<5`)
- **การตัดส่วนข้อมูล (Slicing)**: `str[start..end]`, `sequence[^1]` (ดึงจากตำแหน่งหลังสุดด้วย `^`)

#### รูปแบบข้อความและการแทรกค่าตัวแปร (String Literals & Interpolation)

```nash
let name = "Nash"
let version = 2.3

# Formatted String (Interpolation)
let msg1 = &"Welcome to {name} v{version}!"
let msg2 = fmt"Path: {getCurrentDir()}"

# Raw String (ไม่ต้อง Escape อักขระพิเศษ)
let rawPath = r"C:\Program Files\Nash\bin"

# Triple-Quoted Multiline String
let doc = """
Line 1: Hello
Line 2: World
"""
```

#### Custom Operator Overloading
Nash อนุญาตให้สร้างตัวดำเนินการใหม่หรือ Overload ตัวดำเนินการเดิมสำหรับ Type ของผู้ใช้ได้:

```nash
type Vec2 = object
  x, y: float

proc `+`(a, b: Vec2): Vec2 =
  Vec2(x: a.x + b.x, y: a.y + b.y)

let v1 = Vec2(x: 1.0, y: 2.0)
let v2 = Vec2(x: 3.0, y: 4.0)
let v3 = v1 + v2
echo "v3: (", v3.x, ", ", v3.y, ")"
```

---

### 3.4 ฟังก์ชัน แลมบ์ดา และ UFCS (Procs, Lambdas & UFCS)

#### ไวยากรณ์การประกาศ Proc และ Func
- `proc`: ฟังก์ชันทั่วไป
- `func`: ฟังก์ชันบริสุทธิ์ (Pure function) ที่ถูก Type Checker ตรวจสอบอย่างเข้มงวด ห้ามมี Side-effect (เช่น ห้ามใช้ `echo`, ห้ามอ่าน/เขียนไฟล์, ห้ามติดต่อ I/O)
- `iterator`: ฟังก์ชันสร้างลำดับข้อมูลด้วย `yield`
- `converter`: ฟังก์ชันแปลงชนิดข้อมูลอัตโนมัติ

```nash
# Proc ทั่วไปพร้อม Default Parameter และ Return Value
proc greet(name: string = "User", times: int = 1): string =
  var res = ""
  for i in 1..times:
    res &= "Hello, " & name & "!\n"
  return res

# Func (Pure Function - ห้ามมี Side-effect)
func addInts(a, b: int): int =
  a + b

# Var Parameter (ส่งผ่านแบบ Pass-by-reference เพื่อแก้ไขค่าตัวแปรต้นทาง)
proc addInPlace(val: var int, amount: int) =
  val += amount

var x = 5
addInPlace(x, 10)
echo x # ผลลัพธ์: 15
```

#### Arrow Lambdas และ Anonymous Procs
```nash
let numbers = @[1, 2, 3, 4, 5]

# Arrow Lambda แบบย่อ
let doubled = numbers.map((n) => n * 2)

# Anonymous Proc แบบเต็ม
let filtered = numbers.filter(proc(n: int): bool = n mod 2 == 0)

echo "Doubled: ", doubled
echo "Filtered: ", filtered
```

#### Unified Function Call Syntax (UFCS)
Nash รองรับ UFCS ทำให้สามารถเรียกฟังก์ชันด้วยรูปแบบ `x.fn(y)` แทน `fn(x, y)` ได้ ช่วยให้การเขียนนิพจน์ลูกโซ่ (Chaining) อ่านง่ายและเป็นธรรมชาติ:

```nash
let text = "  nash scripting engine  "

# เรียกใช้งานผ่าน UFCS
let cleanText = text.strip().toUpper().replace("ENGINE", "LANGUAGE")
echo cleanText # ผลลัพธ์: "NASH SCRIPTING LANGUAGE"
```

---

### 3.5 โครงสร้างการควบคุม (Control Flow)

#### 1. Conditional Branches (`if / elif / else`)
สามารถใช้เป็นทั้ง Statement และ Expression:

```nash
# ใช้งานเป็น Expression
let score = 85
let grade = if score >= 80: "A" elif score >= 70: "B" else: "C"
echo "Grade: ", grade
```

#### 2. Pattern Matching (`case / of / else`)
รองรับการแมตช์ค่า Enum, Integer, String และ Range (`..`):

```nash
let num = 15
case num
of 1..9:
  echo "Single digit"
of 10..99:
  echo "Double digit"
else:
  echo "Other"
```

#### 3. Loops (`while` และ `for ... in`)

```nash
# while loop
var i = 0
while i < 3:
  echo "i: ", i
  i += 1

# for loop บน Range
for k in 1..3:
  echo "k: ", k

# for loop แบบนับก้าว (Zero-allocation countup / countdown)
for n in countup(0, 10, 2):
  echo "n: ", n

# for loop พร้อมกระจายค่า (pairs / enumerate / zip)
let names = @["Alice", "Bob", "Charlie"]
for idx, name in pairs(names):
  echo idx, ": ", name
```

#### 4. Block Expression และ Defer Block
- **Block Expression**: สามารถกำหนดฉลาก (Label) และส่งค่ากลับจากบล็อกได้
- **Defer Block**: ลงทะเบียนบล็อกโค้ดที่จะต้องทำงานเสมอเมื่อออกจากขอบเขตปัจจุบัน (Scope Exit)

```nash
# Defer Block สำหรับ Cleanup
proc processFile(filename: string) =
  echo "Opening file: ", filename
  defer:
    echo "Cleanup: File closed successfully."
  echo "Processing file data..."

processFile("data.txt")

# Block Expression พร้อม Labelled Break
let val = block myBlock:
  var sum = 0
  for i in 1..10:
    sum += i
    if sum > 20:
      break myBlock
  sum
```

---

### 3.6 ระบบจัดการข้อผิดพลาด (Exception Handling)

ลำดับชั้นของ Exception ใน Nash อ้างอิงโครงสร้างเดียวกับ Nim:
- `Exception`
  - `CatchableError` (`ValueError`, `IOError`, `OSError`, `KeyError`, `JsonParsingError`)
  - `Defect` (`DivByZeroDefect`, `IndexDefect`, `NilAccessDefect`)

```nash
try:
  let fileContent = readFile("non_existent_file.txt")
  let num = parseInt(fileContent.strip())
except IOError as e:
  echo "IO Error encountered: ", e.msg
except ValueError as e:
  echo "Value parsing error: ", e.msg
except:
  echo "Unknown exception caught!"
finally:
  echo "Execution completed."

# การส่ง Exception ใหม่
proc checkPositive(n: int) =
  if n <= 0:
    raise newException(ValueError, "Value must be positive!")
```

---

### 3.7 ระบบโมดูลและการนำเข้า (Module System)

สามารถนำเข้าไฟล์สคริปต์ Nash อื่นๆ ด้วยคำสั่ง `import`:

```nash
import mymodule
import "helpers/utils.nash"
```

---

## 4. ฟีเจอร์การเชื่อมต่อกับ Shell และการประมวลผลกระบวนการ (Shell Integration & Process API)

Nash มอบประสบการณ์ขั้นสุดยอดในการเขียนสคริปต์ระบบด้วยไวยากรณ์สัญลักษณ์ Shell สั้นกระชับ:

### 4.1 ไวยากรณ์เรียกใช้ Shell Command

| สัญลักษณ์ | คำอธิบาย | ชนิดข้อมูลที่คืนค่า |
| :--- | :--- | :--- |
| `!cmd args` | รันคำสั่ง Shell โดยแสดงผลลัพธ์ผ่าน Terminal โดยตรง | `int` (Exit Code) |
| `!?cmd args` | รันคำสั่ง Shell จับผลลัพธ์ stdout + stderr และ Exit code | `tuple[output: string, code: int]` |
| `$"cmd"` หรือ `$$"cmd"$$` | นิพจน์รันคำสั่ง Shell ดึงรหัส Exit Code | `int` |
| `""cmd""` หรือ `$"cmd"` | นิพจน์รันคำสั่ง Shell ดึงผลลัพธ์ Standard Output | `string` |
| `?"cmd"` หรือ `$"?"...""` | นิพจน์รันคำสั่ง Shell ดึงผลลัพธ์พร้อม Exit Code | `tuple[output: string, code: int]` |

```nash
# 1. รันคำสั่งตรงๆ แสดงผลออก Terminal
!ls -la /tmp

# 2. จับผลลัพธ์ Output ใส่ตัวแปร
let files = !find . -name "*.nash"
echo "Found files:\n", files

# 3. จับผลลัพธ์และ Exit Code พร้อมกัน
let (output, exitCode) = !?git status
if exitCode == 0:
  echo "Git output:\n", output
else:
  echo "Git command failed with code: ", exitCode

# 4. การแทรกค่าตัวแปรภาษา Nash เข้าไปในคำสั่ง Shell ({expr})
let targetDir = "src"
let matchPattern = "proc"
!grep -rn {matchPattern} {targetDir} | wc -l
```

---

### 4.2 การจัดการกระบวนการแบบ Asynchronous (Process API)

สำหรับงานที่ต้องควบคุม Background Process อย่างใกล้ชิด Nash มี Process API ครอบคลุมดังนี้:

```nash
# เริ่มต้น Background Process
let procHandle = startProcess("ping", @["-c", "5", "8.8.8.8"])

echo "Process PID: ", pid(procHandle)

# วนลูปอ่าน Output แบบ Non-blocking ระหว่างกระบวนการกำลังทำงาน
while running(procHandle):
  let outData = readStdout(procHandle)
  if outData.len > 0:
    stdout.write(outData)
  sleep(100)

# รอจนจบการทำงานและรับ Exit Code
let code = wait(procHandle)
echo "Process exited with code: ", code

# ปิด Resource Handle
close(procHandle)
```

---

## 5. สภาพแวดล้อมการทำงานแบบโต้ตอบ (Interactive REPL & IPython Features)

Interactive Shell ของ Nash มีฟีเจอร์ระดับเดียวกับ IPython รองรับการทำงานในแบบ 2D Multi-line Block Editing:

### 5.1 คีย์ลัดหลักใน REPL (Keyboard Shortcuts)

- **ลูกศร ขึ้น / ลง (Up / Down)**: ย้ายเคอร์เซอร์ระหว่างบรรทัดในบล็อกโค้ดหลายบรรทัด (เมื่ออยู่ที่บรรทัดบนสุด ลูกศรขึ้นจะทำหน้าที่ค้นหาประวัติคำสั่งล่วงหน้าแบบ Prefix Matching)
- **ลูกศร ซ้าย / ขวา (Left / Right)**: ย้ายเคอร์เซอร์ซ้าย-ขวา (หากอยู่ท้ายบรรทัด กดขวาเพื่อยอมรับข้อความแนะนำ Ghost Suggestion)
- **Ctrl+Left / Ctrl+Right** หรือ **Alt+B / Alt+F**: ย้ายเคอร์เซอร์ข้ามทีละคำ
- **Tab / Shift+Tab**: เติมคำสั่งอัตโนมัติ (Autocompletion) พร้อมเมนูป๊อปอัปให้เลือกรายการวนรอบ
- **Enter**: ขึ้นบรรทัดใหม่ในบล็อกคำสั่ง (หรือส่งรันคำสั่งเมื่ออยู่นอกบล็อก)
- **Alt+Enter**: สั่งประมวลผลบล็อกคำสั่งทันทีจากตำแหน่งใดๆ ในบล็อก
- **Ctrl+R**: ค้นหาประวัติคำสั่งย้อนหลัง (Reverse Incremental Search)
- **Ctrl+L**: ล้างหน้าจอ Terminal
- **Ctrl+C / Ctrl+D**: ยกเลิกการพิมพ์คำสั่งปัจจุบัน / ออกจาก REPL

---

### 5.2 ระบบ Numbered Cells และตัวแปรประวัติ (History Variables)

ทุกคำสั่งที่ประมวลผลใน REPL จะแสดงผลในรูป `In [N]:` และ `Out [N]:` พร้อมแสดงผลสีและ static type badge เช่น `# : int`

```nash
In [1]: 10 + 20
Out[1]: 30  # : int

In [2]: "Nash " & "Language"
Out[2]: "Nash Language"  # : string

# การอ้างอิงตัวแปรประวัติผลลัพธ์
In [3]: _1 + 100
Out[3]: 130  # : int

In [4]: _       # ผลลัพธ์ของ Out ล่าสุด (Out[3])
Out[4]: 130  # : int

In [5]: __      # ผลลัพธ์ย้อนหลัง 2 ลำดับ (Out[2])
Out[5]: "Nash Language"  # : string
```

---

### 5.3 การตรวจสอบสัญลักษณ์และชนิดข้อมูล (Introspection)

สามารถพิมพ์ `?obj` หรือ `obj?` หรือคำสั่ง `:type <expr>` เพื่อดูโครงสร้างข้อมูล Signature ฟิลด์ใน Object สมาชิก Enum หรือ Built-in Docstring ได้ทันที:

```nash
In [1]: ?readLine
Built-in:   readLine  [I/O]
Signature:  readLine(prompt: string = ""): string
Docstring:  Read a line of text from standard input.

In [2]: :type getCurrentDir()
string
```

---

### 5.4 คำสั่ง Colon & Magic Commands

คำสั่งพิเศษใน REPL สามารถพิมพ์นำหน้าด้วย `:` หรือ `%`:

- `:whos` / `%whos`: แสดงตารางสรุปตัวแปรทั้งหมดใน Session พร้อมชนิดข้อมูลและค่าปัจจุบัน
- `:procs` / `%procs`: แสดงรายชื่อฟังก์ชันของผู้ใช้ทั้งหมด
- `:types` / `%types`: แสดงรายชื่อชนิดข้อมูล Custom ทั้งหมด
- `:time <stmt>`: วัดเวลาประมวลผลของคำสั่งแบบ Wall-clock
- `:timeit <expr>`: ทำ Benchmark นิพจน์โดยคำนวณจำนวนรอบลูปให้อัตโนมัติ
- `:save <file.nash>`: บันทึกประวัติ Cell คำสั่งออกเป็นไฟล์สคริปต์
- `:load <file.nash>`: โหลดไฟล์สคริปต์มารันใน Session
- `:edit [file]`: เปิดโปรแกรมแก้ไขข้อความระบบ ($EDITOR) เพื่อเขียนโค้ดแล้วรันเมื่อบันทึก
- `:cd [dir]`, `:pwd`, `:ls`: จัดการโฟลเดอร์ทำงาน
- `:reset`: ล้าง State ตัวแปร และชนิดข้อมูลทั้งหมดใน Session
- `:full_help`: เปิดหน้าคู่มือฉบับเต็มใน Pager

---

## 6. อ้างอิงไลบรารีมาตรฐาน (Standard Library Reference)

### 6.1 การจัดการข้อความ (String Utilities)

```nash
let text = "  Hello, Nash Scripting!  "

echo text.strip()                     # "Hello, Nash Scripting!"
echo text.toLower()                   # "  hello, nash scripting!  "
echo text.toUpper()                   # "  HELLO, NASH SCRIPTING!  "
echo text.contains("Nash")           # true
echo "a,b,c".split(",")               # @["a", "b", "c"]
echo @["a", "b", "c"].join("-")        # "a-b-c"
echo "foo bar".replace("bar", "baz")   # "foo baz"
echo "nash.nim".endsWith(".nim")       # true
```

---

### 6.2 การประมวลผล Regular Expressions (`Regex`)

```nash
let pattern = re"(\w+)\s+(\d+)"
let target = "Item 100"

if match(target, pattern):
  echo "Matched!"

let searchResult = search(target, pattern)
if searchResult.found:
  echo "Matched Text: ", searchResult.text
  echo "Group 1: ", searchResult.groups[0] # "Item"
  echo "Group 2: ", searchResult.groups[1] # "100"

let allMatches = findAll("cat dog bird", re"\b\w{3}\b")
echo "All 3-letter words: ", allMatches # @["cat", "dog"]
```

---

### 6.3 การจัดการข้อมูล JSON (`JsonNode`)

```nash
# 1. Parse สตริง JSON เข้าสู่ JsonNode แบบ ไดนามิก
let jsonStr = """{"name": "Alice", "age": 30, "skills": ["Nim", "Nash"]}"""
let node = parseJson(jsonStr)

echo "Name: ", node["name"].getStr()
echo "Age:  ", node["age"].getInt()

# 2. แปลงสตริง JSON เข้าสู่ Typed Object โดยตรงด้วย fromJson
type UserProfile = object
  name: string
  age: int
  skills: seq[string]

let user = fromJson(jsonStr, UserProfile)
echo "Typed User Name: ", user.name
echo "Typed Skills:    ", user.skills

# 3. แปลงค่ากลับเป็น สตริง JSON
echo toJsonPretty(user)
```

---

### 6.4 การจัดการไฟล์และโฟลเดอร์ (File & Directory I/O)

```nash
# เขียนและอ่านไฟล์
writeFile("test.txt", "Hello Nash\nSecond Line\n")
appendFile("test.txt", "Third Line\n")

let content = readFile("test.txt")
let linesSeq = readLines("test.txt")

# ตรวจสอบและค้นหาไฟล์
if fileExists("test.txt"):
  echo "File size: ", fileSize("test.txt"), " bytes"
  echo "File mtime: ", fileMtime("test.txt")

# ท่องค้นหาไฟล์แบบ Recursive
let allNashFiles = walkDirRec(".", yieldDirs = false)
for f in allNashFiles:
  if f.endsWith(".nash"):
    echo "Found Nash script: ", f
```

---

### 6.5 ฟังก์ชันประมวลผลเชิงฟังก์ชัน (Functional Helpers)

```nash
let data = @[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]

# map, filter, foldl
let evens = data.filter((x) => x mod 2 == 0)
let squares = evens.map((x) => x * x)
let sum = squares.foldl(0, (acc, x) => acc + x)

echo "Evens:   ", evens
echo "Squares: ", squares
echo "Sum:     ", sum   # 220

# any, all, deduplicate, reversed
echo "Has negative? ", data.any((x) => x < 0) # false
echo "All positive? ", data.all((x) => x > 0) # true
echo "Reversed:     ", @[1, 2, 3].reversed() # @[3, 2, 1]
```

---

## 7. ตัวอย่างการใช้งานจริง (Real-World Use-Cases & Hands-On Examples)

### Use-Case 1: สคริปต์วิเคราะห์ Log File และสรุปรายงาน

```nash
# log_analyzer.nash
import "std/strutils"

type LogEntry = object
  timestamp: string
  level: string
  message: string

proc parseLogLine(line: string): LogEntry =
  let parts = line.split(" ")
  if parts.len >= 3:
    return LogEntry(timestamp: parts[0], level: parts[1], message: parts[2..<parts.len].join(" "))
  return LogEntry(timestamp: "", level: "UNKNOWN", message: line)

proc main() =
  let logFile = "app.log"
  if not fileExists(logFile):
    echo "Log file not found. Creating dummy log..."
    writeFile(logFile, "2026-11-25T10:00:00 INFO Server started\n2026-11-25T10:01:00 ERROR Database connection failed\n2026-11-25T10:02:00 WARN High memory usage\n2026-11-25T10:03:00 ERROR Timeout reached\n")

  let lines = readLines(logFile)
  var counts = {: }
  counts["INFO"] = 0
  counts["WARN"] = 0
  counts["ERROR"] = 0

  for line in lines:
    if line.isEmptyOrWhitespace(): continue
    let entry = parseLogLine(line)
    if counts.hasKey(entry.level):
      counts[entry.level] = counts[entry.level] + 1

  echo "=== Log Analysis Summary ==="
  for level, count in pairs(counts):
    echo level, ": ", count

main()
```

---

### Use-Case 2: สคริปต์สำรองข้อมูลและจัดการโฟลเดอร์อัตโนมัติ

```nash
# backup.nash

proc backupProject(srcDir, destDir: string) =
  if not dirExists(srcDir):
    echo "Source directory does not exist: ", srcDir
    return

  if not dirExists(destDir):
    createDir(destDir)

  let timestamp = !date "+%Y%m%d_%H%M%S"
  let archiveName = "backup_" & timestamp.strip() & ".tar.gz"
  let targetPath = destDir / archiveName

  echo &"Creating archive from {srcDir} -> {targetPath}..."
  let (outStr, code) = !?tar -czf {targetPath} -C {srcDir} .
  if code == 0:
    echo "Backup completed successfully!"
    echo "Archive size: ", fileSize(targetPath), " bytes"
  else:
    echo "Backup failed with error: ", outStr

backupProject(".", "backups")
```

---

### Use-Case 3: REST API / JSON Data Pipeline เข้าสู่ Typed Object

```nash
# json_pipeline.nash

type Config = object
  host: string
  port: int
  debug: bool
  allowedOrigins: seq[string]

proc loadConfig(path: string): Config =
  if not fileExists(path):
    let defaultConfigJson = """{
      "host": "127.0.0.1",
      "port": 8080,
      "debug": true,
      "allowedOrigins": ["localhost", "127.0.0.1"]
    }"""
    writeFile(path, defaultConfigJson)

  let rawJson = readFile(path)
  return fromJson(rawJson, Config)

let config = loadConfig("config.json")
echo "Loaded Configuration:"
echo "  Server: http://", config.host, ":", config.port
echo "  Debug:  ", config.debug
echo "  Origins: ", config.allowedOrigins.join(", ")
```

---

### Use-Case 4: System Monitor & Async Process Manager

```nash
# process_monitor.nash

proc monitorTask(cmd: string, durationMs: int) =
  echo "Starting async worker for command: ", cmd
  let p = startShell(cmd)
  
  let t0 = fileSize("/dev/null") # placeholder
  var elapsed = 0
  
  while running(p) and elapsed < durationMs:
    let chunk = readStdout(p)
    if chunk.len > 0:
      echo "[Worker Output]: ", chunk.strip()
    sleep(200)
    elapsed += 200

  if running(p):
    echo "Task timed out. Terminating process..."
    terminate(p)
    sleep(100)
    if running(p):
      kill(p)
    echo "Process killed."
  else:
    echo "Process completed cleanly with exit code: ", exitCode(p)
  close(p)

monitorTask("ping -c 3 127.0.0.1", 5000)
```

---

## 8. สรุปภาพรวม (Summary)

ภาษา **Nash** ผสมผสานจุดเด่นอันทรงพลังของการเขียนสคริปต์สไตล์ Nim เข้ากับเครื่องมือและโหมดการทำงานแบบโต้ตอบระดับเฟิร์สคลาส:
- **ปลอดภัยและรวดเร็ว**: ตรวจสอบ ชนิดข้อมูลล่วงหน้าก่อนรัน พร้อม Register-Slot VM และ Fast-ops
- **สะดวกสำหรับงานสคริปต์**: มี First-class Shell syntax (`!cmd`, `!?cmd`, `{expr}`) และคำสั่งจัดการ I/O ครบครัน
- **REPL ทรงพลัง**: 2D Multi-line Editor, Numbered Cells, Introspection (`?obj`), Magic Commands (`:whos`, `:timeit`) และ Autocompletion ที่ช่วยให้การพัฒนาทดสอบโค้ดเป็นไปอย่างราบรื่น
