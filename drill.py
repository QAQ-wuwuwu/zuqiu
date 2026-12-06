# -*- coding: utf-8 -*-
"""对指定对手池钻取：把 player.cpp 的 BOT_NAME 换掉编出变体，只对目标对手跑统计。

  python drill.py sparring --games 32 --names "S9000_d0" "S9000_d6" "S0_d0"
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
GDIR = HERE.parent / "tools" / "w64devkit" / "bin"
if GDIR.is_dir():
    os.environ["PATH"] = str(GDIR) + os.pathsep + os.environ.get("PATH", "")
SRC = HERE / "player.cpp"
DEF = re.compile(r'#define BOT_NAME "([^"]*)"')


def base_name() -> str:
    for line in SRC.read_text(encoding="utf-8").splitlines():
        m = DEF.search(line)
        if m:
            return m.group(1)
    raise SystemExit("player.cpp 里找不到 BOT_NAME")


def make(name: str) -> Path:
    s = SRC.read_text(encoding="utf-8")
    s2 = DEF.sub('#define BOT_NAME "%s"' % name, s, count=2)
    path = HERE / ("_d_%s.cpp" % re.sub(r"\W", "", name))
    path.write_text(s2, encoding="utf-8")
    return path


def run_pool(cpp: Path, opps: str, games: int, seeds: str, out: Path):
    cmd = [PY, "pool.py", str(cpp), "--opps", opps, "--games", str(games),
           "--seeds", seeds, "--out", str(out)]
    subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
    return json.loads(Path(out).read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("opps", nargs="?", default="sparring")
    ap.add_argument("--games", type=int, default=32)
    ap.add_argument("--seeds", default="1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16")
    ap.add_argument("--names", nargs="*", default=None)
    ap.add_argument("--suffix", default="", help="在 base 名字后追加的前缀，如 _S")
    a = ap.parse_args()

    b = base_name()
    names = a.names or [b]
    if a.suffix:
        names = [b + a.suffix + n for n in names]
    tag = re.sub(r"\W+", "_", a.opps)
    rows = []
    for nm in names:
        cpp = make(nm)
        res = run_pool(cpp, a.opps, a.games, a.seeds, HERE / ("_d_%s.json" % re.sub(r"\W", "", nm)))
        t = res["total"]
        rows.append((t["gf"] - t["ga"], nm, res))
        print("%-42s %2d-%2d-%2d  %4d:%-4d gd%+4d" % (
            nm, t["w"], t["d"], t["l"], t["gf"], t["ga"], t["gf"] - t["ga"]), flush=True)
    print("---- 排名")
    for gd, nm, res in sorted(rows, key=lambda r: -r[0]):
        t = res["total"]
        per = res["table"]
        detail = "  ".join("%s %d-%d-%d" % (x["opp"], x["w"], x["d"], x["l"]) for x in per)
        print("%-42s gd%+4d  %d-%d-%d  %s" % (nm, gd, t["w"], t["d"], t["l"], detail))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
