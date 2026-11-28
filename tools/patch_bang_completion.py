#!/usr/bin/env python3
"""
Tab completion for the shell escape at the start of a REPL line:  !git sta<Tab>   !ls ~/Do<Tab>   !echo $HO<Tab>
(also `!?cmd`).

  * command names  -> bash -c 'compgen -c -- <prefix>'   (first word, after | ; & ( and after sudo/env/xargs/...)
  * $VARIABLES     -> bash -c 'compgen -v -- <prefix>'
  * everything else -> file names, natively (completeFilePath), escaped for the shell
  * no bash process is started for the grey ghost hint (it is recomputed on every key press)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-bang-completion",
          title="Tab completion for !cmd (commands and variables from bash, native file names)",
          requires=["claude-builtin-named-args"])   # only because both patches bump the revision line of ARCHITECTURE.md

# base commit seen by the author: not known (snapshot = code.txt + ARCHITECTURE.md rev 16, 98 tests)

p.edit("src/19_completion.nim", "shell-escape completion helpers before getCompletions",
r"""proc getCompletions(line: string, cursor: int, tc: TypeChecker): tuple[replaceStart: int, matches: seq[string]] =
""",
r"""# ---- `!cmd` / `!?cmd` completion ----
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

proc getCompletions(line: string, cursor: int, tc: TypeChecker): tuple[replaceStart: int, matches: seq[string]] =
""")

p.edit("src/19_completion.nim", "hook: lines starting with ! or !? use shell-escape completion",
r"""  # 1. Colon or Magic commands at start of line
""",
r"""  # 0. Shell escape `!cmd` / `!?cmd` at the start of the line
  if trimmedHead.startsWith("!") and not trimmedHead.startsWith("!="):
    let bangEnd = leadLen + (if trimmedHead.startsWith("!?"): 2 else: 1)
    return completeShellEscape(head, bangEnd)

  # 1. Colon or Magic commands at start of line
""")

p.edit("src/20_line_editor.nim", "ghost hint must not start bash",
r"""  let (repStart, matches) = getCompletions(buf, buf.len, tc)
  if matches.len > 0 and repStart < buf.len:
""",
r"""  var repStart = 0
  var matches: seq[string]
  shellCompletionAllowed = false      # CONTRACT(20->19): no bash process for the ghost hint
  try:
    (repStart, matches) = getCompletions(buf, buf.len, tc)
  finally:
    shellCompletionAllowed = true
  if matches.len > 0 and repStart < buf.len:
""")

# ---------------------------------------------------------------- docs (rule R8)
A = "ARCHITECTURE.md"
p.edit(A, "revision line", "**Revision 17** (2026-11-28).", "**Revision 18** (2026-11-28).")
p.edit(A, "history entry",
"tests n130-n135. If you were given an older revision",
"tests n130-n135;\nrev 18 = `!cmd` Tab completion (13, 15, 17). If you were given an older revision")
p.edit(A, "section 13 wishlist",
"* Wishlist for this side (not done, or not working yet): `!` completion from bash\n"
"  (`bash -c 'compgen -c -- <prefix>'`, `compgen -f` for paths), and a complete `:full_help` manual.",
"* Done: `!cmd` / `!?cmd` completion at the start of a line (`completeShellEscape`, 19): command names (first word, after `| ; & (` and after\n"
"  `sudo`/`env`/`xargs`/...) from `bash -c 'compgen -c -- <prefix>'`, `$VAR` from `compgen -v`, file names natively (`completeFilePath`, escaped\n"
"  for the shell). The ghost hint never starts bash (`shellCompletionAllowed`, 19/20). Not done: per-command programmable completion\n"
"  (git subcommands, `--options`), and `!` inside an expression (`var x = !ls<Tab>`). It cannot be covered by `run_tests.py`; check by hand:\n"
"  `!gi<Tab>`, `!ls ~/<Tab>`, `!echo $HO<Tab>`, `!ls | gre<Tab>`, `!cat my\\ f<Tab>`.\n"
"* Wishlist for this side (not done, or not working yet): a complete `:full_help` manual.")
p.edit(A, "section 15 planned order",
"Tab menu, `!` completion,\n`:full_help` manual",
"Tab menu,\n`:full_help` manual")
p.edit(A, "decision log",
"same lowering as user procs |",
"same lowering as user procs |\n"
"| `!cmd` completion takes command/variable names from `bash -c 'compgen ...'` and file names from the native `completeFilePath`; the ghost hint skips bash | the user's shell knows its commands; a process per key press would make typing lag |")

p.run()
