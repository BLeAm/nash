#!/usr/bin/env python3
"""
Patch: int literal -> float (Nim rule), command call on any method chain, `insert` for seq.
Run from the repository root:  python3 tools/patch_literal_cmdcall_insert.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-literal-cmdcall-insert",
          title="int literal converts to float; command call on a method chain; insert for seq",
          requires=[])

# base: master after rev 23 (109 tests green), sources as in the maintainer's code.txt of 2026-11-29

# ======================================================================
# 1. int literal converts where a float is expected  (100 / 2 / 2, x * 2, t += 1)
# ======================================================================
p.edit("src/10_typechecker_expr.nim", "helper intLitToFloat before checkExpr",
"""proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""",
"""# NOTE(design): Nim converts an int LITERAL where a float is expected (`x * 2`, `100 / 2 / 2`, `t += 1`); a non-literal int never does.
# Rewrites the literal (also `-3`) into a float literal in place; returns false when `e` is not an int literal.
proc intLitToFloat(e: Expr): bool =
  if e.kind == ekInt:
    let fl = Expr(line: e.line, kind: ekFloat, floatVal: float(e.intVal), typ: tFloat)
    e[] = fl[]
    return true
  if e.kind == ekUnary and e.unOp == "-" and e.unExpr.kind == ekInt:
    discard intLitToFloat(e.unExpr)
    e.typ = tFloat
    return true
  false

proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""")

p.edit("src/10_typechecker_expr.nim", "binary operators: convert an int literal next to a float (after user operators were tried)",
"""    let lt = tc.checkExpr(e.binLeft)
    let rt = tc.checkExpr(e.binRight)
    e.fastOp = fboGeneric
    if tc.tryUserBinary(e): return e.typ
""",
"""    var lt = tc.checkExpr(e.binLeft)
    var rt = tc.checkExpr(e.binRight)
    e.fastOp = fboGeneric
    if tc.tryUserBinary(e): return e.typ
    if e.binOp in ["+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!="]:
      if lt.kind == tkFloat and rt.kind == tkInt and intLitToFloat(e.binRight): rt = tFloat
      elif lt.kind == tkInt and rt.kind == tkFloat and intLitToFloat(e.binLeft): lt = tFloat
""")

p.edit("src/10_typechecker_expr.nim", "'/' error message names the operand types",
"""        cfail("TypeError", "'/' requires (string, string) for path join or matching numbers", e.line, tc.curFile)""",
"""        cfail("TypeError", "'/' requires (string, string) for path join or matching numbers, got (" & $lt & ", " & $rt &
              "); only an int literal converts to float", e.line, tc.curFile)""")

p.edit("src/11_typechecker_stmt.nim", "compound assignment: x += 1 for a float x",
"""    of "+=", "-=", "*=":
      if lt.kind notin {tkInt, tkFloat} or not sameType(lt, rt):
""",
"""    of "+=", "-=", "*=":
      if lt.kind == tkFloat and rt.kind == tkInt and intLitToFloat(s.asgnVal): discard
      elif lt.kind notin {tkInt, tkFloat} or not sameType(lt, rt):
""")

# ======================================================================
# 2. command call on ANY method chain:  "a.bak".endsWith ".bak"   walkDirRec(d).filter (e) => ...
# ======================================================================
p.edit("src/07_parser.nim", "parenIsLambdaHead helper before parsePrimary",
"""proc parsePrimary(p: var Parser): Expr =
  let ln = p.cur.line
""",
"""# The '(' at token index `j` follows whitespace and its matching ')' is followed by '=>' (the head of `(x) => ...`).
# CONTRACT(06->07): relies on Token.spBefore. Used by command-call syntax and by the postfix loop of parsePrimary,
# which must not take such a '(' for the arguments of a call.
proc parenIsLambdaHead(p: Parser, j: int): bool =
  if j >= p.toks.len or p.toks[j].kind != tokLParen or not p.toks[j].spBefore: return false
  var depth = 1
  var k = j + 1
  while k < p.toks.len and depth > 0:
    if p.toks[k].kind == tokLParen: inc depth
    elif p.toks[k].kind == tokRParen: dec depth
    inc k
  result = k < p.toks.len and p.toks[k].kind == tokArrow

