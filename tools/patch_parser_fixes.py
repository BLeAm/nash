#!/usr/bin/env python3
"""
Parser/lexer/completion fixes:
  * inline `if` expression: `elif` chains, and a command call as condition (`if word.endsWith '.py': a else: b`);
    the `if` / `elif` / `while` statements accept a command call as condition too
  * unnamed tuple types: `var a: (string, int)`, `(name: string, age: int)`, `tuple[string, int]` (was: Expected type name)
  * errors inside `{expr}` of `&"..."` and `$"..."` strings name the real line (tokenize gets `firstLine`)
  * `s.<Tab>` offers `insert` for a string
Run from the repository root:  python3 tools/patch_parser_fixes.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-parser-fixes",
          title="inline if/elif, command-call conditions, unnamed tuple types, line numbers in {expr}, insert completion",
          requires=[])

# base commit seen by the author: the sources of ARCHITECTURE.md rev 69 (src/04, 06, 07, 19, 22 as sent)

p.edit('src/07_parser.nim', 'forward declaration of parseExprOrCommand',
r"""proc parseBlock(p: var Parser): seq[Stmt]
proc parseTypeNode(p: var Parser): TypeNode
""",
r"""proc parseBlock(p: var Parser): seq[Stmt]
proc parseTypeNode(p: var Parser): TypeNode
proc parseExprOrCommand(p: var Parser): Expr
""")

p.edit('src/07_parser.nim', 'interpolation: tokenize the {expr} with its real line number',
r"""      var subParser = Parser(toks: tokenize(innerCode, file), pos: 0, file: file)
""",
r"""      # the tokens of `{expr}` carry the line of the string (plus the line breaks before the '{' in a multi-line string),
      # so a parse, type or run time error in it names the right line instead of always 1
      let innerLine = line + raw[0 ..< start].count('\n')
      var subParser = Parser(toks: tokenize(innerCode, file, innerLine), pos: 0, file: file)
""")

p.edit('src/07_parser.nim', 'types: unnamed tuple types (string, int) and tuple[string, int]',
r"""proc parseTypeNode(p: var Parser): TypeNode =
  let ln = p.cur.line
  if p.match(tokTuple):
    discard p.expect(tokLBracket, "Expected '[' after 'tuple'")
    var fields: seq[tuple[name: string, typ: TypeNode]]
    if not p.match(tokRBracket):
      while true:
        if p.cur.kind == tokIdent and (p.peek().kind == tokColon or p.peek().kind == tokComma):
          var names = @[p.advance().lexeme]
          while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)
          discard p.expect(tokColon)
          let ft = p.parseTypeNode()
          for n in names: fields.add((n, ft))
        else:
          fields.add(("", p.parseTypeNode()))
        if not p.match(tokComma): break
      discard p.expect(tokRBracket)
    return TypeNode(line: ln, kind: tnTuple, tnTupFields: fields)
""",
r"""# Does the tuple field list at the cursor start with named fields (`a: int` / `a, b: int`)? Otherwise it is a list of types
# (`tuple[string, int]`, `(string, seq[int])`).
proc tupleFieldIsNamed(p: Parser): bool =
  var j = p.pos
  while j + 1 < p.toks.len and p.toks[j].kind == tokIdent and p.toks[j + 1].kind == tokComma: j += 2
  result = j + 1 < p.toks.len and p.toks[j].kind == tokIdent and p.toks[j + 1].kind == tokColon

# The fields of a tuple type after its opening bracket, up to and including `closer` (']' of `tuple[..]`, ')' of `(..)`).
proc parseTupleFieldList(p: var Parser, closer: TokKind): seq[tuple[name: string, typ: TypeNode]] =
  if p.match(closer): return
  while true:
    if p.tupleFieldIsNamed():
      var names = @[p.advance().lexeme]
      while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)
      discard p.expect(tokColon)
      let ft = p.parseTypeNode()
      for n in names: result.add((n, ft))
    else:
      result.add(("", p.parseTypeNode()))
    if not p.match(tokComma): break
    if p.cur.kind == closer: break
  discard p.expect(closer)

proc parseTypeNode(p: var Parser): TypeNode =
  let ln = p.cur.line
  if p.match(tokTuple):
    discard p.expect(tokLBracket, "Expected '[' after 'tuple'")
    let fields = p.parseTupleFieldList(tokRBracket)
    return TypeNode(line: ln, kind: tnTuple, tnTupFields: fields)

  if p.match(tokLParen):
    # Nim's tuple type without the keyword: `(string, int)`, `(name: string, age: int)`; `(T)` is just T
    let fields = p.parseTupleFieldList(tokRParen)
    if fields.len == 0:
      cfail("ParseError", "Expected a type, got '()'", ln, p.file)
    if fields.len == 1 and fields[0].name.len == 0:
      return fields[0].typ
    return TypeNode(line: ln, kind: tnTuple, tnTupFields: fields)
