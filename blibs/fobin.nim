import std/[
  streams,
  os,
  strutils
]

proc isBinaryFile(path: string, sampleSize = 8192): bool =
  var fs = newFileStream(path, fmRead)
  if fs == nil:
    #raise newException(IOError, "Cannot open file: " & path)
    return true
  defer: fs.close()

  var buf = newSeq[byte](sampleSize)
  let bytesRead = fs.readData(addr buf[0], sampleSize)
  if bytesRead <= 0:
    return false # ไฟล์ว่างเปล่า ถือว่าเป็น text ได้

  for i in 0 ..< bytesRead:
    let b = buf[i]
    # เจอ null byte มักเป็นไฟล์ binary (ยกเว้นบาง encoding เช่น UTF-16)
    if b == 0'u8:
      return true
    # อักขระควบคุมที่ไม่ใช่ TAB (9), LF (10), CR (13)
    if b < 32'u8 and b notin {9'u8, 10'u8, 13'u8}:
      return true

  return false

when isMainModule:
  var
    filename = try:commandLineParams()[0] except: ""

    resultList:seq[string] = @[]
    files = block:
      var
        data = readFile(filename)
        res = data.splitLines
      res
  for f in files:
    if f.isBinaryFile: continue
    resultList.add f
  writeFile(filename, resultList.join("\n"))
  
