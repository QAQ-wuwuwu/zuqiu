#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""横向体检：任意一批 .cpp / 陪练名，同一批种子对同一个对手，输出 W-D-L 与 GF-GA。

  python eval.py --opp sparring --games 12 base_ace.cpp player.cpp _t_ace16_n32_p4_k1200
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

W64 = os.path.abspath(os.path.join(HERE, "..", "tools", "w64devkit", "bin"))
if os.path.isdir(W64):
    os.environ["PATH"] = W64 + os.pathsep + os.environ.get("PATH", "")

from build import load_config  # noqa: E402
from play import require_arena, resolve_bot, run_match  # noqa: E402


def one(job):
    nm, exe, onm, oexe, seed, swap = job
    arena = require_arena()
    ta, tb = ((onm, oexe), (nm, exe)) if swap else ((nm, exe), (onm, oexe))
    res = run_match(arena, ta, tb, seed=seed, steps=1200, step_ms=10)
    sa, sb = res["score"]
    my, og = (sb, sa) if swap else (sa, sb)
    p50 = res["seats"][1 if swap else 0].get("p50_step_ms", 0)
    return nm, my, og, p50


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--opp", default="sparring")
    ap.add_argument("--games", type=int, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    cfg = load_config()
    t0 = time.time()
    me = []
    for s in a.specs:
        nm, exe = resolve_bot(s, cfg)
        me.append((nm, str(exe)))
    onm, oexe = resolve_bot(a.opp, cfg)
    oexe = str(oexe)
    print("build %.1fs" % (time.time() - t0), flush=True)

    jobs = []
    for nm, exe in me:
        for g in range(a.games):
            jobs.append((nm, exe, onm, oexe, a.seed + g // 2, g % 2 == 1))
    t1 = time.time()
    agg = {}
    order = [nm for nm, _ in me]
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for nm, my, og, p50 in ex.map(one, jobs, chunksize=2):
            d = agg.setdefault(nm, [0, 0, 0, 0, 0, p50])
            d[3] += my
            d[4] += og
            d[0 if my > og else (2 if my < og else 1)] += 1
    print("play %.1fs  vs %s  (%d games each)" % (time.time() - t1, onm, a.games), flush=True)
    rows = []
    for nm in order:
        w, dr, l, gf, ga, p50 = agg[nm]
        rows.append((w * 3 + dr, gf - ga, w, dr, l, gf, ga, nm))
    rows.sort(reverse=True)
    print("%-30s %5s %5s %-12s %9s" % ("name", "pts", "win%", "W-D-L", "GF-GA"))
    for pts, gd, w, dr, l, gf, ga, nm in rows:
        n = max(1, w + dr + l)
        print("%-30s %5d %5.0f %3d-%2d-%2d %5d:%-5d" % (nm[:30], pts, 100.0 * w / n, w, dr, l, gf, ga))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
