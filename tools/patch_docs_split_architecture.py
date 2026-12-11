#!/usr/bin/env python3
"""patch id: docs-split-architecture   (rev 116 -> rev 117, documentation only)

Splits the 373 KB ARCHITECTURE.md by purpose. Nothing is rewritten: every section is
moved verbatim and KEEPS ITS NUMBER, so every cross-reference ("14.4", "section 10",
"22.7") still works; ARCHITECTURE.md gets a section map that says which file holds
which number.

    ARCHITECTURE.md              sections 1-7, 9, 10, 11, 13, 16 + the document map
    docs/COLLABORATION.md        sections 0 and 14   (rules R1-R11, chat protocol)
    docs/FEATURE_NOTES.md        section 8
    docs/TESTING.md              section 12
    docs/LIMITATIONS.md          section 15
    docs/DECISIONS.md            section 17          (decision log)
    docs/STATUS.md               "Last verified state", features list, work board (from 14.9)
    docs/HISTORY.md              the revision history (rev 1 ... 117)
    docs/roadmaps/18-html.md  19-modules.md  20-native-stdlib.md  21-binary.md  22-break-when.md

It also records two results of the rev 116 green run that were not in the file yet
(`run_repl_tests.py`: 15 tests, 0 failed, n470 included; `grep -rn grpStmts src/` finds no
other walker). That step is idempotent: skipped when the text is already there.

    python3 tools/patch_docs_split_architecture.py --dry-run   # checks everything, writes nothing
    python3 tools/patch_docs_split_architecture.py             # applies (keeps ARCHITECTURE.md.pre-split)
    python3 tools/patch_docs_split_architecture.py --revert    # restores the single file

Same rules as tools/patch_engine.py (14.4): every anchor must match exactly, all edits or
none, nothing is written when any check fails. Run it from the repository root.
"""
import os, re, sys
from collections import Counter

SRC = "ARCHITECTURE.md"
BACKUP = "ARCHITECTURE.md.pre-split"
NEW_REV = 117

# section number -> destination file
DEST = {}
for n in (0, 14):  DEST[n] = "docs/COLLABORATION.md"
DEST[8]  = "docs/FEATURE_NOTES.md"
DEST[12] = "docs/TESTING.md"
DEST[15] = "docs/LIMITATIONS.md"
DEST[17] = "docs/DECISIONS.md"
DEST[18] = "docs/roadmaps/18-html.md"
DEST[19] = "docs/roadmaps/19-modules.md"
DEST[20] = "docs/roadmaps/20-native-stdlib.md"
DEST[21] = "docs/roadmaps/21-binary.md"
DEST[22] = "docs/roadmaps/22-break-when.md"
KEEP = (1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 13, 16)          # stay in ARCHITECTURE.md

TITLES = {
    "docs/COLLABORATION.md": "Nash — Collaboration guide: rules for assistants (0) and the chat protocol (14)",
    "docs/FEATURE_NOTES.md": "Nash — Feature notes (8)",
    "docs/TESTING.md": "Nash — Testing and test index (12)",
    "docs/LIMITATIONS.md": "Nash — Known limitations and roadmap backlog (15)",
    "docs/DECISIONS.md": "Nash — Decision log (17)",
    "docs/STATUS.md": "Nash — Status: verified state, completed features, work board",
    "docs/HISTORY.md": "Nash — Revision history",
    "docs/roadmaps/18-html.md": "Nash — Roadmap 18: HTML parser and jQuery-like queries",
    "docs/roadmaps/19-modules.md": "Nash — Roadmap 19: modules, import, export and namespaces",
    "docs/roadmaps/20-native-stdlib.md": "Nash — Roadmap 20: native standard-library modules",
    "docs/roadmaps/21-binary.md": "Nash — Roadmap 21: byte, sized numerics, binary packing, FileStream",
    "docs/roadmaps/22-break-when.md": "Nash — Roadmap 22: unnamed `break`, `when isMainModule:`",
}

class Fail(Exception):
    pass

def need(cond, msg):
    if not cond:
        raise Fail(msg)

# ---------------------------------------------------------------- step 1: fix-ups of rev 116
def sub_once(text, old, new, what):
    c_old, c_new = text.count(old), text.count(new)
    if c_old == 1:
        return text.replace(old, new, 1)
    need(c_old == 0 and c_new >= 1, f"fix-up '{what}': anchor occurs {c_old} times and the new text {c_new} times")
    return text                                             # already applied

