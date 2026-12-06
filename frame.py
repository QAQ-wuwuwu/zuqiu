"""局面切块框架 (4 类 + 转换) —— 天梯/本地回放通用

定义（每步给双方各打一个标签）
  持球方 = 最近一次 kick 的球员所属队（kickoff 同理）
  <= TR 步内刚换手        -> 转换得球 / 转换失球
  否则 我方持球            -> 进攻
       对方持球 且我方最近球员距球 <= PRESS -> 抢球
       对方持球 且都不近                    -> 防守

归属规则（重要）
  进球不算在「进球那一步」，算在「进球前我方最后一次触球」那一步的局面里。
  否则所有进球都会被算进转换窗口，因为射门本身就会换手。

指标
  步数占比 / 每千步进球 / 每千步失球 / 每千步触球 / 每千步射门 / 射门转化率
用法
  python frame.py online            聚合全目录，按队打印
  python frame.py logs/m11_g1.txt   单局
"""
import sys
from pathlib import Path
from collections import defaultdict

TR = 25          # 转换窗口(步)
PRESS = 1200     # 我方最近球员距球在此以内算"在抢"
GOALCY = 4000
STATES = ("进攻", "抢球", "防守", "转换得球", "转换失球")


def parse(path):
    cfg, players, frames, evs = {}, {}, [], []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for ln in f:
            if ln.startswith("CFG "):
                for kv in ln.split()[1:]:
                    if "=" in kv:
                        k, v = kv.split("=", 1)
                        cfg[k] = v
            elif ln.startswith("PLAYER "):
                p = ln.split()
                players[int(p[1])] = p[4] if len(p) > 4 else "?"
            elif ln.startswith("S "):
                p = ln.split()
                frames.append((int(p[1]), int(p[4]), int(p[5]),
                               [(int(p[8 + 5 * i]), int(p[9 + 5 * i])) for i in range(4)]))
            elif ln.startswith("EV "):
                p = ln.split()
                evs.append((int(p[1]), p[2], p[3:]))
            elif ln.startswith("END "):
                players["__end__"] = tuple(ln.split()[1:3])
    return cfg, players, frames, evs


def is_shot(cfg, a, bx, by):
    """kick 事件 -> 是否射门。注意 EV kick 的四个数是速度(kx,ky 是 v 不是坐标, 见实测),
    所以起点取当步球位, 用速度射线判断是否穿过门框。"""
    W = int(cfg.get("W", 12000)); GOAL = int(cfg.get("GOAL", 2000))
    team = int(a[0]) // 2
    kx, ky, nvx, nvy = bx, by, int(a[1]), int(a[2])
    gx = W if team == 0 else 0
    if (gx - kx) * nvx <= 0:
        return None
    y = ky if nvy == 0 else ky + nvy * (gx - kx) / nvx
    return team if abs(y - GOALCY) <= GOAL * 1.2 else None


def run(path):
    cfg, players, frames, evs = parse(path)
    evs.sort(key=lambda e: e[0])
    blank = lambda: dict(steps=0, kicks=0, shots=0, gf=0, ga=0)
    stat = {0: {s: blank() for s in STATES}, 1: {s: blank() for s in STATES}}
    label = {}                       # step -> {team: label}
    holder, last_change, ei = None, -10 ** 9, 0
    last_kick = {0: None, 1: None}   # team -> (step)
    goals = []                       # (step, scoring team)

    for t, bx, by, pos in frames:
        while ei < len(evs) and evs[ei][0] <= t:
            et, kind, a = evs[ei]
            ei += 1
            if kind == "kickoff":
                holder, last_change = int(a[0]), et
            elif kind == "kick":
                team = int(a[0]) // 2
                if holder != team:
                    last_change = et
                holder = team
                last_kick[team] = et
                st = stat[team][_lab(holder, team, bx, by, pos, et, last_change)]
                st["kicks"] += 1
                if is_shot(cfg, a, bx, by) is not None:
                    st["shots"] += 1
            elif kind == "goal":
                goals.append((et, int(a[0])))
                last_change = et
        if holder is None:
            continue
        lab = {tm: _lab(holder, tm, bx, by, pos, t, last_change) for tm in (0, 1)}
        label[t] = lab
        for tm in (0, 1):
            stat[tm][lab[tm]]["steps"] += 1

    # 进球归属：算在进球方最后一次触球那一步的局面
    for gstep, gteam in goals:
        ks = last_kick[gteam]
        if ks is None:
            continue
        lab = label.get(ks)
        if not lab:
            continue
        stat[gteam][lab[gteam]]["gf"] += 1
        stat[1 - gteam][lab[1 - gteam]]["ga"] += 1
    return players, stat


def _lab(holder, team, bx, by, pos, t, last_change):
    if t - last_change <= TR:
        return "转换得球" if holder == team else "转换失球"
    if holder == team:
        return "进攻"
    d = min((bx - pos[i][0]) ** 2 + (by - pos[i][1]) ** 2 for i in (2 * team, 2 * team + 1)) ** 0.5
    return "抢球" if d <= PRESS else "防守"


def report(paths, top=None):
    agg = defaultdict(lambda: {s: dict(steps=0, kicks=0, shots=0, gf=0, ga=0) for s in STATES})
    names, n = {}, 0
    for f in paths:
        players, stat = run(f)
        n += 1
        for tm in (0, 1):
            nm = players.get(2 * tm, "?")
            agg[nm]
            for s in STATES:
                for k in agg[nm][s]:
                    agg[nm][s][k] += stat[tm][s][k]
    print(f"回放 {n} 局\n")
    for nm, a in sorted(agg.items(), key=lambda kv: -kv[1]["进攻"]["steps"]):
        tot = sum(a[s]["steps"] for s in STATES) or 1
        print(f"== {nm}   (总进球 {sum(a[s]['gf'] for s in STATES)})")
        print(f"{'局面':10s}{'步数%':>7s}{'进/千步':>9s}{'失/千步':>9s}{'触球/千步':>10s}{'射门/千步':>10s}{'转化%':>7s}")
        for s in STATES:
            d = a[s]; ts = d["steps"] or 1
            conv = d["gf"] * 100 / d["shots"] if d["shots"] else 0
            print(f"{s:10s}{d['steps']*100/tot:6.1f}%{d['gf']*1000/ts:9.2f}{d['ga']*1000/ts:9.2f}"
                  f"{d['kicks']*1000/ts:10.1f}{d['shots']*1000/ts:10.1f}{conv:6.0f}%")
        print()


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "online")
    files = [target] if target.is_file() else sorted(target.glob("*.txt"))
    report([f for f in files if f.stat().st_size > 1000])
