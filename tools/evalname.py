#!/usr/bin/env python3
"""按名字跑对局：把 player.cpp 里的 BOT_NAME 换成指定名字，编译跑 N 个种子。

用法：
  python tools/evalname.py ace16_l2w1_k600_a850_A11_b1           # 只跑一个名字
  python tools/evalname.py name1 name2 name3 --seeds 11,12,13
输出：每个名字的 总分/场均进失球，以及逐局比分。
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "player.cpp"


def build_variant(name: str) -> Path:
    src = SRC.read_text(encoding="utf-8", errors="replace")
    src = re.sub(r'#define BOT_NAME "[^"]*"', f'#define BOT_NAME "{name}"', src, count=1)
    p = ROOT / "tmp_bot.cpp"
    p.write_text(src, encoding="utf-8")
    return p


def play(bot: Path, seed: int):
    r = subprocess.run([sys.executable, "play.py", str(bot), "--opp", "player.cpp",
                        "--seed", str(seed), "--games", "2"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = []
    for line in (r.stdout + "\n" + r.stderr).splitlines():
        m = re.search(r"seed=\d+, ([AB])队）: (胜|负|平) (\d+):(\d+)", line)
        if m:
            out.append((m.group(1), m.group(2), int(m.group(3)), int(m.group(4))))
    return out


if __name__ == "__main__":
    seeds = [11, 12, 13]
    argv = sys.argv[1:]
    if "--seeds" in argv:
        i = argv.index("--seeds")
        seeds = [int(x) for x in argv[i + 1].split(",")]
        del argv[i:i + 2]
    args = [a for a in argv if not a.startswith("--")]
    rows = []
    for name in args:
        bot = build_variant(name)
        res, gf, ga = [], 0, 0
        for s in seeds:
            g = play(bot, s)
            res.extend(g)
            for side, wl, a, b in g:
                gf += a
                ga += b
        pts = sum(3 if w == "胜" else (1 if w == "平" else 0) for _, w, _, _ in res)
        rows.append((pts, gf, ga, name, res))
        print(f"{name:34s} 积分{pts:2d}  进{gf:2d} 失{ga:2d}  净{gf - ga:+3d}  " +
              " ".join(f"{s}{w}{a}:{b}" for s, w, a, b in res), flush=True)
    rows.sort(key=lambda r: (-r[0], r[2] - r[1]))
    print("\n排名：")
    for pts, gf, ga, name, _ in rows:
        print(f"  {pts:3d}分 净{gf - ga:+3d}  {name}")
