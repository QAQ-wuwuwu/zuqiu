"""回合层指标（补充 frame.py 的局面层）

一回合 = 同一队连续触球的一段。局面层有个结构性缺陷: 「抢球」局面里永远不会出现我方触球,
因为抢下来的那一脚本身就换手了 —— 所以抢断只能按回合口径算:
  对方回合数 = 100, 其中 N 个以我方触球结束 -> 抢断率 = N/100
  我方回合丢掉后, 对方 25 步内射门 = 快反威胁

输出: 抢断率 / 每回合触球 / 每回合射门 / 每回合进球 / 被抢后 25 步内对方射门率
"""
import sys
from pathlib import Path
from collections import defaultdict

HOT = 25   # 丢球后多少步内算快反


def spells(path):
    import frame
    cfg, players, frames, evs = frame.parse(path)
    evs.sort(key=lambda e: e[0])
    kicks, goals = [], []
    for t, k, a in evs:
        if k == "kick":
            kicks.append((t, int(a[0]) // 2))
        elif k == "goal":
            goals.append((t, int(a[0])))
    out = {0: [], 1: []}          # team -> [dict]
    i = 0
    while i < len(kicks):
        team = kicks[i][1]
        seq = [kicks[i]]
        j = i + 1
        while j < len(kicks) and kicks[j][1] == team:
            seq.append(kicks[j]); j += 1
        start, last = seq[0][0], seq[-1][0]
        end = kicks[j][0] if j < len(kicks) else 10 ** 9
        g = [t for t, tm in goals if tm == team and start <= t <= end + 1]
        out[team].append(dict(start=start, last=last, end=end, n=len(seq),
                              goals=len(g), goal_step=g[0] if g else None))
        i = j
    return out


def run(paths):
    agg = defaultdict(lambda: defaultdict(float))
    names = {}
    for f in paths:
        import frame
        cfg, players, _, _ = frame.parse(f)
        names[0] = players.get(0, "?"); names[1] = players.get(2, "?")
        sp = spells(f)
        for team in (0, 1):
            nm = names[team]; a = agg[nm]
            mine = sp[team]; theirs = sp[1 - team]
            a["n"] += len(mine)
            a["kicks"] += sum(s["n"] for s in mine)
            a["goals"] += sum(s["goals"] for s in mine)
            a["turn"] += sum(1 for s in mine if s["end"] < 10 ** 9)
            a["hot"] += sum(1 for s in mine if s["goal_step"] is not None and s["n"] == 1)
            # 快反: 我方回合被对方紧跟一脚结束, 且对方在 HOT 步内射门/进球
            opp = sorted(theirs, key=lambda s: s["start"])
            for s in mine:
                if s["end"] >= 10 ** 9:
                    continue
                nxt = next((o for o in opp if o["start"] >= s["end"]), None)
                if nxt and nxt["start"] - s["end"] <= HOT:
                    a["hot_n"] += 1
                    if nxt["goals"]:
                        a["hot_ga"] += 1
    for nm, a in agg.items():
        n = a["n"] or 1
        print(f"== {nm}")
        print(f"  回合 {int(a['n'])}  每回合触球 {a['kicks']/n:.2f}  每回合进球 {a['goals']/n:.3f}"
              f"  一触即射得分 {int(a['hot'])}")
        print(f"  丢球后 {HOT} 步内被紧跟一脚 {a['hot_n']/n*100:.1f}% 其中对方得分 {a['hot_ga']/n*100:.1f}%")


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "online")
    files = [target] if target.is_file() else sorted(target.glob("*.txt"))
    sys.path.insert(0, str(Path(__file__).parent))
    run([f for f in files if f.stat().st_size > 1000])
