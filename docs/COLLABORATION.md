# Nash — Collaboration guide: rules for assistants (0) and the chat protocol (14)

> Part of the Nash documentation set; the section map is in [../ARCHITECTURE.md](../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.

## 0. Rules for AI assistants (read first)

**R1. Tests are the contract — and only the maintainer can run them.** Never claim that tests pass
unless the maintainer pasted the result. Deliver the change together with its tests and the pre-flight checklist
(14.6). The pasted output of `python3 run_tests.py --nash <binary>` is the only source of truth. Never edit
`.golden` / `.expected` files to make a failing test pass unless the *intended behaviour* changed and the
maintainer approved it.

**R2. Add a test for every change.** New behaviour → a `tests/new/nXX_*.nash` file with a hand-computed
`.expected` file (or a `# expect-error: <text>` header for compile/runtime errors). Bug fix → a test that
fails before and passes after.

**R3. The whole code base is in scope.** Claude reads, fixes and extends any file (language core, REPL, libraries,
CLI, tests, docs) when the task needs it; there is no area boundary. Keep every change focused on the task (R4) and
list the files touched in the hand-off note. Files marked as *hotspots* in 14.2 must not be edited by two
in-flight tasks at once.

**R4. No drive-by refactors.** Do not rename, reorder, reformat, or "clean up" code you were not asked to
change. Several designs here look odd on purpose (section 10). If something looks wrong, report it instead of
rewriting it.

**R5. Never remove a feature or change documented behaviour silently.** If a change alters existing
behaviour, list it explicitly under "Behaviour changes" in your hand-off note.

**R6. Deliver changes as patch scripts.** Use `tools/patch_engine.py` (template: `tools/patch_template.py`):
small anchor-based edits that apply all-or-nothing, with `--dry-run` and `--revert`. Do not send line-number
based diffs from chat (they drift). For a brand-new file, use `new_file(...)` or send the whole file.

**R7. Do not invent APIs.** All procs/fields mentioned here exist; if you need information that is not in
these documents, ask the maintainer to paste the relevant source file instead of guessing.

**R8. Keep docs in sync.** If you change an invariant, a cross-file contract, or add a keyword/AST field that
other code depends on, update the relevant section of the document that holds it (section map in `ARCHITECTURE.md`) in the same change. Do it with a patch (`p.edit("<doc file>", ...)`),
never by sending the whole file (14.4).

**R9. Compile-risk awareness.** The code base is one compilation unit built from `include`d files (section 3).
Nim `case` statements without `else` over enums fail to compile when you add an enum member. Prefer a new
flag/field over a new enum member (section 10).

**R10. State your base.** Every task starts from a snapshot of the sources; the maintainer tells you the
branch and its git short hash (the first line of a `tools/pack.py` file shows the hash). Mention it in your hand-off. If the sources you
see contradict these documents or your earlier work, stop and ask — do not patch against guesses.

**R11. Use the comment conventions** of 14.7 when you leave information for another session or for a future
reader; do not leave chatty or stale comments.

---

## 14. Collaboration protocol (chat-based: Claude sessions ↔ maintainer)

### 14.1 Working model

* **Sessions do not share memory.** Claude is used in many chats, sessions and accounts (another assistant, e.g.
  Gemini, may be brought back later), and none of them sees the others' chats. This document, the code,
  `interfaces.txt`, the hand-off notes and the work board (14.9) are the only shared memory.
* **One task = one fresh chat on one feature branch is the recommended pattern.** A new chat that is given this
  document, a `tools/pack.py` file and a task brief must be able to do the task without any earlier conversation.
  If a task cannot be done that way, the document is missing something — fix the document. (A fresh Gemini chat
  did NOT manage the `TcSnapshot` fix: it kept repeating the same wrong edits, so that fix was done separately.
  When a session loops on the same failure, stop it and start a fresh chat with the exact error text.)
* **Start of a session (assistant):** (1) read sections 0 and 14 (this file), (2) read the work board (14.9, `docs/STATUS.md`) and the task
  brief, (3) confirm the branch and base hash (R10), (4) if the sources contradict these documents, stop and ask.
* The maintainer is the integrator: applies patches, builds, runs tests, resolves conflicts, merges, tags.
* Git: **`master`** is always green; every task has its own branch (14.3).
* Sessions normally run one after another: when a quota or the context runs out, the work continues in another
  account or a fresh chat. Parallel work on several branches is possible but the exception (14.10).

### 14.2 Areas and hotspots

The areas are only a map of the code base, not a boundary (R3): Claude maintains all of them.

| Area | Files | Maintainer | Rule |
|---|---|---|---|
| Language core | 01, 04–16 | Claude | — |
| Interactive shell | 17–24 | Claude | — |
| Libraries / CLI | 02, 03, 25 | Claude | — |
| Tests | `tests/`, `run_tests.py` | Claude | every change adds/updates tests |
| Docs | `ARCHITECTURE.md`, `docs/` | Claude | rule R8 |

**Hotspots** (changes ripple everywhere — at most one unmerged branch may touch each, tracked in 14.9):
`04_types_ast.nim` (Expr/Stmt/NType/Val definitions), the `TypeChecker`/`TypeScope` definitions (08), the `VM`
definition (12), `BuiltinDocs` and `runInto` (16), `TcSnapshot` (21), the keyword/operator tables of the lexer/
parser (06/07) and of the highlighter/completion (17/19), `interfaces.txt`, the shared status files (the revision line of `ARCHITECTURE.md`, `docs/STATUS.md`, `docs/HISTORY.md`).

### 14.3 Branch and merge procedure (maintainer)

`master` is always green. Every task (feature, fix, docs) runs on its own short-lived branch.

1. **Start:** `git checkout master && git checkout -b <type>/<topic>` (e.g. `feat/named-args`, `fix/tail-types`);
   build; run all tests (must be green). Give the session this branch name and the short hash (R10).
2. **Work:** apply the session's patch (`python3 tools/patch_<name>.py --dry-run`, then for real), build, run
   tests and `python3 tools/check_sync.py`, fix, commit on the branch. A red state may only be a WIP commit on the
   branch, never merged (`git restore .` or the patch's `--revert` discards a bad attempt).
3. **Sync before merging:** `git merge master` into the branch, so conflicts show up on the branch and not on
   `master`; rebuild; run all tests and `check_sync.py` again. Do this for every branch that lived while `master`
   moved — the longer a branch drifts, the more later patches will hit anchor mismatches (14.4).
4. **Merge:** `git checkout master && git merge --no-ff <branch>`; build; run all tests. If red: fix on the
   branch and merge again, or undo with `git reset --hard ORIG_HEAD` (before pushing).
5. **Tag every green merge:** `git tag green-YYYYMMDD-N`. A tag is a known-good point to fall back to.
6. **Clean up:** delete the merged branch; update the shared parts of the docs (work board and test count in `docs/STATUS.md`, revision line in
   `ARCHITECTURE.md`, entry in `docs/HISTORY.md`) and regenerate `interfaces.txt` if signatures changed.
7. **Conflicts:** the maintainer resolves textual conflicts; for semantic ones, give the conflicted region and
   both versions to a session that has the newer change in context (or a fresh session given both) and re-run all
   tests afterwards.

### 14.4 Patch format and failure handling

* Every change is delivered as `tools/patch_<topic>.py` built on `tools/patch_engine.py`: anchors that must occur
  exactly once, all-or-nothing, `--dry-run`, `--revert`, patch ids and `requires`.
* **The documents are updated the same way**, with `p.edit("<file>", ...)` on the file that holds the section (section map in
  `ARCHITECTURE.md`), never by sending a file whole. A code
  change that needs a doc change (R8) puts both in ONE patch script; a doc-only change gets its own
  `tools/patch_docs_<topic>.py` (documentation only: no build needed, but `--dry-run` first). Anchors are copied from
  the current file, and a docs patch bumps the `Revision` line (top of `ARCHITECTURE.md`) and appends one history entry at the end of
  `docs/HISTORY.md`. The test count in "Last verified state" (`docs/STATUS.md`) changes only after the maintainer has reported a green run.
* **An anchor mismatch is a signal, not an error to work around:** the file differs from what the author saw
  (stale snapshot, or `master` was merged into the branch after the author's base). The maintainer sends the
  author the **current** file;
  the author issues a corrected patch.
* The author of a patch owns follow-up fixes for compile errors or test failures it causes: the maintainer
  pastes the exact error text back to that same session (or, if it is gone, to a fresh one that is given the
  patch and the error).

### 14.5 Task brief (maintainer → assistant) and hand-off (assistant → maintainer)

```
TASK BRIEF
Goal:            <one sentence>
Branch / base:   <feature branch>, created from master at <short hash>   (from the pack header)
Primary files:   <list>        Read-only context: <list>
Behaviour:       <syntax/semantics with examples>
Constraints:     rules R1–R11 of docs/COLLABORATION.md; no refactors outside the task
Deliver:         tools/patch_<topic>.py + tests (tests/new/nXX_*.nash with .expected) + hand-off note
```

```
HAND-OFF NOTE
Summary:            what was done and why
Branch / base:      <feature branch>, <short hash you worked from>
Files changed:      list
Behaviour changes:  anything that differs from before (or "none")
Tests:              files added/changed (you cannot run them — say what you expect to see)
New/changed APIs:   signatures, new TypeChecker/VM fields (⇒ TcSnapshot!), keywords, AST fields
Doc updates:        sections of the docs that must change (or the edited text)
Risks / not done:   known gaps, assumptions, things the maintainer should verify
Next session:       what a fresh session needs to continue (open questions, planned next steps)
```

### 14.6 Pre-flight checklist (because you cannot compile)

Before handing over, verify by reading the provided sources, and say so in the note:

1. Every proc, field, enum member and type you use appears in the sources you were given (quote the file).
2. Definition order: file order in 3 / forward declarations; no use-before-define.
3. No new `case` on an enum without an `else` unless every member is handled; no new enum members (R9).
4. No duplicate `of "name":` labels (grep the whole file); a new builtin has its `BuiltinDocs` row and the
   maintainer is asked to run `python3 tools/check_sync.py`.
5. Indentation of Nim code in the patch matches the surrounding code; string anchors are copied verbatim.
6. Each new behaviour has a test with a **hand-computed** expected output; error tests quote text that
   appears in the message you wrote.
7. Cross-file contracts (section 13, hotspots) were checked: callers of changed signatures, `TcSnapshot`,
   keyword lists.

### 14.7 Comment conventions (to communicate across sessions and over time)

Comments are written in English, one or two lines, explain **why / constraint / contract**, not what the code
does, and carry no names, dates or conversation history. Allowed tags (grep-friendly):

| Tag | Meaning | Lifetime |
|---|---|---|
| `# INVARIANT: …` | must not be broken; see ARCHITECTURE section if long | permanent |
| `# CONTRACT(a→b): …` | dependency between files/areas (e.g. "TcSnapshot must mirror TypeChecker fields") | permanent, update when the contract changes |
| `# NOTE(design): …` | non-obvious design decision | permanent |
| `# HACK: …` / `# WORKAROUND: …` | deliberate ugliness and why | until removed |
| `# TODO(claude\|gemini\|maint): …` | a request to a specific party | **delete when done** |
| `# QUESTION(from→to): …` | transient question (answer it in the hand-off) | **delete after answering** |

Rules: never delete or weaken an existing `INVARIANT`/`CONTRACT` comment without the maintainer's
approval; long explanations belong in this document or the decision log (section 17), not in comments; keep
comments short because every pasted source costs tokens; a comment that inside a region touched by two
patches changes anchors — keep tags on their own lines.

### 14.8 Choosing tasks that can run in parallel

Good pairs (disjoint files): language feature in 07/09/10/13/14 ↔ REPL work in 17–24; documentation ↔ anything.
Bad pairs: two tasks that both add a builtin (both touch `BuiltinDocs`, 09, 13); a language change that adds
`TypeChecker`/`VM` fields ↔ any task editing `TcSnapshot`; a task that adds syntax ↔ a task editing highlighter/
completion keyword lists (sequence them: language first, then update the REPL lists).
Rule of thumb: if two tasks share a hotspot file, run them one after the other.

### 14.9 Context packs, notebook sources and the work board

* Build the packs with `tools/pack.py` and give each assistant only what the task needs: `ARCHITECTURE.md` + this file (+ the roadmap file of a feature round) + the
  affected files (+ `interfaces.txt`). The first line of every pack carries the commit hash (R10).
* For a notebook/project with fixed sources: **re-upload the sources after every merge** and delete the old
  versions — stale sources are the main source of hallucinated APIs. Name uploaded files with the short hash.
* Regenerate `interfaces.txt` after any signature change (maintainer).
* **Work board:** `docs/STATUS.md` (the maintainer edits it; assistants read it first). Until rev 116 the table was here.
### 14.10 Switching sessions, and occasional parallel work

Sessions mostly run one after another. What makes the switch seamless is the hand-off:

* **Ask for a hand-off note before a session ends** (14.5), even in the middle of a task: branch, base hash, which
  patch scripts were delivered and applied, what is committed and what is not, and the next step. The next session
  gets this note, the current files (R10) and the failing output, if there is any.
* **Patch bookkeeping:** `.nash_patches_applied` and `.patch_backup/` describe one working tree and are
  git-ignored. `requires=[...]` is checked against the patches applied in the current working tree only; after a
  branch is merged its patches are part of the sources and are not applied again.
* **If two branches ever do run at the same time** (not the normal case): give each a different range of test
  numbers in its task brief, and do not let both edit the shared status lines (the revision line of `ARCHITECTURE.md`, `docs/STATUS.md`, `docs/HISTORY.md`). Hotspots (14.2) stay at one unmerged branch each.
