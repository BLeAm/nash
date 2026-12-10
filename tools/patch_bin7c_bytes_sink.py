#!/usr/bin/env python3
"""
Follow-up of 21.8 round C2: `bytesToVal` takes its string as `sink`, so the bytes read from a file are moved into the packed seq
instead of copied (peak memory of `readBytes` on a 10 MB file: data twice -> data once).
Run from the repository root:  python3 tools/patch_bin7c_bytes_sink.py --dry-run   then without the flag.
Base: `bin-7b-packed-bytes` (rev 104) with the documentation patches up to rev 107.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-7c-bytes-sink",
          title="bytesToVal takes a sink string (no transient copy of the bytes of readBytes / readStreamBytes / ...)",
          requires=["bin-7b-packed-bytes"])

p.edit("src/13_vm_builtins.nim", "bytesToVal: sink parameter",
r'''proc bytesToVal(s: string): Val = newBytesVal(s)
''',
r'''# `sink`: the producers pass a temporary (the bytes just read), which is moved into the seq; a plain `string` parameter would copy it.
proc bytesToVal(s: sink string): Val = newBytesVal(s)
''')

p.edit("ARCHITECTURE.md", "revision number", "**Revision 107** (2026-12-11).", "**Revision 108** (2026-12-11).")

p.edit("ARCHITECTURE.md", "history: rev 108",
r'''test n446, from a REPL check by the maintainer (`map` over a seq that the callback grows).
''',
r'''test n446, from a REPL check by the maintainer (`map` over a seq that the callback grows).
rev 108 = `bin-7c-bytes-sink` (NOT yet run by the maintainer): `bytesToVal` (13) takes its string as `sink string`; before, the non-`sink` parameter made `newBytesVal` copy the bytes that `readBytes` had just read, so the peak held the data twice (measured on a 200 MB string in a stand-alone Nim 2.4.3 program: 392160 KB with the plain parameter, 196960 KB with `sink`); no behaviour change, no new test; expected `mem_after` for the 10 MB script: about 14 MB instead of 24360 KB (not measured).
''')

p.edit("ARCHITECTURE.md", "21.8.5: where the rest of the memory went",
r'''which fits 24 -> 1 (inferred; `sizeof(Val)` itself was never printed).
''',
r'''which fits 24 -> 1 (inferred; `sizeof(Val)` itself was never printed). The 24360 KB still held the 10 MB of input twice for a moment: `bytesToVal` took a plain `string`, so `newBytesVal` copied what `binReadFileSlice` had returned (rev 108 makes the parameter `sink`). If a later measurement still shows about twice the input plus the interpreter, the next place to look is `binReadFileSlice` in `03e_binary.nim` (not sent so far).
''')

p.run()