proc parsePrimary(p: var Parser): Expr =
  let ln = p.cur.line
""")

p.edit("src/07_parser.nim", "postfix loop: `f (x) => ...` is not a call of f with arguments (x)",
"""    elif p.cur.kind == tokLParen and p.cur.line == p.prevLine:
      let cln = p.advance().line
""",
"""    elif p.cur.kind == tokLParen and p.cur.line == p.prevLine and not p.parenIsLambdaHead(p.pos):
      let cln = p.advance().line
""")

p.edit("src/07_parser.nim", "command call: shared argument test, argument parser, method-chain callee",
"""proc isCommandCallStart(p: Parser): bool =
  if p.cur.kind != tokIdent: return false
  var j = p.pos + 1
  while j + 1 < p.toks.len and p.toks[j].kind == tokDot and p.toks[j + 1].kind == tokIdent:
    j += 2
  if j >= p.toks.len: return false
  let t = p.toks[j]
  if not t.spBefore or t.line != p.cur.line: return false
  if t.kind == tokLParen:
    # `foo (x) => x + 1`: only when the matching ')' is followed by '=>' (otherwise `foo (x)` is an ordinary call)
    var depth = 1
    var k = j + 1
    while k < p.toks.len and depth > 0:
      if p.toks[k].kind == tokLParen: inc depth
      elif p.toks[k].kind == tokRParen: dec depth
      inc k
    return k < p.toks.len and p.toks[k].kind == tokArrow
  case t.kind
  of tokInt, tokFloat, tokStr, tokFmtStr, tokBool, tokNil, tokIdent, tokShellCode, tokShellOut, tokShellBoth,
     tokNot, tokAt, tokLBracket, tokLBrace, tokDollar:
    result = true
  else:
    result = false

proc parseCommandCall(p: var Parser): Expr =
  let ln = p.cur.line
  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  while p.cur.kind == tokDot:
    discard p.advance()
    let f = p.expect(tokIdent, "Expected a method name after '.'")
    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)
  var args: seq[Expr]
  var named: seq[tuple[name: string, val: Expr]]
  while true:
    if p.cur.kind == tokIdent and p.peek().kind == tokAssign and p.peek().lexeme == "=":
      # `say "x", level = 2`: a named argument
      let n = p.advance().lexeme
      discard p.advance()
      named.add((n, p.parseExpr()))
    else:
      args.add(p.parseExpr())
    if not p.match(tokComma): break
  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named)

proc parseExprOrCommand(p: var Parser): Expr =
  if p.isCommandCallStart(): result = p.parseCommandCall()
  else: result = p.parseExpr()
""",
"""# Does the token at index `j` start the first argument of a command call? (whitespace before it, on line `line`,
# and a token that can only start an argument.)
proc startsCommandArg(p: Parser, j: int, line: int): bool =
  if j >= p.toks.len: return false
  let t = p.toks[j]
  if not t.spBefore or t.line != line: return false
  if t.kind == tokLParen:
    # `foo (x) => x + 1`: only when the matching ')' is followed by '=>' (otherwise `foo (x)` is an ordinary call)
    return p.parenIsLambdaHead(j)
  case t.kind
  of tokInt, tokFloat, tokStr, tokFmtStr, tokBool, tokNil, tokIdent, tokShellCode, tokShellOut, tokShellBoth,
     tokNot, tokAt, tokLBracket, tokLBrace, tokDollar:
    result = true
  else:
    result = false

