#!/usr/bin/env python3
import re
from pathlib import Path

type_pat = re.compile(r"^type.*(?:\r?\n[ \t]+.*)*", re.M)
proc_pat = re.compile(r"^proc\b(?:[^=(){}]|\([^)]*\)|\{[^}]*\})*=", re.M)

files = sorted(
    p for p in Path("src").rglob("*")
    if p.is_file() and p.suffix != ".bak"
)

sections = [
    "### This file consists of the Nash project's structure and all interfaces within each file, helping the user and AI communicate, reference, and collaborate to develop the project.\n\n"
    "=====================\nProject structure\n\n./nash.nim\n"
    + "\n".join(f"./{f.as_posix()}" for f in files),

    "\n=======================\nInterfaces within each file.\n\n\n"
    f"------------- ./nash.nim ------------\n{Path('nash.nim').read_text(encoding='utf-8')}\n"
]

for f in files:
    data = f.read_text(encoding="utf-8")
    matches = "\n".join(type_pat.findall(data) + proc_pat.findall(data))
    sections.append(f"------------- ./{f.as_posix()} ------------\n{matches}\n")

Path("interfaces.txt").write_text("\n".join(sections), encoding="utf-8")

