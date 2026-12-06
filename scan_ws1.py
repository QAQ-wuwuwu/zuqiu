"""在指定对手上扫描 a/X 组合：python scan_ws1.py <opp> <seeds_lo> <seeds_hi> VAR [VAR...]"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
GDIR = HERE.parent / "tools" / "w64devkit" / "bin"
if GDIR.is_dir():
    os.environ["PATH"] = str(GDIR) + os.pathsep + os.environ.get("PATH", "")

import play  # noqa: E402

SRC = HERE / "player.cpp"
BASE = "ace16_l2w1_k600_a850_A11_b1_S9000_d0_W3_WS2"


def make_cpp(name: str) -> Path:
    p = HERE / f"{name}.cpp"
    if not p.is_file():
        text = SRC.read_text(encoding="utf-8")
        text = re.sub(r'#define BOT_NAME "[^"]*"', f'#define BOT_NAME "{name}"', text, count=1)
        p.write_text(text, encoding="utf-8")
    return p


def main() -> int:
    opp = sys.argv[1]
    lo, hi = int(sys.argv[2]), int(sys.argv[3])
    names = sys.argv[4:]
    seeds = list(range(lo, hi + 1))
    cfg = play.load_config()
    arena = play.require_arena()
    fo = play.resolve_bot(opp, cfg)
    jobs = []
    for n in names:
        p = make_cpp(n)
        ours = play.resolve_bot(str(p), cfg)  # 编译
        for s in seeds:
            for swap in (0, 1):
                jobs.append((n, ours, s, swap))
    res = {}

    def go(j):
        n, ours, s, swap = j
        a, b = (fo, ours) if swap else (ours, fo)
        r = play.run_match(arena, a, b, seed=s)
        gf, ga = r["score"]
        if swap:
            gf, ga = ga, gf
        return n, gf, ga

    with ThreadPoolExecutor(max_workers=4) as ex:
        for n, gf, ga in ex.map(go, jobs):
            w, d, l, x, y = res.get(n, (0, 0, 0, 0, 0))
            res[n] = (w + (gf > ga), d + (gf == ga), l + (gf < ga), x + gf, y + ga)
    print(f"opp={opp}  seeds={lo}-{hi}  (每档 {len(seeds) * 2} 局)")
    for n in names:
        w, d, l, x, y = res[n]
        print(f"  {n.replace(BASE + '_', ''):24s} W{w}-D{d}-L{l}  {x:4d}:{y:<4d} gd{x - y:+4d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
