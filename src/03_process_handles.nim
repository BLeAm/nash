# ==============================================================================
# 1c. Process handles (non-blocking pipes) & direct command execution
# ==============================================================================
type
  ProcHandle = ref object
    p: Process
    cmd: string
    outBuf: string
    errBuf: string
    outEof: bool
    errEof: bool
    exitCode: int

proc phWrap(p: Process, cmd: string, mergedErr: bool): ProcHandle =
  ProcHandle(p: p, cmd: cmd, exitCode: -1, errEof: mergedErr)

# Reads whatever is available on `fd` (waiting at most timeoutMs). Sets eof when closed.
proc phReadAvail(fd: FileHandle, timeoutMs: int, eof: var bool): string =
  if eof: return ""
  var pfd: posix.TPollfd
  pfd.fd = fd
  pfd.events = posix.POLLIN
  let r = posix.poll(addr pfd, 1, cint(timeoutMs))
  if r <= 0: return ""
  var buf = newString(8192)
  let n = posix.read(fd, addr buf[0], 8192)
  if n <= 0:
    eof = true
    return ""
  buf.setLen(int(n))
  buf

proc phDrain(h: ProcHandle) =
  while not h.outEof:
    let d = phReadAvail(h.p.outputHandle, 0, h.outEof)
    if d.len == 0: break
    h.outBuf.add(d)
  while not h.errEof:
    let d = phReadAvail(h.p.errorHandle, 0, h.errEof)
    if d.len == 0: break
    h.errBuf.add(d)

proc phTakeOut(h: ProcHandle): string =
  phDrain(h)
  result = h.outBuf
  h.outBuf = ""

proc phTakeErr(h: ProcHandle): string =
  phDrain(h)
  result = h.errBuf
  h.errBuf = ""

# Waits (up to timeoutMs) until stdout or stderr has data or reaches EOF, and buffers it.
proc phPoll(h: ProcHandle, timeoutMs: int) =
  var fds: array[2, posix.TPollfd]
  var which: array[2, int]
  var n = 0
  if not h.outEof:
    fds[n].fd = h.p.outputHandle
    fds[n].events = posix.POLLIN
    which[n] = 0
    inc n
  if not h.errEof:
    fds[n].fd = h.p.errorHandle
    fds[n].events = posix.POLLIN
    which[n] = 1
    inc n
  if n == 0:
    if timeoutMs > 0: sleep(min(timeoutMs, 2))
    return
  let r = posix.poll(addr fds[0], posix.Tnfds(n), cint(timeoutMs))
  if r <= 0: return
  for t in 0 ..< n:
    if fds[t].revents != 0:
      var buf = newString(8192)
      let got = posix.read(fds[t].fd, addr buf[0], 8192)
      if got <= 0:
        if which[t] == 0: h.outEof = true
        else: h.errEof = true
      else:
        buf.setLen(int(got))
        if which[t] == 0: h.outBuf.add(buf)
        else: h.errBuf.add(buf)

proc phReadAllOut(h: ProcHandle): string =
  while not h.outEof: phPoll(h, 100)
  result = h.outBuf
  h.outBuf = ""

proc phReadAllErr(h: ProcHandle): string =
  while not h.errEof: phPoll(h, 100)
  result = h.errBuf
  h.errBuf = ""

proc phRunning(h: ProcHandle): bool =
  if h.exitCode >= 0: return false
  if h.p.running: return true
  h.exitCode = h.p.peekExitCode()
  false

# Waits for exit while keeping the pipes drained (so the child never blocks on a full pipe).
# Returns the exit code, or -1 when timeoutMs >= 0 elapsed first.
proc phWait(h: ProcHandle, timeoutMs: int): int =
  let t0 = epochTime()
  while phRunning(h):
    if timeoutMs >= 0 and int((epochTime() - t0) * 1000) >= timeoutMs: return -1
    phPoll(h, 10)           # returns as soon as output arrives, otherwise after 10 ms
  phDrain(h)
  h.exitCode

