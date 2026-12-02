import std/[os, osproc, tables, hashes, strutils, sequtils, terminal, json, streams, algorithm, times, monotimes]
from std/posix import nil
from std/unicode import nil
import times

# ---- source parts (textual `include`, order matters) ----
include "src/01_diagnostics.nim"
include "src/02_regex_engine.nim"
include "src/03_process_handles.nim"
include "src/03b_html_dom.nim"
include "src/03c_css_select.nim"
include "src/04_types_ast.nim"
include "src/04b_times.nim"
include "src/05_values_json.nim"
include "src/06_lexer.nim"
include "src/07_parser.nim"
include "src/08_typechecker_core.nim"
include "src/09_typechecker_builtins.nim"
include "src/10_typechecker_expr.nim"
include "src/11_typechecker_stmt.nim"
include "src/12_vm_core.nim"
include "src/13_vm_builtins.nim"
include "src/14_vm_eval.nim"
include "src/15_vm_exec.nim"
include "src/16_runner_docs.nim"
include "src/17_repl_highlight.nim"
include "src/18_terminal_raw.nim"
include "src/19_completion.nim"
include "src/20_line_editor.nim"
include "src/21_repl_engine.nim"
include "src/22_pager_manual.nim"
include "src/23_block_editor.nim"
include "src/24_repl_loop.nim"
include "src/25_cli_main.nim"
