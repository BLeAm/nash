#!/usr/bin/env python3
"""
patcher.py - add Nim-style `try` *expressions* to the Nash interpreter.

After patching, all of these work (and yield the value of the last expression
of the `try` body, or of the `except` body when an exception was raised):

    var a = try: parseInt("x") except: 0

    var b = try:
      parseInt("x")
    except:
      0

    var c = block:
      try:
        parseInt("x")
      except:
        0

It also lets `try`/`except`/`finally` (and therefore `defer`) appear as the
last statement of a `block:` expression, and nested `try` expressions.

How it works (3 files touched, nothing else):
  src/07_parser.nim         `try:` in expression position is wrapped into a
                            block expression:  ekBlock(blkBody = @[<try stmt>])
  src/10_typechecker_expr.nim  a block expression whose LAST statement is a
                            `try` gets the type of the try body / except body
                            (they must agree, unless one of them ends in
                            raise / return / break / continue).
  src/14_vm_eval.nim        the same case in the VM: evaluate the try and
                            return the value of its tail expression.

Usage:
    python3 patcher.py                 # run from the project root (where src/ is)
    python3 patcher.py /path/to/nash   # or give the project directory
    python3 patcher.py --dry-run       # only check that everything would apply
    python3 patcher.py --revert        # restore the *.bak files made by the patch

The script is idempotent (safe to run twice), checks every anchor BEFORE
writing anything, and keeps a one-time backup as <file>.bak.
"""
import os
import shutil
import sys

# --------------------------------------------------------------------------- #
# Patch definitions
# --------------------------------------------------------------------------- #

PARSER_FILE = "src/07_parser.nim"
TC_FILE = "src/10_typechecker_expr.nim"
VM_FILE = "src/14_vm_eval.nim"

# ---- 1. parser: `try:` as an expression -------------------------------------
PARSER_OLD = """\
    return Expr(line: ln, kind: ekBlock, blkLabel: blabel, blkBody: p.parseBlock())
"""
PARSER_NEW = """\
    return Expr(line: ln, kind: ekBlock, blkLabel: blabel, blkBody: p.parseBlock())
  of tokTry:
    # `try:` used as an expression (Nim: `var x = try: f() except: 0`).
    # It becomes a block expression whose only (= tail) statement is the try
    # statement; the type checker / VM then use the tail-try as the block value.
    return Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: @[p.parseStmt()])
"""
PARSER_MARKER = "`try:` used as an expression"

# ---- 2. type checker ---------------------------------------------------------
TC_HELPERS_ANCHOR = "proc checkExpr(tc: TypeChecker, e: Expr): NType =\n"
TC_HELPERS = """\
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
TC_MARKER = "proc checkTryValue(tc: TypeChecker, s: Stmt): NType =\n"

TC_BLOCK_OLD = """\
      if idx == e.blkBody.len - 1 and st.kind == skExpr:
        blkType = tc.checkExpr(st.exprStmt)
      else:
        tc.checkStmt(st)
"""
TC_BLOCK_NEW = """\
      if idx == e.blkBody.len - 1 and st.kind == skExpr:
        blkType = tc.checkExpr(st.exprStmt)
      elif idx == e.blkBody.len - 1 and st.kind == skTry:
        blkType = tc.checkTryValue(st)          # `try` as the value of the block
      else:
        tc.checkStmt(st)
"""
TC_BLOCK_MARKER = "blkType = tc.checkTryValue(st)"

# ---- 3. VM -------------------------------------------------------------------
VM_HELPERS_ANCHOR = "proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =\n"
VM_HELPERS = """\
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
VM_MARKER = "proc execTryValue(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): (ExecSig, Val) =\n"

VM_BLOCK_OLD = """\
      if bi == blkLen - 1 and bst.kind == skExpr:
        return vm.evalExpr(fp, curClosure, bst.exprStmt)
"""
VM_BLOCK_NEW = """\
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
VM_BLOCK_MARKER = "let tr = vm.execTryValue(fp, curClosure, bst)"

# Each step: (file, description, marker (already applied?), old, new)
# "insert-before" steps use old == anchor and new == helpers + anchor.
STEPS = [
    (PARSER_FILE, "parser: accept `try:` in expression position",
     PARSER_MARKER, PARSER_OLD, PARSER_NEW),
    (TC_FILE, "typechecker: helpers for value-producing try",
     TC_MARKER, TC_HELPERS_ANCHOR, TC_HELPERS + TC_HELPERS_ANCHOR),
    (TC_FILE, "typechecker: block expression may end with try",
     TC_BLOCK_MARKER, TC_BLOCK_OLD, TC_BLOCK_NEW),
    (VM_FILE, "vm: helpers for value-producing try",
     VM_MARKER, VM_HELPERS_ANCHOR, VM_HELPERS + VM_HELPERS_ANCHOR),
    (VM_FILE, "vm: block expression may end with try",
     VM_BLOCK_MARKER, VM_BLOCK_OLD, VM_BLOCK_NEW),
]

# --------------------------------------------------------------------------- #
# Machinery
# --------------------------------------------------------------------------- #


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


def revert(root):
    restored = 0
    for rel in sorted({s[0] for s in STEPS}):
        path = os.path.join(root, rel)
        bak = path + ".bak"
        if os.path.exists(bak):
            shutil.copyfile(bak, path)
            os.remove(bak)
            print("  restored  " + rel)
            restored += 1
        else:
            print("  (no backup for " + rel + ")")
    print("Reverted %d file(s)." % restored)
    return 0


def main(argv):
    dry = "--dry-run" in argv
    do_revert = "--revert" in argv
    args = [a for a in argv if not a.startswith("--")]
    root = args[0] if args else os.getcwd()

    if not os.path.isdir(os.path.join(root, "src")):
        print("error: '%s' does not look like the Nash project root (no src/ directory)." % root)
        print("       Run the script from the project root or pass the path as an argument.")
        return 1

    if do_revert:
        return revert(root)

    # Load every file once, work on in-memory copies.
    files = {}
    for rel in sorted({s[0] for s in STEPS}):
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            print("error: missing file " + rel)
            return 1
        files[rel] = list(read_text(path))  # [text, crlf]

    plan = []      # (rel, description, status)
    problems = []
    for rel, desc, marker, old, new in STEPS:
        text = files[rel][0]
        if marker in text:
            plan.append((rel, desc, "already applied"))
            continue
        n = text.count(old)
        if n != 1:
            problems.append("%s: %s -> anchor found %d time(s), expected exactly 1" % (rel, desc, n))
            continue
        files[rel][0] = text.replace(old, new, 1)
        plan.append((rel, desc, "will patch" if dry else "patched"))

    for rel, desc, status in plan:
        print("  [%-15s] %s  (%s)" % (status, desc, rel))

    if problems:
        print("")
        print("Nothing was written. These anchors could not be matched (the source has")
        print("probably changed since this patcher was written):")
        for p in problems:
            print("  - " + p)
        return 2

    changed = [rel for rel in files
               if any(r == rel and s in ("patched", "will patch") for r, _, s in plan)]
    if dry:
        print("\nDry run OK: %d file(s) would change." % len(changed))
        return 0

    for rel in changed:
        path = os.path.join(root, rel)
        bak = path + ".bak"
        if not os.path.exists(bak):
            shutil.copyfile(path, bak)
        write_text(path, files[rel][0], files[rel][1])

    if changed:
        print("\nDone. Patched: " + ", ".join(changed))
        print("Rebuild with your usual command, e.g.:  nim c -d:release nash.nim")
    else:
        print("\nNothing to do - already patched.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
