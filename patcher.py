#!/usr/bin/env python3
"""
patcher.py - Nim-style value-producing `try` / `if` / `case` for the Nash interpreter.

After patching, the last statement of a `block:` may be a multi-line
`if`/`elif`/`else`, a `case`, or a `try`/`except` (nested to any depth), and the
block takes the value of the branch that ran:

    files = block:
      if argv.rest.len > 0:
        argv.rest
      else:
        if config.include.len > 0:
          config.include
        else:
          walkDirRec(".").filter((e: string) => not e.endsWith(".bak"))

    var a = try: parseInt("x") except: 0          # one-liner
    var b = try:                                  # multi-line
      parseInt("x")
    except:
      0
    var c = if n > 0:                             # `if` / `case` directly as expression
      "pos"
    else:
      "non-pos"

Rules (same as Nim): all branches must have the same type; a branch that ends in
raise / return / break / continue does not count; an `if` without `else` is void.

This script works on BOTH the original sources and sources already patched by the
previous (try-only) version of patcher.py: it upgrades that patch in place.

Files touched:
  src/04_types_ast.nim            Stmt gets a flag `isValue` (tail expr that feeds a block)
  src/07_parser.nim               `try:` / multi-line `if` / `case` accepted as expressions
  src/10_typechecker_expr.nim     type of a block whose tail is if/case/try
  src/12_vm_core.nim              VM gets `lastTail` (where a flagged tail stores its value)
  src/14_vm_eval.nim              block expression returns the tail value
  src/15_vm_exec.nim              flagged expression statements store their value;
                                  `finally` no longer clobbers it

Usage:
    python3 patcher.py                 # run from the project root (where src/ is)
    python3 patcher.py /path/to/nash   # or give the project directory
    python3 patcher.py --dry-run       # only check that everything would apply
    python3 patcher.py --revert        # restore the *.bak files (= the original sources)

Idempotent; every anchor is verified BEFORE anything is written; one-time backups
are kept as <file>.bak (an existing .bak from the earlier patch is left untouched,
so --revert always returns to the original sources).
"""
import os
import shutil
import sys

# =========================================================================== #
# Old (v1 = try-only) texts that must be recognised / replaced
# =========================================================================== #

V1_PARSER_NEW = """\
    return Expr(line: ln, kind: ekBlock, blkLabel: blabel, blkBody: p.parseBlock())
  of tokTry:
    # `try:` used as an expression (Nim: `var x = try: f() except: 0`).
    # It becomes a block expression whose only (= tail) statement is the try
    # statement; the type checker / VM then use the tail-try as the block value.
    return Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: @[p.parseStmt()])
"""

V1_TC_HELPERS = """\
# ---- value-producing `try` (tail of a block expression / `var x = try: ...`) ----
proc stmtDiverges(s: Stmt): bool =
  s.kind in {skRaise, skReturn, skBreak, skContinue}

proc checkTryValue(tc: TypeChecker, s: Stmt): NType

# Checks `stmts` in a fresh scope. The result is the type of the last statement
# when that one yields a value (an expression or a nested `try`), else void.
proc checkTailValue(tc: TypeChecker, stmts: seq[Stmt]): NType =
  let saved = tc.scope
  tc.scope = newScope(saved)
  result = tVoid
  for idx in 0 ..< stmts.len:
    let st = stmts[idx]
    if idx == stmts.len - 1 and st.kind == skExpr:
      result = tc.checkExpr(st.exprStmt)
    elif idx == stmts.len - 1 and st.kind == skTry:
      result = tc.checkTryValue(st)
    else:
      tc.checkStmt(st)
  tc.scope = saved

proc checkTryValue(tc: TypeChecker, s: Stmt): NType =
  let bodyT = tc.checkTailValue(s.tryBody)
  var exceptT = tVoid
  if s.hasExcept:
    let saved = tc.scope
    tc.scope = newScope(saved)
    if s.excVar.len > 0:
      let (isG, sl) = tc.allocVarSlot(s.excVar, tStr, false)
      s.excIsGlobal = isG
      s.excSlot = sl
    exceptT = tc.checkTailValue(s.exceptBody)
    tc.scope = saved
  if s.finallyBody.len > 0:
    let savedF = tc.scope
    tc.scope = newScope(savedF)
    for st in s.finallyBody: tc.checkStmt(st)
    tc.scope = savedF
  if not s.hasExcept:
    return bodyT
  let bodyEnds = s.tryBody.len > 0 and stmtDiverges(s.tryBody[^1])
  let excEnds = s.exceptBody.len > 0 and stmtDiverges(s.exceptBody[^1])
  if bodyT.kind == tkVoid and exceptT.kind == tkVoid: return tVoid
  if bodyT.kind == tkVoid and bodyEnds: return exceptT      # body always leaves (raise/return/...)
  if exceptT.kind == tkVoid and excEnds: return bodyT       # except always leaves
  if not sameType(bodyT, exceptT):
    cfail("TypeError", "'try' expression: body has type '" & $bodyT &
          "' but 'except' has type '" & $exceptT & "'", s.line, tc.curFile)
  bodyT

"""

