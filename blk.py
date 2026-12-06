#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诊断：每个丢球，我方是否有人『来得及』碰到球？"""
import glob
import sys

REACH = 520.0   # 大约能触到球的距离（身位+球）
VMAX = 900.0
ACC = 850.0


def t_need(d):
    """从静止到覆盖 d 距离所需步数（加速+限速的粗略估算）"""
    if d <= REACH:
        return 0
    if d < VMAX * VMAX / ACC:
        return (2 * d / ACC) ** 0.5
    return d / VMAX + VMAX / ACC


def run(path):
    S, EV = {}, []
    for line in open(path, encoding="utf-8"):
        t = line.split()
        if not t:
            continue
        if t[0] == "S":
            n = [int(x) for x in t[1:]]
            S[n[0]] = n
        elif t[0] == "EV" and t[2] == "goal":
            EV.append((int(t[1]), int(t[3]), [int(x) for x in t[4:]]))

    saved = 0
    hopeless = 0
    detail = []
    for gs, team, arg in EV:
        if team != 1:
            continue
        # 回放：球到达 gs 前，我方两名队员能否在某一步够到球
        ok = False
        best = 1e9
        for s in range(max(0, gs - 40), gs):
            st = S.get(s)
            if not st:
                continue
            bx, by = st[3], st[4]
            for base in (7, 12):
                px, py = st[base], st[base + 1]
                d = ((px - bx) ** 2 + (py - by) ** 2) ** 0.5
                best = min(best, d)
                # 我方在 s 步就够到球的位置，球在 gs 步前还会往哪走？只需要能拦住当时位置附近
                if d <= REACH:
                    ok = True
        if ok:
            saved += 1
        else:
            hopeless += 1
        detail.append((gs, round(best)))
    print("丢 %d 球：最后 40 步内我方有人够得到的 %d，够不到的 %d"
          % (saved + hopeless, saved, hopeless))
    print("  最接近时刻的最小距离（中位）：", sorted(d for _, d in detail)[len(detail) // 2])


if __name__ == "__main__":
    pat = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\*\AppData\Local\Temp\diag_0.txt"
    for p in sorted(glob.glob(pat))[:3]:
        print("==", p[-24:])
        run(p)
