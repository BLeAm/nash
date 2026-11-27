#!/usr/bin/env python3
"""
ARCHITECTURE.md rev 6 (documentation only): the collaboration protocol (section 14) for the way the project is
now developed: several independent Claude sessions/accounts, one git feature branch per task merged into an
always-green master; Gemini paused (may return). Removes the two-assistant / dev-Gemini model and the obsolete
area-boundary tag, adds 14.10 (parallel feature branches).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev6",
          title="ARCHITECTURE.md rev 6: collaboration protocol for several Claude sessions and feature branches",
          requires=["claude-docs-rev5"])

# base commit seen by the author: unknown (ARCHITECTURE.md revision 5)

A = "ARCHITECTURE.md"

p.edit(A, "revision header", "**Revision 5** (2026-11-27).", "**Revision 6** (2026-11-27).")

p.edit(A, "revision history",
"section 13 refreshed to the real REPL state.",
"section 13 refreshed to the real REPL state;\nrev 6 = collaboration protocol for several Claude sessions and feature branches (R10, section 14).")

p.edit(A, "audience",
"> Audience: the human maintainer and AI chat assistants (Claude, Gemini) working on Nash.",
"> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions\n> (Gemini or others only if the maintainer brings them back).")

p.edit(A, "R10: branch and base",
"""the maintainer tells you its git
short hash (the first line of a `tools/pack.py` file shows it).""",
"""the maintainer tells you the
branch and its git short hash (the first line of a `tools/pack.py` file shows the hash).""")

p.edit(A, "R11: wording", "information for the other assistant or for a future",
"information for another session or for a future")

p.edit(A, "14 title",
"## 14. Collaboration protocol (chat-based: Claude ↔ Gemini ↔ maintainer)",
"## 14. Collaboration protocol (chat-based: Claude sessions ↔ maintainer)")

p.edit(A, "14.1 working model",
"""* Each assistant works in its own chat (Gemini possibly inside a project/notebook with fixed sources).
  **Assistants never see each other's chats**; this document, the code, and the hand-off notes are the only
  shared memory.
* **One task = one fresh chat is the recommended pattern.** A new chat that is given this document, a
  `tools/pack.py` file and a task brief must be able to do the task without any earlier conversation. (A
  fresh Gemini chat did NOT manage the `TcSnapshot` fix: it kept repeating the same wrong edits, so that fix was
  done separately.) If a task cannot be done that way, the document is missing something —
  fix the document.
* The maintainer is the integrator: applies patches, builds, runs tests, resolves conflicts, merges, tags.
* Git branches: **`master`** receives Claude's work and everything that has been merged; **`dev-Gemini`**
  receives Gemini's work. (Optionally Claude's patches can also go to a short-lived `dev-Claude` branch that is
  merged when green — only `master` must always be green.)
* The two assistants work on **different topics at the same time**; a topic is chosen to touch as few shared
  files as possible (14.8).
""",
"""* **Sessions do not share memory.** Claude is used in many chats, sessions and accounts (another assistant, e.g.
  Gemini, may be brought back later), and none of them sees the others' chats. This document, the code,
  `interfaces.txt`, the hand-off notes and the work board (14.9) are the only shared memory.
* **One task = one fresh chat on one feature branch is the recommended pattern.** A new chat that is given this
  document, a `tools/pack.py` file and a task brief must be able to do the task without any earlier conversation.
  If a task cannot be done that way, the document is missing something — fix the document. (A fresh Gemini chat
  did NOT manage the `TcSnapshot` fix: it kept repeating the same wrong edits, so that fix was done separately.
  When a session loops on the same failure, stop it and start a fresh chat with the exact error text.)
* **Start of a session (assistant):** (1) read sections 0 and 14, (2) read the work board (14.9) and the task
  brief, (3) confirm the branch and base hash (R10), (4) if the sources contradict this document, stop and ask.
* The maintainer is the integrator: applies patches, builds, runs tests, resolves conflicts, merges, tags.
* Git: **`master`** is always green; every task has its own branch (14.3).
* Sessions work on different topics at the same time only when the topics touch as few shared files as possible
  (14.8, 14.10).
""")

p.edit(A, "14.2 hotspots: in-flight = unmerged",
"at most one in-flight task may touch each, tracked in 14.9)",
"at most one unmerged branch may touch each, tracked in 14.9)")

p.edit(A, "14.3 branch and merge procedure",
"""1. **Sync before a Gemini task:** `git checkout dev-Gemini && git merge master`; build; run all tests (must be
   green). Doing this for *every* task keeps conflicts small — never let `dev-Gemini` drift for long.
2. **Work:** apply the assistant's patch (`python3 tools/patch_<name>.py --dry-run`, then for real), build, run
   tests and `python3 tools/check_sync.py`, fix, commit. Commit to `master`/`dev-*` only when the test run is green (use a scratch branch or
   `git restore .` to discard a bad attempt).
