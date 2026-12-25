#!/usr/bin/env python3
"""
Follow-up patch lsp-5b-subst-keys (roadmap 28, L5):
  - substitute ${DIR} in dict keys as well as values in tools/run_lsp_tests.py (WorkspaceEdit.changes keys are URIs)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-5b-subst-keys",
          title="substitute ${DIR} in dict keys in tools/run_lsp_tests.py",
          requires=["lsp-5-references"])

# base commit: ec16d05 + lsp-5-references

p.edit("tools/run_lsp_tests.py", "substitute ${DIR} in dict keys too",
"""def subst(v, d):
    if isinstance(v, str):
        return v.replace("${DIR}", d)
    if isinstance(v, list):
        return [subst(x, d) for x in v]
    if isinstance(v, dict):
        return {k: subst(x, d) for k, x in v.items()}
    return v""",
"""def subst(v, d):
    if isinstance(v, str):
        return v.replace("${DIR}", d)
    if isinstance(v, list):
        return [subst(x, d) for x in v]
    if isinstance(v, dict):
        return {subst(k, d): subst(x, d) for k, x in v.items()}
    return v""")

p.run()
