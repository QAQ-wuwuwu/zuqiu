#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""丢球归因：对 sparring 打一批，逐球拆出「对手最后一脚 → 球怎么进的门」。

用法：
  python diag.py player.cpp --opp sparring --games 8
  python diag.py player.cpp --opp sparring --games 8 --dump
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

W64 = os.path.abspath(os.path.join(HERE, "..", "tools", "w64devkit", "bin"))
if os.path.isdir(W64):
    os.environ["PATH"] = W64 + os.pathsep + os.environ.get("PATH", "")

from build import load_config  # noqa: E402
from play import require_arena, resolve_bot, run_match  # noqa: E402


def parse(path):
    cfg, players, events, states, acts = {}, {}, [], {}, {}
    step = None
    for line in open(path, encoding="utf-8"):
        t = line.split()
        if not t:
            continue
        if t[0] == "CFG":
            for kv in t[1:]:
                k, _, v = kv.partition("=")
                cfg[k] = v
        elif t[0] == "PLAYER":
            players[int(t[1])] = (t[2], t[3])
        elif t[0] == "EV":
            try:
                events.append((int(t[1]), t[2], [int(x) for x in t[3:]]))
            except ValueError:
                pass
        elif t[0] == "S":
            n = [int(x) for x in t[1:]]
            step = n[0]
            states[step] = dict(sa=n[1], sb=n[2], b=tuple(n[3:7]),
                                pl=[tuple(n[7 + i * 5:12 + i * 5]) for i in range(4)])
        elif t[0] == "|" and step is not None:
            # "<t> | a0 | a1 | a2 | a3" 但 t 已作为 t[0] 被吃掉
            pass
    return cfg, players, events, states


def first_line_actions(path):
    """返回 {step: [act4]}，动作行格式 `<t> | ax ay kx ky msg | ...`"""
    out = {}
    for line in open(path, encoding="utf-8"):
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        try:
            st = int(parts[0].split()[0])
        except (ValueError, IndexError):
            continue
        acts = []
        for p in parts[1:5]:
            v = [int(x) for x in p.split()]
            acts.append(v[:5] if len(v) >= 5 else None)
        out[st] = acts
    return out


