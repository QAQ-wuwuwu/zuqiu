#!/usr/bin/env python3
"""回放分析 v2：失球前 N 步的场面，而不是失球那一帧。

用法：
  python tools/analyze2.py logs/rp1.txt [--we A] [--pre 40 80]

输出每个失球在 goal 前 40/80 步时：球位置速度、我方两台位置、到球距离、
以及复刻 player.cpp 的 tau（24 步内能否接到球）。
判据：如果 pre-40 时 tau 已经 >= 24（算「追不上」→ 退门线），说明是 horizon 截断导致放弃追；
      如果 tau < 24（算能从球路某点接到）却仍被甩开，说明可达性模型乐观。
"""
import sys
from pathlib import Path

import numpy as np

W, H = 12000.0, 8000.0
ACC, PF, BF = 40.0, 0.9, 0.97
REACH = 500.0 - 30.0   # player.cpp: kick_reach - 30
HORIZON = 24

# S1/S2：位置 = p + v*S1[t] + a*S2[t]
S1 = [0.0] * 300
S2 = [0.0] * 300
_s1 = _s2 = 0.0
for _t in range(1, 300):
    _s1 += PF ** (_t - 1)
    _s2 += (1 - PF ** _t) / (1 - PF)
    S1[_t] = _s1
    S2[_t] = _s2


def ball_traj(bx, by, bvx, bvy, n):
    pts = [(bx, by)]
    x, y, vx, vy = bx, by, bvx, bvy
    for _ in range(n):
        x += vx
        y += vy
        if y < 0:
            y = -y
            vy = -vy * 0.8
        elif y > H:
            y = 2 * H - y
            vy = -vy * 0.8
        vx = np.trunc(vx * BF)
        vy = np.trunc(vy * BF)
        pts.append((x, y))
    return pts


def tau(px, py, pvx, pvy, traj):
    for t in range(1, HORIZON):
        qx, qy = traj[t]
        d = np.hypot(qx - px - S1[t] * pvx, qy - py - S1[t] * pvy)
        if d - REACH <= ACC * S2[t]:
            return t
    return HORIZON


def parse(path):
    frames = []
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.startswith("S "):
            continue
        t = line[2:].split()
        step, sa, sb = int(t[0]), int(t[1]), int(t[2])
        ball = np.array([float(t[3]), float(t[4])])
        bv = np.array([float(t[5]), float(t[6])])
        robots = []
        i = 7
        while i + 4 < len(t):
            robots.append((float(t[i]), float(t[i + 1]), float(t[i + 2]), float(t[i + 3])))
            i += 5
        frames.append((step, sa, sb, ball, bv, robots))
    return frames


def report(path, we="A", pre=(40, 80)):
    frames = parse(path)
    ours = (0, 1) if we == "A" else (2, 3)
    goal_x = 0.0 if we == "A" else W
    stats = {p: [] for p in pre}
    concedes = 0
    for k in range(1, len(frames)):
        prev, cur = frames[k - 1], frames[k]
        if not ((cur[2] > prev[2]) if we == "A" else (cur[1] > prev[1])):
            continue
        concedes += 1
        g = k - 1
        for j in range(max(0, k - 40), k):
            if abs(frames[j][3][0] - goal_x) < abs(frames[g][3][0] - goal_x):
                g = j
        for p in pre:
            s = max(0, g - p)
            step, _, _, ball, bv, robots = frames[s]
            traj = ball_traj(ball[0], ball[1], bv[0], bv[1], HORIZON + 2)
            ts = [tau(*robots[i], traj) for i in ours]
            dist = [np.hypot(robots[i][0] - ball[0], robots[i][1] - ball[1]) for i in ours]
            stats[p].append(dict(step=step, ball=ball, speed=float(np.hypot(*bv)),
                                 tau=ts, dist=dist,
                                 pos=[robots[i][:2] for i in ours]))
    print(f"\n{Path(path).name}  失 {concedes}")
    for p in pre:
        e = stats[p]
        if not e:
            continue
        speeds = np.median([x["speed"] for x in e])
        tmin = np.array([min(x["tau"]) for x in e])
        dmin = np.median([min(x["dist"]) for x in e])
        gave_up = int((tmin >= HORIZON).sum())
        print(f"  -{p:3d}步: 球速中位 {speeds:4.0f}  最近机到球中位 {dmin:5.0f}  "
              f"tau 中位 {np.median([min(x['tau']) for x in e]):4.1f}  "
              f"算「追不上」{gave_up}/{len(e)}")
        for x in e[:6]:
            print(f"      step{x['step']:4d} 球({x['ball'][0]:5.0f},{x['ball'][1]:5.0f}) v={x['speed']:4.0f} "
                  f"tau={x['tau']} d={[round(d) for d in x['dist']]}")
    return stats


if __name__ == "__main__":
    we = "A"
    if "--we" in sys.argv:
        we = sys.argv[sys.argv.index("--we") + 1]
    pre = (40, 80)
    if "--pre" in sys.argv:
        i = sys.argv.index("--pre")
        pre = tuple(int(a) for a in sys.argv[i + 1:i + 3])
    for p in [a for a in sys.argv[1:] if a.endswith(".txt")]:
        report(p, we, pre)
