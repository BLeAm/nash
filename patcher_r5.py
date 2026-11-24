#!/usr/bin/env python3
"""
Nash patcher - ROUND 5  (operator overloading, custom operators)   -- apply AFTER rounds 1-4
  * Operators are procs named after the operator, declared with backticks (or bare symbols):
        proc `+`(a, b: Vec): Vec = ...        proc `-`(a: Vec): Vec = ...      (unary)
        proc `==`(a, b: Vec): bool = ...      proc `<`(a, b: Vec): bool = ...
        proc `$`(v: Vec): string = ...        -> used by `$v`, `echo v` and &"{v}"
        proc `[]`(g: Grid, i: int): int       -> g[i]          proc `[]=`(g: var Grid, i: int, v: int) -> g[i] = v
        proc `contains`(s: Set, x: int): bool -> x in s
    Builtin operators on builtin types keep priority; user operators are used when the operand types
    match one of them. Like Nim, `!=` comes from `==`, `>`/`>=` from `<`/`<=`, `a op= b` from `a = a op b`
    (or from a user-defined `op=`).
  * Custom operators: any run of operator characters, e.g.  proc `**`(a, b: int): int,  `|>`, `<->`, `%`, `~`.
    Precedence follows the FIRST character (as in Nim): $ ^ > * / % > + - ~ | > & > = < > > @ ?
    (operators ending in `=` are assignment-like).
  * Unary `+` on numbers, and user-defined prefix operators (`-`, `+`, `~`, `%`, `?`, `|`, custom ones).

Usage (run from the project root, the folder that contains nash.nim and src/):
    python3 patcher_r5.py --dry-run     # check every anchor, change nothing
    python3 patcher_r5.py               # apply (originals saved to .patch_backup/r5/)
    python3 patcher_r5.py --revert      # restore the originals saved by this round

The patch is all-or-nothing: if any anchor is missing or ambiguous, NO file is touched.
"""
import argparse
import os
import shutil
import sys

ROUND = "r5"
REQUIRES = "r4"
MARKER = ".nash_patches_applied"
BACKUP_DIR = os.path.join(".patch_backup", ROUND)

# (file, description, old, new)  -- `old` must occur EXACTLY once in that file.
EDITS = []


def edit(path, desc, old, new):
    EDITS.append((path, desc, old, new))


# --------------------------------------------------------------------------- 06_lexer
edit("src/06_lexer.nim", "lexer: custom operator runs",
r'''proc readEscapedStr(src: string, i: var int, line: var int, file = ""): string =
''',
r'''# A run of operator characters that forms ONE user-definable operator (`**`, `|>`, `<->` ...).
# Known operators and `<op><unary prefix>` sequences such as `*-`, `=-`, `==&` keep the old lexing.
proc isCustomOpRun(run: string): bool =
  if run.len < 2: return false
  const knownOps = ["==", "<=", ">=", "+=", "-=", "*=", "=>"]
  if run in knownOps: return false
  var k = 1
  if run[0 ..< 2] in knownOps: k = 2
  for ci in k ..< run.len:
    if run[ci] notin {'-', '+', '~', '$', '@', '^', '&'}: return true
  false

proc readEscapedStr(src: string, i: var int, line: var int, file = ""): string =
''')

edit("src/06_lexer.nim", "lexer: operator tokens (runs, % | ~ ?)",
r'''    of '+', '-', '*', '/', '=', '<', '>':
      let two = if i + 1 < src.len: src[i .. i+1] else: ""
      if two == "=>":
''',
r'''    of '+', '-', '*', '/', '=', '<', '>', '%', '|', '~', '?':
      var runEnd = i
      while runEnd < src.len and src[runEnd] in {'+', '-', '*', '/', '=', '<', '>', '%', '|', '~', '?', '&', '^', '@', '$'}:
        inc runEnd
      let two = if i + 1 < src.len: src[i .. i+1] else: ""
      if isCustomOpRun(src[i ..< runEnd]):
        result.add(Token(kind: tokOp, lexeme: src[i ..< runEnd], line: line)); i = runEnd
      elif ch in {'%', '|', '~', '?'}:
        result.add(Token(kind: tokOp, lexeme: $ch, line: line)); inc i
      elif two == "=>":
''')

edit("src/06_lexer.nim", "lexer: `backtick names`",
r'''    of '\'':
      let ln = line; inc i
      var cStr = ""
''',
r'''    of '`':
      let ln = line
      inc i
      let nameStart = i
      while i < src.len and src[i] != '`' and src[i] != '\n': inc i
      if i >= src.len or src[i] != '`':
        cfail("LexerError", "Unterminated backtick name", ln, file)
      let quoted = src[nameStart ..< i]
      inc i
      if quoted.len == 0: cfail("LexerError", "Empty backtick name", ln, file)
      result.add(Token(kind: tokIdent, lexeme: quoted, line: ln))
    of '\'':
      let ln = line; inc i
      var cStr = ""
''')

