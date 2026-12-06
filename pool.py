#!/usr/bin/env python3
"""对手池评测：我方 bot 对 build/ 里全部可用对手做循环赛（换边、多种子），输出排名与净胜球。

  python pool.py                 # 默认 player.cpp，每对手 4 局
  python pool.py x.cpp --games 8 --jobs 2
  python pool.py --opps sparring,base_pro,base_ace
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from build import BUILD_DIR, HERE as BUILD_HERE, load_config  # noqa: E402
from play import require_arena, resolve_bot, run_match  # noqa: E402

LEVELS = ["baseline", "midfield", "sparring"]


def pool_opponents(pattern: str | None = None) -> list[tuple[str, str]]:
    """返回 [(显示名, 路径)]。LEVELS 用名字解析，其余用 build/*.exe。"""
    out: list[tuple[str, str]] = [(n, n) for n in LEVELS]
    seen: dict[str, int] = {}
    for p in sorted(glob.glob(os.path.join(BUILD_DIR, "*.exe"))):
        stem = os.path.basename(p)[:-4]
        if stem in ("arena_soccer",) or stem in LEVELS:
            continue
        name = re.sub(r"_[0-9a-f]{10}$", "", stem)
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name = f"{name}#{seen[name]}"
        out.append((name, p))
    if pattern:
        keys = [k.strip() for k in pattern.split(",") if k.strip()]
        exact = [k[1:] for k in keys if k.startswith("=")]
        loose = [k for k in keys if not k.startswith("=")]
        out = [x for x in out if x[0] in exact or any(k in x[0] for k in loose)]
    return out


def _one(job):
    bot_cpp, opp_name, opp_path, seed, swap = job
    cfg = load_config()
    arena = require_arena()
    me = resolve_bot(bot_cpp, cfg)
    op = resolve_bot(opp_path, cfg)
    team_a, team_b = (op, me) if swap else (me, op)
    res = run_match(arena, team_a, team_b, seed=seed, steps=1200, step_ms=10)
    sa, sb = res["score"]
    my, og = (sb, sa) if swap else (sa, sb)
    return {
        "opp": opp_name, "seed": seed, "swap": swap, "my": my, "opp_g": og,
        "wall": res["wall_ms"], "faults": len(res["seats"][1 if swap else 0]["faults"]),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("bot", nargs="?", default="player.cpp")
    ap.add_argument("--games", type=int, default=4, help="每对手局数（偶数, 换边）")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--opps", default=None, help="逗号分隔的名字过滤")
    ap.add_argument("--seeds", default="1,2,3,4,5,6,7,8")
    ap.add_argument("--out", default="pool_result.json")
    a = ap.parse_args()

    opps = pool_opponents(a.opps)
    seeds = [int(x) for x in a.seeds.split(",")]
    jobs = []
    for name, path in opps:
        for i in range(a.games):
            swap = (i % 2 == 1)
            jobs.append((a.bot, name, path, seeds[(i // 2) % len(seeds)], swap))

    t0 = time.time()
    results = []
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for r in ex.map(_one, jobs, chunksize=4):
            results.append(r)

    agg: dict[str, dict] = {}
    for r in results:
        d = agg.setdefault(r["opp"], {"w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "n": 0, "faults": 0})
        d["n"] += 1
        d["gf"] += r["my"]
        d["ga"] += r["opp_g"]
        d["faults"] += r["faults"]
        if r["my"] > r["opp_g"]:
            d["w"] += 1
        elif r["my"] == r["opp_g"]:
            d["d"] += 1
        else:
            d["l"] += 1
    for k, d in agg.items():
        d["pts"] = d["w"] * 2 + d["d"]
        d["winrate"] = d["w"] / max(1, d["n"])
        d["gd"] = d["gf"] - d["ga"]

    table = sorted(agg.items(), key=lambda kv: (-kv[1]["pts"], kv[1]["gd"]))
    tot = {k: sum(d[k] for d in agg.values()) for k in ("w", "d", "l", "gf", "ga", "n", "faults")}
    payload = {
        "bot": a.bot, "games_per_opp": a.games, "elapsed_s": round(time.time() - t0, 1),
        "total": tot, "table": [{"opp": k, **v} for k, v in table],
    }
    with open(os.path.join(HERE, a.out), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)

    print(f"opp={len(agg)} matches={tot['n']} W{tot['w']} D{tot['d']} L{tot['l']} "
          f"GF{tot['gf']}-GA{tot['ga']} faults={tot['faults']} {payload['elapsed_s']}s")
    for k, d in table[:12]:
        print(f"  {k:<22} W{d['w']}-D{d['d']}-L{d['l']}  {d['gf']}:{d['ga']}  gd{d['gd']:+d}")
    print("  ... tail:")
    for k, d in table[-6:]:
        print(f"  {k:<22} W{d['w']}-D{d['d']}-L{d['l']}  {d['gf']}:{d['ga']}  gd{d['gd']:+d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
