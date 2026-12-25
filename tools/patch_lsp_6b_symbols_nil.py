#!/usr/bin/env python3
"""lsp-6b-symbols-nil. base: ec16d05 with patch lsp-6-extras applied"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-6b-symbols-nil", title="nil semIndex in lspSymbols; L6 confirmed green")

p.edit('src/24d_lsp_features.nim', 'lspSymbols works without an analysis',
r'''  # LSP SymbolKind: 5 class, 8 field, 10 enum, 12 function, 13 variable, 14 constant, 22 enum member, 23 struct
  for s in stmts:
''',
r'''  # LSP SymbolKind: 5 class, 8 field, 10 enum, 12 function, 13 variable, 14 constant, 22 enum member, 23 struct
  # semFind reads lines through `semIndex`, which is nil when a file is only parsed (not checked)
  let ownIndex = semIndex.isNil
  if ownIndex: semIndex = SemIndex()
  defer:
    if ownIndex: semIndex = nil
  for s in stmts:
''')

p.new_file('tests/lsp/24_symbols_closed_file.json', 'scenario 24_symbols_closed_file',
r'''{
 "files": {
  "shapes.nash": "type ZedPoint = object\n  zedx: int\n  zedy: int\ntype ZedColor = enum\n  zedRed, zedGreen\nvar zedA, zedB = 0\n"
 },
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {}
   }
  },
  {
   "send": {
    "method": "initialized",
    "params": {}
   }
  },
  {
   "send": {
    "id": 10,
    "method": "workspace/symbol",
    "params": {
     "query": "zed"
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "name": "ZedPoint",
      "kind": 23,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 0,
         "character": 5
        },
        "end": {
         "line": 0,
         "character": 13
        }
       }
      }
     },
     {
      "name": "zedx",
      "kind": 8,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 1,
         "character": 2
        },
        "end": {
         "line": 1,
         "character": 6
        }
       }
      },
      "containerName": "ZedPoint"
     },
     {
      "name": "zedy",
      "kind": 8,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 2,
         "character": 2
        },
        "end": {
         "line": 2,
         "character": 6
        }
       }
      },
      "containerName": "ZedPoint"
     },
     {
      "name": "ZedColor",
      "kind": 10,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 3,
         "character": 5
        },
        "end": {
         "line": 3,
         "character": 13
        }
       }
      }
     },
     {
      "name": "zedRed",
      "kind": 22,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 4,
         "character": 2
        },
        "end": {
         "line": 4,
         "character": 8
        }
       }
      },
      "containerName": "ZedColor"
     },
     {
      "name": "zedGreen",
      "kind": 22,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 4,
         "character": 10
        },
        "end": {
         "line": 4,
         "character": 18
        }
       }
      },
      "containerName": "ZedColor"
     },
     {
      "name": "zedA",
      "kind": 13,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 5,
         "character": 4
        },
        "end": {
         "line": 5,
         "character": 8
        }
       }
      }
     },
     {
      "name": "zedB",
      "kind": 13,
      "location": {
       "uri": "${DIR}/shapes.nash",
       "range": {
        "start": {
         "line": 5,
         "character": 10
        },
        "end": {
         "line": 5,
         "character": 14
        }
       }
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 99,
    "method": "shutdown"
   }
  },
  {
   "expect": {
    "id": 99,
    "result": null
   }
  },
  {
   "send": {
    "method": "exit"
   }
  }
 ]
}
''')

p.new_file('tests/lsp/25_call_hierarchy_closed_file.json', 'scenario 25_call_hierarchy_closed_file',
r'''{
 "files": {
  "shapes.nash": "type Point = object\n  x: int\n\nproc area(): int =\n  1\n"
 },
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {}
   }
  },
  {
   "send": {
    "method": "initialized",
    "params": {}
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "languageId": "nash",
      "version": 1,
      "text": "import shapes\necho area()\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/main.nash",
     "diagnostics": []
    }
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/prepareCallHierarchy",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 6
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "name": "area",
      "kind": 12,
      "uri": "${DIR}/shapes.nash",
      "selectionRange": {
       "start": {
        "line": 3,
        "character": 5
       },
       "end": {
        "line": 3,
        "character": 9
       }
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 99,
    "method": "shutdown"
   }
  },
  {
   "expect": {
    "id": 99,
    "result": null
   }
  },
  {
   "send": {
    "method": "exit"
   }
  }
 ]
}
''')

p.edit('docs/roadmaps/28-lsp.md', 'status board',
r'''| L6 | delivered (rev 218), NOT yet run by the maintainer | not reported | 28.21 |
''',
r'''| L6 | done (rev 218, confirmed rev 219) | 3523448 | 28.21 |
''')

p.edit('docs/roadmaps/28-lsp.md', 'results',
r'''## 28.11 Questions for the maintainer''',
r'''Rev 219 (maintainer, rev 218 built): `run_tests.py` 643, REPL 34, LSP 23, all passed; `check_lsp_recovery.py` 0 failed,
RSS level (~4.4 MB); `check_sync.py` in sync (49 / 384 / 390). Binary 3523448 bytes (+176128 over L4; L5 was not
reported). The L6 requests have not been reported as tried in an editor.

Rev 219 also fixes a nil `semIndex` in `lspSymbols` for files that are parsed but not checked (`workspace/symbol`,
call hierarchy); scenarios 24-25.

## 28.11 Questions for the maintainer''')

p.edit('docs/STATUS.md', 'work board',
r'''L6 `lsp-6-extras` delivered (rev 218, not yet run); L7–L8 open''',
r'''L6 `lsp-6-extras` done and confirmed green (rev 219: 23 LSP scenarios); L7–L8 open''')

p.edit('docs/STATUS.md', 'verified state',
r'''`lsp-5-references` + `lsp-5b-subst-keys` (rev 216, confirmed rev 217), latest verified state:''',
r'''`lsp-6-extras` (rev 218, confirmed rev 219), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 23 passed, 0 failed; `check_lsp_recovery.py` 0 failed; binary 3523448 bytes.

`lsp-5-references` + `lsp-5b-subst-keys` (rev 216, confirmed rev 217), earlier verified state:''')

p.edit('ARCHITECTURE.md', 'revision',
r'''**Revision 218** (2026-12-25).''',
r'''**Revision 219** (2026-12-25).''')

p.edit('docs/HISTORY.md', 'history',
r'''  tokens, folding and selection ranges, inlay hints, code action that adds a missing `import` (28.21); LSP scenarios 19-23.
''',
r'''  tokens, folding and selection ranges, inlay hints, code action that adds a missing `import` (28.21); LSP scenarios 19-23.
- **Rev 219** (2026-12-25) `lsp-6b-symbols-nil`: L6 (rev 218) confirmed green by the maintainer: 643 tests, 34 REPL
  tests, 23 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3523448 bytes. Fix (NOT yet
  run): `lspSymbols` read through a nil `semIndex` for files that are only parsed; scenarios 24-25.
''')

p.run()