V1_TC_BLOCK_NEW = """\
      if idx == e.blkBody.len - 1 and st.kind == skExpr:
        blkType = tc.checkExpr(st.exprStmt)
      elif idx == e.blkBody.len - 1 and st.kind == skTry:
        blkType = tc.checkTryValue(st)          # `try` as the value of the block
      else:
        tc.checkStmt(st)
"""

V1_VM_HELPERS = """\
# ---- value-producing `try` (tail of a block expression / `var x = try: ...`) ----
proc execTryValue(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): (ExecSig, Val)

# Runs `stmts`; when the last one is an expression (or a nested `try`) its value
# is returned together with the control-flow signal (if any).
proc execTailValue(vm: VM, fp: int, curClosure: ProcRef, stmts: seq[Stmt]): (ExecSig, Val) =
  for i in 0 ..< stmts.len:
    let st = stmts[i]
    if i == stmts.len - 1:
      if st.kind == skExpr:
        return (ExecSig(kind: sigNone), vm.evalExpr(fp, curClosure, st.exprStmt))
      if st.kind == skTry:
        return vm.execTryValue(fp, curClosure, st)
    let sig = vm.execStmt(fp, curClosure, st)
    if sig.kind != sigNone: return (sig, Val(kind: vkVoid))
  (ExecSig(kind: sigNone), Val(kind: vkVoid))

proc execTryValue(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): (ExecSig, Val) =
  var outSig = ExecSig(kind: sigNone)
  var outVal = Val(kind: vkVoid)
  try:
    try:
      let r = vm.execTailValue(fp, curClosure, s.tryBody)
      outSig = r[0]
      outVal = r[1]
    except CatchableError as ex:
      if not s.hasExcept: raise
      if s.excVar.len > 0:
        vm.setSlot(s.excIsGlobal, s.excSlot, fp, Val(kind: vkStr, vStr: ex.msg))
      let r = vm.execTailValue(fp, curClosure, s.exceptBody)
      outSig = r[0]
      outVal = r[1]
  finally:
    for st in s.finallyBody:
      let sig = vm.execStmt(fp, curClosure, st)
      if sig.kind != sigNone:
        outSig = sig
        break
  (outSig, outVal)

"""

V1_VM_BLOCK_NEW = """\
      if bi == blkLen - 1 and bst.kind == skExpr:
        return vm.evalExpr(fp, curClosure, bst.exprStmt)
      if bi == blkLen - 1 and bst.kind == skTry:
        let tr = vm.execTryValue(fp, curClosure, bst)   # `try` as the value of the block
        if tr[0].kind == sigBreak and (tr[0].label.len == 0 or tr[0].label == e.blkLabel):
          return defaultVal(e.typ)
        if tr[0].kind != sigNone:
          rfail("'return', 'break' and 'continue' cannot leave a block expression", e.line)
        return tr[1]
"""

# =========================================================================== #
# Original (unpatched) texts
# =========================================================================== #

ORIG_PARSER_BLOCK = """\
    return Expr(line: ln, kind: ekBlock, blkLabel: blabel, blkBody: p.parseBlock())
"""
ORIG_TC_BLOCK = """\
      if idx == e.blkBody.len - 1 and st.kind == skExpr:
        blkType = tc.checkExpr(st.exprStmt)
      else:
        tc.checkStmt(st)
"""
ORIG_VM_BLOCK = """\
      if bi == blkLen - 1 and bst.kind == skExpr:
        return vm.evalExpr(fp, curClosure, bst.exprStmt)
"""

