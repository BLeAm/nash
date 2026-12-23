#!/usr/bin/env python3
"""Compare Nash, Python and NimScript on the same small programs (Linux).

  python3 bench.py --nash /path/to/nash              # all cases, 5 runs each
  python3 bench.py --nash ./nash seq_pass string_read
  python3 bench.py --nash ./nash --scaling           # run N and 2N: how does time grow?
  python3 bench.py --nash ./nash --save before.json  # later: --compare before.json
"""
import argparse, json, os, re, shutil, statistics, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
NIMS_HEADER = "import std/[strutils, tables, algorithm]\n"
ORDER = ["startup", "loop_math", "proc_calls", "seq_ops", "seq_pass",
         "string_read", "text_words", "objects",
         "str_index", "str_slice", "str_while_len", "str_for", "str_param",
         "str_field", "str_elem", "str_find", "str_append"]


def run_once(cmd, timeout):
    """(seconds, max RSS in MB, stdout, error text or None)"""
    import subprocess, threading
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        t0 = time.perf_counter()
        p = subprocess.Popen(cmd, stdout=out, stderr=err)
        timer = threading.Timer(timeout, p.kill)
        timer.start()
        _, status, usage = os.wait4(p.pid, 0)
        secs = time.perf_counter() - t0
        timer.cancel()
        p.returncode = os.waitstatus_to_exitcode(status)
        out.seek(0); err.seek(0)
        stdout = out.read().decode(errors="replace").strip()
        msg = None
        if p.returncode != 0:
            text = err.read().decode(errors="replace").strip() or stdout
            msg = "timeout" if secs >= timeout else (text.splitlines() or ["exit %d" % p.returncode])[-1]
        return secs, usage.ru_maxrss / 1024, stdout, msg


def measure(cmd, runs, timeout):
    times, mem, out = [], 0, ""
    for _ in range(runs):
        secs, rss, out, msg = run_once(cmd, timeout)
        if msg:
            return {"error": msg}
        times.append(secs)
        mem = max(mem, rss)
    return {"time": statistics.median(times), "mem": mem, "out": out}


def prepare(case, lang, factor, tmp):
    src = os.path.join(HERE, "cases", case + (".py" if lang == "python" else ".nash"))
    code = open(src).read()
    if factor != 1 and case != "startup":
        code = re.sub(r"^((?:const )?N = )(\d+)", lambda m: m[1] + str(int(m[2]) * factor), code, count=1, flags=re.M)
    ext = {"nash": ".nash", "python": ".py", "nims": ".nims"}[lang]
    if lang == "nims":
        code = NIMS_HEADER + code
    path = os.path.join(tmp, "%s_%d%s" % (case, factor, ext))
    open(path, "w").write(code)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--nash", default="./nash")
    ap.add_argument("--nim", default=shutil.which("nim"))
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--scaling", action="store_true")
    ap.add_argument("--scale", type=int, default=1, help="multiply every N")
    ap.add_argument("--save")
    ap.add_argument("--compare")
    ap.add_argument("--ratio", action="store_true", help="nash / python, startup subtracted")
    a = ap.parse_args()

    nash = shutil.which(a.nash) or os.path.abspath(a.nash)
    if not os.path.isfile(nash):
        sys.exit("nash binary not found: %s (use --nash)" % a.nash)
    langs = {"nash": [nash], "python": [sys.executable]}
    if a.nim:
        langs["nims"] = [a.nim, "e", "--hints:off", "--warnings:off", "--maxLoopIterationsVM:1000000000"]
    else:
        print("nim not found: NimScript column skipped")
    old = json.load(open(a.compare)) if a.compare else {}
    results = {}

    base = {}                      # startup time of each language, subtracted for --scaling
    if a.scaling or a.ratio:
        with tempfile.TemporaryDirectory() as tmp:
            for lang in langs:
                base[lang] = measure(langs[lang] + [prepare("startup", lang, 1, tmp)], a.runs, a.timeout).get("time", 0)

    head = "%-12s" % "case" + "".join("%18s" % l for l in langs)
    print(head + ("   nash vs saved" if old else "") + ("   nash/py" if a.ratio else ""))
    with tempfile.TemporaryDirectory() as tmp:
        for case in a.cases or ORDER:
            row, line, problems, want = {}, "%-12s" % case, [], None
            for lang in ["python"] + [l for l in langs if l != "python"]:
                r = measure(langs[lang] + [prepare(case, lang, a.scale, tmp)], a.runs, a.timeout)
                if "error" not in r:
                    if want is None:
                        want = r["out"]
                    elif r["out"] != want:
                        r = {"error": "wrong output %r, expected %r" % (r["out"][:60], want[:60])}
                if "error" not in r and a.scaling and case != "startup":
                    r2 = measure(langs[lang] + [prepare(case, lang, 2 * a.scale, tmp)], a.runs, a.timeout)
                    if "error" not in r2:
                        work = r["time"] - base[lang]
                        # too little work above startup: a ratio would be noise
                        r["growth"] = (r2["time"] - base[lang]) / work if work > 0.05 else 0
                row[lang] = r
            for lang in langs:
                r = row[lang]
                if "error" in r:
                    line += "%18s" % "FAIL"
                    problems.append("    %s: %s" % (lang, r["error"]))
                elif "growth" in r:
                    g = "x%.1f" % r["growth"] if r["growth"] else "(small)"
                    line += "%18s" % ("%.3fs %s" % (r["time"], g))
                else:
                    line += "%18s" % ("%.3fs %4.0fMB" % (r["time"], r["mem"]))
            prev = old.get(case, {}).get("nash", {}).get("time")
            if prev and "time" in row["nash"]:
                line += "   %+.0f%%" % ((row["nash"]["time"] / prev - 1) * 100)
            if a.ratio and case != "startup" and all("time" in row[l] for l in ("nash", "python")):
                num = row["nash"]["time"] - base["nash"]
                den = row["python"]["time"] - base["python"]
                line += "   %.2f" % (num / den) if den > 0.01 else "   (small)"
            print(line, flush=True)
            for pr in problems:
                print(pr)
            results[case] = row
    if a.save:
        json.dump(results, open(a.save, "w"), indent=1)
        print("saved", a.save)


if __name__ == "__main__":
    main()
