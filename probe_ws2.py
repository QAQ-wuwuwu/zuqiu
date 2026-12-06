"""鎷?c_ws2bd1000锛氶€愬眬鏄庣粏 + 鎹㈣竟/绉嶅瓙/鍒嗗樊鍒嗘瀽銆?""
import glob
import json
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pool import _one, pool_opponents  # noqa: E402

OPP = sys.argv[1] if len(sys.argv) > 1 else "c_ws2bd1000"
GAMES = int(sys.argv[2]) if len(sys.argv) > 2 else 30
SEEDS = [1, 2, 3, 4, 5, 6, 7, 8]


def main():
    target = [x for x in pool_opponents() if x[0] == OPP][0]
    jobs = []
    for i in range(GAMES):
        jobs.append(("player.cpp", target[0], target[1], SEEDS[(i // 2) % len(SEEDS)], i % 2 == 1))
    with ProcessPoolExecutor(max_workers=2) as ex:
        rows = list(ex.map(_one, jobs, chunksize=2))

    print(f"== {OPP}  {GAMES} 灞€ ==")
    for r in sorted(rows, key=lambda r: (r["seed"], r["swap"])):
        d = r["my"] - r["opp_g"]
        print(f"seed{r['seed']} swap={int(r['swap'])}  {r['my']:2d}:{r['opp_g']:<2d} {d:+3d}  wall={r['wall']} faults={r['faults']}")

    def stat(rows):
        w = sum(1 for r in rows if r["my"] > r["opp_g"])
        d = sum(1 for r in rows if r["my"] == r["opp_g"])
        return f"W{w}D{d}L{len(rows)-w-d}  {sum(r['my'] for r in rows)}:{sum(r['opp_g'] for r in rows)}"

    print("\n== 鎹㈣竟 ==")
    for sw in (0, 1):
        rs = [r for r in rows if r["swap"] == bool(sw)]
        print(f"{'鍚庢墜(swap)' if sw else '鍏堟墜     '} {stat(rs)}")
    print("\n== 鎸夌瀛?==")
    by_seed = defaultdict(list)
    for r in rows:
        by_seed[r["seed"]].append(r)
    for s in sorted(by_seed):
        print(f"seed{s}: {stat(by_seed[s])}")
    diff = Counter(r["my"] - r["opp_g"] for r in rows)
    print("\n== 鍒嗗樊鍒嗗竷 ==")
    for k in sorted(diff):
        print(f"{k:+3d}: {'#' * diff[k]} {diff[k]}")
    near = sum(v for k, v in diff.items() if abs(k) <= 2)
    print(f"|宸畖<=2 鐨勫眬: {near}/{len(rows)}")
    print(f"faults 鍚堣: {sum(r['faults'] for r in rows)}")
    json.dump(rows, open(f"probe_{OPP.split('#')[0]}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