""")

p.edit('src/07_parser.nim', 'inline if: command-call condition',
r"""    let cond = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' in inline 'if' expression")
""",
r"""    let cond = p.parseExprOrCommand()
    discard p.expect(tokColon, "Expected ':' in inline 'if' expression")
""")

p.edit('src/07_parser.nim', 'inline if: elif chain',
r"""    let tExpr = p.parseExpr()
    discard p.expect(tokElse, "Inline 'if' expression requires 'else:'")
    discard p.expect(tokColon, "Expected ':' after 'else'")
    let eExpr = p.parseExpr()
    result = Expr(line: ln, kind: ekIfExpr, ifeCond: cond, ifeThen: tExpr, ifeElse: eExpr)
""",
r"""    let tExpr = p.parseExpr()
    result = Expr(line: ln, kind: ekIfExpr, ifeCond: cond, ifeThen: tExpr)
    var tail = result
    while p.cur.kind == tokElif:
      # `if a: x elif b: y else: z` is nested ekIfExpr nodes: the `elif` is the `else` of the one before
      let eln = p.advance().line
      let c2 = p.parseExprOrCommand()
      discard p.expect(tokColon, "Expected ':' after 'elif' condition")
      let t2 = p.parseExpr()
      let node = Expr(line: eln, kind: ekIfExpr, ifeCond: c2, ifeThen: t2)
      tail.ifeElse = node
      tail = node
    discard p.expect(tokElse, "Inline 'if' expression requires 'else:'")
    discard p.expect(tokColon, "Expected ':' after 'else'")
    tail.ifeElse = p.parseExpr()
""")

p.edit('src/07_parser.nim', 'if statement: command-call condition',
r"""    let c0 = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' after 'if' condition")
""",
r"""    let c0 = p.parseExprOrCommand()
    discard p.expect(tokColon, "Expected ':' after 'if' condition")
""")

p.edit('src/07_parser.nim', 'elif: command-call condition',
r"""        let ec = p.parseExpr()
        discard p.expect(tokColon, "Expected ':' after 'elif' condition")
""",
r"""        let ec = p.parseExprOrCommand()
        discard p.expect(tokColon, "Expected ':' after 'elif' condition")
""")

p.edit('src/07_parser.nim', 'while: command-call condition',
r"""    let cond = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' after 'while' condition")
""",
r"""    let cond = p.parseExprOrCommand()
    discard p.expect(tokColon, "Expected ':' after 'while' condition")
""")

p.edit('src/06_lexer.nim', 'tokenize: first line number parameter',
r"""proc tokenize(src: string, file = ""): seq[Token] =
  var
    i = 0
    line = 1
""",
r"""proc tokenize(src: string, file = "", firstLine = 1): seq[Token] =
  var
    i = 0
    line = firstLine       # `firstLine` > 1 for the {expr} of an interpolated string (07), so its errors name the real line
""")

p.edit('src/19_completion.nim', 'string completion: insert',
r"""                "isCombining", "validateUtf8"]""",
r"""                "isCombining", "validateUtf8", "insert"]""")

p.edit('src/22_pager_manual.nim', 'manual: unnamed tuple types',
r"""  (also OrderedSet[T], set[T]: one type, insertion order) | tuple[a: int,
  b: string] | object | enum | ref object | proc(x: int): int | JsonNode |
  Regex | Process | HtmlNode. User types: `type Name = ...` (also generic,
  see 6).
""",
r"""  (also OrderedSet[T], set[T]: one type, insertion order) | tuple[a: int,
  b: string] | (string, int) (an unnamed tuple, also tuple[string, int]) |
  object | enum | ref object | proc(x: int): int | JsonNode | Regex |
  Process | HtmlNode. User types: `type Name = ...` (also generic, see 6).
""")

p.edit('src/22_pager_manual.nim', 'manual: inline elif, command call condition',
r"""let kind = if x > 0: "pos" else: "other"      # also as an expression
""",
r"""let kind = if x > 0: "pos" else: "other"      # also as an expression
let sign = if x > 0: 1 elif x < 0: -1 else: 0   # elif works as well
if name.endsWith ".py":                       # a command call as condition
  echo "python"
""")

p.run()