3. **Merge back:** after 1–2 finished topics: `git checkout master && git merge --no-ff dev-Gemini`; build;
   run all tests. If red: fix on `master`, or undo with `git reset --hard ORIG_HEAD` (before pushing).
4. **Tag every green merge:** `git tag green-YYYYMMDD-N`. A tag is a known-good point to fall back to.
5. **Sync again:** `git checkout dev-Gemini && git merge master`, so the next Gemini task starts from the merged state.
6. **Conflicts:** the maintainer resolves textual conflicts; for semantic ones, give the conflicted region and
   both versions to the assistant that wrote the *newer* change and re-run all tests afterwards.
""",
"""`master` is always green. Every task (feature, fix, docs) runs on its own short-lived branch.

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
6. **Clean up:** delete the merged branch; update the shared parts of this file (work board, revision line, test
   count, 14.10) and regenerate `interfaces.txt` if signatures changed.
7. **Conflicts:** the maintainer resolves textual conflicts; for semantic ones, give the conflicted region and
   both versions to a session that has the newer change in context (or a fresh session given both) and re-run all
   tests afterwards.
""")

p.edit(A, "14.4 anchor mismatch wording",
"(stale snapshot or a merge from the other branch). The maintainer sends the author the **current** file;",
"(stale snapshot, or `master` was merged into the branch after the author's base). The maintainer sends the\n  author the **current** file;")

p.edit(A, "14.4 follow-up owner",
"""pastes the exact error text back to that same assistant.""",
"""pastes the exact error text back to that same session (or, if it is gone, to a fresh one that is given the
  patch and the error).""")

p.edit(A, "14.5 task brief: branch and reserved ids",
"""Branch / base:   <branch>, commit <short hash>   (from the pack header)
""",
"""Branch / base:   <feature branch>, created from master at <short hash>   (from the pack header)
Reserved ids:    tests nXX–nYY, patch-id prefix <topic>-   (so parallel branches cannot collide, 14.10)
""")

p.edit(A, "14.5 hand-off: branch",
"""Base commit:        <short hash you worked from>
""",
"""Branch / base:      <feature branch>, <short hash you worked from>
""")

p.edit(A, "14.5 hand-off: next session",
"""Risks / not done:   known gaps, assumptions, things the maintainer should verify
```""",
"""Risks / not done:   known gaps, assumptions, things the maintainer should verify
Next session:       what a fresh session needs to continue (open questions, planned next steps)
```""")

p.edit(A, "14.7 header", "### 14.7 Comment conventions (to communicate across assistants and over time)",
"### 14.7 Comment conventions (to communicate across sessions and over time)")

p.edit(A, "14.7 question tag",
"| `# QUESTION(claude→gemini): …` |",
"| `# QUESTION(from→to): …` |")

p.edit(A, "14.7 drop the obsolete area tag",
"""| `# TOUCHED-OUTSIDE-AREA: …` | cross-area edit: what and why | delete after the maintainer reviewed the merge |
""",
"")

p.edit(A, "14.7 rules wording", "never delete or weaken another assistant's `INVARIANT`/`CONTRACT` comment",
"never delete or weaken an existing `INVARIANT`/`CONTRACT` comment")

p.edit(A, "14.9 work board header",
"| Task | Assistant | Branch | Hotspots touched | State |",
"| Task | Session / assistant | Branch | Hotspots touched | State |")

p.edit(A, "14.10 parallel feature branches",
"""## 15. Known limitations / roadmap
""",
"""### 14.10 Parallel feature branches (several sessions at once)

* **Reserve identifiers in the task brief:** a range of test numbers (e.g. `n71–n79`) and a patch-id prefix (e.g.
  `named-args-`). Otherwise two branches create the same `tests/new/n71_*` or the same patch id and collide at
  merge.
* **The shared parts of this file belong to the maintainer at merge time:** a feature patch edits only the section
  it concerns (R8). The revision/history line, "Last verified state", test counts and the work board are updated
  when merging; every branch that edited them would conflict.
* **Hotspots:** at most one *unmerged* branch may touch each hotspot (14.2); sequence the others after the merge.
* **Patch bookkeeping:** `.nash_patches_applied` and `.patch_backup/` describe one working tree. Recommended: keep
  them out of git (`.gitignore`), and remember that `requires=[...]` is checked against the patches applied in the
  current working tree only; after a branch is merged its patches are part of the sources and are not applied again.

## 15. Known limitations / roadmap
""")

p.edit(A, "decision log: collaboration row",
"| Collaboration: Claude maintains the whole code base; patch scripts, tagged green merges (a Gemini trial on `dev-Gemini` did not work out) | chat-only workflow |",
"| Collaboration: independent Claude sessions, one feature branch per task merged into an always-green `master`; patch scripts; tagged green merges (Gemini paused, may return) | chat-only workflow; sessions share only this file, the code and the hand-offs |")

p.run()