# --------------------------------------------------------------------------- 07_parser
edit("src/07_parser.nim", "parser: precedence of custom operators, prefix operators",
'''proc parseUnary(p: var Parser): Expr =
  let ln = p.cur.line
  if p.cur.kind == tokNot or p.cur.kind == tokDollar or (p.cur.kind == tokOp and p.cur.lexeme == "-"):
''',
'''# Precedence of a user-definable operator, decided by its FIRST character (as in Nim); -1 = not an operator.
proc customOpPrec(lex: string): int =
  if lex.len == 0: return -1
  let c = lex[0]
  if c notin {'+', '-', '*', '/', '<', '>', '=', '~', '|', '%', '&', '^', '@', '$', '?'}: return -1
  if lex.len >= 2 and lex[^1] == '=' and c notin {'=', '<', '>'}: return 1     # assignment-like
  case c
  of '$', '^': 8
  of '*', '/', '%': 7
  of '+', '-', '~', '|': 6
  of '&': 5
  of '=', '<', '>': 3
  else: 1

# Operators that may also appear in prefix position (`-x`, `~x`, user-defined `%x` ...).
proc isPrefixOpLexeme(lex: string): bool =
  if lex in ["-", "+", "~"]: return true
  if lex in ["==", "!=", "<", "<=", ">", ">=", "..", "..<", "&", "*", "/", "shl", "shr", "ashr", "xor"]:
    return false
  customOpPrec(lex) >= 0

proc parseUnary(p: var Parser): Expr =
  let ln = p.cur.line
  if p.cur.kind == tokNot or p.cur.kind == tokDollar or (p.cur.kind == tokOp and isPrefixOpLexeme(p.cur.lexeme)):
''')

edit("src/07_parser.nim", "parser: binary precedence for custom operators",
'''    of "xor": 1
    else: -1
  else: -1
''',
'''    of "xor": 1
    else: customOpPrec(t.lexeme)
  of tokCaret: 8
  else: -1
''')

edit("src/07_parser.nim", "parser: proc named by an operator symbol",
'''    let name = p.expect(tokIdent, (if isIterDecl: "Expected iterator name" else: "Expected proc name")).lexeme
''',
'''    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme
                else: p.expect(tokIdent, (if isIterDecl: "Expected iterator name" else: "Expected proc name")).lexeme)
''')

# --------------------------------------------------------------------------- 10_typechecker_expr
edit("src/10_typechecker_expr.nim", "operator overloading helpers",
'''proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
''',
'''# ---- operator overloading: operators are procs named after the operator ----
# Rewrites node `e` (in place) into the call `name(args)` bound to the overload chosen by userProcAccepts.
proc rewriteToUserCall(tc: TypeChecker, e: Expr, name: string, args: seq[Expr], retT: NType) =
  let callee = Expr(line: e.line, kind: ekIdent, identName: name)
  tc.bindIdent(callee, lastCandInfo)
  tc.applyArgConversions(lastCandInfo.typ, args)
  let node = Expr(line: e.line, kind: ekCall, callTarget: callee, callArgs: args, callUser: true, typ: retT)
  e[] = node[]

proc tryUserBinary(tc: TypeChecker, e: Expr): bool =
  let op = e.binOp
  if op in ["..", "..<", "of"]: return false
  let args = @[e.binLeft, e.binRight]
  let (ok, rt) = tc.userProcAccepts(op, args, e.line)
  if ok:
    tc.rewriteToUserCall(e, op, args, rt)
    return true
  case op
  of ">", ">=":
    let base = if op == ">": "<" else: "<="
    let swapped = @[e.binRight, e.binLeft]
    let (ok2, rt2) = tc.userProcAccepts(base, swapped, e.line)
    if ok2:
      tc.rewriteToUserCall(e, base, swapped, rt2)
      return true
  of "!=":
    let (ok2, rt2) = tc.userProcAccepts("==", args, e.line)
    if ok2:
      let inner = Expr(line: e.line, kind: ekBinary, binOp: "==", binLeft: e.binLeft, binRight: e.binRight)
      tc.rewriteToUserCall(inner, "==", args, rt2)
      e[] = Expr(line: e.line, kind: ekUnary, unOp: "not", unExpr: inner, typ: tBool)[]
      return true
  of "in", "notin":
    let cargs = @[e.binRight, e.binLeft]
    let (ok2, rt2) = tc.userProcAccepts("contains", cargs, e.line)
    if ok2:
      if op == "in":
        tc.rewriteToUserCall(e, "contains", cargs, rt2)
      else:
        let inner = Expr(line: e.line, kind: ekBinary, binOp: "in", binLeft: e.binLeft, binRight: e.binRight)
        tc.rewriteToUserCall(inner, "contains", cargs, rt2)
        e[] = Expr(line: e.line, kind: ekUnary, unOp: "not", unExpr: inner, typ: tBool)[]
      return true
  else: discard
  false

proc tryUserUnary(tc: TypeChecker, e: Expr): bool =
  let args = @[e.unExpr]
  let (ok, rt) = tc.userProcAccepts(e.unOp, args, e.line)
  if ok:
    tc.rewriteToUserCall(e, e.unOp, args, rt)
    return true
  false

proc tryUserIndex(tc: TypeChecker, e: Expr): bool =
  let args = @[e.idxTarget, e.idxExpr]
  let (ok, rt) = tc.userProcAccepts("[]", args, e.line)
  if ok:
    tc.rewriteToUserCall(e, "[]", args, rt)
    return true
  false

# `echo x` / `&"{x}"`: use a user-defined `$` for the value if there is one
proc tryUserStringify(tc: TypeChecker, a: Expr) =
  let orig = Expr()
  orig[] = a[]
  let (ok, rt) = tc.userProcAccepts("$", @[orig], a.line)
  if ok: tc.rewriteToUserCall(a, "$", @[orig], rt)

proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
''')

