#!/usr/bin/env python3
"""线上公开回放采样：按 bot_id 拉对局，下载回放，量防守站位特征。

用法: pull_online.py b_xxx:4 b_yyy:4    (bot_id:局数)
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import measure

PY = r"C:\AstrBot\.venv\Scripts\python.exe"
ROOT = Path(__file__).parent
ON = ROOT / "online"
ON.mkdir(exist_ok=True)


def cli(*args: str) -> str:
    r = subprocess.run([PY, "-u", "rank_cli.py", *args], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.stdout


def fetch(bot: str, n: int) -> list[dict]:
    mf = ON / f"matches_{bot}.json"
    if mf.exists():
        data = json.loads(mf.read_text(encoding="utf-8"))
    else:
        out = cli("matches", "--bot-id", bot, "--json")
        try:
            data = json.loads(out)
        except ValueError:
            print(f"  [{bot}] matches 解析失败", out[:200])
            return []
        mf.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return (data.get("matches") or [])[:n]


def main() -> int:
    specs = sys.argv[1:]
    if not specs:
        specs = ["b_cb1bc805ae09:4"]
    got = defaultdict(set)   # 名字 -> 回放文件
    for spec in specs:
        bot, _, n = spec.partition(":")
        n = int(n or 4)
        ms = fetch(bot, n)
        print(f"{bot}: {len(ms)} 局待下", flush=True)
        for m in ms:
            mid = m["match_id"]
            rp = ON / f"{mid}.txt"
            if not rp.exists():
                cli("replay", mid, "-o", str(rp))
            if not rp.exists():
                continue
            names = measure.parse(str(rp))[4]
            for k in (0, 2):
                got[names[k]].add(rp.name)
    print()
    print(f"{'bot':<34}{'局':>3}{'帧':>6}{'lead':>8}{'lead_m':>9}{'near':>7}{'vol':>6}")
    rows = []
    for name, files in got.items():
        agg = defaultdict(list)
        frames = 0
        for f in files:
            s = measure.summary(str(ON / f))
            if not s:
                continue
            names = measure.parse(str(ON / f))[4]
            team = 0 if names[0] == name else 2
            d = s[0 if team == 0 else 1]
            if d["n"] == 0:
                continue
            frames += d["n"]
            for k in ("lead", "lead_m", "near", "vol"):
                agg[k].append(d[k])
        if frames < 60:
            continue
        rows.append((name, len(files), frames, *[sum(agg[k]) / len(agg[k]) for k in ("lead", "lead_m", "near", "vol")]))
    rows.sort(key=lambda r: -r[3])
    for r in rows:
        print(f"{r[0][:32]:<34}{r[1]:>3}{r[2]:>6}{r[3]:>8.0f}{r[4]:>9.0f}{r[5]:>7.0f}{r[6]:>6.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
