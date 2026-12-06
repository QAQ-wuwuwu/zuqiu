# -*- coding: utf-8 -*-
"""胜率统计：逐局解析 play.py 的 胜/平/败。"""
import argparse, subprocess, sys
res = {"胜": 0, "平": 0, "负": 0}
ap = argparse.ArgumentParser()
ap.add_argument("bot"); ap.add_argument("--opp", default="sparring")
ap.add_argument("--seeds", default="1-16"); ap.add_argument("--games", type=int, default=2)
ap.add_argument("--swap", action="store_true")
a = ap.parse_args()
lo, _, hi = a.seeds.partition("-")
for s in range(int(lo), int(hi) + 1):
    cmd = [sys.executable, "play.py", a.bot, "--opp", a.opp, "--seed", str(s), "--games", str(a.games)]
    if a.swap: cmd.append("--swap")
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    for line in out.splitlines():
        if "seed=" not in line: continue
        for k in res:
            if k in line.split(":")[1] if ":" in line else "":
                res[k] += 1; break
n = sum(res.values())
print("bot=%s opp=%s 场=%d 胜=%d 平=%d 负=%d 胜率=%.1f%% 不败率=%.1f%%" % (
    a.bot, a.opp, n, res["胜"], res["平"], res["负"], 100.0*res["胜"]/max(n,1), 100.0*(res["胜"]+res["平"])/max(n,1)))