edit("src/10_typechecker_expr.nim", "unary operators: user-defined first, builtin unary +",
'''    let sub = tc.checkExpr(e.unExpr)
    case e.unOp
    of "not":
''',
'''    let sub = tc.checkExpr(e.unExpr)
    if tc.tryUserUnary(e): return e.typ
    case e.unOp
    of "+":
      if sub.kind notin {tkInt, tkFloat}: cfail("TypeError", "Unary '+' requires int or float", e.line, tc.curFile)
      e[] = e.unExpr[]
    of "not":
''')

edit("src/10_typechecker_expr.nim", "binary operators: user-defined first",
'''    let lt = tc.checkExpr(e.binLeft)
    let rt = tc.checkExpr(e.binRight)
    e.fastOp = fboGeneric
''',
'''    let lt = tc.checkExpr(e.binLeft)
    let rt = tc.checkExpr(e.binRight)
    e.fastOp = fboGeneric
    if tc.tryUserBinary(e): return e.typ
''')

edit("src/10_typechecker_expr.nim", "index: user-defined []",
'''    else:
      cfail("TypeError", "Cannot index value of type '" & $tt & "'", e.line, tc.curFile)
  of ekSlice:
''',
'''    else:
      if not e.idxFromBack and tc.tryUserIndex(e): return e.typ
      cfail("TypeError", "Cannot index value of type '" & $tt & "'", e.line, tc.curFile)
  of ekSlice:
''')

# --------------------------------------------------------------------------- 11_typechecker_stmt
edit("src/11_typechecker_stmt.nim", "assignment: user []= and compound operators",
'''  of skAssign:
    if not tc.isMutableLVal(s.asgnTarget):
''',
'''  of skAssign:
    # user-defined `[]=`:  x[i] = v
    if s.asgnOp == "=" and s.asgnTarget.kind == ekIndex and not s.asgnTarget.idxFromBack:
      let tt0 = tc.checkExpr(s.asgnTarget.idxTarget)
      if tt0.kind notin {tkSeq, tkStr, tkTable, tkJson, tkTuple}:
        let setArgs = @[s.asgnTarget.idxTarget, s.asgnTarget.idxExpr, s.asgnVal]
        let (okSet, _) = tc.userProcAccepts("[]=", setArgs, s.line)
        if okSet:
          let callSet = Expr(line: s.line, kind: ekCall)
          tc.rewriteToUserCall(callSet, "[]=", setArgs, tVoid)
          s[] = Stmt(line: s.line, kind: skExpr, exprStmt: callSet)[]
          return
    # compound assignment on a user type: a user-defined `+=`, or  a = a + b
    if s.asgnOp in ["+=", "-=", "*=", "&="]:
      var userTarget = false                  # x[i] op= v where x is a user type (uses its [] and []=)
      if s.asgnTarget.kind == ekIndex:
        let ct0 = tc.checkExpr(s.asgnTarget.idxTarget)
        userTarget = ct0.kind notin {tkSeq, tkStr, tkTable, tkJson, tkTuple}
      let readCopy = Expr()
      readCopy[] = s.asgnTarget[]
      let lt0 = tc.checkExpr(readCopy)
      if userTarget or lt0.kind notin {tkInt, tkFloat, tkStr, tkSeq, tkJson}:
        let compArgs = @[s.asgnTarget, s.asgnVal]
        let (okC, _) = tc.userProcAccepts(s.asgnOp, compArgs, s.line)
        if okC and s.asgnTarget.kind != ekIndex:
          let callC = Expr(line: s.line, kind: ekCall)
          tc.rewriteToUserCall(callC, s.asgnOp, compArgs, tVoid)
          s[] = Stmt(line: s.line, kind: skExpr, exprStmt: callC)[]
          return
        s.asgnVal = Expr(line: s.line, kind: ekBinary, binOp: s.asgnOp[0 ..< s.asgnOp.len - 1],
                         binLeft: readCopy, binRight: s.asgnVal)
        s.asgnOp = "="
        tc.checkStmt(s)
        return
    if not tc.isMutableLVal(s.asgnTarget):
''')

