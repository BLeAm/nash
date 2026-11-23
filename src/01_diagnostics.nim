# ==============================================================================
# 1. Diagnostics & Exceptions
# ==============================================================================
type
  NashCompileError = object of CatchableError
    line: int
    file: string

  NashRuntimeError = object of CatchableError
    line: int
    excType: string      # Nash exception type name ("" = generic runtime error)
    bareMsg: string      # message without the "[RuntimeError line N]" prefix

proc cfail(kind, msg: string, line = 0, file = "") {.noreturn.} =
  let loc = (if file.len > 0: extractFilename(file) & ":" else: "") &
            (if line > 0: $line else: "")
  var e = newException(NashCompileError, "[" & kind & (if loc.len > 0: " " & loc else: "") & "] " & msg)
  e.line = line
  e.file = file
  raise e

proc rfail(msg: string, line = 0, exc = "") {.noreturn.} =
  var e = newException(NashRuntimeError, if line > 0: "[RuntimeError line " & $line & "] " & msg else: msg)
  e.line = line
  e.excType = exc
  e.bareMsg = msg
  raise e

