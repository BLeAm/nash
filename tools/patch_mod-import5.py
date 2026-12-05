#!/usr/bin/env python3
"""
mod-import5: the import gate of times/json/html is permanent, --strict-std is removed, `export <native>` forwards
the gated names. Base: d0e0c64 (dev-native_builtin_mod_namespace).
Run from the repository root:  python3 tools/patch_mod-import5.py --dry-run
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-import5", title="permanent native import gate + export forwarding")

HDR = "# nash-flags: --strict-std\n"


def rewrite(path, desc, fn):
    """Whole-file edit for test files: fn(text) -> new text, or None when the file is not what was expected."""
    if not os.path.isfile(path):
        p.edit(path, desc, "<missing>", "")
        return
    with open(path, encoding="utf-8", newline="") as f:
        old = f.read().replace("\r\n", "\n")
    new = fn(old)
    if new is None:
        p.edit(path, desc, "<unexpected content: %s>" % desc, "")
    else:
        p.edit(path, desc, old, new)


def add_import(mods):
    def fn(text):
        if any(l.startswith("import ") for l in text.split("\n")):
            return None
        line = "import %s\n" % mods
        if text.startswith("# expect-error:"):
            head, rest = text.split("\n", 1)
            return head + "\n" + line + rest
        return line + text
    return fn


# ---------------- 08: the gate is always on ----------------
p.edit("src/08_typechecker_core.nim", "field comment",
"""    strictStd: bool                      # section 20: builtins of times/json/html need an import (CONTRACT(TcSnapshot): mirrored in 21)
""",
"""    strictStd: bool                      # section 20: always true (builtins of times/json/html need an import); mirrored in 21
""")

p.edit("src/08_typechecker_core.nim", "remove gStrictStd",
"""# NOTE(design): temporary transition switch of section 20 (rounds 2-4). main() (25) sets it from `--strict-std` before any
# TypeChecker exists (runScript / checkScript in 16 build their own checker); round 5 removes it and makes the gate permanent.
var gStrictStd = false

""", "")

p.edit("src/08_typechecker_core.nim", "gate on",
"""    strictStd: gStrictStd
""",
"""    strictStd: true
""")

p.edit("src/08_typechecker_core.nim", "type comment",
"""  # NOTE(design): the date/time types are visible without an import unless strictStd is on (section 20; the gate is
  # requireNativeType / checkNativeConst in 08b); see 04b_times.nim
""",
"""  # NOTE(design): the date/time types are registered here, but their names need `import times` (section 20; the gate is
  # requireNativeType / checkNativeConst in 08b); see 04b_times.nim
""")

# ---------------- 25: no more --strict-std ----------------
p.edit("src/25_cli_main.nim", "remove --strict-std",
"""  var argv = commandLineParams()
  # TODO(maint): temporary transition switch of section 20 (see gStrictStd in 08); removed by round 5
  while argv.len > 0 and argv[0] == "--strict-std":
    gStrictStd = true
    argv.delete(0)
""",
"""  let argv = commandLineParams()
""")

# ---------------- 08b: follow re-exports ----------------
p.edit("src/08b_std_modules.nim", "qualified names through re-exports",
"""proc nativeModuleOwns(mods: seq[ModuleInfo], name: string): bool =
  for m in mods:
    if m.isNative and nativeModuleOf(name) == m.nativeName:
      return true
  false
""",
"""# True when `m` is the native module `owner`, or re-exports it (`export`, also through a chain) without excluding `name`.
proc forwardsNative(m: ModuleInfo, owner, name: string, seen: var seq[ModuleInfo]): bool =
  if m.isNative: return m.nativeName == owner
  if m in seen: return false
  seen.add(m)
  for rx in m.reexports:
    if name notin rx.excluded and forwardsNative(rx.modInfo, owner, name, seen): return true
  false

proc forwardsNative(m: ModuleInfo, owner, name: string): bool =
  var seen: seq[ModuleInfo]
  forwardsNative(m, owner, name, seen)

