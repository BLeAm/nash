#!/usr/bin/env python3
"""
Nash patcher - ROUND 1
  * Bitwise operators: and/or/not on int, xor, shl, shr, ashr (+ bool xor)
  * Hex / binary / octal integer literals: 0xFF, 0b1010, 0o17 (with `_` separators)
  * `if` / `case` / `try` as the LAST statement of a proc / lambda now yield its value
    (Nim's implicit result); also fixes `defer` + trailing value expression
  * `case` used as a value must be exhaustive (else branch, or a fully covered enum)

Usage (run from the project root, the folder that contains nash.nim and src/):
    python3 patcher.py --dry-run     # check every anchor, change nothing
    python3 patcher.py               # apply (originals saved to .patch_backup/r1/)
    python3 patcher.py --revert      # restore the originals saved by this round

The patch is all-or-nothing: if any anchor is missing or ambiguous, NO file is touched.
"""
import argparse
import os
import shutil
import sys

ROUND = "r1"
MARKER = ".nash_patches_applied"
BACKUP_DIR = os.path.join(".patch_backup", ROUND)

# (file, description, old, new)  -- `old` must occur EXACTLY once in that file.
EDITS = []


def edit(path, desc, old, new):
    EDITS.append((path, desc, old, new))


# --------------------------------------------------------------------------- 04_types_ast
edit("src/04_types_ast.nim", "FastBinOp: bitwise fast ops",
"""    fboConcatStr, fboConcatSeq, fboJoinPath, fboAnd, fboOr
""",
"""    fboConcatStr, fboConcatSeq, fboJoinPath, fboAnd, fboOr,
    fboAndInt, fboOrInt, fboXorInt, fboXorBool, fboShlInt, fboShrInt, fboAshrInt
""")

# --------------------------------------------------------------------------- 06_lexer
edit("src/06_lexer.nim", "lexer: 0x / 0b / 0o integer literals",
"""    of '0'..'9':
      let start = i
      var isFloat = false
""",
"""    of '0'..'9':
      let start = i
      if src[i] == '0' and i + 1 < src.len and src[i+1] in {'x', 'X', 'b', 'B', 'o', 'O'}:
        let radix = src[i+1].toLowerAscii()
        i += 2
        let dStart = i
        while i < src.len and src[i] in {'0'..'9', 'a'..'z', 'A'..'Z', '_'}: inc i
        let digits = src[dStart ..< i].replace("_", "")
        var litVal = 0
        try:
          if digits.len == 0: raise newException(ValueError, "empty literal")
          litVal = case radix
            of 'x': parseHexInt(digits)
            of 'b': parseBinInt(digits)
            else: parseOctInt(digits)
        except ValueError:
          cfail("LexerError", "Invalid integer literal '" & src[start ..< i] & "'", line, file)
        result.add(Token(kind: tokInt, lexeme: $litVal, line: line))
        continue
      var isFloat = false
""")

edit("src/06_lexer.nim", "lexer: xor / shl / shr / ashr are operator words",
"""        of "mod": tokMod
""",
"""        of "mod": tokMod
        of "xor", "shl", "shr", "ashr": tokOp
""")

# --------------------------------------------------------------------------- 07_parser
edit("src/07_parser.nim", "parser: precedence of xor / shl / shr / ashr (as in Nim)",
"""    of "*", "/": 7
""",
"""    of "*", "/": 7
    of "shl", "shr", "ashr": 7
    of "xor": 1
""")

