#!/usr/bin/env python3
"""
Consistency checks that the compiler cannot do. Run from the repository root:  python3 tools/check_sync.py

  1. lexer keywords   : the words handled by `case word` in src/06_lexer.nim == nashKeywordList
  2. builtin docs     : every builtin typed in src/09_typechecker_builtins.nim (checkBuiltinCall) has a row in
                        BuiltinDocs (src/16_runner_docs.nim), and every row's `sig` starts with `name(`
  3. row syntax      : every BuiltinDoc row is one well-formed line with properly escaped quotes
  4. duplicate labels : no `of "name":` label appears twice inside checkBuiltinCall / evalBuiltin
                        (the Nim compiler also rejects it, but this names the culprit)
  5. HTML wiring      : every BuiltinDocs row of category "HTML" is in NashBuiltinFuncs (src/16), and every row whose first
                        parameter is an HtmlNode is in HtmlMethods (src/19), whose first parameter is a seq[HtmlNode] in HtmlSeqMethods
  6. manual           : ManualSource (src/22_pager_manual.nim) keeps lines <= 78 columns (the pager counts lines),
                        numbered headings `## 1.` .. `## N.` in order, exactly one @@KEYWORDS@@ and one @@BUILTINS@@
                        line, balanced ``` code fences
  7. stdlib modules   : every BuiltinDocs row of category "HTML", "Date/Time", "JSON", "Math", "Random", "Stats" is in the corresponding table in
                        src/08b_std_modules.nim, and those tables list only documented builtins of that category
  8. FileStream wiring: every BuiltinDocs row whose first parameter is a FileStream is in FileStreamMethods (src/19), and
                        FileStreamMethods lists only documented builtins
Exit code 0 = everything in sync.
"""
import re
import sys


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def labels(text, indent=None):
    """String labels of `of "a", "b":` lines. With `indent`, only lines indented by exactly that many
    spaces count: this selects the labels of the main `case name` and skips nested `case` statements."""
    lead = r"\s*" if indent is None else " {%d}" % indent
    pat = r"^" + lead + r'of ((?:"[^"]+"(?:,\s*)?)+):'
    out = []
    for m in re.finditer(pat, text, re.M):
        out += re.findall(r'"([^"]+)"', m.group(1))
    return out


def manual_problems(text, path="src/22_pager_manual.nim"):
    """Structural checks of ManualSource (check 6). Returns a list of problem strings."""
    m = re.search(r'const ManualSource = """\n(.*?)\n"""', text, re.S)
    if not m:
        return ["ManualSource not found in %s" % path]
    first = text[:m.start(1)].count("\n") + 1
    out, nums, fence = [], [], False
    counts = {"@@KEYWORDS@@": 0, "@@BUILTINS@@": 0}
    for i, raw in enumerate(m.group(1).split("\n")):
        no = first + i
        line = raw.replace("TRIPLEQ", '"' * 3)     # the renderer expands TRIPLEQ before printing
        if len(line) > 78:
            out.append("%s:%d: manual line is %d columns (limit 78): %s" % (path, no, len(line), line.strip()[:50]))
        if line.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if line in counts:
            counts[line] += 1
        if line.startswith("## "):
            h = re.match(r"## (\d+)\. \S", line)
            if not h:
                out.append("%s:%d: manual heading is not of the form `## N. TITLE`: %s" % (path, no, line))
            else:
                nums.append(int(h.group(1)))
    if fence:
        out.append("%s: a ``` code fence in the manual is never closed" % path)
    if nums != list(range(1, len(nums) + 1)):
        out.append("%s: manual headings are not numbered 1..N in order: %s" % (path, nums))
    for k, c in counts.items():
        if c != 1:
            out.append("%s: %s must appear on a line of its own exactly once (found %d)" % (path, k, c))
    return out