def fixups(text):
    text = sub_once(text,
        " `tools/run_repl_tests.py` (n470) was not part of the report. No source change.",
        " `tools/run_repl_tests.py`: 15 tests, 0 failed (n470 included); `grep -rn grpStmts src/` finds no"
        " walker besides 07, 11 and 15. No source change.", "history rev 116")
    text = sub_once(text,
        "`python3 tools/run_repl_tests.py` was last reported at rev 93 (14 tests, 0 failed, n420 included).",
        "`python3 tools/run_repl_tests.py` was last reported at rev 116 (15 tests, 0 failed, n420 and n470 included).",
        "last verified state")
    text = sub_once(text,
        "n460-n465 confirmed green in rev 116, the REPL transcript n470 not reported yet)",
        "n460-n465 and the REPL transcript n470 confirmed green in rev 116)", "test index n460")
    text = sub_once(text,
        "(rev 116, 389 tests; the REPL transcript n470 not reported); section 22 finished",
        "(rev 116, 389 tests, 15 REPL tests); section 22 finished", "work board")
    text = sub_once(text,
        "(+ REPL transcript n470, not reported) | 22.5, notes in 22.9; `run_tests.py`: 389 passed, 0 failed, 0 skipped; `check_sync.py`",
        "(+ REPL transcript n470) | 22.5, notes in 22.9; `run_tests.py`: 389 passed, 0 failed, 0 skipped; "
        "`run_repl_tests.py`: 15 ok; `check_sync.py`", "status board R2")
    # 22.9 "Green run" bullet: replace everything before " A later extension, if wanted:"
    lines = text.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith("* **Green run (rev 116, `docs-when-confirm`).**")]
    need(len(idx) == 1, "fix-up '22.9 green run': bullet not found exactly once")
    l = lines[idx[0]]
    if "`grep -rn grpStmts src/` lists only" not in l:
        head, sep, tail = l.partition(" A later extension, if wanted:")
        need(sep != "", "fix-up '22.9 green run': tail not found")
        lines[idx[0]] = (
            "* **Green run (rev 116, `docs-when-confirm`).** One run of both rounds on the maintainer's build: "
            "`run_tests.py` 389 passed, 0 failed, 0 skipped (368 + 13 + 8, as expected above); `check_sync.py` in sync "
            "(48 lexer words, 322 builtins typed, 328 documented rows); `tools/run_repl_tests.py`: 15 tests, 0 failed "
            "(n470 included). That settles the counts (round 1 (e), round 2 (c)), round 1 (b) (no older test expects the "
            "old message), round 2 (a) (`grep -rn grpStmts src/` lists only 07 (builders), 04 (field), 15 (runs a group) "
            "and 11 (the checker and the two `*` pre-scans): no other walker sees the dropped body), round 2 (b) (`when` "
            "lexes as `tokIdent`: n465 passes), round 2 (d) (the error text of n464) and round 2 (e) (n470 passes). Still "
            "open, because the report did not cover them: the scanner and the other checks of round 1 (a), (c), (d) on "
            "scripts outside the tests, and the untested cases of round 2 (f). Section 22 is finished."
            + sep + tail)
    return "\n".join(lines)

# ---------------------------------------------------------------- step 2: split
def split(text):
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    fence, heads = False, []
    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            fence = not fence
        elif not fence:
            m = re.match(r"^## (\d+)\. ", ln)
            if m:
                heads.append((int(m.group(1)), i))
    need(not fence, "unbalanced code fence in the source")
    nums = [n for n, _ in heads]
    need(nums == list(range(23)), f"expected sections 0..22 in order, found {nums}")
    header = lines[:heads[0][1]]
    secs = {}
    for k, (n, i) in enumerate(heads):
        j = heads[k + 1][1] if k + 1 < len(heads) else len(lines)
        body = lines[i:j]
        while body and body[-1].strip() == "":
            body.pop()
        secs[n] = body
    return header, secs

def parse_header(header):
    need(header[0].startswith("# Nash"), "line 1 is not the title")
    need(header[2].startswith("**Revision 116**") and "History: " in header[2], "line 3 is not the rev 116 revision line")
    first = header[2].split("History: ", 1)[1]
    hist = [first]
    i = 3
    while i < len(header) and header[i].startswith("rev "):
        hist.append(header[i]); i += 1
    need(hist[-1].startswith("rev 116 = "), "the history does not end with rev 116")
    aud = [l for l in header[i:] if l.startswith("> ")]
    need(len(aud) == 5 and "Audience" in aud[0], "audience block not found (5 lines expected)")
    k = next((j for j, l in enumerate(header) if l.startswith("Last verified state")), None)
    need(k is not None, "'Last verified state' not found")
    e = next((j for j in range(k, len(header)) if header[j].strip() == "---"), None)
    need(e is not None, "end of the header ('---') not found")
    status = header[k:e]
    while status and status[-1].strip() == "":
        status.pop()
    m = next((j for j, l in enumerate(status) if l.startswith("Language features completed")), None)
    need(m is not None, "'Language features completed' not found")
    return hist, aud, status[:m], status[m:]

