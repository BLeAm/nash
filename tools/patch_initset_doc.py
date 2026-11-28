#!/usr/bin/env python3
"""
`initHashSet()` / `initOrderedSet()` without the element type is an error ("Undeclared identifier"): only
`initHashSet[T]()` is typed (10). The BuiltinDocs rows now say so first thing in their description.
The `sig` text stays `name(...)`: ARCHITECTURE.md section 11 requires a sig to start with `name(` (tools/check_sync.py).
Text only: no build needed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-initset-doc", title="BuiltinDocs: initHashSet needs the element type", requires=[])

p.edit("src/16_runner_docs.nim", "initHashSet description",
r'''desc: "An empty set; the element type is written in brackets: initHashSet[int](). set[T] and OrderedSet[T] are the same type; elements keep insertion order."''',
r'''desc: "Always call it WITH the element type in brackets: initHashSet[int]() (a bare initHashSet() is an error). set[T] and OrderedSet[T] are the same type; elements keep insertion order."''')
p.edit("src/16_runner_docs.nim", "initOrderedSet description",
r'''desc: "Same as initHashSet: initOrderedSet[string]()."''',
r'''desc: "Same as initHashSet, with the element type in brackets: initOrderedSet[string]()."''')

p.run()
