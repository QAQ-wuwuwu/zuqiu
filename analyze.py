#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""看丢球前的最后几脚：谁踢的、球在哪、我们两人的位置。"""
import sys

def parse(path):
    cfg = {}
    events = []
    states = {}
    acts = {}
    players = {}
    for line in open(path, encoding="utf-8"):
        t = line.split()
        if not t:
            continue
        if t[0] == "CFG":
            for kv in t[1:]:
                k, _, v = kv.partition("=")
                cfg[k] = v
        elif t[0] == "PLAYER":
            players[int(t[1])] = (t[3], t[4])
        elif t[0] == "EV":
            ev = t[2]
            try:
                events.append((int(t[1]), ev, [int(x) for x in t[3:]]))
            except ValueError:
                pass
        elif t[0] == "S":
            n = [int(x) for x in t[1:]]
            step = n[0]
            # step left my opp bx by bvx bvy  then 4*(x y vx vy cd)
            my, opp = n[1], n[2]
            bx, by, bvx, bvy = n[3], n[4], n[5], n[6]
            pl = []
            for i in range(4):
                b = 7 + i * 5
                pl.append(n[b:b + 5])
            states[step] = dict(my=my, opp=opp, b=(bx, by, bvx, bvy), pl=pl)
    return cfg, players, events, states

def main(path, me_left_team=True):
    cfg, players, events, states = parse(path)
    W = int(cfg.get("W", 12000)); H = int(cfg.get("H", 8000))
    # 我们坐 A 队 => 我方球门在 x=0；球门纵向 gy0..gy1
    gy0 = (H - int(cfg.get("GOAL", 2000))) // 2
    gy1 = gy0 + int(cfg.get("GOAL", 2000))
    goals = [e for e in events if e[1] == "goal"]
    print("players:", players)
    print("goals:", [(e[0], e[2]) for e in goals])
    for (step, ev, rest) in events:
        if ev == "goal":
            print("\n=== goal at step", step, rest)
            for st in range(max(0, step - 30), step + 1):
                s = states.get(st)
                if not s:
                    continue
                pl = s["pl"]
                keep = pl[1]
                print(" s%-4d score %d:%d ball(%5d,%5d v%4d,%4d) | us0(%5d,%5d) us1(%5d,%5d) | op0(%5d,%5d) op1(%5d,%5d)"
                      % (st, s["my"], s["opp"], s["b"][0], s["b"][1], s["b"][2], s["b"][3],
                         pl[0][0], pl[0][1], pl[1][0], pl[1][1], pl[2][0], pl[2][1], pl[3][0], pl[3][1]))
            print(" last kicks:", [(e[0], e[1], e[2][:8]) for e in events if step - 60 <= e[0] <= step and e[1] in ("kick", "kickoff")])

if __name__ == "__main__":
    main(sys.argv[1])