proc isCommandCallStart(p: Parser): bool =
  if p.cur.kind != tokIdent: return false
  var j = p.pos + 1
  while j + 1 < p.toks.len and p.toks[j].kind == tokDot and p.toks[j + 1].kind == tokIdent:
    j += 2
  result = p.startsCommandArg(j, p.cur.line)

# The arguments of a command call (`a, b, name = v` up to the end of the line); `target` is the callee expression.
proc parseCommandArgs(p: var Parser, target: Expr, ln: int): Expr =
  var args: seq[Expr]
  var named: seq[tuple[name: string, val: Expr]]
  while true:
    if p.cur.kind == tokIdent and p.peek().kind == tokAssign and p.peek().lexeme == "=":
      # `say "x", level = 2`: a named argument
      let n = p.advance().lexeme
      discard p.advance()
      named.add((n, p.parseExpr()))
    else:
      args.add(p.parseExpr())
    if not p.match(tokComma): break
  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named)

proc parseCommandCall(p: var Parser): Expr =
  let ln = p.cur.line
  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  while p.cur.kind == tokDot:
    discard p.advance()
    let f = p.expect(tokIdent, "Expected a method name after '.'")
    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)
  result = p.parseCommandArgs(target, ln)

proc parseExprOrCommand(p: var Parser): Expr =
  if p.isCommandCallStart(): return p.parseCommandCall()
  result = p.parseExpr()
  # A method chain on any expression followed by arguments without parentheses: `"a.bak".endsWith ".bak"`,
  # `walkDirRec(d).filter (e) => e.len > 3`, `xs[0].add 5`. Only a plain `.name` result qualifies (not `a.b + c`).
  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine):
    result = p.parseCommandArgs(result, result.line)
""")

# ======================================================================
# 3. insert(s: var seq[T], item: T, i = 0)
# ======================================================================
p.edit("src/09_typechecker_builtins.nim", "typing rule of insert (seq)",
"""      cfail("TypeError", "'delete' requires (var seq[T], int)", line, tc.curFile)
    return (true, tVoid)
""",
"""      cfail("TypeError", "'delete' requires (var seq[T], int)", line, tc.curFile)
    return (true, tVoid)
  of "insert":
    reqCount(2, 3)
    let t0 = argT(0); let t1 = argT(1)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'insert' on immutable seq; declare with 'var'", line, tc.curFile)
    if t0.kind != tkSeq or not sameType(t0.seqElem, t1):
      cfail("TypeError", "'insert' expects (seq[T], T[, int]), got (" & $t0 & ", " & $t1 & ")", line, tc.curFile)
    if args.len == 3 and not sameType(argT(2), tInt):
      cfail("TypeError", "'insert' index must be int", line, tc.curFile)
    return (true, tVoid)
""")

p.edit("src/13_vm_builtins.nim", "runtime of insert",
"""      s.vSeq.data.delete(idx)
      return (true, Val(kind: vkVoid))
""",
"""      s.vSeq.data.delete(idx)
      return (true, Val(kind: vkVoid))
    of "insert":
      let s = av(0); let item = cloneFor(args[1], av(1))
      let idx = if args.len > 2: av(2).vInt else: 0
      if idx < 0 or idx > s.vSeq.data.len: rfail("'insert' index out of bounds", line, "IndexDefect")
      s.vSeq.data.insert(item, idx)
      return (true, Val(kind: vkVoid))
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs row for insert",
"""  BuiltinDoc(name: "delete", sig: "delete(s: var seq[T], i: int)", category: "Seq", desc: "Remove the element at index `i` (raises IndexDefect when out of range)."),
""",
"""  BuiltinDoc(name: "delete", sig: "delete(s: var seq[T], i: int)", category: "Seq", desc: "Remove the element at index `i` (raises IndexDefect when out of range)."),
  BuiltinDoc(name: "insert", sig: "insert(s: var seq[T], item: T, i: int = 0)", category: "Seq", desc: "Insert `item` before index `i` (default 0; `i == len(s)` appends; raises IndexDefect when out of range)."),
""")

