#!/usr/bin/env python3
"""回放分析：我方失球那一刻，球和四台机器人的关系。

用法：
  python tools/analyze_goals.py logs/rp1.txt            # 我方=A 队（左边两号位）
  python tools/analyze_goals.py logs/rp1.txt --we B

失球判定：比分数值变化（对方 +1）。真正该看的是「变化的那一帧的上一帧」，
因为进球帧里球已经被重置回中圈。

每个失球打印：进球前一帧的球位/球速、我方每台机器人的位置与到球距离、
是否"从球后面追"（机器人在球的远端，来不及先到球前面）。
"""
import sys
from pathlib import Path

import numpy as np

W, H, GOAL = 12000.0, 8000.0, 2000.0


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
            robots.append((float(t[i]), float(t[i + 1]), int(float(t[i + 4]))))
            i += 5
        frames.append((step, sa, sb, ball, bv, robots))
    return frames


def analyze(path, we="A", half=30.0):
    frames = parse(path)
    if not frames:
        print("空回放")
        return []
    ours = (0, 1) if we == "A" else (2, 3)
    our_goal_x = 0.0 if we == "A" else W
    sign = 1.0 if we == "A" else -1.0        # 我方球门在左 → 球门前方向是 -1*sign
    events = []
    for k in range(1, len(frames)):
        prev, cur = frames[k - 1], frames[k]
        conceded = (cur[2] > prev[2]) if we == "A" else (cur[1] > prev[1])
        if not conceded:
            continue
        # 回退到真正进球的那一刻：往更早的帧里找球最靠近我方球门线的
        goal_frame = prev
        for j in range(max(0, k - half.__int__()), k):
            f = frames[j]
            if abs(f[3][0] - our_goal_x) < abs(goal_frame[3][0] - our_goal_x):
                goal_frame = f
        step, ball, bv, robots = goal_frame[0], goal_frame[3], goal_frame[4], goal_frame[5]
        dist = [np.hypot(robots[i][0] - ball[0], robots[i][1] - ball[1]) for i in ours]
        # 从后追：机器人的 x 比球更远离我方球门
        behind = [sign * (robots[i][0] - ball[0]) > 0 for i in ours]
        speed = float(np.hypot(*bv))
        events.append(dict(step=step, ball=ball, bv=bv, speed=speed, dist=dist,
                           behind=behind, robots=[robots[i][:2] for i in ours]))
    n_con = int(frames[-1][2] if we == "A" else frames[-1][1])
    n_our = int(frames[-1][1] if we == "A" else frames[-1][2])
    print(f"{Path(path).name}  失 {n_con}  进 {n_our}")
    if events:
        near = np.array([min(e["dist"]) for e in events])
        nbehind = sum(all(e["behind"]) for e in events)
        print(f"  最近机器人到球：中位 {np.median(near):.0f}  最小 {near.min():.0f}  最大 {near.max():.0f}")
        print(f"  球速：中位 {np.median([e['speed'] for e in events]):.0f}")
        print(f"  两台都在球后面追（来不及上位）的失球：{nbehind}/{len(events)}")
        for e in events:
            print(f"    step{e['step']:4d} 球({e['ball'][0]:5.0f},{e['ball'][1]:5.0f}) "
                  f"v={e['speed']:4.0f} 我方[{e['robots'][0][0]:5.0f},{e['robots'][0][1]:5.0f}]"
                  f" d={e['dist'][0]:4.0f} | [{e['robots'][1][0]:5.0f},{e['robots'][1][1]:5.0f}]"
                  f" d={e['dist'][1]:4.0f} | 后追 {sum(e['behind'])}/2")
    return events


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    we = "A"
    if "--we" in sys.argv:
        we = sys.argv[sys.argv.index("--we") + 1]
    for p in [a for a in sys.argv[1:] if a.endswith(".txt")]:
        analyze(p, we)
