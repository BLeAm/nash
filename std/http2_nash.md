# คู่มือการใช้งาน `http2.nash` (HTTP/2 & Browser-Grade HTTP Client for Nash)

`http2.nash` คือไลบรารี HTTP Client สำหรับภาษา **Nash** ที่ออกแบบมาเพื่อการเชื่อมต่อเว็บยุคใหม่อย่างครบวงจร โดยใช้ `curl` เป็นเอนจินเบื้องหลัง รองรับ **HTTP/2 และ HTTP/3**, การจำลองส่วนหัวของเบราว์เซอร์ (Browser Client Hints & Fetch Metadata), การจัดการ Cookie อัตโนมัติ, การอัปโหลดไฟล์แบบ Multipart และการเข้ารหัส URL ภาษาไทย/UTF-8 ตามมาตรฐาน RFC 3986

---

## สารบัญ
1. [การติดตั้งและการนำเข้า (Setup & Import)](#1-การติดตั้งและการนำเข้า-setup--import)
2. [เริ่มต้นใช้งานอย่างรวดเร็ว (Quick Start)](#2-เริ่มต้นใช้งานอย่างรวดเร็ว-quick-start)
3. [โครงสร้างข้อมูลหลัก (Core Types)](#3-โครงสร้างข้อมูลหลัก-core-types)
4. [การตั้งค่า Request (`CRequestOptions`)](#4-การตั้งค่า-request-crequestoptions)
5. [การจัดการ Headers และ Query Parameters](#5-การจัดการ-headers-และ-query-parameters)
6. [ฟังก์ชันการส่ง Request ทั้งหมด (HTTP Methods)](#6-ฟังก์ชันการส่ง-request-ทั้งหมด-http-methods)
7. [การส่งข้อมูล: JSON, Form URL-Encoded และ Multipart File Upload](#7-การส่งข้อมูล-json-form-url-encoded-และ-multipart-file-upload)
8. [การจัดการ Response (`CResponse`) และ Error Handling](#8-การจัดการ-response-cresponse-และ-error-handling)
9. [ตัวอย่างการใช้งานขั้นสูง (Real-World Recipes)](#9-ตัวอย่างการใช้งานขั้นสูง-real-world-recipes)
10. [ข้อควรรู้และแนวทางปฏิบัติที่ดี (Best Practices)](#10-ข้อควรรู้และแนวทางปฏิบัติที่ดี-best-practices)

---

## 1. การติดตั้งและการนำเข้า (Setup & Import)

### ข้อกำหนดของระบบ
* ตัวแปลภาษา **Nash**
* โปรแกรม **`curl`** ติดตั้งอยู่ในระบบ (Linux, macOS และ Windows 10/11 มีติดตั้งมาให้เป็นมาตรฐานอยู่แล้ว)
* *(ทางเลือก)* หากต้องการยิงเว็บไซต์ที่มีระบบป้องกันบอทขั้นสูง (เช่น Cloudflare TLS Fingerprinting) สามารถติดตั้ง **`curl-impersonate`** และระบุ path ผ่านตัวเลือก `curlBin` ได้ทันที

### การเรียกใช้งานในสคริปต์ Nash
วางไฟล์ `http2.nash` ไว้ในโฟลเดอร์เดียวกับสคริปต์ของคุณ (หรือใน library path ของ Nash) แล้วนำเข้าด้วยคำสั่ง `include` หรือ `import`:

```nim
# กรณีใช้งานไฟล์โดยตรงในโปรเจกต์
include http2

# หรือกรณีนำเข้าเป็นโมดูล (ต้องมีการประกาศ export * ใน http2.nash)
# import http2
```

---

## 2. เริ่มต้นใช้งานอย่างรวดเร็ว (Quick Start)

ตัวอย่างการดึงข้อมูลหน้าเว็บและเรียกใช้งาน REST API พื้นฐาน:

```nim
include http2

# 1. ส่ง GET Request แบบง่ายที่สุด (ใช้ HTTP/2 และ Chrome Headers อัตโนมัติ)
let res = httpGet("https://httpbin.org/get")

if res.ok:
  echo "สถานะ: " & $res.statusCode
  echo "Content-Type: " & res.getHeader("content-type")
  echo "เนื้อหาตอบกลับ:\n" & res.text
else:
  echo "เกิดข้อผิดพลาด: " & res.error & " (HTTP " & $res.statusCode & ")"
```

---

## 3. โครงสร้างข้อมูลหลัก (Core Types)

### `HttpMethod` (Enum)
ระบุเมธอดของ HTTP Request:
* `hmGet` (`"GET"`)
* `hmPost` (`"POST"`)
* `hmPut` (`"PUT"`)
* `hmDelete` (`"DELETE"`)
* `hmPatch` (`"PATCH"`)
* `hmHead` (`"HEAD"`)

### `HeaderItem` (Object)
เก็บคู่คีย์และค่าสำหรับ Header หรือ Query Parameter:
```nim
type HeaderItem = object
  key: string
  val: string
```

### `FormField` (Object)
เก็บข้อมูลฟิลด์สำหรับ Multipart Form (`-F`):
```nim
type FormField = object
  key: string
  val: string
  isFile: bool   # true = อัปโหลดไฟล์จาก path ใน val, false = ส่งข้อความธรรมดา
```

### `CResponse` (Object)
ผลลัพธ์ที่ได้จากการส่ง HTTP Request:
```nim
type CResponse = object
  text: string               # เนื้อหา Response Body (จะเป็น "" หากใช้ httpDownload / outFile)
  statusCode: int            # รหัสสถานะ HTTP เช่น 200, 404, 500 (เป็น 0 หากเชื่อมต่อไม่ได้)
  headers: seq[HeaderItem]   # รายการ Response Headers ทั้งหมด (key เป็นตัวพิมพ์เล็กทั้งหมด)
  error: string              # ข้อความแจ้งเตือนหรือ Error กรณีเกิดปัญหา
  ok: bool                   # true เมื่อ statusCode อยู่ในช่วง 200..299
```

---

## 4. การตั้งค่า Request (`CRequestOptions`)

คุณสามารถสร้างออบเจกต์ตั้งค่าด้วย `newCRequestOptions(...)` โดยระบุเฉพาะพารามิเตอร์ที่ต้องการเปลี่ยนจากค่าเริ่มต้น:

```nim
var opts = newCRequestOptions(
  curlBin = "curl",                # เปลี่ยนเป็น "curl_chrome116" ได้ถ้ามี curl-impersonate
  httpVersion = "2",               # รองรับ "1.0", "1.1", "2", "3" (ค่าเริ่มต้น: "2")
  userAgent = "Mozilla/5.0 ...",   # ค่าเริ่มต้น: Chrome 131 บน Windows 10
  accept = "text/html,...",        # ค่า Header: Accept
  acceptLang = "en-US,en;q=0.9,th;q=0.8",
  acceptEncoding = "gzip, deflate, br, zstd",
  browserHeaders = true,           # เติม Sec-CH-UA และ Sec-Fetch-* อัตโนมัติ (ค่าเริ่มต้น: true)
  compressed = true,               # บีบอัดและแตกไฟล์ gzip/br อัตโนมัติ (ค่าเริ่มต้น: true)
  followRedirects = true,          # ตาม HTTP 301/302/307/308 อัตโนมัติ (ค่าเริ่มต้น: true)
  maxRedirects = 10,               # จำนวนครั้งสูงสุดในการตาม Redirect (ค่าเริ่มต้น: 10)
  timeoutSec = 30,                 # เวลารอสูงสุดทั้งหมดของ Request ในหน่วยวินาที (ค่าเริ่มต้น: 30)
  connectTimeoutSec = 10,          # เวลารอเชื่อมต่อ Server สูงสุดในหน่วยวินาที (ค่าเริ่มต้น: 10)
  insecure = false,                # true = ข้ามการตรวจสอบ SSL Certificate (-k)
  proxy = "",                      # เช่น "http://127.0.0.1:8080" หรือ "socks5://127.0.0.1:9050"
  outFile = "",                    # ระบุ path เพื่อบันทึก Body ลงไฟล์โดยตรง (-o)
  cookieJar = ""                   # ระบุ path ไฟล์สำหรับอ่านและบันทึก Cookies อัตโนมัติ
)
```

> **หมายเหตุสำคัญเกี่ยวกับ `browserHeaders`:**
> * เมื่อใช้ `httpGet`, `httpPost`, `httpPut`, `httpDelete` ค่าเริ่มต้น `browserHeaders` จะเป็น `true` เพื่อจำลองการเปิดหน้าเว็บจาก Chrome
> * เมื่อใช้ `httpPostJson` และ `httpPostForm` ไลบรารีจะปรับ `browserHeaders = false` ให้อัตโนมัติ เพื่อให้เหมาะสมกับการเรียก API และไม่ส่ง Header ของการเปิดหน้า HTML ปะปนไป

---

## 5. การจัดการ Headers และ Query Parameters

### การเพิ่มหรือแก้ไข Request Header (`setHeader`)
`setHeader` จะตรวจสอบชื่อ Header แบบ **ไม่สนใจตัวพิมพ์เล็ก-ใหญ่ (Case-Insensitive)** หากมี Header ชื่อนั้นอยู่แล้วจะเขียนทับค่าเดิมให้ทันที:

```nim
var opts = newCRequestOptions()
opts.setHeader("Authorization", "Bearer my-secret-token")
opts.setHeader("X-Custom-ID", "12345")

# เขียนทับ User-Agent เริ่มต้นของเบราว์เซอร์
opts.setHeader("user-agent", "MyNashBot/1.0")
```

### การเพิ่ม Query Parameters (`setParam`)
ไม่ต้องต่อสตริง `?a=1&b=2` เองให้เสี่ยง URL พัง `setParam` จะเข้ารหัส **UTF-8 Percent-Encoding (RFC 3986)** ให้โดยอัตโนมัติ (รองรับภาษาไทย, ช่องว่าง, เครื่องหมาย `&`, `+`, `=` และ Emoji):

```nim
var opts = newCRequestOptions()
opts.setParam("search", "เขียนโปรแกรมภาษา Nash")
opts.setParam("category", "tools & utilities")
opts.setParam("page", "1")

# URL ที่ส่งจริงจะเป็น:
# https://example.com/api?search=%E0%B9%80%E0%B8%82%E0%B8%B5%E0%B8%A2%E0%B8%99...&category=tools%20%26%20utilities&page=1
let res = httpGet("https://example.com/api", opts)
```
*(หาก URL ต้นทางมี `?` อยู่แล้ว เช่น `https://example.com/api?v=2` ไลบรารีจะเชื่อมพารามิเตอร์ใหม่ด้วย `&` ให้โดยอัตโนมัติ)*

### การอ่าน Response Headers (`getHeader` และ `getHeaders`)
ชื่อ Header ใน `CResponse` จะถูกแปลงเป็นตัวพิมพ์เล็กทั้งหมด แต่คุณสามารถค้นหาด้วยตัวพิมพ์เล็กหรือใหญ่ก็ได้:

```nim
let res = httpGet("https://httpbin.org/response-headers?Set-Cookie=a=1&Set-Cookie=b=2")

# 1. ดึงค่าแรกที่พบ (สามารถระบุ defaultVal กรณีไม่พบ Header ได้)
let contentType = res.getHeader("Content-Type", "text/plain")
let serverName = res.getHeader("Server", "unknown")

# 2. ดึงค่าทั้งหมดกรณีมี Header ชื่อซ้ำกันหลายบรรทัด (เช่น Set-Cookie)
let cookies = res.getHeaders("Set-Cookie")
for ck in cookies:
  echo "พบ Cookie: " & ck
```

---

## 6. ฟังก์ชันการส่ง Request ทั้งหมด (HTTP Methods)

### 1. `httpGet`
ส่ง `GET` Request:
```nim
let res = httpGet("https://api.example.com/users")
# หรือส่งพร้อม options
let res2 = httpGet("https://api.example.com/users", opts)
```

### 2. `httpPost`
ส่ง `POST` Request พร้อม Raw Body:
```nim
let res = httpPost("https://api.example.com/webhook", "raw text payload", opts)
```

### 3. `httpPostJson`
ส่ง `POST` Request พร้อม JSON String (ตั้งค่า `Content-Type: application/json` และ `Accept: application/json` ให้อัตโนมัติ):
```nim
let jsonStr = "{\"name\":\"Somchai\",\"role\":\"admin\"}"
let res = httpPostJson("https://api.example.com/users", jsonStr)
```

### 4. `httpPostForm`
ส่ง `POST` Request แบบ `multipart/form-data` สำหรับฟอร์มทั่วไปและการอัปโหลดไฟล์:
```nim
var opts = newCRequestOptions()
opts.addFormField("username", "somchai")
opts.addFormFile("avatar", "./profile.jpg")
let res = httpPostForm("https://api.example.com/profile", opts)
```

### 5. `httpPut`
ส่ง `PUT` Request สำหรับอัปเดตข้อมูล:
```nim
var opts = newCRequestOptions()
opts.setHeader("Content-Type", "application/json")
let res = httpPut("https://api.example.com/users/42", "{\"role\":\"editor\"}", opts)
```

### 6. `httpDelete`
ส่ง `DELETE` Request สำหรับลบข้อมูล:
```nim
let res = httpDelete("https://api.example.com/users/42", opts)
```

### 7. `httpDownload`
ดาวน์โหลดไฟล์ (ทั้งรูปภาพ, PDF, ZIP, วิดีโอ หรือไฟล์ขนาดใหญ่) บันทึกลงดิสก์โดยตรงโดยไม่โหลดเข้าตัวแปร `res.text`:
```nim
let res = httpDownload("https://example.com/archive.zip", "./downloads/archive.zip")
if res.ok:
  echo "ดาวน์โหลดสำเร็จ!"
```

### 8. `httpRequest` (Core Function)
ฟังก์ชันหลักสำหรับควบคุมทุกเมธอดด้วยตนเอง (เช่น `hmPatch` หรือ `hmHead`):
```nim
let resHead = httpRequest(hmHead, "https://example.com/large-video.mp4")
echo "ขนาดไฟล์ (Bytes): " & resHead.getHeader("content-length")

var patchOpts = newCRequestOptions()
patchOpts.setHeader("Content-Type", "application/json")
let resPatch = httpRequest(hmPatch, "https://api.example.com/items/1", "{\"active\":true}", patchOpts)
```

---

## 7. การส่งข้อมูล: JSON, Form URL-Encoded และ Multipart File Upload

### การส่งข้อมูล JSON ร่วมกับ `parseJson` / `toJson` ของ Nash
```nim
include http2

# สร้างข้อมูลจาก Table หรือ Object ของ Nash แล้วแปลงเป็น JSON
var payload = {"title": "สวัสดี Nash", "published": "true"}
let res = httpPostJson("https://httpbin.org/post", toJson(payload))

if res.ok:
  let data = parseJson(res.text)
  echo "URL ปลายทาง: " & data["url"].getStr()
```

### การส่งข้อมูลแบบ `application/x-www-form-urlencoded` (เช่น Login Form)
สำหรับฟอร์มเว็บมาตรฐานที่รับค่าเป็น `key1=val1&key2=val2`:
```nim
var opts = newCRequestOptions()
opts.setHeader("Content-Type", "application/x-www-form-urlencoded")

let formBody = "username=" & urlEncode("admin@example.com") &
               "&password=" & urlEncode("p@ssw0rd&123!")

let res = httpPost("https://example.com/login", formBody, opts)
```

### การอัปโหลดไฟล์หลายไฟล์พร้อมข้อมูล (`multipart/form-data`)
```nim
var opts = newCRequestOptions()
opts.addFormField("document_title", "รายงานประจำปี 2026")
opts.addFormField("department", "Engineering")
opts.addFormFile("pdf_file", "./docs/report_2026.pdf")
opts.addFormFile("cover_image", "./images/cover.png")

let res = httpPostForm("https://httpbin.org/post", opts)
```

---

## 8. การจัดการ Response (`CResponse`) และ Error Handling

ในการเขียนสคริปต์ใช้งานจริง ควรตรวจสอบสถานะตามลำดับดังนี้:
1. **`res.statusCode == 0`**: เชื่อมต่อ Server ไม่ได้ (เช่น DNS ผิด, ไม่มีอินเทอร์เน็ต, Connection Refused หรือ Timeout) รายละเอียดจะอยู่ใน `res.error`
2. **`not res.ok` (`statusCode < 200` หรือ `>= 300`)**: เชื่อมต่อได้ แต่ Server ตอบกลับเป็น Error เช่น `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `429 Too Many Requests`, `500 Internal Server Error`
3. **`res.ok` (`200..299`)**: ทำงานสำเร็จ สามารถนำ `res.text` ไปประมวลผลต่อได้

```nim
let res = httpGet("https://api.example.com/data")

if res.statusCode == 0:
  echo "[Network Error] ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้: " & res.error
elif not res.ok:
  echo "[HTTP Error] เซิร์ฟเวอร์ปฏิเสธคำขอ รหัสสถานะ: " & $res.statusCode
  echo "รายละเอียดจากเซิร์ฟเวอร์: " & res.text
else:
  echo "[Success] ได้รับข้อมูลความยาว " & $res.text.len & " ตัวอักษร"
```

---

## 9. ตัวอย่างการใช้งานขั้นสูง (Real-World Recipes)

### Recipe 1: การรักษา Session การล็อกอินด้วย Cookie Jar
เมื่อกำหนด `cookieJar` ไลบรารีจะสั่งให้ `curl` อ่าน Cookie เก่าก่อนยิง (`-b`) และบันทึก Cookie ใหม่ที่ Server ส่งกลับมาลงไฟล์ (`-c`) โดยอัตโนมัติ:

```nim
include http2

let sessionFile = "my_session_cookies.txt"
var sessionOpts = newCRequestOptions(cookieJar = sessionFile)

# ขั้นตอนที่ 1: ยิง Login (Server จะส่ง Set-Cookie กลับมาเก็บใน my_session_cookies.txt)
let loginBody = "user=alice&pass=123456"
sessionOpts.setHeader("Content-Type", "application/x-www-form-urlencoded")
let resLogin = httpPost("https://httpbin.org/cookies/set?session_id=tok_998877", loginBody, sessionOpts)

# ขั้นตอนที่ 2: เข้าหน้า Dashboard (Cookie session_id=tok_998877 จะถูกส่งไปด้วยอัตโนมัติ)
var dashOpts = newCRequestOptions(cookieJar = sessionFile)
let resDash = httpGet("https://httpbin.org/cookies", dashOpts)
echo "ข้อมูลในหน้า Dashboard: " & resDash.text

# ลบไฟล์ session เมื่อเลิกใช้งาน
if fileExists(sessionFile):
  removeFile(sessionFile)
```

### Recipe 2: การดึงหน้าเว็บและแยกข้อมูล HTML ร่วมกับ HTML DOM ของ Nash
Nash มีความสามารถในการ parse HTML และใช้ CSS Selector ในตัว เมื่อนำมาใช้คู่กับ `http2.nash` จะทำ Web Scraping ได้ในไม่กี่บรรทัด:

```nim
include http2

let res = httpGet("https://example.com")
if res.ok:
  let doc = parseHtml(res.text)
  let title = doc.selectFirst("h1").text()
  echo "หัวข้อหน้าเว็บ: " & title

  for link in doc.select("a"):
    echo "- " & link.text() & " -> " & link.attr("href")
```

### Recipe 3: การตั้งค่า Retry อัตโนมัติเมื่อเจอ Rate Limit (429) หรือ Network สะดุด
```nim
include http2

proc httpGetWithRetry(url: string, maxRetries: int = 3, delayMs: int = 1000): CResponse =
  var attempt = 0
  while attempt < maxRetries:
    attempt += 1
    result = httpGet(url)
    if result.ok:
      return result
    # หยุดลองใหม่หากเป็น Error ฝั่ง Client ที่แก้ไม่ได้ (ยกเว้น 429 Too Many Requests)
    if result.statusCode >= 400 and result.statusCode < 500 and result.statusCode != 429:
      return result
    if attempt < maxRetries:
      echo "ครั้งที่ " & $attempt & " ไม่สำเร็จ (HTTP " & $result.statusCode & ") รอ " & $delayMs & "ms..."
      sleep(delayMs * attempt)

let res = httpGetWithRetry("https://httpbin.org/status/200")
echo "ผลลัพธ์สุดท้าย: " & $res.statusCode
```

### Recipe 4: การใช้งานร่วมกับ `curl-impersonate` เพื่อหลบการตรวจจับ TLS Fingerprint
หากต้องการยิงเว็บไซต์ที่ตรวจสอบ JA3/JA4 TLS Handshake ให้ระบุชื่อไบนารีของ `curl-impersonate` ผ่าน `curlBin`:

```nim
var stealthOpts = newCRequestOptions(
  curlBin = "curl_chrome116",   # หรือ path เต็ม เช่น "/usr/local/bin/curl_chrome116"
  httpVersion = "2",
  browserHeaders = true
)

let res = httpGet("https://protected-site.example.com", stealthOpts)
```

---

## 10. ข้อควรรู้และแนวทางปฏิบัติที่ดี (Best Practices)

1. **การจัดการ Body ขนาดใหญ่ (> 2,000 ตัวอักษร):**
   ไลบรารีมีระบบป้องกันข้อจำกัดความยาว Command Line ของระบบปฏิบัติการ (โดยเฉพาะ Windows ที่จำกัดความยาวคำสั่ง) หาก `body.len > 2000` ไลบรารีจะเขียนข้อมูลลงไฟล์ชั่วคราว (`nash_http_body_<timestamp>_<seq>.tmp`) ส่งให้ `curl` ผ่าน `--data-binary @file` และลบไฟล์ทิ้งอัตโนมัติทันทีที่ทำงานเสร็จ คุณสามารถส่ง JSON หรือข้อความขนาดหลายเมกะไบต์ได้โดยไม่ต้องกังวล
2. **การตาม Redirect (`-L`) กับ Headers:**
   เมื่อเปิด `followRedirects = true` และเซิร์ฟเวอร์มีการ Redirect หลายทอด (เช่น `301 -> 302 -> 200`) `curl` จะพ่น Header ออกมาทุกทอด `http2.nash` จะคัดแยกเฉพาะ **Header บล็อกสุดท้าย (ของหน้าปลายทาง)** มาใส่ใน `res.headers` และ `res.statusCode` ให้โดยอัตโนมัติ
3. **ความปลอดภัยของไฟล์ Cookie Jar:**
   หากเปิดใช้งาน `cookieJar` ไฟล์คุกกี้จะถูกบันทึกลงดิสก์ในรูปแบบข้อความธรรมดา (Netscape Cookie Format) ควรเก็บไว้ในโฟลเดอร์ชั่วคราวหรือลบออกด้วย `removeFile(...)` เมื่อจบการทำงานหากมีข้อมูล Token ที่ละเอียดอ่อน
4. **ความแตกต่างจาก Async HTTP Client:**
   เนื่องจาก `http2.nash` ทำงานแบบ Synchronous ผ่านโปรเซส `curl` แต่ละครั้งที่เรียกฟังก์ชันจะรอจนกว่า Request นั้นจะเสร็จสมบูรณ์ จึงเหมาะอย่างยิ่งสำหรับงาน Scripting, CLI Tools, Automation, API Integration และ Web Scraping ที่ต้องการความเสถียรและ TLS Fingerprint ระดับเบราว์เซอร์จริง