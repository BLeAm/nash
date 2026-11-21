# ==============================================================================
# 1. Diagnostics & Exceptions
# ==============================================================================
type
  NashCompileError = object of CatchableError
    line: int
    file: string

  NashRuntimeError = object of CatchableError
    line: int

proc cfail(kind, msg: string, line = 0, file = "") {.noreturn.} =
  let loc = (if file.len > 0: extractFilename(file) & ":" else: "") &
            (if line > 0: $line else: "")
  var e = newException(NashCompileError, "[" & kind & (if loc.len > 0: " " & loc else: "") & "] " & msg)
  e.line = line
  e.file = file
  raise e

proc rfail(msg: string, line = 0) {.noreturn.} =
  var e = newException(NashRuntimeError, if line > 0: "[RuntimeError line " & $line & "] " & msg else: msg)
  e.line = line
  raise e