def main():
    problems = []
    lexer = read("src/06_lexer.nim")
    m = re.search(r"let k = case word\n(.*?)\n\s*else: tokIdent", lexer, re.S)
    if not m:
        sys.exit("cannot find `case word` in src/06_lexer.nim")
    lex_words = set(labels(m.group(1)))
    m2 = re.search(r"const nashKeywordList = \[(.*?)\]", lexer, re.S)
    if not m2:
        problems.append("nashKeywordList not found in src/06_lexer.nim")
    else:
        listed = set(re.findall(r'"([^"]+)"', m2.group(1)))
        for w in sorted(lex_words - listed):
            problems.append("keyword '%s' is lexed but missing from nashKeywordList" % w)
        for w in sorted(listed - lex_words):
            problems.append("nashKeywordList has '%s' which the lexer does not treat as a keyword" % w)

    tc = read("src/09_typechecker_builtins.nim")
    start = tc.find("proc checkBuiltinCall")
    names09 = labels(tc[start:], 2) if start >= 0 else []
    docs = read("src/16_runner_docs.nim")
    doc_rows = re.findall(r'BuiltinDoc\(name: "([^"]+)", sig: "((?:[^"\\]|\\.)*)"', docs)
    doc_names = {n for n, _ in doc_rows}
    for n in sorted(set(names09) - doc_names):
        problems.append("builtin '%s' (typed in 09) has no row in BuiltinDocs (16)" % n)
    for n, sig in doc_rows:
        if not sig.startswith(n + "("):
            problems.append("BuiltinDocs row '%s': sig %r does not start with '%s('" % (n, sig, n))
    row_pat = re.compile(r'^\s*BuiltinDoc\(name: "[^"]*", sig: "(?:[^"\\]|\\.)*", category: "[^"]*", '
                         r'desc: "(?:[^"\\]|\\.)*"\),?\s*$')
    for i, line in enumerate(docs.splitlines(), 1):
        if "BuiltinDoc(name:" in line and not row_pat.match(line):
            problems.append("src/16_runner_docs.nim:%d: BuiltinDoc row is not a well-formed one-line literal "
                            "(unescaped quote?): %s" % (i, line.strip()[:90]))
    seen = set()
    for n in names09:
        if n in seen:
            problems.append("duplicate label '%s' in checkBuiltinCall (09)" % n)
        seen.add(n)
    vm = read("src/13_vm_builtins.nim")
    vstart = vm.find("proc evalBuiltin")
    seen = set()
    for n in labels(vm[vstart:], 4) if vstart >= 0 else []:
        if n in seen:
            problems.append("duplicate label '%s' in evalBuiltin (13)" % n)
        seen.add(n)

    comp = read("src/19_completion.nim")

    def name_list(text, pattern):
        mm = re.search(pattern, text, re.S)
        return set(re.findall(r'"([^"]+)"', mm.group(1))) if mm else None

    html_methods = name_list(comp, r"\bHtmlMethods = \[(.*?)\]")
    html_seq_methods = name_list(comp, r"\bHtmlSeqMethods = \[(.*?)\]")
    nash_funcs = name_list(docs, r"NashBuiltinFuncs = \[(.*?)\n  \]")
    for what, found in (("HtmlMethods", html_methods), ("HtmlSeqMethods", html_seq_methods), ("NashBuiltinFuncs", nash_funcs)):
        if found is None:
            problems.append("%s not found (src/19_completion.nim / src/16_runner_docs.nim)" % what)
    for n, sig, cat in re.findall(r'BuiltinDoc\(name: "([^"]+)", sig: "((?:[^"\\]|\\.)*)", category: "([^"]*)"', docs):
        if cat != "HTML":
            continue
        if nash_funcs is not None and n not in nash_funcs:
            problems.append("HTML builtin '%s' is missing from NashBuiltinFuncs (16)" % n)
        fm = re.match(r"^[^(]+\(\w+: (?:var )?([^,)]+)", sig)
        first = fm.group(1).strip() if fm else ""
        if (first == "HtmlNode" or first.startswith("HtmlNode |")) and html_methods is not None and n not in html_methods:
            problems.append("'%s' takes an HtmlNode but is missing from HtmlMethods (19)" % n)
        if first == "seq[HtmlNode]" and html_seq_methods is not None and n not in html_seq_methods:
            problems.append("'%s' takes a seq[HtmlNode] but is missing from HtmlSeqMethods (19)" % n)

    problems += manual_problems(read("src/22_pager_manual.nim"))

    std_mod = read("src/08b_std_modules.nim")
    cat_to_const = {
        "HTML": ("html", "NativeHtmlBuiltins"),
        "Date/Time": ("times", "NativeTimesBuiltins"),
        "JSON": ("json", "NativeJsonBuiltins"),
        "Math": ("math", "NativeMathBuiltins"),
        "Random": ("random", "NativeRandomBuiltins"),
        "Stats": ("stats", "NativeStatsBuiltins"),
    }
    doc_by_cat = {}
    for n, _, cat in re.findall(r'BuiltinDoc\(name: "([^"]+)", sig: "((?:[^"\\]|\\.)*)", category: "([^"]*)"', docs):
        doc_by_cat.setdefault(cat, set()).add(n)
    for cat, (mod_name, const_name) in cat_to_const.items():
        listed = name_list(std_mod, r"\b" + const_name + r" = \[(.*?)\]")
        if listed is None:
            problems.append("%s not found in src/08b_std_modules.nim" % const_name)
            continue
        expected = doc_by_cat.get(cat, set())
        for n in sorted(expected - listed):
            problems.append("BuiltinDocs '%s' (category %s) is missing from %s (08b)" % (n, cat, const_name))
        for n in sorted(listed - expected):
            problems.append("%s (08b) lists '%s' which is not in BuiltinDocs category %s" % (const_name, n, cat))

    fs_methods = name_list(comp, r"\bFileStreamMethods = \[(.*?)\]")
    if fs_methods is None:
        problems.append("FileStreamMethods not found in src/19_completion.nim")
    else:
        for n, sig, cat in re.findall(r'BuiltinDoc\(name: "([^"]+)", sig: "((?:[^"\\]|\\.)*)", category: "([^"]*)"', docs):
            fm = re.match(r"^[^(]+\(\w+: (?:var )?([^,)]+)", sig)
            first = fm.group(1).strip() if fm else ""
            if "FileStream" in first and n not in fs_methods:
                problems.append("'%s' takes a FileStream but is missing from FileStreamMethods (19)" % n)
        for n in sorted(fs_methods - doc_names):
            problems.append("FileStreamMethods (19) lists '%s' which has no row in BuiltinDocs" % n)

    if problems:
        print("OUT OF SYNC:")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("in sync: %d lexer words, %d builtins typed, %d documented rows" % (len(lex_words), len(set(names09)), len(doc_rows)))


if __name__ == "__main__":
    main()