def take_work_board(sec14):
    i = next((j for j, l in enumerate(sec14) if l.startswith("* **Work board**")), None)
    need(i is not None, "work board bullet not found in 14.9")
    j = i + 1
    while j < len(sec14) and sec14[j].strip() == "":
        j += 1
    k = j
    while k < len(sec14) and sec14[k].startswith("|"):
        k += 1
    need(k - j >= 3, "work board table not found")
    table = sec14[j:k]
    pointer = ("* **Work board:** `docs/STATUS.md` (the maintainer edits it; assistants read it first). "
               "Until rev 116 the table was here.")
    return sec14[:i] + [pointer] + sec14[k:], sec14[i], table

def banner(path):
    up = "../" * path.count("/")
    b = [f"> Part of the Nash documentation set; the section map is in [{up}ARCHITECTURE.md]({up}ARCHITECTURE.md). "
         "Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as "
         "`14.4`, `section 10` or `22.7` is found by looking the number up in that map."]
    if path.startswith("docs/roadmaps/"):
        b.append("> Session pack for a round of this roadmap: `ARCHITECTURE.md` + `docs/COLLABORATION.md` + this file "
                 "(+ `interfaces.txt`, `tools.txt` and the sources the round lists). The hand-off lists below that say "
                 "`ARCHITECTURE.md` mean this pack, and \"section N of ARCHITECTURE.md\" means this file.")
    return b

def build(text):
    header, secs = split(text)
    hist, aud, verified, features = parse_header(header)
    s14, wb_bullet, table = take_work_board(secs[14])
    secs[14] = s14

    files = {}                                   # path -> list of lines
    # moved sections
    by_file = {}
    for n, p in DEST.items():
        by_file.setdefault(p, []).append(n)
    for p, ns in by_file.items():
        out = [f"# {TITLES[p]}", ""] + banner(p) + [""]
        for n in sorted(ns):
            out += secs[n] + [""]
        files[p] = out
    # history
    rev_note = (f"rev {NEW_REV} = docs only, `docs-split-architecture`: `ARCHITECTURE.md` (373 KB: architecture, rules, protocol, "
                "feature notes, decision log, five roadmaps and this history in one file) is split by purpose; `ARCHITECTURE.md` keeps "
                "sections 1-7, 9, 10, 11, 13, 16 and a section map; new: `docs/COLLABORATION.md` (0, 14), `docs/FEATURE_NOTES.md` (8), "
                "`docs/TESTING.md` (12), `docs/LIMITATIONS.md` (15), `docs/DECISIONS.md` (17), `docs/STATUS.md` (last verified state, "
                "completed features, work board), `docs/HISTORY.md` (this list), `docs/roadmaps/` (18-22, one file each); text and "
                "section numbers are unchanged, so every cross-reference still works; also records the green run of rev 116 for the "
                "REPL tests (15, 0 failed, n470 included) and the `grpStmts` grep. No source change.")
    files["docs/HISTORY.md"] = (
        [f"# {TITLES['docs/HISTORY.md']}", ""] + banner("docs/HISTORY.md") +
        ["", "One entry per revision, newest last. A docs or code patch bumps the `Revision` line at the top of "
         "`ARCHITECTURE.md` and appends its entry at the END of this file (14.4).", ""] + hist + [rev_note, ""])
    # status
    files["docs/STATUS.md"] = (
        [f"# {TITLES['docs/STATUS.md']}", ""] + banner("docs/STATUS.md") + [""] +
        verified + [""] + features + ["", "## Work board", "",
        "The maintainer edits this table; assistants read it first (it was in 14.9).", ""] + table + [""])
    # ARCHITECTURE.md
    titles = {n: secs[n][0][3:] for n in secs}              # "N. Title"
    rows = ["| Section | Title | File |", "|---|---|---|"]
    for n in range(23):
        rows.append(f"| {titles[n].split('. ', 1)[0]} | {titles[n].split('. ', 1)[1]} | `{DEST.get(n, 'ARCHITECTURE.md')}` |")
    rows.append("| 14.9 (work board table) | moved out of section 14 | `docs/STATUS.md` |")
    rows.append("| — | Last verified state, completed features | `docs/STATUS.md` |")
    rows.append("| — | Revision history (rev 1 …) | `docs/HISTORY.md` |")
    arch = [
        "# Nash — Architecture", "",
        f"**Revision {NEW_REV}** (2026-12-12). The history of every revision is in `docs/HISTORY.md`; "
        "this number and the last entry there must agree.", "",
        "> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions",
        "> (Gemini or others only if the maintainer brings them back).",
        "> Work happens in **chat conversations**: the assistants cannot run code, see the repository, or run git;",
        "> the maintainer applies changes, builds, tests and merges. **Read `docs/COLLABORATION.md` (sections 0 and 14) "
        "before proposing code.**",
        "> Keep the documents up to date (rule R8).", "",
        "## Document map", "",
        "Until rev 116 this was one 373 KB file. It is now split by purpose. **Section numbers did not change**, so a reference "
        "such as `14.4`, `section 10` or `22.7` is found by looking the number up here.", ""] + rows + ["",
        "**What to give a chat session:** always `ARCHITECTURE.md` + `docs/COLLABORATION.md` (+ `interfaces.txt`, `tools.txt`); "
        "for a round of a feature roadmap add its file under `docs/roadmaps/`; add `docs/TESTING.md` for test work, "
        "`docs/LIMITATIONS.md` / `docs/DECISIONS.md` only when the task needs them. `docs/HISTORY.md` and `docs/STATUS.md` are the "
        "maintainer's bookkeeping and are rarely needed.", "", "---", ""]
    for n in KEEP:
        arch += secs[n] + [""]
    files[SRC] = arch
    return files, header, aud, wb_bullet

