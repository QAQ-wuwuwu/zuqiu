#!/usr/bin/env python3
"""从 SOCCER2V2-REPLAY 2 回放里量防守站位特征。

指标（对每支球队，只看它当「防守方」的帧）：
  lead   防守方两名球员中，站得最靠前的那位，在球前进方向上的长度（球→门）
          —— 类似「拦截提前距离」
  lead_m 同上，但对两名球员取中位数
  near   防守方离球最近者的距离（贴身程度）
  vol    防守方球员在球前方的数量（0/1/2）平均
只统计球在场地中段（x 在 25%~75%）、且刚触球后不久（球有一定速度）的帧。
"""
from __future__ import annotations

import sys
from pathlib import Path

W = 12000.0
H = 8000.0


def parse(path):
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    frames = {}
    kicks = []
    goals = []
    kickoffs = []
    names = ["A1", "A2", "B1", "B2"]
    for line in lines:
        tok = line.split()
        if not tok:
            continue
        h = tok[0]
        if h == "S":
            if len(tok) < 28:
                continue
            n = [float(x) for x in tok[1:28]]
            t = int(n[0])
            ps = []
            for k in range(4):
                o = 7 + k * 5
                ps.append((n[o], n[o + 1]))
            frames[t] = (n[3], n[4], ps)
        elif h == "EV" and len(tok) > 3:
            t = int(tok[1])
            ty = tok[2]
            if ty == "kick":
                kicks.append((t, int(tok[3])))
            elif ty == "goal":
                goals.append(t)
            elif ty == "kickoff":
                kickoffs.append(t)
        elif h == "PLAYER":
            pid = int(tok[1])
            if 0 <= pid < 4:
                names[pid] = " ".join(tok[4:]) or names[pid]
    return frames, kicks, goals, kickoffs, names


def features(path):
    frames, kicks, goals, kickoffs = parse(path)[:4]
    if not frames:
        return None
    ts = sorted(frames)
    kick_at = {}
    for t, p in kicks:
        kick_at[t] = p
    # 每个 tick 的持球队
    holder = {}
    cur = None
    ki = 0
    kick_list = sorted(kick_at)
    last_holder = 0
    dead = set()
    for t in ts:
        while ki < len(kick_list) and kick_list[ki] <= t:
            last_holder = kick_at[kick_list[ki]] // 2
            ki += 1
        holder[t] = last_holder
    for t in goals:
        for d in range(0, 40):
            dead.add(t + d)
    for t in kickoffs:
        for d in range(0, 40):
            dead.add(t + d)

    stat = {0: {"lead": [], "lead_m": [], "near": [], "vol": []},
            1: {"lead": [], "lead_m": [], "near": [], "vol": []}}
    for t in ts:
        if t in dead:
            continue
        bx, by, ps = frames[t]
        if not (0.25 * W < bx < 0.75 * W):
            continue
        if not (0.2 * H < by < 0.8 * H):
            continue
        off = holder[t]          # 进攻方
        dfn = 1 - off
        sgn = 1.0 if dfn == 1 else -1.0   # 防守方进攻方向：B 队朝 -x，A 队朝 +x
        # 防守方球员在球前方（朝防守方的对方球门）的投影
        lead = []
        near = []
        for k in (2 * dfn, 2 * dfn + 1):
            px, py = ps[k]
            d = (px - bx) * sgn
            lead.append(d)
            near.append(((px - bx) ** 2 + (py - by) ** 2) ** 0.5)
        lead.sort()
        st = stat[dfn]
        st["lead"].append(lead[1])
        st["lead_m"].append((lead[0] + lead[1]) / 2)
        st["near"].append(min(near))
        st["vol"].append(sum(1 for v in lead if v > 0))
    return stat


def med(xs):
    if not xs:
        return float("nan")
    xs = sorted(xs)
    return xs[len(xs) // 2]


def summary(path):
    st = features(path)
    if st is None:
        return None
    out = {}
    for team in (0, 1):
        s = st[team]
        out[team] = dict(n=len(s["lead"]), lead=med(s["lead"]), lead_m=med(s["lead_m"]),
                         near=med(s["near"]), vol=sum(s["vol"]) / max(1, len(s["vol"])))
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        frames, kicks, goals, kickoffs, names = parse(p)
        s = summary(p)
        print(f"\n== {p}  {names[0]}(A) vs {names[2]}(B)  frames={len(frames)}")
        for team in (0, 1):
            d = s[team]
            tag = names[2 * team]
            print(f"  {tag:<28} 防守帧={d['n']:>4}  lead={d['lead']:>7.0f}  lead_m={d['lead_m']:>7.0f}  "
                  f"near={d['near']:>6.0f}  vol={d['vol']:.2f}")
