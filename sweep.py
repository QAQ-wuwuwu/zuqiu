"""参数扫描：生成不同 BOT_NAME 的变体，跑分比较。"""
import os
import re
import subprocess
import sys

PY = sys.executable
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "sparring", "baseline.cpp")


def make(name):
    s = open(SRC, encoding="utf-8").read()
    s = s.replace('#define BOT_NAME "plan16"', '#define BOT_NAME "%s"' % name)
    path = os.path.join(HERE, "_t_%s.cpp" % re.sub(r"\W", "", name))
    open(path, "w", encoding="utf-8").write(s)
    return path


def score(cpp, opp="baseline", seeds=(1, 2, 3), games=2):
    my = op_ = 0
    w = d = l = 0
    for sd in seeds:
        r = subprocess.run([PY, os.path.join(HERE, "play.py"), cpp, "--opp", opp,
                            "--seed", str(sd), "--games", str(games)],
                           cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace")
        for line in (r.stdout or "").splitlines():
            m = re.search(r"(胜|负|平)\s*(\d+):(\d+)", line)
            if not m:
                continue
            a, b = int(m.group(2)), int(m.group(3))
            my += a
            op_ += b
            if a > b:
                w += 1
            elif a == b:
                d += 1
            else:
                l += 1
    return my, op_, w, d, l


if __name__ == "__main__":
    names = sys.argv[1:] or ["ace_d6", "ace10", "ace16"]
    seeds = tuple(range(1, 5))
    rows = []
    for nm in names:
        cpp = make(nm)
        my, op_, w, d, l = score(cpp, "baseline", seeds)
        rows.append((my - op_, nm, my, op_, w, d, l))
        print(f"{nm:24s} 净{my-op_:+4d}  {my}:{op_}  {w}胜{d}平{l}负", flush=True)
    print("---- 排名")
    for r in sorted(rows, reverse=True):
        print(f"  {r[1]:24s} 净{r[0]:+4d}")
