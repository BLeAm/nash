#!/usr/bin/env python3
"""
Round T11 of roadmap 25 (docs/roadmaps/25-templates.md): `do:` blocks, `f(x) do:` / `f x do:` (D18).
Base: `8bf1b1c` + T8 + T9 + T10. Only src/07_parser.nim changes (three edits); tests n640-n649; docs.
Apply from the repository root:  python3 tools/patch_tmpl-11-do-block.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-11-do-block",
          title="roadmap 25 round T11: `do:` trailing block (contextual word, 07 only)",
          requires=["tmpl-10-varargs"])

p.edit('src/07_parser.nim', 'startsCommandArg: `do` followed by `:` is the block marker of T11, never the first argument',
'''  let t = p.toks[j]
  if not t.spBefore or t.line != line: return false
''',
'''  let t = p.toks[j]
  if not t.spBefore or t.line != line: return false
  # Section 25, T11: `f do:` / `r.f do:` / `f x do:`: an identifier `do` directly followed by `:` is the block marker (not an argument).
  if t.kind == tokIdent and t.lexeme == "do" and j + 1 < p.toks.len and p.toks[j + 1].kind == tokColon: return false
''')

p.edit('src/07_parser.nim', 'parseStmt: a statement cannot start with `do:`',
'''  else:
    let stmtLo = p.pos
    var lhs = p.parseExprOrCommand()
''',
'''  else:
    # Section 25, T11: `do` is a contextual word (still an ordinary identifier everywhere else), so a statement that STARTS with `do:`
    # (a stray marker on its own line, or the rest of `let x = f(1) do:`) is a clear error instead of a call of a name `do`.
    if p.cur.kind == tokIdent and p.cur.lexeme == "do" and p.peek().kind == tokColon:
      cfail("ParseError", "'do:' must follow a call on the same line (`f(x) do:` or `f x do:`)", ln, p.file)
    let stmtLo = p.pos
    var lhs = p.parseExprOrCommand()
''')

p.edit('src/07_parser.nim', 'parseStmt: `do:` is the trailing block of T4 with another spelling',
'''    if p.cur.kind == tokColon and lhs.kind in {ekCall, ekIdent, ekDot}:
      if lhs.kind in {ekIdent, ekDot}:
        let endHead = p.pos
        lhs = Expr(line: ln, kind: ekCall, callTarget: lhs, callSrc: p.srcId,
                   callLo: stmtLo, callHi: endHead, callArg: endHead)
      discard p.advance()              # ':'
''',
'''    # Section 25, T11 (D18): `f(x) do:`, `f x do:`, `r.f do:` and `f do:` are the same block as `f(x):` / `f x:` with another spelling
    # (the span `callBlkLo ..< callBlkHi` starts after the `:`, the `do` token is not part of the call or of the block). No parameters,
    # statement level only, one block per call.
    let isDoBlock = p.cur.kind == tokIdent and p.cur.lexeme == "do" and p.peek().kind == tokColon
    if isDoBlock and lhs.kind notin {ekCall, ekIdent, ekDot}:
      cfail("ParseError", "'do:' must follow a call on the same line (`f(x) do:` or `f x do:`)", ln, p.file)
    if (p.cur.kind == tokColon or isDoBlock) and lhs.kind in {ekCall, ekIdent, ekDot}:
      if lhs.kind in {ekIdent, ekDot}:
        let endHead = p.pos
        lhs = Expr(line: ln, kind: ekCall, callTarget: lhs, callSrc: p.srcId,
                   callLo: stmtLo, callHi: endHead, callArg: endHead)
      if isDoBlock: discard p.advance()  # 'do'
      discard p.advance()              # ':'
''')

p.new_file('tests/new/n640_tmpl_do_block.nash', 'T11: `f(x) do:` and bare `f do:` with a statement body',
'''# Section 25, round T11: `do:` is the trailing block of `f(x):` spelled the Nim way (statement level, the last argument).
template twice(body: untyped) =
  body
  body

template repeat(n: int, body: untyped) =
  for i in 1 .. n:
    body

repeat(3) do:
  echo "x"

twice do:
  echo "a"
  echo "b"
''')

p.new_file('tests/new/n640_tmpl_do_block.expected', 'expected output of n640',
'''x
x
x
a
b
a
b
''')

p.new_file('tests/new/n641_tmpl_do_command.nash', 'T11: command call `f x do:`',
'''# A command call (no parentheses) followed by `do:`; the `do` token is not an argument.
template timesDo(n: int, body: untyped) =
  for i in 1 .. n:
    body

timesDo 2 do:
  echo "go"
''')

p.new_file('tests/new/n641_tmpl_do_command.expected', 'expected output of n641',
'''go
go
''')

p.new_file('tests/new/n642_tmpl_do_args.nash', 'T11: `do:` block plus ordinary and default arguments',
'''# The block binds to the last parameter; the parameters before it take their arguments or their defaults.
template logged(prefix: string, suffix: string = "!", body: untyped) =
  echo prefix & " begin"
  body
  echo prefix & " end" & suffix

logged("job") do:
  echo "working"

logged "other", "?" do:
  echo "w2"
''')

p.new_file('tests/new/n642_tmpl_do_args.expected', 'expected output of n642',
'''job begin
working
job end!
other begin
w2
other end?
''')

p.new_file('tests/new/n643_tmpl_do_oneline.nash', 'T11: one-line body after `do:`',
'''# The body may stay on the line of `do:`.
template twice(body: untyped) =
  body
  body

twice do: echo "one"
''')

p.new_file('tests/new/n643_tmpl_do_oneline.expected', 'expected output of n643',
'''one
one
''')

p.new_file('tests/new/n644_tmpl_do_nested.nash', 'T11: a `do:` block inside a `do:` block',
'''# A nested block: the inner call is re-parsed after the outer block is pasted.
template twice(body: untyped) =
  body
  body

template repeat(n: int, body: untyped) =
  for i in 1 .. n:
    body

repeat(2) do:
  echo "outer"
  twice do:
    echo "inner"
''')

p.new_file('tests/new/n644_tmpl_do_nested.expected', 'expected output of n644',
'''outer
inner
inner
outer
inner
inner
''')

p.new_file('tests/new/n645_tmpl_do_ufcs.nash', 'T11: `x.f do:` (the receiver is the first argument)',
'''# UFCS: the receiver is the first argument, the block the last.
template withTimes(n: int, body: untyped) =
  for i in 1 .. n:
    body

let n = 2
n.withTimes do:
  echo "ufcs"
''')

p.new_file('tests/new/n645_tmpl_do_ufcs.expected', 'expected output of n645',
'''ufcs
ufcs
''')

p.new_file('tests/new/n646_tmpl_do_in_proc.nash', 'T11: `do:` inside a proc body',
'''# A template call with a do-block inside a proc (statement position), and the template defined before the proc.
template twice(body: untyped) =
  body
  body

proc run(tag: string) =
  twice do:
    echo "in proc " & tag

run("a")
run("b")
''')

p.new_file('tests/new/n646_tmpl_do_in_proc.expected', 'expected output of n646',
'''in proc a
in proc a
in proc b
in proc b
''')

p.new_file('tests/new/n647_do_identifier.nash', 'T11: `do` stays an ordinary identifier',
'''# `do` is a contextual word: only `do` directly followed by `:` after a call is the block marker. Everywhere else it is a name.
let do = 5
echo do + 1

proc do2(a: int): int = a * 2
echo do2(4)
''')

p.new_file('tests/new/n647_do_identifier.expected', 'expected output of n647',
'''6
8
''')

p.new_file('tests/new/n648_tmpl_do_not_template_err.nash', 'T11 (error): `do:` after a call of a proc',
'''# expect-error: is not a template
# A proc cannot take a block, with `do:` as with `:` (T4).
proc g(x: int) = echo x

g(1) do:
  echo "block"
''')

p.new_file('tests/new/n649_tmpl_do_no_call_err.nash', 'T11 (error): `do:` after something that is not a call',
'''# expect-error: must follow a call
# `do:` after an expression that is not a call is a ParseError.
let a = 1
a + 2 do:
  echo "x"
''')

p.edit('docs/LIMITATIONS.md', 'LIMITATIONS: `do:` is supported',
'''template operators, `do:` blocks. Generic templates''',
'''template operators. A `do:` block (rev 162, round T11) is the trailing `:` block with another spelling: `f(x) do:`, `f x do:`, `r.f do:`, `f do:` at statement level, the LAST argument, no parameters (`do (a, b):` is a ParseError), no block in an expression (`let x = f do:` is a ParseError), one block per call; `do` stays an ordinary identifier except directly before `:` (it is not highlighted or offered by Tab). Generic templates''')

p.edit('docs/LIMITATIONS.md', 'LIMITATIONS: planned order',
'''next are the optional template follow-up rounds T11–T12''',
'''T11 (`do:`, rev 162) is delivered and not yet run; next is the optional template follow-up round T12''')

p.edit('docs/FEATURE_NOTES.md', 'FEATURE_NOTES: do: is no longer an error',
'''template operators, `do:` blocks. Variadic''',
'''template operators. Variadic''')

p.edit('docs/FEATURE_NOTES.md', 'FEATURE_NOTES: the do: spelling of the trailing block',
'''A trailing block goes to the last `untyped` parameter (statement position only).''',
'''A trailing block goes to the last `untyped` parameter (statement position only); `f(x):` and `f(x) do:` (`f x do:`, `r.f do:`, `f do:`; rev 162, round T11) are the same block, `do` is a contextual word and no parameters follow it.''')

p.edit('docs/roadmaps/25-templates.md', '25.4: do: row',
'''| yes, `:` form only (no `do:`) | T4 |''',
'''| yes, the `:` form (T4) and the `do:` spelling `f(x) do:` / `f x do:` (T11, no parameters) | T4, T11 |''')

p.edit('docs/roadmaps/25-templates.md', '25.7: T11 row',
'''| T11 | `tmpl-11-do-block` | planned (rev 155); scope decided first (Q8) | n640-n649 reserved | 06, 07, 10, 16, 17, `check_sync`, docs; 25.5 |''',
'''| T11 | `tmpl-11-do-block` | delivered (rev 162; base `8bf1b1c` + T8 + T9 + T10); NOT yet run, nothing was compiled in the session that wrote it (no Nim available); expected output written by hand | n640-n649 (tests/new; n648, n649 are error tests) | 07 only (three edits); no change to 04, 06, 10, 16, 17, `check_sync`; docs; hand-off: 25.9 |''')

p.edit('docs/roadmaps/25-templates.md', '25.9: T11 note',
'''### 25.9 Notes for the next sessions (rounds fill this in)

''',
'### 25.9 Notes for the next sessions (rounds fill this in)\n\n* **T11 (rev 162, `tmpl-11-do-block`; base `8bf1b1c` + T8 + T9 + T10; NOT yet run: no Nim in the session, the tests are hand-computed and the three parser edits are checked only by reading).** (1) F19 verified: `do` is not a lexer word (`grep -n "\\"do\\"" src/*.nim` printed nothing; 06, 10, 16, 17 and `check_sync.py` have no `"do"`), and `grep -rn "\\bdo\\b" tests/` finds one comment (`n574`, English text) and a binary `.gcda` file: no script uses `do` as an identifier. Q8 took its default (D18: the `f x:` block with another spelling, last argument, statement level, no parameters). (2) DECISION that differs from the wording of 25.5: `do` is NOT made a keyword but a CONTEXTUAL word. Reasons: R9 (a keyword needs a `TokKind`; `template` and `func` reuse `tokProc`, but no existing kind fits `do`), R5 (a keyword would break every script that has a variable or a proc named `do`), and nothing else needs the word. So 06, 16, 17 and `tools/check_sync.py` are unchanged (check 9 only looks at words the lexer turns into keywords). Cost: `do` is not highlighted and Tab does not offer it; if wanted later, add `"do"` to `NashKeywords` (16) only (check 9 does not forbid extra words) and accept that a variable named `do` is coloured as a keyword. (3) What changed, all in 07: `startsCommandArg` returns false for an identifier `do` directly followed by `:` (so `f do:`, `r.f do:` and `f x do:` are not read as a command call with the argument `do`); `parseStmt` (the statement `else:` branch) takes `do :` like `:` after a call, a bare name or a dotted name, advances over `do` and `:` and records the span exactly like T4 (`callBlkLo ..< callBlkHi` starts after the `:`; `callHi` is the position of the `do` token, so the `do` token is neither in the call tokens nor in the block). 10 needed no change: `callTemplateArgs`, `templateBlockTokens`, `tmplMapArgs` and the T4 error for a non-template callee read only the span. (4) Errors: `do:` after a call of a proc or a variable gives the T4 message (`\'g\' is not a template and cannot take a \':\' block`, the text says `\':\'` also for `do:`); `do:` after an expression that is not a call (`a + 2 do:`), and a statement that STARTS with `do:`, give `ParseError: \'do:\' must follow a call on the same line (...)`. (5) Behaviour changes (R5): `f do:` used to mean `f(do)` + a `:` block when a variable `do` existed; it is now the marker. A template that is named `do` can no longer be called as `do:` (a statement starting with `do:` is a ParseError); a variable named `do` and `do + 1` still work (n647). (6) Not supported: `do (a, b):` (the `(` after `do` is a ParseError from the stray `do`), a block in an expression position (`let x = f do:`: the var statement stops before `do`, and the next statement starts with `do:`, so the same ParseError), several blocks in one call, `f x, do:`. A block in the piped REPL is the known gap of `run_repl_tests.py` (T6 note 3), so no REPL transcript was written (n649 is an error test instead). (7) Risks to look at first if a test fails: n641 (`parseCommandArgs` must stop before `do`: it relies on `binPrec` of an identifier being -1 and on the comma loop ending), n645 (`n.withTimes do:` goes through the dotted-name wrap and the UFCS receiver of `callTemplateArgs`), n642 (the block binds to `np - 1` while `suffix` takes its default), n647 (`let do = 5`: the declaration parser expects `tokIdent`). Cost (D12): one extra token comparison per command-call check and one per statement; no bench was run. (8) Manual (22) is not changed (it was not in the pack): its Templates part still says that a block is written `name args:`; add one line about `do:` when 22 is next open. (9) Next round (T12, `tmpl-12-typedesc`, only after the decision of 25.5): send `10` (the T7 block, `typeArgsFromExpr`, `bindTypeParams`), `11` (`grep -n "typedesc" src/*.nim`), `22`, and this note.\n\n')

p.edit('docs/TESTING.md', 'TESTING: n640-n649',
'''n639 REPL transcript (`?f` shows `varargs[untyped]`).''',
'''n639 REPL transcript (`?f` shows `varargs[untyped]`). n640-n649 (round T11, `do:` blocks; expected output written by hand, NOT yet run at rev 162): n640 `repeat(3) do:` and bare `twice do:` with a two-statement body, n641 command call `timesDo 2 do:`, n642 a block plus an ordinary and a default argument (`logged("job") do:` and `logged "other", "?" do:`), n643 one-line body `twice do: echo "one"`, n644 a `do:` inside a `do:`, n645 `n.withTimes do:` (UFCS), n646 `do:` inside a proc, n647 `do` stays an identifier (`let do = 5`, `echo do + 1`), n648 (error) `g(1) do:` on a proc, n649 (error) `a + 2 do:`.''')

p.edit('docs/STATUS.md', 'STATUS: work board row of the template rounds',
'''next: T10–T12; state per round: 25.7''',
'''T10 `tmpl-10-varargs` done (rev 161); T11 `tmpl-11-do-block` delivered (rev 162, not yet run, 07 only); next: T12 (a candidate); state per round: 25.7''')

p.edit('ARCHITECTURE.md', 'ARCHITECTURE 6.2 row: `t a do:`',
'''`t a:` + block (section 25)''',
'''`t a:` / `t a do:` + block (section 25)''')

p.edit('docs/DECISIONS.md', 'DECISIONS: D18 row',
'''| (rev 161, section 25 round T10, D17) `varargs[untyped]` is the only variadic template parameter: the surplus positional arguments are folded into one comma list (`tmplFoldVarargs`, 10) before the three argument mappers run, pasted at each use of the parameter, empty when there is none; it must be the last parameter (an `untyped` block parameter may follow); `varargs[T]` with another element type is a ParseError at the declaration | the folding leaves the mappers (`expandTemplateStmts`, `tmplMapArgs`, `matchTemplateCand`) almost unchanged and the substitution is the same code as for any parameter; Nim's typed `varargs[int]` is a container (`args.len`, `for a in args`) and an empty one needs an element type, which token substitution cannot give: it would be pasted as `@[...]` with per-argument type checks, a different meaning, so it needs its own decision and round | the pasted list is not a seq (`@[args]` makes one); `echo sep, args` with no variadic argument leaves a trailing comma; `name = value` after the fixed parameters is a named argument, not a list element; no `varargs[untyped]` for procs |''',
'''| (rev 161, section 25 round T10, D17) `varargs[untyped]` is the only variadic template parameter: the surplus positional arguments are folded into one comma list (`tmplFoldVarargs`, 10) before the three argument mappers run, pasted at each use of the parameter, empty when there is none; it must be the last parameter (an `untyped` block parameter may follow); `varargs[T]` with another element type is a ParseError at the declaration | the folding leaves the mappers (`expandTemplateStmts`, `tmplMapArgs`, `matchTemplateCand`) almost unchanged and the substitution is the same code as for any parameter; Nim's typed `varargs[int]` is a container (`args.len`, `for a in args`) and an empty one needs an element type, which token substitution cannot give: it would be pasted as `@[...]` with per-argument type checks, a different meaning, so it needs its own decision and round | the pasted list is not a seq (`@[args]` makes one); `echo sep, args` with no variadic argument leaves a trailing comma; `name = value` after the fixed parameters is a named argument, not a list element; no `varargs[untyped]` for procs |
| (rev 162, section 25 round T11, D18) `f(x) do:`, `f x do:`, `r.f do:` and `f do:` at statement level are the trailing `:` block of round T4 with another spelling: the same span `callBlkLo ..< callBlkHi` on the call, the same last-argument rule, no parameters; `do` is a CONTEXTUAL word (an identifier directly followed by `:` after a call), not a keyword | a keyword needs a `TokKind` (R9) and would break scripts that use `do` as a name (R5, nothing in `tests/` does, but user scripts may); with the contextual word 06, 16, 17 and `check_sync.py` stay unchanged and 10 reads the same span as for `f x:` | `do` is not highlighted and Tab does not offer it; a statement that starts with `do:` is a ParseError (a template named `do` cannot be called `do:`); `f do:` no longer means `f(do)` + block; no `do (a, b):`, no block in an expression, one block per call |''')

p.edit('docs/HISTORY.md', 'HISTORY: rev 162',
'''and 13. Tests n630-n638, REPL transcript n639. No VM change.''',
'''and 13. Tests n630-n638, REPL transcript n639. No VM change.
* **Rev 162** (2026-12-21), `tmpl-11-do-block` (roadmap 25, round T11; base `8bf1b1c` + T8 + T9 + T10; NOT yet run by the maintainer, nothing was compiled in the session): `do:` as the spelling of the trailing block of round T4. 07 only: `startsCommandArg` does not take `do` + `:` as an argument, `parseStmt` accepts `do :` like `:` after a call / bare name / dotted name and records the same block span; a statement that starts with `do:` or follows a non-call is a ParseError. `do` is a contextual word, not a keyword (D18): 06, 10, 16, 17 and `check_sync.py` are unchanged. Tests n640-n649 (n648, n649 are error tests). Docs: 25.4, 25.7, 25.9, DECISIONS, FEATURE_NOTES, LIMITATIONS, STATUS, TESTING, ARCHITECTURE 6.2. Manual (22) not changed. No VM change.''')

p.run()
