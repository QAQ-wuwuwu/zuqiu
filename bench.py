"""批量对局统计：总进球/丢球/胜平负，用同一种子集比较不同版本。"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
GDIR = HERE.parent / "tools" / "w64devkit" / "bin"
if GDIR.is_dir():
    os.environ["PATH"] = str(GDIR) + os.pathsep + os.environ.get("PATH", "")
SCORE = re.compile(r"(\d+)\s*:\s*(\d+)")


def run(bot, opp, seed, games, swap):
    args = [sys.executable, "play.py", bot, "--opp", opp, "--seed", str(seed), "--games", str(games)]
    if swap:
        args.append("--swap")
    out = subprocess.run(args, cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    gf = ga = 0
    n = 0
    for line in out.splitlines():
        if "seed=" not in line:
            continue
        m = SCORE.search(line.split("seed=")[1])
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        # A 队恒为我方视角：play.py 报的是「我方:对方」
        gf += a
        ga += b
        n += 1
    return gf, ga, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bots", nargs="+", help="一个或多个 .cpp，逐个跑")
    ap.add_argument("--opp", default="sparring")
    ap.add_argument("--seeds", default="1-8")
    ap.add_argument("--games", type=int, default=2)
    ap.add_argument("--swap", action="store_true")
    a = ap.parse_args()
    lo, _, hi = a.seeds.partition("-")
    seeds = list(range(int(lo), int(hi) + 1))
    print(f"{'bot':38s} {'进球':>5s} {'丢球':>5s} {'净':>5s} {'场':>3s} {'丢/场':>6s}")
    for bot in a.bots:
        gf = ga = n = 0
        for s in seeds:
            f, g, k = run(bot, a.opp, s, a.games, a.swap)
            gf += f
            ga += g
            n += k
        print(f"{Path(bot).name:38s} {gf:5d} {ga:5d} {gf-ga:5d} {n:3d} {ga/max(n,1):6.2f}")


if __name__ == "__main__":
    main()