# =========================================================================== #
# New (v2) texts
# =========================================================================== #

# ---- 04_types_ast.nim -------------------------------------------------------
AST_OLD = """\
  Stmt = ref object
    line: int
    case kind: StmtKind
"""
AST_NEW = """\
  Stmt = ref object
    line: int
    isValue: bool        # tail expression whose value feeds a block expression (if/case/try)
    case kind: StmtKind
"""
AST_MARKER = "isValue: bool"

# ---- 07_parser.nim ----------------------------------------------------------
PARSER_NEW = """\
    return Expr(line: ln, kind: ekBlock, blkLabel: blabel, blkBody: p.parseBlock())
  of tokTry, tokCase:
    # `try:` / `case` used as an expression (Nim: `var x = try: f() except: 0`).
    # Wrapped into a block expression whose only (= tail) statement is that
    # statement; the type checker / VM then use the tail as the block's value.
    return Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: @[p.parseStmt()])
"""
PARSER_MARKER = "of tokTry, tokCase:"

PARSER_IF_OLD = """\
  of tokIf:
    discard p.advance()
    let cond = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' in inline 'if' expression")
"""
PARSER_IF_NEW = """\
  of tokIf:
    let ifStart = p.pos
    let ifPrev = p.prevLine
    discard p.advance()
    let cond = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' in inline 'if' expression")
    if p.cur.kind == tokNewline:
      # multi-line `if ...:` / `elif` / `else:` used as an expression:
      # re-parse it as a statement and wrap it into a block expression
      p.pos = ifStart
      p.prevLine = ifPrev
      return Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: @[p.parseStmt()])
"""
PARSER_IF_MARKER = "let ifStart = p.pos"

# ---- 10_typechecker_expr.nim ------------------------------------------------
TC_HELPERS_ANCHOR = "proc checkExpr(tc: TypeChecker, e: Expr): NType =\n"
TC_HELPERS = """\
# ---- value-producing tail statements (`if` / `case` / `try`) of a block expression ----
# These run AFTER the statement was type-checked: they read the types the checker
# stored on the tail expressions and flag those expressions (Stmt.isValue) so that
# the VM keeps their value.  Returns (type, alwaysLeaves).
proc joinTailTypes(tc: TypeChecker, parts: seq[(NType, bool)], what: string,
                   line: int): (NType, bool) =
  var res: NType = nil
  for p in parts:
    if p[1]: continue                      # this branch always leaves (raise/return/...)
    if res.isNil: res = p[0]
    elif not sameType(res, p[0]):
      cfail("TypeError", "'" & what & "' expression branches have mismatched types: " &
            $res & " vs " & $p[0], line, tc.curFile)
  if res.isNil: return (tVoid, true)
  (res, false)

proc stmtsTailType(tc: TypeChecker, stmts: seq[Stmt]): (NType, bool) =
  if stmts.len == 0: return (tVoid, false)
  let st = stmts[^1]
  case st.kind
  of skExpr:
    st.isValue = true
    if st.exprStmt.typ.isNil: return (tVoid, false)
    return (st.exprStmt.typ, false)
  of skRaise, skReturn, skBreak, skContinue:
    return (tVoid, true)
  of skIf:
    if st.ifElse.len == 0: return (tVoid, false)     # `if` without `else` has no value
    var parts: seq[(NType, bool)]
    for br in st.ifBranches: parts.add(tc.stmtsTailType(br.body))
    parts.add(tc.stmtsTailType(st.ifElse))
    return tc.joinTailTypes(parts, "if", st.line)
  of skCase:
    var parts: seq[(NType, bool)]
    for br in st.caseBranches: parts.add(tc.stmtsTailType(br.body))
    if st.caseElse.len > 0: parts.add(tc.stmtsTailType(st.caseElse))
    return tc.joinTailTypes(parts, "case", st.line)
  of skTry:
    var parts: seq[(NType, bool)]
    parts.add(tc.stmtsTailType(st.tryBody))
    if st.hasExcept: parts.add(tc.stmtsTailType(st.exceptBody))
    return tc.joinTailTypes(parts, "try", st.line)
  else:
    return (tVoid, false)

"""
TC_HELPERS_MARKER = "proc stmtsTailType(tc: TypeChecker"