proc phStart(cmd: string, args: seq[string], cwd: string, mergeErr: bool): ProcHandle =
  var opts = {poUsePath}
  if mergeErr: opts.incl(poStdErrToStdOut)
  try:
    let p = startProcess(cmd, workingDir = cwd, args = args, options = opts)
    return phWrap(p, cmd, mergeErr)
  except OSError as ex:
    rfail("Cannot start '" & cmd & "': " & ex.msg)

# ---- running shell command lines without paying for `bash -c` when not needed ----
const ShellOnlyWords = ["cd", "export", "source", ".", "eval", "exec", "set", "unset", "ulimit",
                        "alias", "unalias", "type", "command", "builtin", "exit", "read", "umask",
                        "wait", "jobs", "fg", "bg", "shopt", "declare", "local", "trap", ":",
                        "if", "for", "while", "until", "case", "function", "time", "[[", "!"]

# Splits a simple command line into argv. Returns @[] when the line needs a real shell
# (pipes, redirects, globs, variables, quoting tricks, shell builtins, ...).
proc shFastArgv(cmd: string): seq[string] =
  for c in cmd:
    if c in {'|', '&', ';', '<', '>', '(', ')', '$', '`', '\\', '*', '?', '[', ']', '{', '}',
             '~', '#', '!', '\n', '\r'}:
      return @[]
  var cur = ""
  var have = false
  var quote = '\x00'
  for c in cmd:
    if quote != '\x00':
      if c == quote: quote = '\x00'
      else: cur.add(c)
    elif c == '\'' or c == '"':
      quote = c
      have = true
    elif c == ' ' or c == '\t':
      if have or cur.len > 0:
        result.add(cur)
        cur = ""
        have = false
    else:
      cur.add(c)
  if quote != '\x00': return @[]
  if have or cur.len > 0: result.add(cur)
  if result.len == 0: return @[]
  if '=' in result[0] or result[0] in ShellOnlyWords: return @[]

var shellExeCache = ""

proc shellExe(): string =
  if shellExeCache.len == 0:
    shellExeCache = (if findExe("bash").len > 0: "bash" else: "sh")
  shellExeCache

proc shArgv(cmd: string): (string, seq[string]) =
  let fast = shFastArgv(cmd)
  if fast.len > 0: return (fast[0], fast[1 .. ^1])
  (shellExe(), @["-c", cmd])

proc stripTrailingNl(s: string): string =
  s.strip(leading = false, trailing = true, chars = {'\n', '\r'})

# $"cmd": run attached to the terminal, return the exit code
proc runShellExitCode(cmd: string): int =
  stdout.flushFile()
  let (exe, args) = shArgv(cmd)
  try:
    let p = startProcess(exe, args = args, options = {poUsePath, poParentStreams})
    result = p.waitForExit()
    p.close()
  except OSError:
    stderr.writeLine("nash: command not found: " & exe)
    result = 127

# $$"cmd": capture stdout (stderr goes to our stderr)
proc runShellOutput(cmd: string): string =
  stdout.flushFile()
  let (exe, args) = shArgv(cmd)
  try:
    let h = phWrap(startProcess(exe, args = args, options = {poUsePath}), exe, false)
    let outp = phReadAllOut(h)
    let errp = phReadAllErr(h)
    discard phWait(h, -1)
    h.p.close()
    if errp.len > 0:
      stderr.write(errp)
    return stripTrailingNl(outp)
  except OSError:
    stderr.writeLine("nash: command not found: " & exe)
    return ""

# $$?"cmd": capture stdout+stderr together plus the exit code
proc runShellBoth(cmd: string): (string, int) =
  stdout.flushFile()
  let (exe, args) = shArgv(cmd)
  try:
    let p = startProcess(exe, args = args, options = {poUsePath, poStdErrToStdOut})
    let outp = p.outputStream.readAll()
    let code = p.waitForExit()
    p.close()
    return (stripTrailingNl(outp), code)
  except OSError:
    return ("nash: command not found: " & exe, 127)

