# ==============================================================================
# 1. Diagnostics & Exceptions
# ==============================================================================
type
  # A source range (roadmap 28, L0). Lines and columns are 1-based, columns count BYTES, the end is exclusive.
  # `sLine == 0` means "unknown" (nodes and tokens made by the program itself).
  Span = object
    sLine, sCol, eLine, eCol: int32

  NashCompileError = object of CatchableError
    line: int
    file: string
    span: Span          # where the error is; unknown = only `line` is valid. Not part of the message text.

  NashRuntimeError = object of CatchableError
    line: int
    excType: string      # Nash exception type name ("" = generic runtime error)
    bareMsg: string      # message without the "[RuntimeError line N]" prefix

proc cfail(kind, msg: string, line = 0, file = "", span = Span()) {.noreturn.} =
  let loc = (if file.len > 0: extractFilename(file) & ":" else: "") &
            (if line > 0: $line else: "")
  var e = newException(NashCompileError, "[" & kind & (if loc.len > 0: " " & loc else: "") & "] " & msg)
  e.line = line
  e.file = file
  e.span = span
  raise e

proc rfail(msg: string, line = 0, exc = "") {.noreturn.} =
  var e = newException(NashRuntimeError, if line > 0: "[RuntimeError line " & $line & "] " & msg else: msg)
  e.line = line
  e.excType = exc
  e.bareMsg = msg
  raise e