proc nativeModuleOwns(mods: seq[ModuleInfo], name: string): bool =
  let owner = nativeModuleOf(name)
  if owner.len == 0: return false
  for m in mods:
    if forwardsNative(m, owner, name): return true
  false
""")

p.edit("src/08b_std_modules.nim", "one visibility rule",
"""# INVARIANT(20.2 item 4): the ONE visibility gate of the native stdlib builtins. A name that no native module owns (a core
# builtin, an operator-lowering name such as `timeAdd`) is always visible, and so is everything while strictStd is off. Only
# the bindings of the module being checked count (each file has its own imports). A binding counts when `importAllows` passes
# AND the module is bound under its own name (plain `import html`, `from html import ...`) or by an explicit `from` list:
# `import html as h` offers `h.x` but not `x`. Qualified calls never ask this gate (Expr.callStd / Expr.fjStd / viaModule).
proc nativeVisible(tc: TypeChecker, name: string): bool =
  if not tc.strictStd: return true
  let owner = nativeModuleOf(name)
  if owner.len == 0 or tc.curModule.isNil: return true
  for b in tc.curModule.activeImports:
    if not b.modInfo.isNative or b.modInfo.nativeName != owner: continue
    if not b.importAllows(name): continue
    if b.isFrom or b.modInfo in tc.curModule.moduleAliases.getOrDefault(owner): return true
  false
""",
"""# Same rule for any name that the import filters (`except`, `from M import a, b`, `from M import nil`) apply to. Only the
# bindings of the module being checked count. A native binding counts when it is bound under its own name or by a `from`
# list (`import html as h` offers `h.x` but not `x`); a file module counts when it re-exports the native module.
proc nativeOwnerVisible(tc: TypeChecker, owner, name: string): bool =
  if not tc.strictStd or tc.curModule.isNil: return true
  for b in tc.curModule.activeImports:
    if not b.importAllows(name): continue
    if b.modInfo.isNative:
      if b.modInfo.nativeName == owner and
         (b.isFrom or b.modInfo in tc.curModule.moduleAliases.getOrDefault(owner)): return true
    elif forwardsNative(b.modInfo, owner, name):
      return true
  false

# INVARIANT(20.2 item 4): the ONE visibility gate of the native stdlib builtins. A name that no native module owns (a core
# builtin, an operator-lowering name such as `timeAdd`) is always visible. Qualified calls never ask this gate
# (Expr.callStd / Expr.fjStd / viaModule).
proc nativeVisible(tc: TypeChecker, name: string): bool =
  let owner = nativeModuleOf(name)
  owner.len == 0 or tc.nativeOwnerVisible(owner, name)
""")

p.edit("src/08b_std_modules.nim", "remove old nativeOwnerVisible",
"""# Same rule as nativeVisible, for any name that the import filters (`except`, `from M import a, b`, `from M import nil`) apply to.
proc nativeOwnerVisible(tc: TypeChecker, owner, name: string): bool =
  if not tc.strictStd or tc.curModule.isNil: return true
  for b in tc.curModule.activeImports:
    if not b.modInfo.isNative or b.modInfo.nativeName != owner: continue
    if not b.importAllows(name): continue
    if b.isFrom or b.modInfo in tc.curModule.moduleAliases.getOrDefault(owner): return true
  false

""", "")

# ---------------- 11: `from lib import <forwarded builtin>` ----------------
p.edit("src/11_typechecker_stmt.nim", "from-import of forwarded builtin",
"""      let inNative = m.isNative and nativeModuleOf(name) == m.nativeName
""",
"""      let owner = nativeModuleOf(name)
      let inNative = owner.len > 0 and forwardsNative(m, owner, name)
