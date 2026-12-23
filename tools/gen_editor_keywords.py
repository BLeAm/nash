#!/usr/bin/env python3
"""Copy nashKeywordList (src/06_lexer.nim) into the editor grammars. Run from the repository root."""
import re
import sys

LEXER = "src/06_lexer.nim"
TARGETS = [  # (file, pattern whose group 2 is the keyword list, separator)
    ("editors/vscode/syntaxes/nash.tmLanguage.json", r'(\\\\b\(\?:)([A-Za-z_|]+)(\)\\\\b)', "|", ()),
    ("editors/neovim/syntax/nash.vim", r'(?m)^(syn keyword nashKeyword )(.*)()$', " ", ()),
    # ned colours these as constants
    ("editors/ned/nash.nims", r'(keywords: @\[")([A-Za-z_", ]+)("\])', '", "', ("true", "false", "nil")),
]


def lexer_keywords():
    with open(LEXER, encoding="utf-8") as f:
        m = re.search(r"const nashKeywordList = \[(.*?)\]", f.read(), re.S)
    if not m:
        sys.exit("nashKeywordList not found in " + LEXER)
    return re.findall(r'"([^"]+)"', m.group(1))


def main():
    words = lexer_keywords()
    for path, pat, sep, skip in TARGETS:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        new, n = re.subn(pat, lambda m: m.group(1) + sep.join(w for w in words if w not in skip) + m.group(3), text)
        if n != 1:
            sys.exit("%s: keyword line matched %d times" % (path, n))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)
        print("%s: %d keywords" % (path, len([w for w in words if w not in skip])))


if __name__ == "__main__":
    main()