TC_BLOCK_NEW = """\
      if idx == e.blkBody.len - 1 and st.kind == skExpr:
        blkType = tc.checkExpr(st.exprStmt)
      elif idx == e.blkBody.len - 1 and st.kind in {skIf, skCase, skTry}:
        tc.checkStmt(st)
        blkType = tc.stmtsTailType(@[st])[0]    # value of the branch that ran
      else:
        tc.checkStmt(st)
"""
TC_BLOCK_MARKER = "blkType = tc.stmtsTailType(@[st])[0]"

# ---- 12_vm_core.nim ---------------------------------------------------------
VMCORE_OLD = """\
    scriptArgs: seq[string]
    executedModules: Table[string, bool]
"""
VMCORE_NEW = """\
    scriptArgs: seq[string]
    executedModules: Table[string, bool]
    lastTail: Val        # value of the last flagged (Stmt.isValue) tail expression
"""
VMCORE_MARKER = "lastTail: Val"

# ---- 14_vm_eval.nim ---------------------------------------------------------
VM_BLOCK_NEW = """\
      if bi == blkLen - 1 and bst.kind == skExpr:
        return vm.evalExpr(fp, curClosure, bst.exprStmt)
      if bi == blkLen - 1 and bst.kind in {skIf, skCase, skTry}:
        vm.lastTail = defaultVal(e.typ)                 # value when no branch yields one
        let tsig = vm.execStmt(fp, curClosure, bst)     # flagged tail exprs fill vm.lastTail
        if tsig.kind == sigBreak and (tsig.label.len == 0 or tsig.label == e.blkLabel):
          return defaultVal(e.typ)
        if tsig.kind != sigNone:
          rfail("'return', 'break' and 'continue' cannot leave a block expression", e.line)
        return vm.lastTail
"""
VM_BLOCK_MARKER = "vm.lastTail = defaultVal(e.typ)"

# ---- 15_vm_exec.nim ---------------------------------------------------------
EXEC_EXPR_OLD = """\
  of skExpr:
    discard vm.callUfcsOrExpr(fp, curClosure, s.exprStmt)
"""
EXEC_EXPR_NEW = """\
  of skExpr:
    if s.isValue: vm.lastTail = vm.callUfcsOrExpr(fp, curClosure, s.exprStmt)
    else: discard vm.callUfcsOrExpr(fp, curClosure, s.exprStmt)
"""
EXEC_EXPR_MARKER = "if s.isValue: vm.lastTail"

EXEC_FINALLY_OLD = """\
    finally:
      for st in s.finallyBody:
        let sig = vm.execStmt(fp, curClosure, st)
        if sig.kind != sigNone:
          outSig = sig
          break
    return outSig
"""
EXEC_FINALLY_NEW = """\
    finally:
      let keepTail = vm.lastTail            # a `finally` must not clobber a block-expression value
      for st in s.finallyBody:
        let sig = vm.execStmt(fp, curClosure, st)
        if sig.kind != sigNone:
          outSig = sig
          break
      vm.lastTail = keepTail
    return outSig
"""
EXEC_FINALLY_MARKER = "let keepTail = vm.lastTail"

# =========================================================================== #
# Steps:  (file, description, done-marker or None, [(old, new), ...], optional)
# The first (old, new) whose `old` occurs exactly once is applied.  Order matters
# where one old text is a substring of another (v1 texts are tried first).
# =========================================================================== #

F_AST = "src/04_types_ast.nim"
F_PARSER = "src/07_parser.nim"
F_TC = "src/10_typechecker_expr.nim"
F_VMCORE = "src/12_vm_core.nim"
F_VMEVAL = "src/14_vm_eval.nim"
F_VMEXEC = "src/15_vm_exec.nim"