# --------------------------------------------------------------------------- 10_typechecker_expr
edit("src/10_typechecker_expr.nim", "tail-value helpers (implicit result of if/case/try)",
"""proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""",
"""# ---- implicit result: `if` / `case` / `try` as the LAST statement of a proc body ----
# Runs AFTER the statement was type-checked (it only reads types stored on the exprs).
# 0 = not a value tail, 1 = yields a value of `retT`, 2 = always leaves (raise / return)
proc tailValueKind(st: Stmt, retT: NType): int

proc tailValueKindSeq(stmts: seq[Stmt], retT: NType): int =
  if stmts.len == 0: return 0
  tailValueKind(stmts[^1], retT)

proc tailValueKind(st: Stmt, retT: NType): int =
  case st.kind
  of skExpr:
    let t = st.exprStmt.typ
    if t.isNil or t.kind == tkVoid: return 0
    if sameType(retT, t): return 1
    return 0
  of skRaise, skReturn:
    return 2
  of skIf:
    if st.ifElse.len == 0: return 0
    var anyValue = false
    for br in st.ifBranches:
      let k = tailValueKindSeq(br.body, retT)
      if k == 0: return 0
      if k == 1: anyValue = true
    let ke = tailValueKindSeq(st.ifElse, retT)
    if ke == 0: return 0
    if ke == 1: anyValue = true
    return (if anyValue: 1 else: 2)
  of skCase:
    let ct = st.caseExpr.typ
    let exhaustive = st.caseElse.len > 0 or (not ct.isNil and ct.kind == tkEnum)
    if not exhaustive: return 0
    var anyValue = false
    for br in st.caseBranches:
      let k = tailValueKindSeq(br.body, retT)
      if k == 0: return 0
      if k == 1: anyValue = true
    if st.caseElse.len > 0:
      let ke = tailValueKindSeq(st.caseElse, retT)
      if ke == 0: return 0
      if ke == 1: anyValue = true
    return (if anyValue: 1 else: 2)
  of skTry:
    var anyValue = false
    let kb = tailValueKindSeq(st.tryBody, retT)
    if kb == 0: return 0
    if kb == 1: anyValue = true
    if st.hasExcept:
      let ke = tailValueKindSeq(st.exceptBody, retT)
      if ke == 0: return 0
      if ke == 1: anyValue = true
    return (if anyValue: 1 else: 2)
  else:
    return 0

proc applyTailReturn(stmts: var seq[Stmt]) =
  if stmts.len == 0: return
  let st = stmts[^1]
  case st.kind
  of skExpr:
    stmts[^1] = Stmt(line: st.line, kind: skReturn, retExpr: st.exprStmt)
  of skIf:
    for bi in 0 ..< st.ifBranches.len: applyTailReturn(st.ifBranches[bi].body)
    applyTailReturn(st.ifElse)
  of skCase:
    for bi in 0 ..< st.caseBranches.len: applyTailReturn(st.caseBranches[bi].body)
    applyTailReturn(st.caseElse)
  of skTry:
    applyTailReturn(st.tryBody)
    if st.hasExcept: applyTailReturn(st.exceptBody)
  else: discard

# Rewrites the value-producing leaves of the tail statement into `return <expr>`.
proc convertTailValue(stmts: var seq[Stmt], retT: NType) =
  if stmts.len > 0 and tailValueKind(stmts[^1], retT) == 1:
    applyTailReturn(stmts)

proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""")

edit("src/10_typechecker_expr.nim", "case expression must be exhaustive",
"""    if st.caseElse.len > 0: parts.add(tc.stmtsTailType(st.caseElse))
    return tc.joinTailTypes(parts, "case", st.line)
""",
"""    if st.caseElse.len > 0: parts.add(tc.stmtsTailType(st.caseElse))
    let caseRes = tc.joinTailTypes(parts, "case", st.line)
    if caseRes[0].kind != tkVoid and st.caseElse.len == 0 and
       not (not st.caseExpr.typ.isNil and st.caseExpr.typ.kind == tkEnum):
      cfail("TypeError", "'case' expression must have an 'else' branch (not all cases are covered)",
            st.line, tc.curFile)
    return caseRes
""")

edit("src/10_typechecker_expr.nim", "unary not: bool or int (bitwise complement)",
"""    of "not":
      if not sameType(sub, tBool): cfail("TypeError", "'not' requires bool, got " & $sub, e.line, tc.curFile)
      e.typ = tBool
""",
"""    of "not":
      if sub.kind == tkInt: e.typ = tInt
      elif sameType(sub, tBool): e.typ = tBool
      else: cfail("TypeError", "'not' requires bool or int, got " & $sub, e.line, tc.curFile)
""")

