import argparse, json, os, random, subprocess, sys, time
from pathlib import Path

WS = Path(__file__).resolve().parent
PY = r"C:\AstrBot\.venv\Scripts\python.exe"
OPP = "b_cb1bc805ae09"   # 6.3astra

def run(exe, seed, swap):
    cmd = [PY, str(WS / "rank_cli.py"), "test", exe, "--opp", OPP,
           "--seed", str(seed), "--json"]
    if swap:
        cmd.append("--swap")
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(WS), encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr

def dig(obj, key):
    """递归找第一个名为 key 的字段"""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = dig(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = dig(v, key)
            if r is not None:
                return r
    return None

def parse(out):
    try:
        obj = json.loads(out[out.find("{"):])
    except Exception:
        return None
    seats = dig(obj, "seats")
    if not seats:
        return None
    return {"seats": seats,
            "winner": dig(obj, "winner_seat"),
            "end": dig(obj, "end_reason"),
            "digest": dig(obj, "digest"),
            "match_id": dig(obj, "match_id") or dig(obj, "test_game_id")}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exe")
    ap.add_argument("--seeds", default="", help="逗号分隔; 空=随机")
    ap.add_argument("--n", type=int, default=4, help="seed 个数, 每 seed 打两局(含 swap)")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    if not os.environ.get("MEOW_TOKEN", "").strip():
        print("没有 MEOW_TOKEN，试打会 401。先 export MEOW_TOKEN=meow_xxx")
        return 2

    if a.seeds.strip():
        seeds = [int(x) for x in a.seeds.split(",") if x.strip()]
    else:
        rnd = random.Random(int(time.time()))
        seeds = [rnd.randrange(1, 2**31 - 1) for _ in range(a.n)]

    tag = time.strftime("%H%M%S")
    outdir = WS / "logs" / f"ch63_{tag}"
    outdir.mkdir(parents=True, exist_ok=True)

    rows = []
    for sd in seeds:
        for swap in (False, True):
            rc, out, err = run(a.exe, sd, swap)
            (outdir / f"{sd}_{'s' if swap else 'n'}.json").write_text(out or err, encoding="utf-8")
            r = parse(out or "")
            if rc != 0 or not r:
                print(f"seed {sd} swap={swap} 失败: {(err or out or '').strip()[:120]}")
                continue
            seats = r["seats"]
            # 我们的座位: bot 名里带 exe 名的那一边不好认, 用 version/name 兜底
            g = [(s.get("name"), s.get("goals"), s.get("kicks"), s.get("faults_count")) for s in seats]
            rows.append({"seed": sd, "swap": swap, **r, "g": g})
            print(f"seed {sd} swap={int(swap)} -> {g} end={r['end']}")

    print("\n--- 汇总 ---")
    if not rows:
        print("没有成功对局")
        return 1
    print(f"局数 {len(rows)}")
    js = WS / "logs" / f"ch63_{tag}_summary.json"
    js.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("原始 ->", js)
    return 0

if __name__ == "__main__":
    sys.exit(main())