p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs: insert",
"""    "add", "pop", "delete", "deduplicate", "reversed", "concat", "zip",
""",
"""    "add", "pop", "delete", "insert", "deduplicate", "reversed", "concat", "zip",
""")

p.edit("src/19_completion.nim", "SeqMethods: insert",
"""  SeqMethods = ["len", "add", "pop", "delete", "deduplicate", "reversed", "concat", "zip",""",
"""  SeqMethods = ["len", "add", "pop", "delete", "insert", "deduplicate", "reversed", "concat", "zip",""")

# ======================================================================
# 4. :full_help manual (rule: syntax changes update ManualSource)
# ======================================================================
p.edit("src/22_pager_manual.nim", "manual: int literal converts to float",
"""  paths ("a" / "b" is "a/b"). int and float never mix implicitly: use
  float(x) or int(x).
""",
"""  paths ("a" / "b" is "a/b"). int and float do not mix implicitly (use
  float(x) or int(x)), except that an int literal converts where a float
  is expected: 100 / 2 / 2, x * 2, 3 < 3.5, t += 1.
""")

p.edit("src/22_pager_manual.nim", "manual: command call on a method chain",
"""  Calls: f(a, b)   x.f(a) (UFCS)   foo a, b (command call at the start of
  a statement or after = var let return discard).
""",
"""  Calls: f(a, b)   x.f(a) (UFCS)   foo a, b (command call at the start of
  a statement or after = var let return discard). The callee may be any
  method chain: "a.bak".endsWith ".bak", names().filter (e) => e.len > 2.
""")

p.edit("src/22_pager_manual.nim", "manual: seq insert",
"""  Table; an empty set is initHashSet[int](). seq: add pop delete
""",
"""  Table; an empty set is initHashSet[int](). seq: add insert pop delete
""")

# ======================================================================
# 5. docs (rule R8)
# ======================================================================
p.edit("ARCHITECTURE.md", "revision number",
"**Revision 23** (2026-11-29).",
"**Revision 24** (2026-11-29).")

p.edit("ARCHITECTURE.md", "revision history entry",
"tests n143-n144. If you were given an older revision, ask the maintainer for the latest.",
"tests n143-n144;\nrev 24 = int literal converts to float (8), command call on any method chain (8), `insert` for seq (11), tests n145-n150. If you were given an older revision, ask the maintainer for the latest.")

p.edit("ARCHITECTURE.md", "section 8: int literal -> float",
"* **Integers:** only 64-bit `int`; `shl`/`shr` logical, `ashr` arithmetic, counts ≥ 64 saturate.\n",
"* **Integers:** only 64-bit `int`; `shl`/`shr` logical, `ashr` arithmetic, counts ≥ 64 saturate.\n"
"* **Int literal → float:** as in Nim, an int LITERAL converts where a float is expected (`100 / 2 / 2`, `x * 2`, `3 < 3.5`, `t += 1`, also `-3`).\n"
"  `intLitToFloat` (10) rewrites the literal node into a float literal in place; `checkExpr` does it for `+ - * / < <= > >= == !=` AFTER `tryUserBinary`\n"
"  (user operators still see the written types) and `checkStmt` (11) for `+= -= *=`. A non-literal int never converts (`f / n` stays a TypeError whose\n"
"  message names both types). `/` on two ints is float division, as before.\n")

p.edit("ARCHITECTURE.md", "section 8: command call on a method chain",
"The node is the same `ekCall` as `foo(a, b)`, so nothing after the parser knows the difference.",
"The node is the same `ekCall` as `foo(a, b)`, so nothing after the parser knows the difference.\n"
"  A callee that is not a plain dotted name (`\"a.bak\".endsWith \".bak\"`, `walkDirRec(d).filter (e) => ...`, `xs[0].add 5`) is recognised after the fact:\n"
"  `parseExprOrCommand` parses an ordinary expression and, when the result is an `ekDot` and the next token passes `startsCommandArg`, turns it into the\n"
"  call (`parseCommandArgs`). For that, the postfix loop of `parsePrimary` does not take a `(` as call arguments when whitespace precedes it and its\n"
"  matching `)` is followed by `=>` (`parenIsLambdaHead`).")

