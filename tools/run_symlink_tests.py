#!/usr/bin/env python3
"""
Symlink tests for module resolution (run_tests.py cannot do this: imports are resolved before a script
could create its own links). Builds a throw-away tree and runs the binary on it. POSIX only.

    python3 tools/run_symlink_tests.py --nash <binary>
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

FILES = {
    "proj/main.nash": 'import lib/somelib\necho somelib.hello()\ninclude "./extra"\necho extra\necho getScriptPath()\n',
    "proj/lib/somelib.nash": 'proc hello(): string = "hello from somelib"\n',
    "proj/extra.nash": 'let extra = "included"\n',
    "store/linked.nash": 'import helper\nproc info(): string = helper.name()\n'
                         'proc here(): string = getScrLibPath()\nproc via(): string = getScrLibPath(false)\n',
    "store/helper.nash": 'proc name(): string = "helper next to the real file"\n',
    "proj2/mod.nash": 'import linked\necho linked.info()\necho linked.here()\necho linked.via()\n',
    "proj3/one.nash": 'echo "loaded"\nproc f(): int = 1\n',
    "proj3/main.nash": 'import one\nimport two\necho one.f() + two.f()\n',
}
LINKS = {                                   # link -> target, relative to the link's directory
    "bin/tool": "../proj/main.nash",
    "bin/tool2": "tool",                    # a chain of two links
    "proj2/linked.nash": "../store/linked.nash",
    "proj3/two.nash": "one.nash",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", required=True)
    nash = os.path.abspath(ap.parse_args().nash)
    root = os.path.realpath(tempfile.mkdtemp(prefix="nash_symlink_"))
    try:
        for rel, text in FILES.items():
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        for rel, target in LINKS.items():
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            os.symlink(target, p)
        env = dict(os.environ)
        env.pop("NASH_PATH", None)
        env.pop("PWD", None)
        script = ["hello from somelib", "included", root + "/proj"]
        cases = [
            ("script run through a link", ["../bin/tool"], "store", script),
            ("script run through a chain of links", ["../bin/tool2"], "store", script),
            ("--check through a link", ["--check", "../bin/tool"], "store", ["Type check passed."]),
            ("imported module that is a link", ["mod.nash"], "proj2",
             ["helper next to the real file", root + "/store", root + "/proj2"]),
            ("two names of one file are one module", ["main.nash"], "proj3", ["loaded", "2"]),
        ]
        failed = 0
        for name, args, cwd, want in cases:
            r = subprocess.run([nash] + args, cwd=os.path.join(root, cwd), env=env, capture_output=True,
                               text=True, timeout=30)
            got = r.stdout.splitlines()
            if r.returncode == 0 and got == want:
                print("ok   %s" % name)
            else:
                failed += 1
                print("FAIL %s (exit %d)\n  want: %r\n  got:  %r\n%s" % (name, r.returncode, want, got, r.stderr))
        print("\n%d symlink test(s), %d failed" % (len(cases), failed))
        return 1 if failed else 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
