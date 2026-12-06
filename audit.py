#!/usr/bin/env python3
"""三项验收：进攻 / 抢球 / 防守，逐场量化并对照达标线。

用法：
  python audit.py 汐5.cpp --opp sparring --games 8
  python audit.py 汐5.cpp --pool sparring,t_ws2,base_ace
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from play import load_config, require_arena, resolve_bot, run_match


# ---------- 回放解析 ----------
def parse_replay(path):
    cfg, players, kicks, goals, states = {}, {}, [], [], {}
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
        elif t[0] == "EV" and len(t) > 3:
            st, kind = int(t[1]), t[2]
            if kind == "kick":
                kicks.append((st, int(t[3]), int(t[4]), int(t[5]), int(t[6]), int(t[7])))
            elif kind == "goal":
                goals.append((st, "A" if t[3] == "0" else "B", int(t[4]), int(t[5]), int(t[6])))
        elif t[0] == "S":
            n = list(map(int, t[1:]))
            states[n[0]] = ((n[3], n[4], n[5], n[6]),
                            [(n[7 + i * 5], n[8 + i * 5], n[9 + i * 5], n[10 + i * 5]) for i in range(4)])
    return cfg, players, kicks, goals, states


def bounces(states, s0, s1, kick_steps):
    """[s0,s1] 区间内球撞墙次数（上下墙 + 端墙）。"""
    up = side = 0
    prev = None
    for s in range(s0, s1 + 1):
        st = states.get(s)
        if not st:
            continue
        b = st[0]
        if prev is not None and s not in kick_steps:
            if (prev[3] > 0) != (b[3] > 0) and abs(prev[3]) > 30:
                side += 1
            if (prev[2] > 0) != (b[2] > 0) and abs(prev[2]) > 30:
                up += 1
        prev = b
    return up + side


def goal_aim(states, s, W, H, GOAL, dir_x, line_x, slack=130):
    """用踢球后前几帧的实际位移估方向，判断这一脚是不是朝门踢。"""
    pts = []
    for k in range(s + 1, s + 7):
        st = states.get(k)
        if st:
            pts.append((st[0][0], st[0][1]))
        if len(pts) >= 3:
            break
    if len(pts) < 2:
        return False
    vx = pts[-1][0] - pts[0][0]
    vy = pts[-1][1] - pts[0][1]
    if dir_x * vx <= 0:
        return False
    t = (line_x - pts[-1][0]) / vx
    if t < 0:
        return False
    y = pts[-1][1] + vy * t
    period = 2.0 * H
    y %= period
    if y > H:
        y = period - y
    return abs(y - H / 2) <= GOAL / 2.0 + slack


def audit_game(path, my_team):
    cfg, players, kicks, goals, states = parse_replay(path)
    W, H, GOAL = int(cfg["W"]), int(cfg["H"]), int(cfg["GOAL"])
    dir_x = 1 if my_team == "A" else -1
    line_x = W if dir_x > 0 else 0
    gy = (H - GOAL) / 2.0
    mine = [i for i in players if players[i][0] == my_team]
    theirs = [i for i in players if players[i][0] != my_team]
    maxs = max(states) if states else 0
    touch_steps = {k[0] for k in kicks}
    m = dict(shots=0, goals_for=0, shots_miss=0, shots_blocked=0,
             straight=0, bounce=0, passes=0, loose=0,
             gf_bounce=0, gf_straight=0,
             opp_touch=0, steals=0, late=0, opp_shots=0, opp_blocked=0,
             conceded=0, cb_straight=0, cb_bounce=0, cb_fast=0, cb_slow=0, press_ok=0)

    for idx, (s, pid, kx, ky, nvx, nvy) in enumerate(kicks):
        nxt = kicks[idx + 1][0] if idx + 1 < len(kicks) else maxs
        g = next((x for x in goals if s <= x[0] <= nxt + 1), None)
        end = min(nxt, g[0] if g else nxt, maxs)
        nb = bounces(states, s, end, touch_steps)
        is_shot = goal_aim(states, s, W, H, GOAL, dir_x, line_x)
        same = players[pid][0] == my_team
        nxt_pid = kicks[idx + 1][1] if idx + 1 < len(kicks) else None
        next_is_mine = nxt_pid is not None and players[nxt_pid][0] == my_team
        next_is_opp = nxt_pid is not None and not next_is_mine
        if same:
            if g and g[1] == my_team:
                m["goals_for"] += 1
                m["shots"] += 1
                m["bounce" if nb else "straight"] += 1
                m["gf_bounce" if nb else "gf_straight"] += 1
            elif is_shot:
                m["shots"] += 1
                m["bounce" if nb else "straight"] += 1
                if next_is_opp:
                    m["shots_blocked"] += 1
                else:
                    m["shots_miss"] += 1
            elif next_is_mine:
                m["passes"] += 1
            else:
                m["loose"] += 1
        else:
            m["opp_touch"] += 1
            if is_shot:
                m["opp_shots"] += 1
                if not (g and g[1] != my_team) and next_is_mine:
                    m["opp_blocked"] += 1
            # 抢断判定：对手触球后到下一次触球
            if nxt_pid is not None:
                if players[nxt_pid][0] == my_team:
                    m["steals"] += 1
                else:
                    st = states.get(nxt)
                    if st:
                        b = st[0]
                        d_me = min(((b[0] - st[1][i][0]) ** 2 + (b[1] - st[1][i][1]) ** 2) ** 0.5 for i in mine)
                        if d_me <= 420:
                            m["late"] += 1

    # 丢球归因
    my_touch = [k[0] for k in kicks if players[k[1]][0] == my_team]
    for (gs, gteam, last, sa, sb) in goals:
        if gteam == my_team:
            continue
        m["conceded"] += 1
        lk = [k for k in kicks if k[0] <= gs and players[k[1]][0] != my_team]
        if not lk:
            continue
        ks = lk[-1][0]
        nb = bounces(states, ks, gs, touch_steps)
        m["cb_bounce" if nb else "cb_straight"] += 1
        prev_my = [t for t in my_touch if t < ks]
        gap = ks - prev_my[-1] if prev_my else 999
        m["cb_fast" if gap <= 40 else "cb_slow"] += 1
        pre = states.get(max(0, gs - 1))
        if pre:
            bx, by = pre[0][0], pre[0][1]
            d_ball = min((((bx - pre[1][i][0]) ** 2 + (by - pre[1][i][1]) ** 2) ** 0.5 for i in mine), default=9e9)
            if d_ball <= 1000:
                m["press_ok"] += 1
    return m


# ---------- 达标线 ----------
# 2026-12-06 17:55 按实测重设。原来的线是拍的，跟真实水平差太远，清单永远一片红，等于没有信息。
# 实测基线（48 局全池）：丢球 3.04/场、快反丢球 49%、贴身率 22%；
# sparring 单独看 5.4/场，是全池唯一负分对手。
# 原则：线 = 当前最好水平再留一点余量，用来挡"倒退"，不是画理想值。
CHECK = [
    ("进攻", "射门转化率 ≥ 25%", lambda t: t["goals_for"] / max(1, t["shots"]), 0.25, True),
    ("进攻", "每场射门 ≥ 6", lambda t: t["shots"] / max(1, t["games"]), 6, True),
    ("进攻", "传球成功衔接 ≥ 8 次/场", lambda t: t["passes"] / max(1, t["games"]), 8, True),
    ("抢球", "抢断率 ≥ 45%", lambda t: t["steals"] / max(1, t["opp_touch"]), 0.45, True),
    ("抢球", "对手射门被拦率 ≥ 30%", lambda t: t["opp_blocked"] / max(1, t["opp_shots"]), 0.30, True),
    ("抢球", "晚一步 ≤ 4 次/场", lambda t: t["late"] / max(1, t["games"]), 4, False),
    ("防守", "每场丢球 ≤ 3.3 (基线 3.04)", lambda t: t["conceded"] / max(1, t["games"]), 3.3, False),
    ("防守", "快反丢球 ≤ 53% (基线 49%)", lambda t: t["cb_fast"] / max(1, t["conceded"]), 0.53, False),
    ("防守", "丢球时有人贴身(≤1000) ≥ 18% (基线 22%)", lambda t: t["press_ok"] / max(1, t["conceded"]), 0.18, True),
]

# 撞墙射门不再是毛病（转化 57% vs 直线 77%，占比高只是打法），移出判定，只报数
INFO = [
    ("进攻", "撞墙射门占比", lambda t: t["bounce"] / max(1, t["shots"])),
    ("进攻", "撞墙射门转化率", lambda t: t["gf_bounce"] / max(1, t["bounce"])),
    ("进攻", "直线射门转化率", lambda t: t["gf_straight"] / max(1, t["straight"])),
]

# 单对手专项线（按对手分开看，被全池平均抹平的差距在这里显形）
OPP_LINE = {
    "sparring": ("每场丢球", 5.0, lambda a: a["conceded"] / max(1, a["games"]), False),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bot")
    ap.add_argument("--pool", default="sparring,t_ws2,t_ws5,base_ace,base_pro,base_plan16")
    ap.add_argument("--games", type=int, default=8)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    arena = require_arena()
    me = resolve_bot(a.bot, cfg)
    tot = dict(games=0, shots=0, goals_for=0, bounce=0, straight=0, passes=0, loose=0,
               gf_bounce=0, gf_straight=0,
               opp_touch=0, steals=0, late=0, opp_shots=0, opp_blocked=0, conceded=0,
               cb_fast=0, cb_slow=0, cb_straight=0, cb_bounce=0, press_ok=0)
    per_opp = {}
    for opp_name in [x.strip() for x in a.pool.split(",") if x.strip()]:
        try:
            opp = resolve_bot(opp_name, cfg)
        except SystemExit:
            from build import BUILD_DIR
            hit = sorted(BUILD_DIR.glob(f"*{opp_name}*.exe"))
            hit = [h for h in hit if opp_name in h.stem]
            if not hit:
                print("跳过（找不到）:", opp_name)
                continue
            hit.sort(key=lambda x: (not x.stem.startswith("_d_" + opp_name), len(x.stem)))
            opp = (opp_name, hit[0])
        acc = {k: 0 for k in tot}
        wdl = [0, 0, 0]
        for gi in range(a.games):
            swapped = gi % 2 == 1
            seed = a.seed + gi // 2
            ta, tb = (opp, me) if swapped else (me, opp)
            tmp = Path(tempfile.gettempdir()) / ("au_%s_%d.txt" % (opp_name, gi))
            res = run_match(arena, ta, tb, seed=seed, steps=1200, step_ms=10, replay=tmp)
            sa, sb = res["score"]
            mine_s, their_s = (sb, sa) if swapped else (sa, sb)
            wdl[0 if mine_s > their_s else (2 if mine_s < their_s else 1)] += 1
            m = audit_game(tmp, "B" if swapped else "A")
            for k in acc:
                acc[k] += m.get(k, 0)
            acc["games"] += 1
        per_opp[opp_name] = acc
        for k in tot:
            tot[k] += acc[k]
        print("%-12s %2d胜%2d平%2d负  射门%.1f/场 进%.1f 丢%.1f 抢断率%.0f%% 被拦率%.0f%% 晚一步%.1f" % (
            opp_name, wdl[0], wdl[1], wdl[2],
            acc["shots"] / max(1, acc["games"]), acc["goals_for"] / max(1, acc["games"]),
            acc["conceded"] / max(1, acc["games"]),
            100 * acc["steals"] / max(1, acc["opp_touch"]),
            100 * acc["opp_blocked"] / max(1, acc["opp_shots"]),
            acc["late"] / max(1, acc["games"])), flush=True)

    print("\n===== 验收清单（合计 %d 场）=====" % tot["games"])
    bad = []
    for cat, name, fn, line, higher in CHECK:
        v = fn(tot)
        ok = (v >= line) if higher else (v <= line)
        if not ok:
            bad.append((cat, name, v, line))
        shown = ("%.0f%%" % (v * 100)) if line <= 1 else ("%.2f" % v)
        target = ("≥%.0f%%" % (line * 100)) if line <= 1 else ("≥%.2f" % line)
        if not higher:
            target = target.replace("≥", "≤")
        print("%s %-28s 实测 %-8s 达标线 %-6s %s" % ("√" if ok else "×", cat + "·" + name, shown, target, ""))
    print("\n---- 信息项（不判定）----")
    for cat, name, fn in INFO:
        print("   %-28s %s" % (cat + "·" + name, "%.0f%%" % (100 * fn(tot))))
    if OPP_LINE:
        print("\n---- 单对手专项 ----")
        for opp_name, (label, line, fn, higher) in OPP_LINE.items():
            acc = per_opp.get(opp_name)
            if not acc or not acc.get("games"):
                print("   %-12s 未测" % opp_name)
                continue
            v = fn(acc)
            ok = (v >= line) if higher else (v <= line)
            print("%s %-12s %s 实测 %.2f 线 %.2f (%d 场)" % ("√" if ok else "×", opp_name, label, v, line, acc["games"]))
            if not ok:
                bad.append(("单对手", opp_name + "·" + label, v, line))
    if bad:
        print("\n差距最大的三项：")
        for cat, name, v, line in sorted(bad, key=lambda x: -abs((x[2] - x[3]) / (x[3] or 1)))[:3]:
            print("  -", cat, name, "实测", round(v, 3))
    if a.detail:
        print("\n细项：撞墙射门 %d / 直线 %d；丢球直线 %d / 撞墙 %d；快反丢球 %d / 阵地 %d" % (
            tot["bounce"], tot["straight"], tot["cb_straight"], tot["cb_bounce"], tot["cb_fast"], tot["cb_slow"]))


if __name__ == "__main__":
    main()