edit("src/11_typechecker_stmt.nim", "echo uses a user-defined $",
'''    for a in s.echoArgs:
      if tc.checkExpr(a).kind == tkVoid:
        cfail("TypeError", "Cannot echo a void expression", s.line, tc.curFile)
''',
'''    for a in s.echoArgs:
      let echoT = tc.checkExpr(a)
      if echoT.kind == tkVoid:
        cfail("TypeError", "Cannot echo a void expression", s.line, tc.curFile)
      if echoT.kind notin {tkStr, tkInt, tkFloat, tkBool}: tc.tryUserStringify(a)
''')


# =========================================================================== engine
def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def main():
    ap = argparse.ArgumentParser(description="Nash patcher (round %s)" % ROUND)
    ap.add_argument("--root", default=".", help="project root (contains nash.nim and src/)")
    ap.add_argument("--dry-run", action="store_true", help="check anchors only, change nothing")
    ap.add_argument("--revert", action="store_true", help="restore files saved by this round")
    ap.add_argument("--force", action="store_true", help="apply even if this round is marked as applied")
    args = ap.parse_args()
    os.chdir(args.root)

    if args.revert:
        if not os.path.isdir(BACKUP_DIR):
            sys.exit("Nothing to revert: %s not found" % BACKUP_DIR)
        for dirpath, _, files in os.walk(BACKUP_DIR):
            for fn in files:
                src = os.path.join(dirpath, fn)
                dst = os.path.relpath(src, BACKUP_DIR)
                shutil.copy2(src, dst)
                print("restored", dst)
        if os.path.exists(MARKER):
            lines = [l for l in read(MARKER).splitlines() if l.strip() != ROUND]
            write(MARKER, "\n".join(lines) + ("\n" if lines else ""))
        return

    applied = read(MARKER).split() if os.path.exists(MARKER) else []
    if REQUIRES not in applied and not args.force:
        sys.exit("Round %s must be applied first." % REQUIRES)
    if ROUND in applied and not args.force:
        sys.exit("Round %s is already applied (use --revert first, or --force)." % ROUND)

    files = {}
    problems = []
    for path, desc, old, new in EDITS:
        if path not in files:
            if not os.path.isfile(path):
                problems.append("%s: file not found (run from the project root)" % path)
                continue
            files[path] = read(path)
        text = files[path]
        crlf = "\r\n" in text
        o = old.replace("\n", "\r\n") if crlf else old
        n = new.replace("\n", "\r\n") if crlf else new
        cnt = text.count(o)
        if cnt != 1:
            problems.append("%s: [%s] anchor matched %d times (expected exactly 1)" % (path, desc, cnt))
            continue
        files[path] = text.replace(o, n, 1)
        print("ok   %-34s %s" % (path, desc))

    if problems:
        print("\nPATCH ABORTED - no file was changed:")
        for p in problems:
            print("  -", p)
        print("\nThe source probably differs from the version the patch was written for.")
        print("Send me the failing file(s) again and I will adjust the patch.")
        sys.exit(1)

    if args.dry_run:
        print("\nDry run OK: all %d edits match. Nothing written." % len(EDITS))
        return

    for path in files:
        bak = os.path.join(BACKUP_DIR, path)
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
        write(path, files[path])
    with open(MARKER, "a", encoding="utf-8") as f:
        f.write(ROUND + "\n")
    print("\nApplied %d edits to %d files. Backups: %s" % (len(EDITS), len(files), BACKUP_DIR))
    print("Next: rebuild nash, then run  python3 run_tests.py")


if __name__ == "__main__":
    main()
