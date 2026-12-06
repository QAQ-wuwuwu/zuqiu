#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对称拆球：给我方/对方同样的统计口径，看差距在哪。"""
from __future__ import annotations

import glob
import sys

W, H, GOAL = 12000, 8000, 2000
GY0, GY1 = (H - GOAL) // 2, (H + GOAL) // 2


def load(path):
    ev, states = [], {}
    step = None
    for line in open(path, encoding="utf-8"):
        t = line.split()
        if not t:
            continue
        if t[0] == "EV":
            try:
                ev.append((int(t[1]), t[2], [int(x) for x in t[3:]]))
            except ValueError:
                pass
        elif t[0] == "S":
            n = [int(x) for x in t[1:]]
            step = n[0]
            states[step] = dict(b=tuple(n[3:7]), pl=[tuple(n[7 + i * 5:12 + i * 5]) for i in range(4)])
    return ev, states


def side_goal_x(team):
    # team 0 守 x=0（攻击 +x），team 1 守 x=W
    return 0 if team == 0 else W


def report(path):
    ev, states = load(path)
    kicks = [(s, a) for (s, k, a) in ev if k == "kick"]
    goals = [(s, a) for (s, k, a) in ev if k == "goal"]
    for team in (0, 1):
        rows = []
        for gs, ga in goals:
            if ga[0] != team:
                continue
            scorer_team = team
            lk = [(s, a) for (s, a) in kicks if s <= gs and a[0] // 2 == scorer_team]
            if not lk:
                continue
            ks, ka = lk[-1]
            st = states.get(ks)
            b = st["b"] if st else (0, 0, 0, 0)
            pre = states.get(gs - 1)
            pb = pre["b"] if pre else (0, 0, 0, 0)
            gx = side_goal_x(team)
            dist = abs(b[0] - gx)
            sp = (b[2] ** 2 + b[3] ** 2) ** 0.5
            rows.append((dist, sp, gs - ks, pb[1], ka[0]))
        if not rows:
            print("team %d 没有进球" % team)
            continue
        n = len(rows)
        rows.sort()
        print("team %d 进 %d 球" % (team, n))
        print("  最后一脚离对方门距离: min %d 中位 %d max %d" % (rows[0][0], rows[n // 2][0], rows[-1][0]))
        ys = sorted(r[3] for r in rows)
        print("  进球入口 y: min %d 中位 %d max %d  (门 %d-%d)" % (ys[0], ys[n // 2], ys[-1], GY0, GY1))
        far = sum(1 for r in rows if r[0] > 4500)
        steps = sorted(r[2] for r in rows)
        print("  远射(>4500) %d/%d   平均推进步数 %.1f" % (far, n, sum(r[2] for r in rows) / n))
        inmouth = sum(1 for r in rows if GY0 <= r[3] <= GY1)
        print("  进门时球在门框内 y: %d/%d" % (inmouth, n))


if __name__ == "__main__":
    pat = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\*\AppData\Local\Temp\diag_0.txt"
    for p in sorted(glob.glob(pat))[:2]:
        print("==", p)
        report(p)