# ---------------------------------------------------------------- step 3: anchored wording edits
EDITS = {
 "docs/COLLABORATION.md": [
  ("information that is not in\nthis file, ask the maintainer", "information that is not in\nthese documents, ask the maintainer"),
  ("update the relevant section of this file in the same change. Do it with a patch (`p.edit(\"ARCHITECTURE.md\", ...)`),",
   "update the relevant section of the document that holds it (section map in `ARCHITECTURE.md`) in the same change. "
   "Do it with a patch (`p.edit(\"<doc file>\", ...)`),"),
  ("see contradict this document or your earlier work", "see contradict these documents or your earlier work"),
  ("(1) read sections 0 and 14, (2) read the work board (14.9) and the task",
   "(1) read sections 0 and 14 (this file), (2) read the work board (14.9, `docs/STATUS.md`) and the task"),
  ("(4) if the sources contradict this document, stop and ask.", "(4) if the sources contradict these documents, stop and ask."),
  ("| Docs | `ARCHITECTURE.md` | Claude | rule R8 |", "| Docs | `ARCHITECTURE.md`, `docs/` | Claude | rule R8 |"),
  ("`interfaces.txt`, this file.",
   "`interfaces.txt`, the shared status files (the revision line of `ARCHITECTURE.md`, `docs/STATUS.md`, `docs/HISTORY.md`)."),
  ("update the shared parts of this file (work board, revision line, test\n   count)",
   "update the shared parts of the docs (work board and test count in `docs/STATUS.md`, revision line in\n   `ARCHITECTURE.md`, entry in `docs/HISTORY.md`)"),
  ("* **This file is updated the same way**, with `p.edit(\"ARCHITECTURE.md\", ...)`, never by sending it whole.",
   "* **The documents are updated the same way**, with `p.edit(\"<file>\", ...)` on the file that holds the section (section map in\n"
   "  `ARCHITECTURE.md`), never by sending a file whole."),
  ("the current file, and a docs patch bumps the `Revision` line and adds one history entry. The test count in\n  \"Last verified state\" changes only",
   "the current file, and a docs patch bumps the `Revision` line (top of `ARCHITECTURE.md`) and appends one history entry at the end of\n"
   "  `docs/HISTORY.md`. The test count in \"Last verified state\" (`docs/STATUS.md`) changes only"),
  ("rules R1–R11 of ARCHITECTURE.md;", "rules R1–R11 of docs/COLLABORATION.md;"),
  ("sections of ARCHITECTURE.md that must change", "sections of the docs that must change"),
  ("give each assistant only what the task needs: this document + the\n  affected files",
   "give each assistant only what the task needs: `ARCHITECTURE.md` + this file (+ the roadmap file of a feature round) + the\n  affected files"),
  ("do not let both edit the shared header lines of this file (revision line, \"Last\n  verified state\", work board)",
   "do not let both edit the shared status lines (the revision line of `ARCHITECTURE.md`, `docs/STATUS.md`, `docs/HISTORY.md`)"),
 ],
 SRC: [
  ("ARCHITECTURE.md               # this file\n",
   "ARCHITECTURE.md               # this file: how Nash is built, plus the document map (sections 1-7, 9-11, 13, 16)\n"
   "docs/COLLABORATION.md         # rules for assistants (0) and the chat protocol (14)\n"
   "docs/FEATURE_NOTES.md         # section 8\n"
   "docs/TESTING.md               # section 12: runner, test index\n"
   "docs/LIMITATIONS.md           # section 15\n"
   "docs/DECISIONS.md             # section 17: decision log (append-only)\n"
   "docs/STATUS.md                # last verified state, completed features, work board\n"
   "docs/HISTORY.md               # revision history\n"
   "docs/roadmaps/NN-*.md         # sections 18-22: one file per feature roadmap, with its status board\n"),
 ],
}

