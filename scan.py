#!/usr/bin/env python3
"""批量跑本地陪练家族，量防守站位特征，看能不能把 blk_d 区分开。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import measure

PY = r"C:\AstrBot\.venv\Scripts\python.exe"
ROOT = Path(__file__).parent
TMP = ROOT / "tmp_scan"
TMP.mkdir(exist_ok=True)

BOTS = sys.argv[1].split(",") if len(sys.argv) > 1 else ["c_ws2bd400", "c_ws2bd600", "c_ws2bd800", "c_ws2bd1000"]
SEEDS = [int(x) for x in (sys.argv[2].split(",") if len(sys.argv) > 2 else ["1", "2", "3", "4"])]


def run(opp: str, seed: int) -> Path:
    rp = TMP / f"{opp}_s{seed}.txt"
    if rp.exists():
        return rp
    cmd = [PY, "-u", "play.py", "player.cpp", "--opp", f"build\\{opp}.exe",
           "--games", "1", "--seed", str(seed), "--replay", str(rp)]
    subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return rp


def agg(rows):
    def m(k):
        v = [r[k] for r in rows if r[k] == r[k]]
        return sum(v) / len(v) if v else float("nan")

    return m("lead"), m("lead_m"), m("near"), m("vol")


print(f"{'bot':<16}{'lead':>8}{'lead_m':>9}{'near':>8}{'vol':>6}   frames")
for opp in BOTS:
    rows = []
    for s in SEEDS:
        rp = run(opp, s)
        if not rp.exists():
            continue
        st = measure.summary(str(rp))
        if not st:
            continue
        rows.append(st[1])   # 对手默认在 B 队
    if not rows:
        print(f"{opp:<16}  无数据")
        continue
    a = agg(rows)
    n = sum(r["n"] for r in rows)
    print(f"{opp:<16}{a[0]:>8.0f}{a[1]:>9.0f}{a[2]:>8.0f}{a[3]:>6.2f}   {n}")