def analyse(path, me_is_a=True):
    cfg, players, events, states = parse(path)
    W = int(cfg.get("W", 12000)); H = int(cfg.get("H", 8000)); GOAL = int(cfg.get("GOAL", 2000))
    gy0 = (H - GOAL) // 2
    mine = (0, 1) if me_is_a else (2, 3)
    theirs = (2, 3) if me_is_a else (0, 1)
    my_goal_x = 0 if me_is_a else W

    kicks = [(s, e[2][0], e[2][1], e[2][2]) for s, e, in [(x[0], x[2]) for x in events] if False]  # unused
    ev_kick = [(s, a) for (s, k, a) in events if k == "kick"]
    goals = [(s, a) for (s, k, a) in events if k == "goal"]

    rows = []
    for gstep, a in goals:
        team, last_touch = a[0], a[1]
        conceded = (team == 1) if me_is_a else (team == 0)
        if not conceded:
            continue
        # 找到进球前对手最后一脚
        lk = [(s, argv) for (s, argv) in ev_kick if s <= gstep and argv[0] in theirs]
        if not lk:
            rows.append(dict(step=gstep, kind="no_kick"))
            continue
        ks, ka = lk[-1]
        kp = ka[0]
        st = states.get(ks) or {}
        b = st.get("b")
        pl = st.get("pl") or []
        speeds = []
        # 从踢球步到进球步，逐帧算「我方离球最近距离」与球速
        for s in range(ks, min(gstep + 1, max(states) + 1)):
            ss = states.get(s)
            if not ss:
                continue
            bx, by, bvx, bvy = ss["b"]
            speeds.append((bvx * bvx + bvy * bvy) ** 0.5)
            d = min(((bx - ss["pl"][i][0]) ** 2 + (by - ss["pl"][i][1]) ** 2) ** 0.5 for i in mine)
        # 球进门前一刻的场地状态
        pre = states.get(gstep - 1) or states.get(gstep) or {}
        pb = pre.get("b") or (0, 0, 0, 0)
        pp = pre.get("pl") or [(0, 0, 0, 0, 0)] * 4
        kx_world, ky_world = ka[1], ka[2]
        me0 = pp[mine[0]]; me1 = pp[mine[1]]
        keeper = min(mine, key=lambda i: abs(pp[i][0] - my_goal_x))
        rows.append(dict(
            step=gstep, kick_step=ks, kicker_last_touch=kp,
            kick_speed=round(speeds[0]) if speeds else 0,
            roll_steps=gstep - ks,
            ball_at_kick=(b[0], b[1]) if b else None,
            keeper_x=abs(pp[keeper][0] - my_goal_x), keeper_y=pp[keeper][1],
            me0=(me0[0], me0[1]), me1=(me1[0], me1[1]),
            entry_y=pb[1], entry_x=pb[0],
            nearest=round(d) if speeds else None,
            max_speed=round(max(speeds)) if speeds else 0,
        ))
    return rows, cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bot")
    ap.add_argument("--opp", default="sparring")
    ap.add_argument("--games", type=int, default=8)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--dump", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    arena = require_arena()
    me = resolve_bot(a.bot, cfg)
    opp = resolve_bot(a.opp, cfg)

    allrows = []
    score = [0, 0, 0]
    for gi in range(a.games):
        swapped = gi % 2 == 1
        seed = a.seed + gi // 2
        team_a, team_b = (opp, me) if swapped else (me, opp)
        tmp = Path(tempfile.gettempdir()) / ("diag_%d.txt" % gi)
        res = run_match(arena, team_a, team_b, seed=seed, steps=1200, step_ms=10, replay=tmp)
        sa, sb = res["score"]
        my, og = (sb, sa) if swapped else (sa, sb)
        score[0 if my > og else (2 if my < og else 1)] += 1
        rows, _ = analyse(tmp, me_is_a=not swapped)
        for r in rows:
            r["seed"] = seed
            r["swap"] = swapped
        allrows += rows
        print("seed %-2d %s %d:%d  丢 %d" % (seed, "B队" if swapped else "A队", my, og, len(rows)), flush=True)

    print("\n总战绩 %d胜 %d平 %d负，共丢 %d 球" % (score[0], score[1], score[2], len(allrows)))
    if not allrows:
        return
    kicks = [r for r in allrows if r.get("kick_speed") is not None]
    if not kicks:
        return
    n = len(kicks)
    fast = sum(1 for r in kicks if r["kick_speed"] >= 600)
    far = sum(1 for r in kicks if r.get("ball_at_kick") and r["ball_at_kick"][0] > 6000)
    mid = sum(1 for r in kicks if r.get("ball_at_kick") and 3000 < r["ball_at_kick"][0] <= 6000)
    near = sum(1 for r in kicks if r.get("ball_at_kick") and r["ball_at_kick"][0] <= 3000)
    keeper_out = sum(1 for r in kicks if r["keeper_x"] > 900)
    keeper_mid = sum(1 for r in kicks if 500 < r["keeper_x"] <= 900)
    keeper_home = sum(1 for r in kicks if r["keeper_x"] <= 500)
    tight = sum(1 for r in kicks if abs(r["entry_y"] - 4000) > 700)
    short = sum(1 for r in kicks if r["roll_steps"] <= 12)
    print("对手最后一脚分布：远半场 %d / 中场 %d / 我方半场 %d（共 %d）" % (far, mid, near, n))
    print("踢球速度 ≥600（高速球）：%d/%d" % (fast, n))
    print("踢球时我方最后一人到门线距离：≤500 %d / 500-900 %d / >900 %d" % (keeper_home, keeper_mid, keeper_out))
    print("推进步数 ≤12 步（短距离丢球）：%d/%d" % (short, n))
    print("进球偏出门中 700 以上（贴柱）：%d/%d" % (tight, n))
    print("球滚到门前时我方最近距离中位数：%s" % sorted(r["nearest"] for r in kicks)[n // 2])
    ys = sorted(r["entry_y"] for r in kicks)
    print("进球入口 y 分布：min %d / 中位 %d / max %d（门 3000-5000）" % (ys[0], ys[n // 2], ys[-1]))
    if a.dump:
        for r in allrows:
            print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()

