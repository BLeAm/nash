#!/usr/bin/env python3
"""
Shared patch engine for the Nash project (used by every patch script, written by any assistant).

A patch script is a short Python file (see patch_template.py) that declares edits and calls Patch.run().
Run it from the repository root:

    python3 tools/patch_<name>.py --dry-run   # check every anchor, change nothing
    python3 tools/patch_<name>.py             # apply (originals saved to .patch_backup/<id>/)
    python3 tools/patch_<name>.py --revert    # undo this patch

Safety rules enforced here:
  * every `old` anchor must occur EXACTLY ONCE in its file, otherwise NOTHING is changed (all-or-nothing);
    an anchor mismatch means the file differs from what the author saw (stale snapshot or a merge
    conflict) -> send the author the CURRENT file;
  * new files are never overwritten;
  * a patch id can be applied once; `requires=[...]` lists patch ids that must be applied first.
"""
import argparse
import os
import shutil
import sys

MARKER = ".nash_patches_applied"
BACKUP_ROOT = ".patch_backup"


def _read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def _write(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


class Patch:
    def __init__(self, patch_id, title="", requires=None):
        self.id = patch_id
        self.title = title
        self.requires = list(requires or [])
        self.ops = []          # ("edit", path, desc, old, new) | ("new", path, desc, content)

    def edit(self, path, desc, old, new):
        """Replace the single occurrence of `old` in `path` by `new` (include enough context to be unique)."""
        self.ops.append(("edit", path, desc, old, new))

    def new_file(self, path, desc, content):
        """Create a new file (refuses to overwrite an existing one)."""
        self.ops.append(("new", path, desc, content))

    # ------------------------------------------------------------------
    def run(self, argv=None):
        ap = argparse.ArgumentParser(description="%s: %s" % (self.id, self.title))
        ap.add_argument("--root", default=".", help="repository root (contains nash.nim and src/)")
        ap.add_argument("--dry-run", action="store_true", help="check anchors only, change nothing")
        ap.add_argument("--revert", action="store_true", help="undo this patch")
        ap.add_argument("--force", action="store_true", help="ignore 'already applied' / 'requires' checks")
        args = ap.parse_args(argv)
        os.chdir(args.root)
        backup_dir = os.path.join(BACKUP_ROOT, self.id)
        applied = _read(MARKER).split() if os.path.exists(MARKER) else []

        if args.revert:
            return self._revert(backup_dir, applied)

        if self.id in applied and not args.force:
            sys.exit("Patch %s is already applied (use --revert first, or --force)." % self.id)
        missing = [r for r in self.requires if r not in applied]
        if missing and not args.force:
            sys.exit("Patch %s requires: %s (apply them first)." % (self.id, ", ".join(missing)))

        files, created, problems = {}, [], []
        for op in self.ops:
            if op[0] == "new":
                _, path, desc, content = op
                if os.path.exists(path) or path in files:
                    problems.append("%s: [%s] file already exists" % (path, desc))
                    continue
                files[path] = content
                created.append(path)
                print("new  %-40s %s" % (path, desc))
                continue
            _, path, desc, old, new = op
            if path not in files:
                if not os.path.isfile(path):
                    problems.append("%s: file not found (run from the repository root)" % path)
                    continue
                files[path] = _read(path)
            text = files[path]
            crlf = "\r\n" in text
            o = old.replace("\n", "\r\n") if crlf else old
            n = new.replace("\n", "\r\n") if crlf else new
            cnt = text.count(o)
            if cnt != 1:
                problems.append("%s: [%s] anchor matched %d times (expected exactly 1)" % (path, desc, cnt))
                continue
            files[path] = text.replace(o, n, 1)
            print("ok   %-40s %s" % (path, desc))

        if problems:
            print("\nPATCH ABORTED - no file was changed:")
            for p in problems:
                print("  -", p)
            print("\nThe sources differ from what the patch author saw (stale snapshot or a merge conflict).")
            print("Send the author the CURRENT version of the failing file(s).")
            sys.exit(1)

        if args.dry_run:
            print("\nDry run OK: all %d operations match. Nothing written." % len(self.ops))
            return

        os.makedirs(backup_dir, exist_ok=True)
        for path, text in files.items():
            if path not in created:
                bak = os.path.join(backup_dir, path)
                os.makedirs(os.path.dirname(bak), exist_ok=True)
                if not os.path.exists(bak):
                    shutil.copy2(path, bak)
            _write(path, text)
        _write(os.path.join(backup_dir, "_created.txt"), "\n".join(created) + ("\n" if created else ""))
        with open(MARKER, "a", encoding="utf-8") as f:
            f.write(self.id + "\n")
        print("\nApplied %d operations to %d files. Backups: %s" % (len(self.ops), len(files), backup_dir))
        print("Next: build, then run  python3 run_tests.py --nash <binary>")

    def _revert(self, backup_dir, applied):
        if not os.path.isdir(backup_dir):
            sys.exit("Nothing to revert: %s not found" % backup_dir)
        for dirpath, _, names in os.walk(backup_dir):
            for fn in names:
                if fn == "_created.txt":
                    continue
                src = os.path.join(dirpath, fn)
                dst = os.path.relpath(src, backup_dir)
                shutil.copy2(src, dst)
                print("restored", dst)
        cfile = os.path.join(backup_dir, "_created.txt")
        if os.path.exists(cfile):
            for line in _read(cfile).splitlines():
                if line.strip() and os.path.exists(line.strip()):
                    os.remove(line.strip())
                    print("removed ", line.strip())
        left = [a for a in applied if a != self.id]
        _write(MARKER, "\n".join(left) + ("\n" if left else ""))