edit("src/10_typechecker_expr.nim", "binary and / or / xor / shl / shr / ashr",
"""    of "and":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboAnd; e.typ = tBool
      else: cfail("TypeError", "'and' requires (bool, bool)", e.line, tc.curFile)
    of "or":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboOr; e.typ = tBool
      else: cfail("TypeError", "'or' requires (bool, bool)", e.line, tc.curFile)
""",
"""    of "and":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboAnd; e.typ = tBool
      elif lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboAndInt; e.typ = tInt
      else: cfail("TypeError", "'and' requires (bool, bool) or (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "or":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboOr; e.typ = tBool
      elif lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboOrInt; e.typ = tInt
      else: cfail("TypeError", "'or' requires (bool, bool) or (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "xor":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboXorBool; e.typ = tBool
      elif lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboXorInt; e.typ = tInt
      else: cfail("TypeError", "'xor' requires (bool, bool) or (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "shl", "shr", "ashr":
      if lt.kind == tkInt and rt.kind == tkInt:
        if e.binOp == "shl": e.fastOp = fboShlInt
        elif e.binOp == "shr": e.fastOp = fboShrInt
        else: e.fastOp = fboAshrInt
        e.typ = tInt
      else: cfail("TypeError", "'" & e.binOp & "' requires (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
""")

edit("src/10_typechecker_expr.nim", "lambda body: implicit result from tail if/case/try",
"""        tc.checkStmt(e.lamBody[i])
    e.lamLocalCount = tc.curLocalCount
""",
"""        tc.checkStmt(e.lamBody[i])
        if i == e.lamBody.len - 1 and retT.kind != tkVoid:
          convertTailValue(e.lamBody, retT)
    e.lamLocalCount = tc.curLocalCount
""")

# --------------------------------------------------------------------------- 11_typechecker_stmt
edit("src/11_typechecker_stmt.nim", "proc body: implicit result from tail if/case/try",
"""      tc.checkStmt(s.procBody[i])
    s.procLocalCount = tc.curLocalCount
""",
"""      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid:
        convertTailValue(s.procBody, retT)
    s.procLocalCount = tc.curLocalCount
""")

# --------------------------------------------------------------------------- 14_vm_eval
edit("src/14_vm_eval.nim", "shift helpers",
"""proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
  of ekInt: Val(kind: vkInt, vInt: e.intVal)
""",
"""# ---- bitwise shift helpers: shl/shr are logical (like Nim), ashr is arithmetic ----
# Shift counts >= 64 saturate (shl/shr -> 0, ashr -> 0 or -1); negative counts are an error.
proc nashShl(a, b: int, line: int): int =
  if b < 0: rfail("Negative shift count", line)
  if b >= 64: return 0
  cast[int](cast[uint](a) shl b)

proc nashShr(a, b: int, line: int): int =
  if b < 0: rfail("Negative shift count", line)
  if b >= 64: return 0
  cast[int](cast[uint](a) shr b)

proc nashAshr(a, b: int, line: int): int =
  if b < 0: rfail("Negative shift count", line)
  let n = min(b, 63)
  if a >= 0: cast[int](cast[uint](a) shr n)
  else: not cast[int](cast[uint](not a) shr n)

proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
  of ekInt: Val(kind: vkInt, vInt: e.intVal)
""")

edit("src/14_vm_eval.nim", "unary not on int",
"""    of "not": Val(kind: vkBool, vBool: not v.vBool)
""",
"""    of "not":
      if v.kind == vkInt: Val(kind: vkInt, vInt: not v.vInt)
      else: Val(kind: vkBool, vBool: not v.vBool)
""")

edit("src/14_vm_eval.nim", "bitwise fast ops",
"""    of fboGeneric:
""",
"""    of fboAndInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l and r)
    of fboOrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l or r)
    of fboXorInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l xor r)
    of fboXorBool:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vBool
      let r = vm.evalExpr(fp, curClosure, e.binRight).vBool
      return Val(kind: vkBool, vBool: l xor r)
    of fboShlInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashShl(l, r, e.line))
    of fboShrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashShr(l, r, e.line))
    of fboAshrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashAshr(l, r, e.line))
    of fboGeneric:
""")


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

    if os.path.exists(MARKER) and ROUND in read(MARKER).split() and not args.force:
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