""")

# ---------------- runners ----------------
p.edit("run_tests.py", "docstring",
'''A test may carry a header line  # nash-flags: --strict-std  among its first 5 lines (after an optional
# expect-error: line); those flags are inserted right after the binary: `nash --strict-std file.nash`.

''', "")
p.edit("run_tests.py", "run_one",
'''def run_one(cmd_tpl, nash, path, timeout, flags=""):
    if "{flags}" not in cmd_tpl:
        cmd_tpl = cmd_tpl.replace("{nash}", "{nash} {flags}", 1)
    cmd = shlex.split(cmd_tpl.format(nash=nash, file=os.path.basename(path), flags=flags))
''',
'''def run_one(cmd_tpl, nash, path, timeout):
    cmd = shlex.split(cmd_tpl.format(nash=nash, file=os.path.basename(path)))
''')
p.edit("run_tests.py", "file_flags",
'''def file_flags(path):
    """Flags of a `# nash-flags: ...` header among the first 5 lines ("" when there is none)."""
    with open(path, encoding="utf-8") as f:
        for _ in range(5):
            m = re.match(r"#\\s*nash-flags:\\s*(.+)", f.readline())
            if m:
                return m.group(1).strip()
    return ""


''', "")
p.edit("run_tests.py", "call",
"""a.timeout, file_flags(f))
""",
"""a.timeout)
""")

p.edit("tools/run_repl_tests.py", "docstring",
"""A `.repl` file may carry the header line `# nash-flags: --strict-std` among its first 5 lines: the flags are put before the
default arguments (a leading switch of the binary) and the line is removed from the input.
""", "")
p.edit("tools/run_repl_tests.py", "regex",
'''FLAGS = re.compile(r"#\\s*nash-flags:\\s*(.*)$")
''', "")
p.edit("tools/run_repl_tests.py", "header handling",
'''    flags = []
    lines = src.split("\\n")
    for i in range(min(5, len(lines))):
        m = FLAGS.match(lines[i])
        if m:
            flags += m.group(1).split()
            lines[i] = ""
    src = "\\n".join(lines)
''', "")
p.edit("tools/run_repl_tests.py", "command",
"""[nash] + flags + extra""",
"""[nash] + extra""")

# ---------------- test migration ----------------
NEW = "tests/new/"
for name in """n316_gate_error_hint n317_gate_ok_after_import n318_gate_alias_qualified
        n319_gate_alias_hides_unqualified n320_gate_from_import_hides_fromjson
        n321_gate_from_import_and_qualified n322_gate_ufcs_hidden n323_gate_named_args_hidden
        n324_gate_callstd_survives_recheck n325_gate_core_and_shadow n326_gate_type_err
        n326b_gate_user_type_shadows n326c_gate_core_types_free n327_gate_types_ok n328_gate_qualified_types
        n329_gate_enum_const_err n330_gate_alias_hides_type_err n331_gate_from_import_types
        n332_gate_from_import_hides_type_err n333_gate_value_without_import n334_gate_lib_needs_import_err
        n335_gate_generic_home_context""".split():
    p.edit(NEW + name + ".nash", "drop flag header", HDR, "")
p.edit("tests/repl/n337b_native_strict.repl", "drop flag header", HDR, "")

IMPORTS = {
    "json": "n166_fast_json n167_json_syntax_err n168_fromjson_type_err",
    "times": """n170_times_types n171_times_arith n172_times_calendar n173_times_format n174_times_error_date
        n175_times_error_parse n176_times_clock""",
    "html": """n180_html_basic n181_html_entities n182_html_error n183_html_implied_close n184_html_misc
        n190_select_basic n191_select_combinators n192_select_attributes n193_select_structural n194_select_logic
        n195_select_api n196_select_err_combinator n197_select_err_pseudo n198_select_err_attr
        n199_select_err_nth n199b_select_catch n210_html_list_select n211_html_filter_not n212_html_traversal
        n213_html_positional n214_html_pos_in_not n215_html_pos_not_last n216_html_pos_bad_arg
        n217_html_form_pseudos n218_html_pos_compound_order n230_html_attrs_text n231_html_list_mutators
        n232_html_insert_remove n233_html_move_fragment n234_html_clone n235_html_pretty
        n236_html_mitems_remove n237_html_mutate_errors n238_html_err_let_node n239_html_err_let_list
        n239b_html_err_call_receiver n239c_html_err_property_receiver n239d_html_err_pretty_negative
        n250_html_entities n251_html_class_attr n252_html_sibling_index n253_html_table n255_html_loadhtml
        n256_html_descendants_loop""",
    "html, json": "n254_html_to_json",
}
for mods, names in IMPORTS.items():
    for name in names.split():
        rewrite(NEW + name + ".nash", "add import " + mods, add_import(mods))

p.edit(NEW + "n328b_qualified_types_default_mode.nash", "needs import html now",
"""# no --strict-std: qualified native types resolve too, and the bare names stay usable without an import
import times
""",
"""# qualified and bare native names work side by side after the imports
import times
import html
""")

# ---------------- new tests ----------------
p.new_file(NEW + "lib/m338_fwd.nash", "forwarder", "import html\nimport times\nexport html\nexport times\n")
p.new_file(NEW + "lib/m338_chain.nash", "second level", "import m338_fwd\nexport m338_fwd\n")
p.new_file(NEW + "lib/m339_except.nash", "forwarder with except", "import html\nexport html except parseHtml\n")
p.new_file(NEW + "n338_export_native.nash", "forwarded names pass the gate",
"""import m338_chain
let doc: HtmlNode = parseHtml("<p>hi</p>")
echo doc.text
echo m338_chain.parseHtml("<b>q</b>").text
let m: Month = mMar
echo m
""")
p.new_file(NEW + "n338_export_native.expected", "expected", "hi\nq\nMarch\n")
p.new_file(NEW + "n338b_export_native_from.nash", "from-import of a forwarded builtin",
"""from m338_chain import parseHtml
echo m338_chain.text(parseHtml("<i>z</i>"))
""")
p.new_file(NEW + "n338b_export_native_from.expected", "expected", "z\n")
p.new_file(NEW + "n339_export_native_except.nash", "export except hides the builtin",
"""# expect-error: Unknown proc 'parseHtml'
import m339_except
echo parseHtml("x")
""")

# ---------------- docs ----------------
p.edit("ARCHITECTURE.md", "revision", "**Revision 63**", "**Revision 64**")
p.edit("ARCHITECTURE.md", "history",
"""`check_sync.py` unchanged.
> Audience:""",
"""`check_sync.py` unchanged.
rev 64 = native stdlib modules round 5 `mod-import5`: `import times` / `json` / `html` is required everywhere, `--strict-std` and `# nash-flags:` are removed, `export` of a native module forwards its names through the gate (also through a chain and `from lib import name`), tests migrated, n338, n338b, n339 added (not yet run).
> Audience:""")
p.edit("ARCHITECTURE.md", "testing section",
"""* A test may carry the header line `# nash-flags: --strict-std` among its first 5 lines (after the optional `# expect-error:` first line): `run_tests.py` inserts those flags after the binary (`nash --strict-std file.nash`). Temporary: round 5 removes the switch together with the header lines.""",
"""* A test that uses `times`, `json` or `html` imports it, as any script does (rev 64 removed the `--strict-std` switch).""")
p.edit("ARCHITECTURE.md", "decisions",
"""11. **REPL and manual (round 4, implemented in rev 63).**""",
"""    Rev 64 (supersedes the flag and the open questions above): the gate is always on (`strictStd` is always true). The maintainer
    confirmed assumptions 1-3 of item 6, and that names forwarded by `export` pass the gate (`forwardsNative`, 08b).
    Before rev 64 they did not (checked by the maintainer with `--strict-std`).
11. **REPL and manual (round 4, implemented in rev 63).**""")
p.edit("ARCHITECTURE.md", "status board",
"""| 5 | `mod-import5` | planned | n338–n339 |""",
"""| 5 | `mod-import5` | delivered (rev 64, base `d0e0c64`), not yet run | n338, n338b, n339 | Open: tests/baseline, tests/**/lib, tests/repl and the manual (22) were not seen. Plan notes:""")

p.run()