STEPS = [
    (F_AST, "ast: Stmt.isValue flag", AST_MARKER,
     [(AST_OLD, AST_NEW)], False),

    (F_PARSER, "parser: `try:` and `case` accepted as expressions", PARSER_MARKER,
     [(V1_PARSER_NEW, PARSER_NEW), (ORIG_PARSER_BLOCK, PARSER_NEW)], False),
    (F_PARSER, "parser: multi-line `if` accepted as expression", PARSER_IF_MARKER,
     [(PARSER_IF_OLD, PARSER_IF_NEW)], False),

    (F_TC, "typechecker: remove try-only helpers of the earlier patch", None,
     [(V1_TC_HELPERS, "")], True),
    (F_TC, "typechecker: tail-value helpers for if/case/try", TC_HELPERS_MARKER,
     [(TC_HELPERS_ANCHOR, TC_HELPERS + TC_HELPERS_ANCHOR)], False),
    (F_TC, "typechecker: block expression may end with if/case/try", TC_BLOCK_MARKER,
     [(V1_TC_BLOCK_NEW, TC_BLOCK_NEW), (ORIG_TC_BLOCK, TC_BLOCK_NEW)], False),

    (F_VMCORE, "vm core: VM.lastTail", VMCORE_MARKER,
     [(VMCORE_OLD, VMCORE_NEW)], False),

    (F_VMEVAL, "vm eval: remove try-only helpers of the earlier patch", None,
     [(V1_VM_HELPERS, "")], True),
    (F_VMEVAL, "vm eval: block expression returns the tail value", VM_BLOCK_MARKER,
     [(V1_VM_BLOCK_NEW, VM_BLOCK_NEW), (ORIG_VM_BLOCK, VM_BLOCK_NEW)], False),

    (F_VMEXEC, "vm exec: flagged expression statements keep their value", EXEC_EXPR_MARKER,
     [(EXEC_EXPR_OLD, EXEC_EXPR_NEW)], False),
    (F_VMEXEC, "vm exec: `finally` keeps the block value", EXEC_FINALLY_MARKER,
     [(EXEC_FINALLY_OLD, EXEC_FINALLY_NEW)], False),
]

# =========================================================================== #
# Machinery
# =========================================================================== #


def read_text(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        raw = f.read()
    crlf = "\r\n" in raw
    return raw.replace("\r\n", "\n"), crlf


def write_text(path, text, crlf):
    if crlf:
        text = text.replace("\n", "\r\n")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def all_files():
    return sorted({s[0] for s in STEPS})


def revert(root):
    restored = 0
    for rel in all_files():
        path = os.path.join(root, rel)
        bak = path + ".bak"
        if os.path.exists(bak):
            shutil.copyfile(bak, path)
            os.remove(bak)
            print("  restored  " + rel)
            restored += 1
    print("Reverted %d file(s)." % restored)
    return 0


def main(argv):
    dry = "--dry-run" in argv
    args = [a for a in argv if not a.startswith("--")]
    root = args[0] if args else os.getcwd()

    if not os.path.isdir(os.path.join(root, "src")):
        print("error: '%s' does not look like the Nash project root (no src/ directory)." % root)
        print("       Run the script from the project root or pass the path as an argument.")
        return 1

    if "--revert" in argv:
        return revert(root)

    files = {}
    for rel in all_files():
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            print("error: missing file " + rel)
            return 1
        files[rel] = list(read_text(path))      # [text, crlf]
    changed = set()
    problems = []

    for rel, desc, marker, alts, optional in STEPS:
        text = files[rel][0]
        if marker is not None and marker in text:
            status = "already applied"
        else:
            status = None
            for old, new in alts:
                n = text.count(old)
                if n == 1:
                    files[rel][0] = text.replace(old, new, 1)
                    changed.add(rel)
                    status = "will patch" if dry else "patched"
                    break
                if n > 1:
                    problems.append("%s: %s -> anchor found %d times, expected exactly 1" % (rel, desc, n))
                    status = "ERROR"
                    break
            if status is None:
                if optional:
                    status = "not needed"
                else:
                    problems.append("%s: %s -> anchor not found" % (rel, desc))
                    status = "ERROR"
        print("  [%-15s] %s  (%s)" % (status, desc, rel))

    if problems:
        print("\nNothing was written. These anchors could not be matched (the source has")
        print("probably changed since this patcher was written):")
        for p in problems:
            print("  - " + p)
        return 2

    if dry:
        print("\nDry run OK: %d file(s) would change." % len(changed))
        return 0

    for rel in sorted(changed):
        path = os.path.join(root, rel)
        bak = path + ".bak"
        if not os.path.exists(bak):
            shutil.copyfile(path, bak)
        write_text(path, files[rel][0], files[rel][1])

    if changed:
        print("\nDone. Patched: " + ", ".join(sorted(changed)))
        print("Rebuild with your usual command, e.g.:  nim c -d:release nash.nim")
    else:
        print("\nNothing to do - already patched.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