def apply_edits(files):
    for path, edits in EDITS.items():
        t = "\n".join(files[path]) + "\n"
        for old, new in edits:
            c = t.count(old)
            need(c == 1, f"anchor in {path} occurs {c} times (need exactly 1): {old[:90]!r}")
            t = t.replace(old, new, 1)
        files[path] = t.rstrip("\n").split("\n") + [""]

# ---------------------------------------------------------------- step 4: no content lost
def conserve(text, files, header, aud, wb_bullet):
    allowed = {header[0], header[2], wb_bullet} | set(aud)
    src = Counter(l for l in text.split("\n") if l.strip() and l != "---")
    new = Counter()
    for lines in files.values():
        new.update(l for l in lines if l.strip() and l != "---")
    missing = src - new
    bad = [l for l in missing if l not in allowed]
    need(not bad, "content would be lost:\n  " + "\n  ".join(b[:120] for b in bad[:5]))
    return len(missing)

# ---------------------------------------------------------------- main
def main():
    argv = sys.argv[1:]
    dry, revert = "--dry-run" in argv, "--revert" in argv
    try:
        if revert:
            need(os.path.exists(BACKUP), f"{BACKUP} not found: nothing to revert (use git checkout {SRC})")
            if dry:
                print("dry run OK: would restore", SRC, "and delete the docs files created by this patch"); return
            with open(BACKUP, encoding="utf-8", newline="") as f: old = f.read()
            for p in [p for p in dict.fromkeys(list(DEST.values()) + ["docs/STATUS.md", "docs/HISTORY.md"]) if os.path.exists(p)]:
                os.remove(p)
            for d in ("docs/roadmaps", "docs"):
                if os.path.isdir(d) and not os.listdir(d): os.rmdir(d)
            with open(SRC, "w", encoding="utf-8", newline="") as f: f.write(old)
            os.remove(BACKUP)
            print(f"reverted: {SRC} restored, docs files removed"); return
        need(os.path.exists(SRC), f"{SRC} not found (run from the repository root)")
        with open(SRC, encoding="utf-8", newline="") as f: text = f.read()
        need("\r" not in text, "the file has CRLF line endings: convert to LF first")
        need("**Revision 116**" in text.split("\n", 3)[2], "ARCHITECTURE.md is not at revision 116: send the current file to the author (14.4)")
        raw = text                                                  # what --revert restores
        text = fixups(text)
        files, header, aud, wb_bullet = build(text)
        lost = conserve(text, files, header, aud, wb_bullet)        # before the wording edits
        apply_edits(files)
        targets = [p for p in files if p != SRC]
        need(not any(os.path.exists(p) for p in targets), "a target file already exists: " + ", ".join(p for p in targets if os.path.exists(p)))
        need(not os.path.exists(BACKUP), f"{BACKUP} already exists: remove it or run --revert")
        out = {p: "\n".join(l).rstrip("\n") + "\n" for p, l in files.items()}
        total = sum(len(v.encode("utf-8")) for v in out.values())
        for p in sorted(out, key=lambda p: (p != SRC, p)):
            print(f"  {len(out[p].encode('utf-8')):>8,} bytes  {p}")
        print(f"  {total:>8,} bytes  total   ({lost} header lines were rewritten on purpose; no other line was lost)")
        if dry:
            print("dry run OK: nothing written"); return
        with open(BACKUP, "w", encoding="utf-8", newline="") as f: f.write(raw)
        for p, v in out.items():
            os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="") as f: f.write(v)
        print(f"applied: {len(out)} files written; the old file is kept as {BACKUP} (delete it after you have committed)")
    except Fail as e:
        sys.exit(f"ERROR: {e}\nNothing was written.")

if __name__ == "__main__":
    main()