p.edit("ARCHITECTURE.md", "section 12: test index",
"n143–n144 regex bytecode VM and pre-filters.",
"n143–n144 regex bytecode VM and pre-filters, n145–n146 int literal to float (n146 is an error test), n147 command call on a method chain, n148–n150 `insert` (n149–n150 are error tests).")

# ======================================================================
# tests (hand-computed)
# ======================================================================
p.new_file("tests/new/n145_float_literal_arith.nash", "int literal converts to float",
"""# An int literal converts where a float is expected (Nim rule).
echo 100 / 2 / 2
echo 1.5 + 2
echo 2 * 1.5
echo 10.0 - 1
echo 7.5 / 3 > 2
echo 2.5 == 2.5
echo 3 < 3.5
let a = -2 + 0.5
echo a
let b = 1.5 * -2
echo b
var t = 0.5
t += 1
t *= 4
t -= 2
echo t
var x = 4.0
echo x / 2
echo 7 / 2
""")
p.new_file("tests/new/n145_float_literal_arith.expected", "expected output of n145",
"""25.0
3.5
3.0
9.0
true
true
true
-1.5
-3.0
4.0
2.0
3.5
""")

p.new_file("tests/new/n146_float_int_var_error.nash", "a non-literal int does not convert",
"""# expect-error: only an int literal converts to float
var n = 3
var f = 1.5
echo f / n
""")

p.new_file("tests/new/n147_command_call_chain.nash", "command call on a method chain",
"""# command-call syntax where the receiver is not a plain name
proc names(): seq[string] = @["a.bak", "b.txt", "c.bak"]
let hit = "file.bak".endsWith ".bak"
echo hit
let miss = "file.txt".endsWith ".bak"
echo miss
let baks = names().filter (e) => e.endsWith(".bak")
echo baks.len
echo baks[1]
let lens = names().map (e) => e.len
echo lens[0]
let joined = names().join ", "
echo joined
var xs = @[1, 2]
xs.add 3
echo xs.len
""")
p.new_file("tests/new/n147_command_call_chain.expected", "expected output of n147",
"""true
false
2
c.bak
5
a.bak, b.txt, c.bak
3
""")

p.new_file("tests/new/n148_insert.nash", "insert on a seq",
"""proc show(xs: seq[int]): string =
  for i in 0 ..< xs.len:
    if i > 0: result &= ","
    result &= $xs[i]

var xs = @[1, 2, 3]
xs.insert(10)
echo show(xs)
xs.insert(20, 2)
echo show(xs)
insert(xs, 30, xs.len)
echo show(xs)
xs.insert(item = 5, i = 1)
echo show(xs)
var ws = @["b", "c"]
ws.insert("a")
echo ws.join(",")
var ys: seq[int] = @[]
ys.insert(7)
echo show(ys)
try:
  xs.insert(1, 99)
except IndexDefect:
  echo "out of range"
""")
p.new_file("tests/new/n148_insert.expected", "expected output of n148",
"""10,1,2,3
10,1,20,2,3
10,1,20,2,3,30
10,5,1,20,2,3,30
a,b,c
7
out of range
""")

p.new_file("tests/new/n149_insert_immutable_error.nash", "insert needs a var seq",
"""# expect-error: Cannot call 'insert' on immutable seq
let xs = @[1, 2]
xs.insert(3)
""")

p.new_file("tests/new/n150_insert_type_error.nash", "insert element type must match",
"""# expect-error: 'insert' expects (seq[T], T[, int])
var xs = @[1, 2]
xs.insert("a")
""")

p.run()
